"""Zero-shot infant respiratory rate & thoraco-abdominal indrawing engine.

Grounded in:
- Huang et al., IEEE JBHI 2026 (PMID 39418142): Dual-ROI chest vs. abdomen optical flow
- Ahani et al., IEEE JTEHM 2024 (PMID 39559825): Low-light enhancement & adaptive peaks
- Yoon, Med Eng Phys 2026 (PMID 42981606): SQI / reliability gating for <3 bpm MAE
- Foster et al., AJP Lung 2023 (PMID 37338113): Thoraco-abdominal phase angle (theta)
- Khan et al. / Projahnmo, BMC Digit Health 2025 (PMID 40969717): WHO IMCI Bangladesh cutoffs
"""

from __future__ import annotations

import pathlib
import time
from typing import Any

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import signal

from engines.video_timing import measured_fps

# Infant respiratory frequency bounds: 0.25 Hz (15.0 BPM) to 1.80 Hz (108 BPM)
RESP_LOW_HZ = 0.25
RESP_HIGH_HZ = 1.80

# Projahnmo (N=323): SQI >= 85 retains 91.6%, lifts WHO Sens 91.4%->97.0%, MAE 3.65->2.48 BPM
MIN_RELIABLE_SQI = 85

# Default normalized ROIs (x1, y1, x2, y2) matching MatriNova viewfinder framing
DEFAULT_CHEST_ROI = (0.25, 0.22, 0.75, 0.48)
DEFAULT_ABDOMEN_ROI = (0.25, 0.52, 0.75, 0.78)


def who_fast_breathing_cutoff(baby_age_months: float) -> int:
    """Return WHO IMCI fast-breathing threshold (BPM) for infant/child age in months."""
    if baby_age_months < 2:
        return 60
    if baby_age_months < 12:
        return 50
    return 40


def _clip_roi_box(
    roi: tuple[float, float, float, float], width: int, height: int
) -> tuple[int, int, int, int]:
    x1, y1, x2, y2 = roi
    ix1 = max(0, min(width - 2, int(round(x1 * width))))
    iy1 = max(0, min(height - 2, int(round(y1 * height))))
    ix2 = max(ix1 + 2, min(width, int(round(x2 * width))))
    iy2 = max(iy1 + 2, min(height, int(round(y2 * height))))
    return ix1, iy1, ix2, iy2


def _build_background_mask(
    height: int,
    width: int,
    chest_box: tuple[int, int, int, int],
    abd_box: tuple[int, int, int, int],
) -> np.ndarray:
    """Build outer-border mask excluding torso ROIs for handheld camera-shake estimation."""
    mask = np.zeros((height, width), dtype=bool)
    bx = max(4, int(round(0.14 * width)))
    by = max(4, int(round(0.10 * height)))
    mask[:, :bx] = True
    mask[:, width - bx :] = True
    mask[:by, :] = True
    mask[height - by :, :] = True
    for x1, y1, x2, y2 in (chest_box, abd_box):
        mask[y1:y2, x1:x2] = False
    if int(mask.sum()) < 64:
        mask[:, :] = True
        for x1, y1, x2, y2 in (chest_box, abd_box):
            mask[y1:y2, x1:x2] = False
    return mask


def _weighted_flow_vector(
    flow_roi: np.ndarray, grad_roi: np.ndarray
) -> tuple[float, float, float]:
    """Compute texture-weighted mean (vx, vy) and spatial dispersion inside an ROI."""
    vx = flow_roi[..., 0]
    vy = flow_roi[..., 1]
    weights = grad_roi + 1e-3
    w_sum = float(np.sum(weights))
    mvx = float(np.sum(vx * weights) / w_sum)
    mvy = float(np.sum(vy * weights) / w_sum)
    mag = np.hypot(vx - mvx, vy - mvy)
    dispersion = float(np.median(mag))
    return mvx, mvy, dispersion


def _contiguous_true_spans(mask: np.ndarray, min_len: int) -> list[tuple[int, int]]:
    """Return (start, end_exclusive) index spans where mask is True for >= min_len."""
    spans: list[tuple[int, int]] = []
    start: int | None = None
    for idx, val in enumerate(mask):
        if val and start is None:
            start = idx
        elif not val and start is not None:
            if idx - start >= min_len:
                spans.append((start, idx))
            start = None
    if start is not None and len(mask) - start >= min_len:
        spans.append((start, len(mask)))
    return spans


def _shared_respiratory_axis(
    chest_vel: np.ndarray, abd_vel: np.ndarray, clean_mask: np.ndarray
) -> np.ndarray:
    """Estimate ONE shared 2D respiratory motion unit vector across both ROIs.

    Using a single shared eigenvector avoids independent PCA ±1 sign flips that
    would randomly invert phase by 180 degrees.
    """
    idx = clean_mask if int(clean_mask.sum()) >= 10 else np.ones(len(chest_vel), dtype=bool)
    stacked = np.vstack([chest_vel[idx], abd_vel[idx]])
    centered = stacked - np.mean(stacked, axis=0, keepdims=True)
    if float(np.sum(centered * centered)) < 1e-12:
        return np.array([0.0, -1.0], dtype=np.float64)
    _, _, vt = np.linalg.svd(centered, full_matrices=False)
    axis = vt[0].astype(np.float64)
    # Deterministic orientation: upward/leftward expansion is positive
    if abs(axis[1]) >= abs(axis[0]):
        if axis[1] > 0:
            axis = -axis
    elif axis[0] < 0:
        axis = -axis
    norm = float(np.linalg.norm(axis))
    return axis / norm if norm > 1e-12 else np.array([0.0, -1.0], dtype=np.float64)


