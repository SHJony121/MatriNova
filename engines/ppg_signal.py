"""Shared PPG signal processing, SQI, HRV, and Elgendi (2018) APG morphology library.

Used identically for:
- Smartphone 30s fingertip video inference (`engines/ppg_engine.py`)
- VitalDB 30s continuous finger PPG training (`ml/prepare_ppg_datasets.py`)
- PPG-BP 2.1s fingertip PPG external validation (`ml/prepare_ppg_datasets.py`)

Grounded in:
- Avram et al., Nature Medicine 2020 (PMID 32807931)
- Liang, Chen, Liu & Elgendi, Scientific Data 2018 (PMID 29485624)
- Elgendi, Liang & Ward, Diseases 2018 (PMID 29534495)
"""

from __future__ import annotations

import pathlib
from typing import Any

import cv2
import numpy as np
from scipy import signal, stats

TARGET_FS = 30.0
BEAT_LEN = 64

MORPH_FEATURE_NAMES = [
    "hr_bpm",
    "crest_time_norm",
    "pulse_width_25",
    "pulse_width_50",
    "pulse_width_75",
    "amp_at_45",
    "amp_at_60",
    "amp_at_75",
    "reflection_index",
    "notch_prominence",
    "dicrotic_curv",
    "sys_area_ratio",
    "ipa_ratio",
    "vpg_min_dn",
    "vpg_ratio",
    "apg_b_a",
    "apg_c_a",
    "apg_d_a",
    "apg_e_a",
    "aging_index",
    "apg_bd_ratio",
    "beat_skewness",
    "beat_kurtosis",
    "upstroke_slope",
    "harmonic_r21",
    "harmonic_r31",
]

HRV_FEATURE_NAMES = [
    "rmssd_ms",
    "sdnn_ms",
    "pnn50_pct",
    "ibi_cv",
]

ALL_PPG_FEATURE_NAMES = MORPH_FEATURE_NAMES + HRV_FEATURE_NAMES


