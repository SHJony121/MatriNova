"""Unit and integration tests for MatriNova Engine 2 (`engines/ppg_engine.py`).

Synthesizes realistic 30s 30fps smartphone fingertip PPG videos:
- Healthy elastic pulse (clear dicrotic notch, higher HRV RMSSD ~40ms, 70 BPM)
- Stiff low-HRV diabetic-like pulse (blunted dicrotic notch, low RMSSD ~12ms, 88 BPM)
- No-finger / dark noisy video (SQI & contact gate)
And verifies cross-module 75g OGTT referral + strict flat frontend JSON contract.
"""

from __future__ import annotations

import pathlib
import sys

import cv2
import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.ppg_engine import analyze_ppg


def _synthesize_ppg_video(
    out_path: pathlib.Path,
    hr_bpm: float = 72.0,
    rmssd_target_ms: float = 42.0,
    stiff: bool = False,
    dark_no_finger: bool = False,
    duration_s: float = 30.0,
    fps: float = 30.0,
    seed: int = 42,
) -> pathlib.Path:
    """Create a compact 64x64 30fps fingertip PPG MP4 video."""
    rng = np.random.default_rng(seed)
    n_frames = int(round(duration_s * fps))
    t = np.arange(n_frames, dtype=np.float64) / fps

    if dark_no_finger:
        r_sig = rng.normal(22.0, 4.0, size=n_frames)
        g_sig = rng.normal(20.0, 4.0, size=n_frames)
        b_sig = rng.normal(21.0, 4.0, size=n_frames)
    else:
        # Build beat-by-beat IBI train with realistic respiratory sinus arrhythmia + jitter
        mean_ibi = 60.0 / hr_bpm
        ibis: list[float] = []
        tot_t = 0.0
        beat_idx = 0
        # Sinusoidal RSA + small random beat-to-beat variation calibrated to target RMSSD
        rsa_amp = (rmssd_target_ms / 1000.0) * 0.65
        while tot_t < duration_s + 2.0:
            rsa = rsa_amp * np.sin(2.0 * np.pi * 0.25 * tot_t)
            jitter = rng.normal(0.0, (rmssd_target_ms / 1000.0) * 0.35)
            ibi = float(np.clip(mean_ibi + rsa + jitter, 0.45, 1.35))
            ibis.append(ibi)
            tot_t += ibi
            beat_idx += 1

        # Render two-Gaussian arterial volume pulse for each beat
        ppg = np.zeros(n_frames, dtype=np.float64)
        onset = 0.0
        for ibi in ibis:
            end = onset + ibi
            mask = (t >= onset) & (t < end)
            if np.any(mask):
                u = (t[mask] - onset) / ibi  # normalized beat phase [0, 1)
                if stiff:
                    # Stiff artery: broader systolic wave, merged/blunted dicrotic notch
                    sys_wave = 1.0 * np.exp(-0.5 * ((u - 0.24) / 0.115) ** 2)
                    dias_wave = 0.48 * np.exp(-0.5 * ((u - 0.44) / 0.16) ** 2)
                else:
                    # Elastic artery: crisp systolic peak + distinct dicrotic notch + diastolic bump
                    sys_wave = 1.0 * np.exp(-0.5 * ((u - 0.20) / 0.075) ** 2)
                    dias_wave = 0.42 * np.exp(-0.5 * ((u - 0.56) / 0.095) ** 2)
                ppg[mask] = sys_wave + dias_wave
            onset = end

        # Camera fingertip optics: higher arterial blood volume absorbs more Red light -> inverted AC
        r_sig = 195.0 - 14.0 * ppg + rng.normal(0.0, 0.18, size=n_frames)
        g_sig = 42.0 - 2.5 * ppg + rng.normal(0.0, 0.15, size=n_frames)
        b_sig = 20.0 + rng.normal(0.0, 0.15, size=n_frames)

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out_path), fourcc, fps, (64, 64))
    for i in range(n_frames):
        frame = np.zeros((64, 64, 3), dtype=np.uint8)
        frame[..., 0] = int(np.clip(round(b_sig[i]), 0, 255))
        frame[..., 1] = int(np.clip(round(g_sig[i]), 0, 255))
        frame[..., 2] = int(np.clip(round(r_sig[i]), 0, 255))
        writer.write(frame)
    writer.release()
    return out_path


@pytest.fixture(scope="module")
def synthetic_videos(tmp_path_factory: pytest.TempPathFactory) -> dict[str, pathlib.Path]:
    d = tmp_path_factory.mktemp("ppg_videos")
    return {
        "healthy": _synthesize_ppg_video(
            d / "healthy_elastic.mp4", hr_bpm=70.0, rmssd_target_ms=45.0, stiff=False, seed=11
        ),
        "stiff": _synthesize_ppg_video(
            d / "diabetic_stiff.mp4", hr_bpm=88.0, rmssd_target_ms=10.0, stiff=True, seed=22
        ),
        "dark": _synthesize_ppg_video(
            d / "dark_no_finger.mp4", dark_no_finger=True, seed=33
        ),
    }