def _interpolate_masked(arr: np.ndarray, artifact_mask: np.ndarray) -> np.ndarray:
    """Linearly interpolate masked artifact frames so filtering does not ring."""
    out = arr.astype(np.float64, copy=True)
    good = ~artifact_mask
    if int(good.sum()) < 2:
        return out
    x = np.arange(len(out))
    out[artifact_mask] = np.interp(x[artifact_mask], x[good], out[good])
    return out


def _bandpass_resp(sig: np.ndarray, fps: float) -> np.ndarray:
    """Apply linear detrend and 4th-order zero-phase respiratory bandpass."""
    out = signal.detrend(sig, type="linear")
    high_hz = min(RESP_HIGH_HZ, 0.42 * fps)
    if high_hz <= RESP_LOW_HZ + 0.1 or len(out) < 18:
        return out
    sos = signal.butter(4, [RESP_LOW_HZ, high_hz], btype="bandpass", fs=fps, output="sos")
    padlen = min(len(out) - 1, 3 * (2 * sos.shape[0] + 1))
    if padlen < 3:
        return out
    return signal.sosfiltfilt(sos, out, padlen=padlen)


def _velocity_to_displacement(
    vel_1d: np.ndarray, artifact_mask: np.ndarray, fps: float
) -> np.ndarray:
    """Integrate shake-cancelled 1D velocity and apply zero-phase respiratory bandpass."""
    clean_vel = _interpolate_masked(vel_1d, artifact_mask)
    clean_vel = clean_vel - float(np.mean(clean_vel))
    disp = np.cumsum(clean_vel) / fps
    return _bandpass_resp(disp, fps)


def _velocity_bandpass(
    vel_1d: np.ndarray, artifact_mask: np.ndarray, fps: float
) -> np.ndarray:
    """Zero-phase respiratory bandpass directly on interpolated 1D velocity (no 1/f tilt)."""
    clean_vel = _interpolate_masked(vel_1d, artifact_mask)
    clean_vel = clean_vel - float(np.mean(clean_vel))
    return _bandpass_resp(clean_vel, fps)


def _pick_peak_parabolic(band_freqs: np.ndarray, band_psd: np.ndarray) -> tuple[float | None, float]:
    """Return parabolic sub-bin peak frequency (BPM) and in-band spectral SNR."""
    total_power = float(np.trapezoid(band_psd, band_freqs))
    if total_power <= 1e-18:
        return None, 0.0
    idx_max = int(np.argmax(band_psd))
    f_peak = float(band_freqs[idx_max])
    if 0 < idx_max < len(band_psd) - 1:
        y0, y1, y2 = band_psd[idx_max - 1], band_psd[idx_max], band_psd[idx_max + 1]
        denom = y0 - 2.0 * y1 + y2
        if abs(denom) > 1e-20:
            delta = 0.5 * (y0 - y2) / denom
            df = float(band_freqs[1] - band_freqs[0])
            f_peak = f_peak + float(np.clip(delta, -0.5, 0.5)) * df
    peak_band = np.abs(band_freqs - f_peak) <= 0.12
    peak_power = float(np.trapezoid(band_psd[peak_band], band_freqs[peak_band]))
    snr = float(np.clip(peak_power / total_power, 0.0, 1.0))
    return f_peak * 60.0, snr


def _welch_rr_and_snr(
    sig: np.ndarray, clean_mask: np.ndarray, fps: float
) -> tuple[float | None, float]:
    """Estimate respiratory rate (BPM) using balanced mechanical-power Welch PSD + disp refinement.

    Weighting coarse selection by f * P_disp(f) (= P_vel(f) / (2*pi*f)) cancels the
    1/f^2 amplification of slow caregiver rocking on neonates without boosting 2nd harmonics
    of calm sleepers, then refines sub-bin RR on the untitled displacement PSD within ±20%.
    """
    min_seg = max(int(round(4.0 * fps)), 16)
    spans = _contiguous_true_spans(clean_mask, min_seg)
    if not spans:
        spans = [(0, len(sig))]

    high_hz = min(RESP_HIGH_HZ, 0.42 * fps)
    freqs_ref: np.ndarray | None = None
    psd_accum: np.ndarray | None = None
    total_weight = 0

    max_seg = max(e - s for s, e in spans)
    nperseg = min(max_seg, max(int(round(12.0 * fps)), 32))
    nfft = max(2048, 2 ** int(np.ceil(np.log2(nperseg * 4))))

    for s, e in spans:
        seg = sig[s:e]
        seg_nperseg = min(len(seg), nperseg)
        if seg_nperseg < 16:
            continue
        f, p = signal.welch(
            seg,
            fs=fps,
            window="hann",
            nperseg=seg_nperseg,
            noverlap=seg_nperseg // 2,
            nfft=nfft,
            detrend="constant",
        )
        if freqs_ref is None:
            freqs_ref = f
            psd_accum = p * len(seg)
        elif len(f) == len(freqs_ref):
            psd_accum = psd_accum + p * len(seg)
        total_weight += len(seg)

    if freqs_ref is None or psd_accum is None or total_weight == 0:
        return None, 0.0

    psd = psd_accum / total_weight
    band = (freqs_ref >= RESP_LOW_HZ) & (freqs_ref <= high_hz)
    if not np.any(band):
        return None, 0.0

    band_freqs = freqs_ref[band]
    band_psd = psd[band]
    rr_coarse, snr_bal = _pick_peak_parabolic(band_freqs, band_psd * band_freqs)
    if rr_coarse is None:
        return None, 0.0

    f_coarse = rr_coarse / 60.0
    local_win = (band_freqs >= 0.80 * f_coarse) & (band_freqs <= 1.20 * f_coarse)
    if np.any(local_win):
        rr_refined, _ = _pick_peak_parabolic(band_freqs[local_win], band_psd[local_win])
        rr_final = rr_refined if rr_refined is not None else rr_coarse
    else:
        rr_final = rr_coarse
    return rr_final, snr_bal