def extract_ppg_from_video(video_path: str) -> dict[str, Any]:
    """Extract 30 Hz fingertip PPG waveforms and finger-contact diagnostics from video."""
    path = pathlib.Path(video_path)
    if not path.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"Unable to open video: {video_path}")

    raw_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    if raw_fps < 10.0 or raw_fps > 120.0:
        raw_fps = 30.0

    r_means: list[float] = []
    g_means: list[float] = []
    b_means: list[float] = []
    clipped_fracs: list[float] = []

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        # Use central 50% patch to avoid vignette/edge light leaks
        h, w = frame.shape[:2]
        roi = frame[h // 4 : (3 * h) // 4, w // 4 : (3 * w) // 4]
        if roi.size == 0:
            roi = frame
        b_ch = roi[..., 0].astype(np.float32)
        g_ch = roi[..., 1].astype(np.float32)
        r_ch = roi[..., 2].astype(np.float32)

        r_means.append(float(np.mean(r_ch)))
        g_means.append(float(np.mean(g_ch)))
        b_means.append(float(np.mean(b_ch)))
        clipped_fracs.append(float(np.mean(r_ch >= 253.0)))

    cap.release()
    n_frames = len(r_means)
    duration_s = n_frames / raw_fps
    if n_frames < int(round(5.0 * raw_fps)):
        raise ValueError(f"Video too short for PPG analysis ({duration_s:.1f}s < 5.0s).")

    r_arr = np.asarray(r_means, dtype=np.float64)
    g_arr = np.asarray(g_means, dtype=np.float64)
    b_arr = np.asarray(b_means, dtype=np.float64)

    mean_r = float(np.mean(r_arr))
    mean_g = float(np.mean(g_arr))
    mean_b = float(np.mean(b_arr))
    clip_frac = float(np.mean(clipped_fracs))

    # Contact heuristic: fingertip over flash yields strong Red brightness dominating Blue
    finger_contact_ok = (mean_r >= 70.0) and (mean_r > 1.25 * max(mean_b, 1.0)) and (clip_frac < 0.85)

    # Resample raw RGB traces to exact 30.0 Hz
    n_target = max(30, int(round(duration_s * TARGET_FS)))
    t_orig = np.linspace(0.0, duration_s, n_frames, endpoint=False)
    t_new = np.linspace(0.0, duration_s, n_target, endpoint=False)
    r_30 = np.interp(t_new, t_orig, r_arr)
    g_30 = np.interp(t_new, t_orig, g_arr)

    # Optional optical Red/Green AC/DC ratio (pulsatile modulation ratio)
    r_ac = float(np.std(preprocess_ppg(r_30, fs=TARGET_FS)))
    g_ac = float(np.std(preprocess_ppg(g_30, fs=TARGET_FS)))
    ac_dc_r = r_ac / max(mean_r, 1.0)
    ac_dc_g = g_ac / max(mean_g, 1.0)
    rg_ac_dc_ratio = ac_dc_r / max(ac_dc_g, 1e-6) if mean_g > 5.0 else 1.0

    # Camera fingertip PPG: higher blood volume absorbs more light -> invert if needed
    # preprocess_ppg + polarity check standardizes upward systolic peaks automatically.
    return {
        "signal_30hz": -r_30,
        "fs": TARGET_FS,
        "duration_s": duration_s,
        "raw_fps": raw_fps,
        "finger_contact_ok": finger_contact_ok,
        "mean_r": mean_r,
        "mean_g": mean_g,
        "mean_b": mean_b,
        "clip_frac": clip_frac,
        "rg_ac_dc_ratio": float(np.clip(rg_ac_dc_ratio, 0.0, 10.0)),
    }


def resample_signal(sig: np.ndarray, orig_fs: float, target_fs: float = TARGET_FS) -> np.ndarray:
    """Resample 1D PPG signal cleanly from orig_fs to target_fs."""
    arr = np.asarray(sig, dtype=np.float64)
    if len(arr) < 8 or abs(orig_fs - target_fs) < 1e-3:
        return arr.copy()
    duration_s = len(arr) / orig_fs
    n_out = max(16, int(round(duration_s * target_fs)))
    t_in = np.linspace(0.0, duration_s, len(arr), endpoint=False)
    t_out = np.linspace(0.0, duration_s, n_out, endpoint=False)
    return np.interp(t_out, t_in, arr)


def preprocess_ppg(sig: np.ndarray, fs: float = TARGET_FS) -> np.ndarray:
    """Clean NaNs, detrend, and apply 0.5-8.0 Hz zero-phase 4th-order Butterworth bandpass."""
    arr = np.asarray(sig, dtype=np.float64)
    finite = np.isfinite(arr)
    if int(finite.sum()) < max(16, int(round(1.5 * fs))):
        return np.zeros_like(arr, dtype=np.float64)
    if not np.all(finite):
        x = np.arange(len(arr))
        arr = arr.copy()
        arr[~finite] = np.interp(x[~finite], x[finite], arr[finite])

    arr = signal.detrend(arr, type="linear")
    high_hz = min(8.0, 0.42 * fs)
    low_hz = 0.5
    if high_hz <= low_hz + 0.2 or len(arr) < 20:
        return arr

    sos = signal.butter(4, [low_hz, high_hz], btype="bandpass", fs=fs, output="sos")
    padlen = min(len(arr) - 1, 3 * (2 * sos.shape[0] + 1))
    if padlen < 3:
        return arr
    filtered = signal.sosfiltfilt(sos, arr, padlen=padlen)
    return filtered


def _enforce_upward_polarity(filtered: np.ndarray) -> np.ndarray:
    """Ensure systolic peaks point upward (positive skewness / steeper positive upstroke)."""
    sk = float(stats.skew(filtered))
    # Steep upstroke has larger positive 95th percentile derivative than negative 5th percentile
    d1 = np.diff(filtered)
    up_sharp = float(np.percentile(d1, 95))
    dn_sharp = abs(float(np.percentile(d1, 5)))
    if (sk < -0.15) or (sk < 0.05 and dn_sharp > 1.15 * up_sharp):
        return -filtered
    return filtered


def _extract_beats(
    filtered: np.ndarray, fs: float
) -> tuple[np.ndarray, np.ndarray, list[np.ndarray]]:
    """Detect systolic peaks & inter-peak global-minimum pulse onsets, returning 64-pt beats.

    Using the global minimum between consecutive systolic peaks guarantees a prominent
    dicrotic notch is NEVER mistaken for the end-of-beat diastolic foot.
    """
    std = float(np.std(filtered))
    if std < 1e-8:
        return np.array([], dtype=int), np.array([], dtype=int), []

    min_dist = max(3, int(round(0.38 * fs)))  # up to ~158 BPM
    peaks, _ = signal.find_peaks(filtered, distance=min_dist, prominence=0.35 * std)
    if len(peaks) < 2:
        # Ultra-short fallback (< 2 full peaks, e.g. 2.1s clip at slow HR): use troughs
        troughs, _ = signal.find_peaks(-filtered, distance=min_dist, prominence=0.35 * std)
        beats: list[np.ndarray] = []
        valid_peaks: list[int] = []
        for p in peaks:
            left_t = troughs[troughs < p]
            right_t = troughs[troughs > p]
            if len(left_t) == 0 or len(right_t) == 0:
                continue
            t0, t1 = int(left_t[-1]), int(right_t[0])
            dur = (t1 - t0) / fs
            if not (0.35 <= dur <= 1.60):
                continue
            seg = filtered[t0 : t1 + 1]
            if len(seg) < 6:
                continue
            baseline = np.linspace(seg[0], seg[-1], len(seg))
            seg_flat = seg - baseline
            s_min, s_max = float(np.min(seg_flat)), float(np.max(seg_flat))
            if s_max - s_min < 1e-8:
                continue
            seg_norm = (seg_flat - s_min) / (s_max - s_min)
            beats.append(np.interp(np.linspace(0.0, 1.0, BEAT_LEN), np.linspace(0.0, 1.0, len(seg_norm)), seg_norm))
            valid_peaks.append(int(p))
        return peaks, np.asarray(valid_peaks, dtype=int), beats

    # Compute the true diastolic foot (global minimum) between each consecutive pair of systolic peaks
    feet: list[int] = []
    for i in range(len(peaks) - 1):
        p0, p1 = int(peaks[i]), int(peaks[i + 1])
        if p1 <= p0 + 2:
            continue
        f_idx = p0 + int(np.argmin(filtered[p0 : p1 + 1]))
        feet.append(f_idx)

    # Also include leading foot before peaks[0] and trailing foot after peaks[-1] if present (vital for 2.1s clips)
    if len(peaks) >= 2:
        med_step = int(round(float(np.median(np.diff(peaks)))))
        pre_start = max(0, int(peaks[0]) - int(round(0.75 * med_step)))
        if int(peaks[0]) > pre_start + 2:
            f_pre = pre_start + int(np.argmin(filtered[pre_start : int(peaks[0])]))
            feet.insert(0, f_pre)
        post_end = min(len(filtered), int(peaks[-1]) + int(round(0.85 * med_step)))
        if post_end > int(peaks[-1]) + 3:
            f_post = int(peaks[-1]) + int(np.argmin(filtered[int(peaks[-1]) : post_end]))
            feet.append(f_post)

    feet_arr = np.unique(np.asarray(feet, dtype=int))
    beats = []
    valid_peaks = []
    for i in range(len(feet_arr) - 1):
        t0, t1 = int(feet_arr[i]), int(feet_arr[i + 1])
        dur = (t1 - t0) / fs
        if not (0.35 <= dur <= 1.60):
            continue
        inside_peaks = peaks[(peaks > t0) & (peaks < t1)]
        if len(inside_peaks) != 1:
            continue
        seg = filtered[t0 : t1 + 1]
        if len(seg) < 6:
            continue
        baseline = np.linspace(seg[0], seg[-1], len(seg))
        seg_flat = seg - baseline
        s_min, s_max = float(np.min(seg_flat)), float(np.max(seg_flat))
        if s_max - s_min < 1e-8:
            continue
        seg_norm = (seg_flat - s_min) / (s_max - s_min)
        x_old = np.linspace(0.0, 1.0, len(seg_norm))
        x_new = np.linspace(0.0, 1.0, BEAT_LEN)
        beats.append(np.interp(x_new, x_old, seg_norm))
        valid_peaks.append(int(inside_peaks[0]))

    return peaks, np.asarray(valid_peaks, dtype=int), beats


def _extract_apg_and_morphology(template: np.ndarray) -> dict[str, float]:
    """Extract standardized Elgendi (2018) PPG, VPG, APG & harmonic morphology features."""
    # Mild Savitzky-Golay smoothing keeps 1st/2nd derivatives crisp at 30 Hz
    smooth = signal.savgol_filter(template, window_length=9, polyorder=3)
    s_min, s_max = float(np.min(smooth)), float(np.max(smooth))
    if s_max - s_min > 1e-8:
        smooth = (smooth - s_min) / (s_max - s_min)

    sys_idx = int(np.argmax(smooth[: int(0.65 * BEAT_LEN)]))
    crest_time_norm = float(sys_idx / (BEAT_LEN - 1))

    # Pulse widths at 25%, 50%, 75% amplitude
    def _pw(level: float, default: float) -> float:
        idx = np.where(smooth >= level)[0]
        return float((idx[-1] - idx[0]) / (BEAT_LEN - 1)) if len(idx) >= 2 else default

    pulse_width_25 = _pw(0.25, 0.55)
    pulse_width_50 = _pw(0.50, 0.35)
    pulse_width_75 = _pw(0.75, 0.20)

    # Continuous diastolic contour amplitudes (captures blunted shelf even without sharp valley)
    amp_at_45 = float(smooth[int(round(0.45 * (BEAT_LEN - 1)))])
    amp_at_60 = float(smooth[int(round(0.60 * (BEAT_LEN - 1)))])
    amp_at_75 = float(smooth[int(round(0.75 * (BEAT_LEN - 1)))])

    # Systolic vs diastolic area ratio & Inflection Point Area (IPA) ratio
    total_area = float(np.sum(smooth)) + 1e-9
    sys_area = float(np.sum(smooth[: max(sys_idx + 1, 1)]))
    dias_area = float(np.sum(smooth[max(sys_idx + 1, 1) :]))
    sys_area_ratio = float(sys_area / total_area)
    ipa_ratio = float(np.clip(dias_area / max(sys_area, 1e-6), 0.1, 6.0))

    # 1st (VPG) & 2nd (APG) derivatives
    d1 = np.gradient(smooth)
    d2 = np.gradient(d1)
    upstroke_slope = float(np.max(d1[: max(sys_idx + 1, 2)]))
    vpg_min_dn = float(np.min(d1[max(sys_idx, 1) :]))
    vpg_ratio = float(np.clip(abs(vpg_min_dn) / max(upstroke_slope, 1e-6), 0.0, 3.0))

    # Continuous dicrotic curvature (positive 2nd derivative peak in post-systolic shelf)
    curv_start = min(BEAT_LEN - 6, max(sys_idx + 3, int(0.35 * BEAT_LEN)))
    curv_end = min(BEAT_LEN - 3, int(0.76 * BEAT_LEN))
    dicrotic_curv = float(np.max(d2[curv_start:curv_end])) if curv_end > curv_start else 0.0

    # Dicrotic notch prominence & reflection index
    notch_region_start = min(BEAT_LEN - 8, max(sys_idx + 4, int(0.30 * BEAT_LEN)))
    notch_region_end = min(BEAT_LEN - 4, int(0.75 * BEAT_LEN))
    if notch_region_end > notch_region_start + 2:
        dias_region = smooth[notch_region_start:notch_region_end]
        local_mins, _ = signal.find_peaks(-dias_region)
        local_maxs, _ = signal.find_peaks(dias_region)
        if len(local_mins) > 0 and len(local_maxs) > 0:
            n_idx = notch_region_start + int(local_mins[0])
            later_maxs = [notch_region_start + int(m) for m in local_maxs if notch_region_start + int(m) > n_idx]
            if later_maxs:
                d_idx = later_maxs[0]
                notch_prom = float(max(0.0, smooth[d_idx] - smooth[n_idx]))
                reflection_index = float(smooth[d_idx])
            else:
                notch_prom = 0.0
                reflection_index = float(smooth[int(0.55 * BEAT_LEN)])
        else:
            notch_prom = 0.0
            reflection_index = float(smooth[int(0.55 * BEAT_LEN)])
    else:
        notch_prom = 0.0
        reflection_index = float(smooth[int(0.55 * BEAT_LEN)])

    # APG (2nd derivative) landmark waves: a (early systolic +), b (early -), c (+), d (-), e (+)
    a_search_end = max(6, min(sys_idx + 2, int(0.35 * BEAT_LEN)))
    a_idx = int(np.argmax(d2[:a_search_end]))
    a_val = float(d2[a_idx])
    if abs(a_val) < 1e-6:
        a_val = 1e-6

    b_end = min(BEAT_LEN - 6, max(a_idx + 10, int(0.45 * BEAT_LEN)))
    b_idx = a_idx + 1 + int(np.argmin(d2[a_idx + 1 : b_end])) if b_end > a_idx + 2 else min(BEAT_LEN - 1, a_idx + 3)
    b_val = float(d2[b_idx])

    c_end = min(BEAT_LEN - 4, max(b_idx + 8, int(0.58 * BEAT_LEN)))
    c_idx = b_idx + 1 + int(np.argmax(d2[b_idx + 1 : c_end])) if c_end > b_idx + 2 else min(BEAT_LEN - 1, b_idx + 3)
    c_val = float(d2[c_idx])

    d_end = min(BEAT_LEN - 3, max(c_idx + 8, int(0.70 * BEAT_LEN)))
    d_idx = c_idx + 1 + int(np.argmin(d2[c_idx + 1 : d_end])) if d_end > c_idx + 2 else min(BEAT_LEN - 1, c_idx + 3)
    d_val = float(d2[d_idx])

    e_end = min(BEAT_LEN - 1, max(d_idx + 10, int(0.84 * BEAT_LEN)))
    e_idx = d_idx + 1 + int(np.argmax(d2[d_idx + 1 : e_end])) if e_end > d_idx + 2 else min(BEAT_LEN - 1, d_idx + 3)
    e_val = float(d2[e_idx])

    b_a = float(np.clip(b_val / a_val, -3.0, 1.0))
    c_a = float(np.clip(c_val / a_val, -2.0, 2.0))
    d_a = float(np.clip(d_val / a_val, -2.0, 2.0))
    e_a = float(np.clip(e_val / a_val, -2.0, 2.0))
    aging_index = float(np.clip((b_val - c_val - d_val - e_val) / a_val, -4.0, 4.0))
    apg_bd_ratio = float(np.clip((b_val - d_val) / a_val, -3.0, 3.0))

    # Pulse harmonic energy ratios (2nd & 3rd cardiac harmonics vs fundamental)
    fft_mag = np.abs(np.fft.rfft(smooth - float(np.mean(smooth))))
    h1 = float(fft_mag[1]) if len(fft_mag) > 1 else 1e-6
    harmonic_r21 = float(np.clip(fft_mag[2] / max(h1, 1e-6), 0.0, 2.0)) if len(fft_mag) > 2 else 0.0
    harmonic_r31 = float(np.clip(fft_mag[3] / max(h1, 1e-6), 0.0, 2.0)) if len(fft_mag) > 3 else 0.0

    return {
        "crest_time_norm": crest_time_norm,
        "pulse_width_25": pulse_width_25,
        "pulse_width_50": pulse_width_50,
        "pulse_width_75": pulse_width_75,
        "amp_at_45": amp_at_45,
        "amp_at_60": amp_at_60,
        "amp_at_75": amp_at_75,
        "reflection_index": reflection_index,
        "notch_prominence": notch_prom,
        "dicrotic_curv": dicrotic_curv,
        "sys_area_ratio": sys_area_ratio,
        "ipa_ratio": ipa_ratio,
        "vpg_min_dn": vpg_min_dn,
        "vpg_ratio": vpg_ratio,
        "apg_b_a": b_a,
        "apg_c_a": c_a,
        "apg_d_a": d_a,
        "apg_e_a": e_a,
        "aging_index": aging_index,
        "apg_bd_ratio": apg_bd_ratio,
        "beat_skewness": float(stats.skew(smooth)),
        "beat_kurtosis": float(stats.kurtosis(smooth)),
        "upstroke_slope": upstroke_slope,
        "harmonic_r21": harmonic_r21,
        "harmonic_r31": harmonic_r31,
        "d2_apg": d2,
        "smooth_beat": smooth,
    }


def _refine_peaks_parabolic(sig: np.ndarray, peaks: np.ndarray) -> np.ndarray:
    """Sub-sample parabolic interpolation of systolic peaks (<2 ms IBI precision at 30 Hz)."""
    refined = peaks.astype(np.float64).copy()
    n = len(sig)
    for i, p in enumerate(peaks):
        if 1 <= p < n - 1:
            y0, y1, y2 = float(sig[p - 1]), float(sig[p]), float(sig[p + 1])
            denom = y0 - 2.0 * y1 + y2
            if abs(denom) > 1e-9:
                delta = 0.5 * (y0 - y2) / denom
                if -0.5 <= delta <= 0.5:
                    refined[i] = float(p) + delta
    return refined


def extract_ppg_features(
    sig: np.ndarray, fs: float = TARGET_FS, allow_short: bool = False
) -> dict[str, Any]:
    """Extract SQI, HR, HRV, Elgendi APG morphology, and ensemble beat template."""
    filtered = preprocess_ppg(sig, fs=fs)
    filtered = _enforce_upward_polarity(filtered)
    duration_s = len(filtered) / fs

    all_peaks, valid_peaks, beats = _extract_beats(filtered, fs=fs)
    min_beats = 1 if allow_short else 5
    if len(beats) < min_beats:
        return {
            "valid": False,
            "sqi": 0,
            "features": {},
            "template": np.zeros(BEAT_LEN, dtype=np.float64),
            "filtered": filtered,
            "peaks": all_peaks,
        }

    beats_arr = np.asarray(beats, dtype=np.float64)
    template = np.median(beats_arr, axis=0)
    t_std = float(np.std(template))

    # Beat-to-template Pearson correlation SQI
    corrs: list[float] = []
    for b in beats_arr:
        if t_std > 1e-8 and float(np.std(b)) > 1e-8:
            c = float(np.corrcoef(b, template)[0, 1])
            if np.isfinite(c):
                corrs.append(max(0.0, c))
    mean_corr = float(np.mean(corrs)) if corrs else 0.0

    # Keep only clean beats (corr >= 0.70) for ensemble morphology
    good_beats = [b for b, c in zip(beats_arr, corrs) if c >= 0.70]
    if good_beats:
        template = np.mean(np.asarray(good_beats, dtype=np.float64), axis=0)

    # Spectral cardiac-band SNR (0.6-3.0 Hz = 36-180 BPM)
    nperseg = min(len(filtered), max(16, int(round(10.0 * fs))))
    f_w, p_w = signal.welch(filtered, fs=fs, nperseg=nperseg, nfft=max(256, nperseg * 4))
    card_band = (f_w >= 0.6) & (f_w <= 3.0)
    tot_p = float(np.trapezoid(p_w, f_w)) + 1e-12
    card_p = float(np.trapezoid(p_w[card_band], f_w[card_band])) if np.any(card_band) else 0.0
    card_snr = float(np.clip(card_p / tot_p, 0.0, 1.0))

    # Sub-sample parabolic peak refinement for accurate 30 Hz IBIs & HRV (<2 ms precision)
    refined_peaks = _refine_peaks_parabolic(filtered, all_peaks) if len(all_peaks) >= 2 else all_peaks.astype(np.float64)
    ibis_raw = np.diff(refined_peaks) / fs if len(refined_peaks) >= 2 else np.array([], dtype=np.float64)
    ibis_phys = ibis_raw[(ibis_raw >= 0.38) & (ibis_raw <= 1.55)]
    if len(ibis_phys) >= 3:
        med_ibi = float(np.median(ibis_phys))
        ibis_clean = ibis_phys[np.abs(ibis_phys - med_ibi) <= 0.22 * med_ibi]
    else:
        ibis_clean = ibis_phys

    if len(ibis_clean) >= 1:
        hr_bpm = 60.0 / float(np.median(ibis_clean))
    elif np.any(card_band):
        hr_bpm = float(f_w[card_band][int(np.argmax(p_w[card_band]))]) * 60.0
    else:
        hr_bpm = 75.0

    if len(ibis_clean) >= 4 and duration_s >= 8.0:
        ibis_ms = ibis_clean * 1000.0
        diffs_ms = np.diff(ibis_ms)
        rmssd_ms = float(np.sqrt(np.mean(diffs_ms ** 2)))
        sdnn_ms = float(np.std(ibis_ms, ddof=1))
        pnn50_pct = float(np.mean(np.abs(diffs_ms) > 50.0) * 100.0)
        ibi_cv = float(sdnn_ms / max(float(np.mean(ibis_ms)), 1.0))
    else:
        rmssd_ms = np.nan
        sdnn_ms = np.nan
        pnn50_pct = np.nan
        ibi_cv = np.nan

    # Expected beat coverage
    expected_beats = max(1.0, (hr_bpm / 60.0) * duration_s)
    beat_coverage = float(np.clip(len(good_beats) / max(0.75 * expected_beats, 1.0), 0.0, 1.0))
    if allow_short:
        sqi_val = 100.0 * (0.65 * mean_corr + 0.35 * card_snr)
    else:
        sqi_val = 100.0 * (0.50 * mean_corr + 0.30 * beat_coverage + 0.20 * card_snr)
    sqi_int = int(np.clip(round(sqi_val), 0, 100))

    morph = _extract_apg_and_morphology(template)
    features: dict[str, float] = {"hr_bpm": float(hr_bpm)}
    for k in MORPH_FEATURE_NAMES:
        if k != "hr_bpm":
            features[k] = float(morph[k])
    features["rmssd_ms"] = float(rmssd_ms) if np.isfinite(rmssd_ms) else np.nan
    features["sdnn_ms"] = float(sdnn_ms) if np.isfinite(sdnn_ms) else np.nan
    features["pnn50_pct"] = float(pnn50_pct) if np.isfinite(pnn50_pct) else np.nan
    features["ibi_cv"] = float(ibi_cv) if np.isfinite(ibi_cv) else np.nan

    return {
        "valid": True,
        "sqi": sqi_int,
        "mean_beat_corr": round(mean_corr, 3),
        "cardiac_snr": round(card_snr, 3),
        "n_beats": len(beats),
        "n_good_beats": len(good_beats),
        "features": features,
        "template": morph["smooth_beat"],
        "apg": morph["d2_apg"],
        "filtered": filtered,
        "peaks": all_peaks,
    }