def test_healthy_elastic_fingertip_video(synthetic_videos: dict[str, pathlib.Path]) -> None:
    plot_out = ROOT / "outputs" / "demo_ppg_healthy.png"
    res = analyze_ppg(
        str(synthetic_videos["healthy"]),
        age=25.0,
        bmi_class="normal",
        is_pregnant=False,
        family_diabetes=False,
        anemia_or_hbe_flag=False,
        save_plot_path=str(plot_out),
    )
    assert res["metrics"]["sqi"] >= 75
    assert abs(res["metrics"]["hr"] - 70) <= 3
    assert isinstance(res["metrics"]["hrv"], int) and res["metrics"]["hrv"] >= 15
    assert res["severity"] == "green"
    assert res["metrics"]["risk"] == "Low"
    assert "Elastic" in res["metrics"]["pulse"]
    assert res["details"]["model_version"] == "3.2.0-maternal"
    assert "gluc_aux_z" in res["details"]["model_components"]
    assert plot_out.exists()


def test_diabetic_stiff_higher_risk_than_healthy(synthetic_videos: dict[str, pathlib.Path]) -> None:
    plot_out = ROOT / "outputs" / "demo_ppg_high_risk.png"
    healthy = analyze_ppg(
        str(synthetic_videos["healthy"]),
        age=25.0,
        bmi_class="normal",
        is_pregnant=False,
        family_diabetes=False,
    )
    stiff = analyze_ppg(
        str(synthetic_videos["stiff"]),
        age=48.0,
        bmi_class="high",
        is_pregnant=False,
        family_diabetes=True,
        save_plot_path=str(plot_out),
    )
    assert stiff["metrics"]["sqi"] >= 70
    assert abs(stiff["metrics"]["hr"] - 88) <= 3
    assert stiff["metrics"]["risk_pct"] > healthy["metrics"]["risk_pct"] + 15.0
    assert stiff["severity"] in ("yellow", "red")
    assert len(stiff["labs"]) >= 1
    assert plot_out.exists()


def test_dark_no_finger_video_rejected(synthetic_videos: dict[str, pathlib.Path]) -> None:
    res = analyze_ppg(str(synthetic_videos["dark"]), age=30.0, bmi_class="normal")
    assert res["severity"] == "yellow"
    assert res["value"] == "Retake Required"
    assert res["metrics"]["risk"] == "Retake"
    assert res["labs"] == []


def test_cross_module_ogtt_override(synthetic_videos: dict[str, pathlib.Path]) -> None:
    # Pregnant -> strictly 75g OGTT
    res_preg = analyze_ppg(
        str(synthetic_videos["stiff"]),
        age=36.0,
        bmi_class="high",
        is_pregnant=True,
        family_diabetes=True,
        anemia_or_hbe_flag=False,
    )
    assert res_preg["labs"] == ["75g OGTT"]
    assert res_preg["details"]["ogtt_override_active"] is True

    # Non-pregnant BUT Engine 1 Anemia/HbE flag -> strictly 75g OGTT (HbA1c unreliable!)
    res_hbe = analyze_ppg(
        str(synthetic_videos["stiff"]),
        age=42.0,
        bmi_class="high",
        is_pregnant=False,
        family_diabetes=True,
        anemia_or_hbe_flag=True,
    )
    assert res_hbe["labs"] == ["75g OGTT"]
    assert res_hbe["details"]["ogtt_override_active"] is True

    # Non-pregnant & no anemia/HbE -> standard HbA1c / 75g OGTT
    res_std = analyze_ppg(
        str(synthetic_videos["stiff"]),
        age=48.0,
        bmi_class="high",
        is_pregnant=False,
        family_diabetes=True,
        anemia_or_hbe_flag=False,
    )
    assert res_std["labs"] == ["HbA1c / 75g OGTT"]


def test_frontend_contract_strict_flat_metrics(synthetic_videos: dict[str, pathlib.Path]) -> None:
    res = analyze_ppg(str(synthetic_videos["healthy"]), age=27.0, bmi_class="normal")
    for key in ("severity", "value", "summary", "action", "labs", "metrics"):
        assert key in res
    assert res["severity"] in ("green", "yellow", "red")
    assert isinstance(res["labs"], list)
    assert all(isinstance(x, str) for x in res["labs"])

    # Exact keys read by frontend ResultView.tsx
    for mkey in ("hr", "hrv", "sqi", "risk", "pulse"):
        assert mkey in res["metrics"]

    # Frontend screeningApi.ts strictly requires flat string | number values in metrics (not bool/dict/list/None)
    for k, v in res["metrics"].items():
        assert not isinstance(v, bool), f"metrics['{k}'] must not be bool"
        assert isinstance(v, (str, int, float)), f"metrics['{k}'] has invalid type {type(v)}"