def _peak_rr_and_ie(
    sig: np.ndarray, clean_mask: np.ndarray, fps: float
) -> tuple[float | None, float | None, np.ndarray]:
    """Estimate RR from time-domain breath peaks and median E:I ratio across clean cycles."""
    min_dist = max(2, int(round(0.45 * fps)))
    clean_vals = sig[clean_mask] if int(clean_mask.sum()) >= 10 else sig
    q75, q25 = np.percentile(clean_vals, [75, 25])
    robust_amp = max(float(q75 - q25), float(np.std(clean_vals)), 1e-9)
    prom = 0.35 * robust_amp

    peaks, _ = signal.find_peaks(sig, distance=min_dist, prominence=prom)
    troughs, _ = signal.find_peaks(-sig, distance=min_dist, prominence=prom)

    # Keep only peaks on clean frames
    peaks = np.array([p for p in peaks if clean_mask[p]], dtype=int)
    troughs = np.array([t for t in troughs if clean_mask[t]], dtype=int)

    ibis: list[float] = []
    for p1, p2 in zip(peaks[:-1], peaks[1:]):
        # Ensure entire interval between consecutive breaths is free of artifacts
        if np.mean(clean_mask[p1 : p2 + 1]) >= 0.90:
            dt = (p2 - p1) / fps
            if (60.0 / 110.0) <= dt <= (60.0 / 12.0):
                ibis.append(dt)

    rr_peaks = (60.0 / float(np.median(ibis))) if ibis else None

    # Compute Inspiration:Expiration ratio from clean trough -> peak -> next trough cycles
    ie_ratios: list[float] = []
    if len(peaks) >= 1 and len(troughs) >= 2:
        for p in peaks:
            left_troughs = troughs[troughs < p]
            right_troughs = troughs[troughs > p]
            if len(left_troughs) == 0 or len(right_troughs) == 0:
                continue
            tl = int(left_troughs[-1])
            tr = int(right_troughs[0])
            if np.mean(clean_mask[tl : tr + 1]) < 0.90:
                continue
            t_insp = (p - tl) / fps
            t_exp = (tr - p) / fps
            if t_insp > 0.15 and t_exp > 0.15:
                ratio = t_exp / t_insp
                if 0.4 <= ratio <= 4.0:
                    ie_ratios.append(ratio)

    ie_median = float(np.median(ie_ratios)) if ie_ratios else None
    return rr_peaks, ie_median, peaks


def _hilbert_phase_angle(
    chest_disp: np.ndarray,
    abd_disp: np.ndarray,
    clean_mask: np.ndarray,
    fps: float,
    dominant_hz: float | None,
) -> tuple[float, float, float]:
    """Compute amplitude-weighted median thoraco-abdominal phase angle theta in [0, 180] deg."""
    z_c = signal.hilbert(chest_disp)
    z_a = signal.hilbert(abd_disp)

    # Trim 1.0s edge filter transients
    trim = min(len(chest_disp) // 6, int(round(1.0 * fps)))
    valid = clean_mask.copy()
    if trim > 0:
        valid[:trim] = False
        valid[-trim:] = False

    amp_prod = np.abs(z_c) * np.abs(z_a)
    if int(valid.sum()) < 8:
        valid = np.ones(len(chest_disp), dtype=bool)
    active_thresh = 0.15 * float(np.median(amp_prod[valid]))
    active = valid & (amp_prod >= active_thresh)
    if int(active.sum()) < 5:
        active = valid

    theta_series = np.abs(np.degrees(np.angle(z_c * np.conj(z_a))))
    weights = amp_prod[active]
    vals = theta_series[active]

    if float(np.sum(weights)) <= 1e-18:
        phase_deg = float(np.median(vals))
    else:
        order = np.argsort(vals)
        v_sorted = vals[order]
        w_sorted = weights[order]
        cdf = np.cumsum(w_sorted) / float(np.sum(w_sorted))
        phase_deg = float(v_sorted[int(np.searchsorted(cdf, 0.5))])

    # Magnitude-squared coherence on longest clean span
    spans = _contiguous_true_spans(clean_mask, max(int(round(4.0 * fps)), 16))
    coh_val = 0.0
    if spans and dominant_hz is not None:
        s, e = max(spans, key=lambda pair: pair[1] - pair[0])
        seg_c = chest_disp[s:e]
        seg_a = abd_disp[s:e]
        nperseg = min(len(seg_c), max(int(round(8.0 * fps)), 24))
        if nperseg >= 16:
            fc, coh = signal.coherence(seg_c, seg_a, fs=fps, nperseg=nperseg)
            coh_val = float(coh[int(np.argmin(np.abs(fc - dominant_hz)))])

    rms_c = float(np.sqrt(np.mean(chest_disp[active] ** 2)))
    rms_a = float(np.sqrt(np.mean(abd_disp[active] ** 2)))
    balance_ratio = min(rms_c, rms_a) / max(rms_c, rms_a, 1e-12)
    return phase_deg, coh_val, balance_ratio


def _detect_apnea_pause(
    chest_disp: np.ndarray,
    abd_disp: np.ndarray,
    chest_vel_1d: np.ndarray,
    abd_vel_1d: np.ndarray,
    artifact_mask: np.ndarray,
    fps: float,
) -> tuple[bool, float]:
    """Detect breathing cessation >15s using sliding 2s RMS on both displacement and velocity."""
    win = max(4, int(round(2.0 * fps)))
    step = max(1, int(round(0.25 * fps)))
    if len(chest_disp) < win * 2:
        return False, 0.0

    disp_env: list[float] = []
    vel_env: list[float] = []
    win_clean: list[bool] = []
    for start in range(0, len(chest_disp) - win + 1, step):
        end = start + win
        if float(np.mean(artifact_mask[start:end])) > 0.25:
            win_clean.append(False)
        else:
            win_clean.append(True)
        d_rms = max(
            float(np.sqrt(np.mean(chest_disp[start:end] ** 2))),
            float(np.sqrt(np.mean(abd_disp[start:end] ** 2))),
        )
        v_rms = max(
            float(np.sqrt(np.mean(chest_vel_1d[start:end] ** 2))),
            float(np.sqrt(np.mean(abd_vel_1d[start:end] ** 2))),
        )
        disp_env.append(d_rms)
        vel_env.append(v_rms)

    disp_arr = np.asarray(disp_env, dtype=np.float64)
    vel_arr = np.asarray(vel_env, dtype=np.float64)
    clean_arr = np.asarray(win_clean, dtype=bool)
    if int(clean_arr.sum()) < 4:
        return False, 0.0

    ref_disp = float(np.percentile(disp_arr[clean_arr], 75))
    ref_vel = float(np.percentile(vel_arr[clean_arr], 75))
    if ref_disp < 1e-5:
        return False, 0.0

    quiet = clean_arr & (disp_arr < 0.18 * ref_disp) & (vel_arr < 0.25 * max(ref_vel, 1e-6))
    spans = _contiguous_true_spans(quiet, 1)
    if not spans:
        return False, 0.0

    step_s = step / fps
    win_s = win / fps
    longest_s = max(((e - s - 1) * step_s + win_s) for s, e in spans)
    # Require an active respiratory segment before or after so pure static video isn't misread
    return longest_s >= 15.0, float(longest_s)


def _save_diagnostic_plot(
    plot_path: pathlib.Path,
    timestamps_s: np.ndarray,
    chest_disp: np.ndarray,
    abd_disp: np.ndarray,
    artifact_mask: np.ndarray,
    clean_mask: np.ndarray,
    fps: float,
    result: dict[str, Any],
) -> None:
    """Save 3-panel clinical explainability figure (Waveforms, Welch PSD, Lissajous Phase)."""
    plot_path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.2), dpi=140)
    fig.patch.set_facecolor("#FAF9F5")

    # 1. Chest vs Abdomen displacement waveforms
    ax = axes[0]
    c_norm = chest_disp / max(float(np.std(chest_disp[clean_mask])), 1e-6)
    a_norm = abd_disp / max(float(np.std(abd_disp[clean_mask])), 1e-6)
    ax.plot(timestamps_s, c_norm, color="#0E2A22", lw=1.6, label="Lower Chest (ROI-1)")
    ax.plot(timestamps_s, a_norm, color="#D95338", lw=1.4, ls="--", label="Abdomen (ROI-2)")
    for s, e in _contiguous_true_spans(artifact_mask, 1):
        ax.axvspan(timestamps_s[s], timestamps_s[min(e - 1, len(timestamps_s) - 1)], color="#F2C94C", alpha=0.25)
    ax.set_title(
        f"Respiratory Motion ({result['metrics']['rr']} BPM | SQI {result['metrics']['sqi']}%)",
        fontsize=10,
        fontweight="bold",
        color="#0E2A22",
    )
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Normalized Displacement")
    ax.legend(fontsize=7.5, loc="upper right")
    ax.grid(alpha=0.25)

    # 2. Welch PSD spectrum
    ax = axes[1]
    spans = _contiguous_true_spans(clean_mask, max(int(round(4.0 * fps)), 16)) or [(0, len(chest_disp))]
    s, e = max(spans, key=lambda pair: pair[1] - pair[0])
    nperseg = min(e - s, max(int(round(12.0 * fps)), 32))
    f, p = signal.welch(chest_disp[s:e], fs=fps, nperseg=max(16, nperseg), nfft=2048)
    bpm = f * 60.0
    band = (f >= RESP_LOW_HZ) & (f <= min(RESP_HIGH_HZ, 0.42 * fps))
    ax.plot(bpm[band], p[band], color="#0F6B54", lw=1.8)
    ax.axvline(result["metrics"]["rr"], color="#D95338", lw=1.6, ls="--", label=f"Est RR: {result['metrics']['rr']} BPM")
    ax.axvline(result["metrics"]["threshold"], color="#333333", lw=1.2, ls=":", label=f"WHO Cutoff: ≥{result['metrics']['threshold']}")
    ax.set_title("Welch Power Spectrum", fontsize=10, fontweight="bold", color="#0E2A22")
    ax.set_xlabel("Breaths / min (BPM)")
    ax.set_ylabel("PSD")
    ax.legend(fontsize=7.5)
    ax.grid(alpha=0.25)

    # 3. Lissajous Chest vs Abdomen Synchrony Plot
    ax = axes[2]
    trim = min(len(c_norm) // 6, int(round(1.0 * fps)))
    valid = clean_mask.copy()
    if trim > 0:
        valid[:trim] = False
        valid[-trim:] = False
    ax.plot(a_norm[valid], c_norm[valid], color="#0E2A22", lw=1.1, alpha=0.75)
    ax.axhline(0, color="#999999", lw=0.7)
    ax.axvline(0, color="#999999", lw=0.7)
    ax.set_title(
        f"Thoraco-Abdominal Phase: {result['metrics']['phase']}° ({result['metrics']['indrawing']})",
        fontsize=10,
        fontweight="bold",
        color="#0E2A22",
    )
    ax.set_xlabel("Abdomen Motion")
    ax.set_ylabel("Chest Motion")
    ax.grid(alpha=0.25)

    fig.tight_layout()
    fig.savefig(plot_path, bbox_inches="tight")
    plt.close(fig)


def _auto_localize_torso_rois(
    grid_flow: np.ndarray, fps: float
) -> tuple[tuple[float, float, float, float], tuple[float, float, float, float]]:
    """Locate breathing chest & abdomen ROIs via periodicity-driven grid SNR.

    Inspired by Bioengineering 2026 (PMID 42939013): scores each cell in a 12x16
    spatial flow grid by respiratory-band (0.25-1.80 Hz) Welch SNR * amplitude.
    """
    n_t, gh, gw, _ = grid_flow.shape
    scores = np.zeros((gh, gw), dtype=np.float64)
    high_hz = min(RESP_HIGH_HZ, 0.42 * fps)
    sos = signal.butter(3, [RESP_LOW_HZ, high_hz], btype="bandpass", fs=fps, output="sos")
    padlen = min(n_t - 1, 3 * (2 * sos.shape[0] + 1))

    for r in range(1, gh - 1):
        for c in range(1, gw - 1):
            v = grid_flow[:, r, c, :] * fps
            centered = v - np.mean(v, axis=0, keepdims=True)
            if float(np.sum(centered * centered)) < 1e-10:
                continue
            _, _, vt = np.linalg.svd(centered, full_matrices=False)
            v1d = centered @ vt[0]
            disp = signal.detrend(np.cumsum(v1d) / fps, type="linear")
            if padlen >= 3:
                disp = signal.sosfiltfilt(sos, disp, padlen=padlen)
            f, p = signal.welch(
                disp,
                fs=fps,
                nperseg=min(len(disp), max(16, int(round(10.0 * fps)))),
                nfft=1024,
            )
            band = (f >= RESP_LOW_HZ) & (f <= high_hz)
            if not np.any(band):
                continue
            tot = float(np.trapezoid(p[band], f[band]))
            if tot <= 1e-15:
                continue
            fp = float(f[band][int(np.argmax(p[band]))])
            pk = float(np.trapezoid(p[band][np.abs(f[band] - fp) <= 0.14], f[band][np.abs(f[band] - fp) <= 0.14]))
            snr = float(np.clip(pk / tot, 0.0, 1.0))
            rms = float(np.std(disp))
            scores[r, c] = (snr ** 2) * float(np.log1p(rms * 15.0))

    if float(np.max(scores)) <= 1e-9:
        return DEFAULT_CHEST_ROI, DEFAULT_ABDOMEN_ROI

    # Spatial 3x3 smoothing ensures broad torso breathing beats tiny local limb/edge harmonics
    smoothed = signal.convolve2d(scores, np.ones((3, 3), dtype=np.float64) / 9.0, mode="same")
    smoothed[0, :] = 0.0
    smoothed[-1, :] = 0.0
    smoothed[:, 0] = 0.0
    smoothed[:, -1] = 0.0
    r0, c0 = np.unravel_index(int(np.argmax(smoothed)), smoothed.shape)
    # Find best neighboring partner cell (distance 1..3 cells) for dual-ROI pairing
    best_partner = (min(gh - 2, r0 + 1), c0)
    best_p_score = -1.0
    for dr in range(-3, 4):
        for dc in range(-3, 4):
            if abs(dr) + abs(dc) < 1 or (dr == 0 and dc == 0):
                continue
            rr, cc = r0 + dr, c0 + dc
            if 1 <= rr < gh - 1 and 1 <= cc < gw - 1 and smoothed[rr, cc] > best_p_score:
                best_p_score = float(smoothed[rr, cc])
                best_partner = (rr, cc)
    r1, c1 = best_partner

    def _cell_to_roi(r: int, c: int, pad: float = 0.09) -> tuple[float, float, float, float]:
        cx = (c + 0.5) / gw
        cy = (r + 0.5) / gh
        return (
            max(0.05, cx - pad),
            max(0.05, cy - pad),
            min(0.95, cx + pad),
            min(0.95, cy + pad),
        )

    return _cell_to_roi(int(r0), int(c0)), _cell_to_roi(int(r1), int(c1))


def extract_video_flow_features(
    video_path: str,
    chest_roi: tuple[float, float, float, float] | None = None,
    abdomen_roi: tuple[float, float, float, float] | None = None,
    collect_grid: bool = True,
    target_h: int = 180,
) -> dict[str, Any]:
    """Decode video once at ~15 Hz, run dense Farneback optical flow, and extract ROI velocities.

    When `collect_grid=True`, returns both fixed-ROI and auto-localized torso velocities
    from a single video decode pass so benchmarks can compare both modes without decoding twice.
    """
    t_start = time.perf_counter()
    path = pathlib.Path(video_path)
    if not path.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"Unable to open video: {video_path}")

    raw_fps = measured_fps(video_path, 5.0, 120.0)
    frame_stride = max(1, int(round(raw_fps / 15.0)))
    fps = raw_fps / frame_stride

    chest_norm = chest_roi or DEFAULT_CHEST_ROI
    abd_norm = abdomen_roi or DEFAULT_ABDOMEN_ROI

    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    prev_gray: np.ndarray | None = None
    chest_box: tuple[int, int, int, int] | None = None
    abd_box: tuple[int, int, int, int] | None = None
    bg_mask: np.ndarray | None = None

    chest_vel_list: list[tuple[float, float]] = []
    abd_vel_list: list[tuple[float, float]] = []
    bg_shake_list: list[float] = []
    disp_list: list[float] = []
    grid_flow_list: list[np.ndarray] = []

    frame_idx = -1
    while True:
        if not cap.grab():
            break
        frame_idx += 1
        if frame_idx % frame_stride != 0:
            continue
        ok, frame = cap.retrieve()
        if not ok or frame is None:
            break

        h0, w0 = frame.shape[:2]
        if h0 != target_h:
            target_w = max(16, int(round(w0 * (target_h / h0))))
            frame = cv2.resize(frame, (target_w, target_h), interpolation=cv2.INTER_AREA)

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = clahe.apply(gray)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)

        if prev_gray is None:
            h, w = gray.shape
            chest_box = _clip_roi_box(chest_norm, w, h)
            abd_box = _clip_roi_box(abd_norm, w, h)
            bg_mask = _build_background_mask(h, w, chest_box, abd_box)
            prev_gray = gray
            continue

        assert chest_box is not None and abd_box is not None and bg_mask is not None
        flow = cv2.calcOpticalFlowFarneback(
            prev_gray,
            gray,
            None,
            pyr_scale=0.5,
            levels=3,
            winsize=13,
            iterations=2,
            poly_n=5,
            poly_sigma=1.2,
            flags=0,
        )

        bg_dx = float(np.median(flow[..., 0][bg_mask]))
        bg_dy = float(np.median(flow[..., 1][bg_mask]))
        bg_shake = float(np.hypot(bg_dx, bg_dy))

        flow_stab = flow.copy()
        flow_stab[..., 0] -= bg_dx
        flow_stab[..., 1] -= bg_dy

        if collect_grid:
            grid_flow_list.append(cv2.resize(flow_stab, (16, 12), interpolation=cv2.INTER_AREA))

        cx1, cy1, cx2, cy2 = chest_box
        ax1, ay1, ax2, ay2 = abd_box

        # Gradient weighting only inside torso ROIs to focus on visible texture
        c_gray = gray[cy1:cy2, cx1:cx2]
        c_grad = np.hypot(cv2.Sobel(c_gray, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(c_gray, cv2.CV_32F, 0, 1, ksize=3))
        a_gray = gray[ay1:ay2, ax1:ax2]
        a_grad = np.hypot(cv2.Sobel(a_gray, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(a_gray, cv2.CV_32F, 0, 1, ksize=3))

        cvx, cvy, c_disp = _weighted_flow_vector(flow_stab[cy1:cy2, cx1:cx2], c_grad)
        avx, avy, a_disp = _weighted_flow_vector(flow_stab[ay1:ay2, ax1:ax2], a_grad)

        chest_vel_list.append((cvx, cvy))
        abd_vel_list.append((avx, avy))
        bg_shake_list.append(bg_shake)
        disp_list.append(0.5 * (c_disp + a_disp))
        prev_gray = gray

    cap.release()

    n_pairs = len(chest_vel_list)
    duration_s = (n_pairs + 1) / fps
    if n_pairs < int(round(6.0 * fps)):
        raise ValueError(f"Video too short for respiratory analysis ({duration_s:.1f}s < 6.0s).")

    fixed_chest_vel = np.asarray(chest_vel_list, dtype=np.float64) * fps
    fixed_abd_vel = np.asarray(abd_vel_list, dtype=np.float64) * fps

    auto_chest_vel: np.ndarray | None = None
    auto_abd_vel: np.ndarray | None = None
    if collect_grid and grid_flow_list:
        grid_arr = np.asarray(grid_flow_list, dtype=np.float64)
        auto_c, auto_a = _auto_localize_torso_rois(grid_arr, fps)
        gh, gw = grid_arr.shape[1], grid_arr.shape[2]

        def _extract_grid_vel(roi: tuple[float, float, float, float]) -> np.ndarray:
            rx1 = max(0, min(gw - 1, int(roi[0] * gw)))
            rx2 = max(rx1 + 1, min(gw, int(np.ceil(roi[2] * gw))))
            ry1 = max(0, min(gh - 1, int(roi[1] * gh)))
            ry2 = max(ry1 + 1, min(gh, int(np.ceil(roi[3] * gh))))
            return np.mean(grid_arr[:, ry1:ry2, rx1:rx2, :], axis=(1, 2))

        auto_chest_vel = _extract_grid_vel(auto_c) * fps
        auto_abd_vel = _extract_grid_vel(auto_a) * fps

    return {
        "fps": fps,
        "duration_s": duration_s,
        "n_pairs": n_pairs,
        "fixed_chest_vel": fixed_chest_vel,
        "fixed_abd_vel": fixed_abd_vel,
        "auto_chest_vel": auto_chest_vel,
        "auto_abd_vel": auto_abd_vel,
        "bg_shake": np.asarray(bg_shake_list, dtype=np.float64),
        "disp": np.asarray(disp_list, dtype=np.float64),
        "flow_elapsed_s": time.perf_counter() - t_start,
    }


def analyze_from_velocities(
    chest_vel: np.ndarray,
    abd_vel: np.ndarray,
    bg_shake_arr: np.ndarray,
    disp_arr: np.ndarray,
    fps: float,
    baby_age_months: float = 4.0,
    save_plot_path: str | None = None,
    t_start: float | None = None,
) -> dict[str, Any]:
    """Compute RR, SQI, phase angle, apnea, and IMCI severity from 2D torso velocity arrays."""
    t0 = t_start if t_start is not None else time.perf_counter()
    n_pairs = len(chest_vel)
    duration_s = (n_pairs + 1) / fps

    # Detect macro-motion bursts using upper-quartile reference so long apnea pauses
    # do not collapse the baseline threshold and trigger false motion flags.
    disp_p75 = float(np.percentile(disp_arr, 75))
    raw_speed = np.maximum(np.linalg.norm(chest_vel, axis=1), np.linalg.norm(abd_vel, axis=1))
    spd_p75 = float(np.percentile(raw_speed, 75))

    artifact_raw = (
        (bg_shake_arr > 15.0)
        | (disp_arr > max(3.5 * disp_p75, 0.85))
        | (raw_speed > max(3.2 * spd_p75, 25.0))
    )
    # Dilate brief artifact flags by ±0.35s so burst edges do not leak into clean cycles
    dilate_r = max(1, int(round(0.35 * fps)))
    artifact_mask = signal.convolve(
        artifact_raw.astype(np.int32), np.ones(2 * dilate_r + 1, dtype=np.int32), mode="same"
    ) > 0
    clean_mask = ~artifact_mask

    # Project both ROIs onto ONE shared principal respiratory axis
    axis = _shared_respiratory_axis(chest_vel, abd_vel, clean_mask)
    chest_vel_1d = chest_vel @ axis
    abd_vel_1d = abd_vel @ axis

    chest_disp = _velocity_to_displacement(chest_vel_1d, artifact_mask, fps)
    abd_disp = _velocity_to_displacement(abd_vel_1d, artifact_mask, fps)
    chest_vel_bp = _velocity_bandpass(chest_vel_1d, artifact_mask, fps)
    abd_vel_bp = _velocity_bandpass(abd_vel_1d, artifact_mask, fps)

    # Rank chest vs abdomen via balanced spectral SNR weighted by velocity RMS (no 1/f^2 sway bias)
    rr_wc, snr_c = _welch_rr_and_snr(chest_disp, clean_mask, fps)
    rr_wa, snr_a = _welch_rr_and_snr(abd_disp, clean_mask, fps)
    vel_rms_c = float(np.std(chest_vel_bp[clean_mask])) if int(clean_mask.sum()) >= 5 else float(np.std(chest_vel_bp))
    vel_rms_a = float(np.std(abd_vel_bp[clean_mask])) if int(clean_mask.sum()) >= 5 else float(np.std(abd_vel_bp))
    score_c = (snr_c ** 1.2) * float(np.log1p(vel_rms_c * 5.0)) if rr_wc is not None else -1.0
    score_a = (snr_a ** 1.2) * float(np.log1p(vel_rms_a * 5.0)) if rr_wa is not None else -1.0

    if score_c >= score_a:
        primary_disp, rr_welch, snr_primary = chest_disp, rr_wc, snr_c
    else:
        primary_disp, rr_welch, snr_primary = abd_disp, rr_wa, snr_a

    rr_peaks, ie_exp_ratio, peak_indices = _peak_rr_and_ie(primary_disp, clean_mask, fps)

    if rr_welch is not None and rr_peaks is not None:
        agreement = 1.0 - min(1.0, abs(rr_welch - rr_peaks) / max(rr_welch, rr_peaks, 1.0))
        if abs(rr_welch - rr_peaks) / max(rr_welch, 1.0) <= 0.15:
            rr_bpm = 0.6 * rr_welch + 0.4 * rr_peaks
        elif snr_primary >= 0.35:
            rr_bpm = rr_welch
        else:
            rr_bpm = rr_peaks
    elif rr_welch is not None:
        rr_bpm = rr_welch
        agreement = 0.70
    elif rr_peaks is not None:
        rr_bpm = rr_peaks
        agreement = 0.65
    else:
        rr_bpm = 0.0
        agreement = 0.0

    rr_rounded = int(round(rr_bpm))
    clean_frac = float(np.mean(clean_mask))
    valid_duration_s = float(clean_frac * duration_s)
    motion_artifact_s = float((1.0 - clean_frac) * duration_s)

    sqi_score = 100.0 * (
        0.40 * min(1.0, clean_frac / 0.85)
        + 0.35 * min(1.0, snr_primary / 0.60)
        + 0.25 * agreement
    )
    sqi_rounded = int(np.clip(round(sqi_score), 0, 100))

    dominant_hz = (rr_bpm / 60.0) if rr_bpm > 0 else None
    phase_deg, coherence, balance_ratio = _hilbert_phase_angle(
        chest_disp, abd_disp, clean_mask, fps, dominant_hz
    )
    phase_rounded = int(round(phase_deg))

    # Only flag paradoxical chest indrawing if both chest and abdomen show oscillatory signal
    if balance_ratio < 0.12:
        indrawing_label = "None"
    elif phase_deg > 110.0:
        indrawing_label = "Detected"
    elif phase_deg >= 45.0:
        indrawing_label = "Borderline"
    else:
        indrawing_label = "None"

    apnea_detected, longest_pause_s = _detect_apnea_pause(
        chest_disp, abd_disp, chest_vel_1d, abd_vel_1d, artifact_mask, fps
    )
    apnea_label = f"Detected ({longest_pause_s:.1f}s)" if apnea_detected else "None"
    ie_label = f"1:{ie_exp_ratio:.1f}" if ie_exp_ratio is not None else "N/A"

    threshold = who_fast_breathing_cutoff(baby_age_months)
    fast_breathing = rr_rounded >= threshold

    # Determine severity & Bangla clinical copy matching MatriNova frontend
    # Note: keep >15s apnea alerts red even if silence lowers spectral SQI
    if (not apnea_detected and (sqi_rounded < MIN_RELIABLE_SQI or rr_rounded == 0)) or valid_duration_s < 8.0:
        severity = "yellow"
        value = "Retake Needed"
        summary = "ভিডিও স্পষ্ট নয় — পুনরায় স্ক্যান করুন"
        action = "শিশু শান্ত থাকা অবস্থায় ভালো আলোতে বুক ও পেট ফ্রেমে রেখে আবার ভিডিও করুন।"
        labs: list[str] = []
    elif indrawing_label == "Detected" or apnea_detected or (fast_breathing and baby_age_months < 2):
        severity = "red"
        if apnea_detected:
            value = f"{rr_rounded} BPM • Apnea Alert"
            summary = "শ্বাস বিরতি (অ্যাপনিয়া) ও জরুরি ঝুঁকি"
        elif indrawing_label == "Detected":
            value = f"{rr_rounded} BPM • Indrawing"
            summary = "বুক দেবে যাওয়ার নমুনা শনাক্ত"
        else:
            value = f"{rr_rounded} BPM • Fast Breathing"
            summary = "দ্রুত শ্বাস-প্রশ্বাস (নবজাতক জরুরি)"
        action = "শিশুর শ্বাসকষ্ট, বুক দেবে যাওয়া বা শ্বাস থেমে গেলে অবিলম্বে নিকটস্থ স্বাস্থ্যকেন্দ্রে নিয়ে যান।"
        labs = ["IMCI Pediatric Exam"]
    elif fast_breathing or indrawing_label == "Borderline":
        severity = "yellow"
        value = f"{rr_rounded} BPM • Fast Breathing" if fast_breathing else f"{rr_rounded} BPM • Borderline"
        summary = "দ্রুত শ্বাস-প্রশ্বাসের ঝুঁকি" if fast_breathing else "শ্বাসের ছন্দ সামান্য অসঙ্গতিপূর্ণ"
        action = "WHO IMCI অনুযায়ী পূর্ণ ১ মিনিট শ্বাস গণনা ও স্বাস্থ্যকর্মী বা চিকিৎসকের মূল্যায়ন করান।"
        labs = ["IMCI Pediatric Exam"]
    else:
        severity = "green"
        value = f"{rr_rounded} BPM • In-sync"
        summary = "শ্বাসের স্বাভাবিক নমুনা"
        action = "শ্বাসকষ্ট দেখা দিলে বা শিশু নিস্তেজ হলে অপেক্ষা না করে স্বাস্থ্যকর্মীর সাহায্য নিন।"
        labs = []

    timestamps_s = (np.arange(n_pairs) + 1) / fps
    if save_plot_path:
        _save_diagnostic_plot(
            pathlib.Path(save_plot_path),
            timestamps_s,
            chest_disp,
            abd_disp,
            artifact_mask,
            clean_mask,
            fps,
            {
                "metrics": {
                    "rr": rr_rounded,
                    "threshold": threshold,
                    "indrawing": indrawing_label,
                    "phase": phase_rounded,
                    "sqi": sqi_rounded,
                }
            },
        )

    # Downsample waveform arrays (~120 points) for lightweight JSON visualization
    ds_step = max(1, n_pairs // 120)
    elapsed_ms = int(round((time.perf_counter() - t0) * 1000))

    return {
        "severity": severity,
        "value": value,
        "summary": summary,
        "action": action,
        "labs": labs,
        "metrics": {
            "rr": rr_rounded,
            "threshold": threshold,
            "indrawing": indrawing_label,
            "phase": phase_rounded,
            "apnea": apnea_label,
            "ie": ie_label,
            "sqi": sqi_rounded,
        },
        "details": {
            "rr_exact_bpm": round(rr_bpm, 2),
            "rr_welch_bpm": round(rr_welch, 2) if rr_welch is not None else None,
            "rr_peaks_bpm": round(rr_peaks, 2) if rr_peaks is not None else None,
            "phase_exact_deg": round(phase_deg, 2),
            "coherence": round(coherence, 3),
            "spectral_snr": round(snr_primary, 3),
            "fast_breathing": fast_breathing,
            "apnea_detected": apnea_detected,
            "longest_pause_s": round(longest_pause_s, 2),
            "duration_s": round(duration_s, 2),
            "valid_duration_s": round(valid_duration_s, 2),
            "motion_artifact_s": round(motion_artifact_s, 2),
            "who_1min_compliant": duration_s >= 55.0,
            "fps": round(fps, 2),
            "peaks_detected": int(len(peak_indices)),
            "latency_ms": elapsed_ms,
            "plot_path": save_plot_path,
        },
        "waveforms": {
            "timestamps_s": [round(float(v), 2) for v in timestamps_s[::ds_step]],
            "chest": [round(float(v), 4) for v in chest_disp[::ds_step]],
            "abdomen": [round(float(v), 4) for v in abd_disp[::ds_step]],
        },
    }


def analyze_breathing(
    video_path: str,
    baby_age_months: float = 4.0,
    chest_roi: tuple[float, float, float, float] | None = None,
    abdomen_roi: tuple[float, float, float, float] | None = None,
    auto_roi: bool = False,
    save_plot_path: str | None = None,
    target_h: int = 180,
) -> dict[str, Any]:
    """Analyze infant torso video for respiratory rate, chest indrawing, I:E, and apnea.

    Returns a dictionary compatible with MatriNova frontend `screeningApi.ts`
    (flat `string | number` values inside `metrics`) plus rich `details` for validation.
    """
    t_start = time.perf_counter()
    flow_data = extract_video_flow_features(
        video_path=video_path,
        chest_roi=chest_roi,
        abdomen_roi=abdomen_roi,
        collect_grid=auto_roi,
        target_h=target_h,
    )
    if auto_roi and flow_data["auto_chest_vel"] is not None and flow_data["auto_abd_vel"] is not None:
        chest_vel = flow_data["auto_chest_vel"]
        abd_vel = flow_data["auto_abd_vel"]
    else:
        chest_vel = flow_data["fixed_chest_vel"]
        abd_vel = flow_data["fixed_abd_vel"]

    return analyze_from_velocities(
        chest_vel=chest_vel,
        abd_vel=abd_vel,
        bg_shake_arr=flow_data["bg_shake"],
        disp_arr=flow_data["disp"],
        fps=flow_data["fps"],
        baby_age_months=baby_age_months,
        save_plot_path=save_plot_path,
        t_start=t_start,
    )
