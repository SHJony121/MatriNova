"""Automated test suite for MatriNova Engine 3 (breathing_engine.py)."""

from __future__ import annotations

import pathlib
import sys

import cv2
import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.breathing_engine import (
    MIN_RELIABLE_SQI,
    analyze_breathing,
    analyze_from_velocities,
    who_fast_breathing_cutoff,
)


def _asymmetric_breath_wave(
    t: np.ndarray,
    bpm: float,
    phase_deg: float = 0.0,
    insp_fraction: float = 0.40,
) -> np.ndarray:
    """Generate smooth asymmetric respiratory cycle (e.g., insp_fraction=0.40 -> I:E = 1:1.5)."""
    freq = bpm / 60.0
    cycle_phase = np.mod(freq * t + (phase_deg / 360.0), 1.0)
    # Smoothly warp phase so [0, insp_fraction] maps to [0, pi] and [insp_fraction, 1] to [pi, 2*pi]
    warped = np.where(
        cycle_phase < insp_fraction,
        np.pi * (cycle_phase / insp_fraction),
        np.pi + np.pi * ((cycle_phase - insp_fraction) / (1.0 - insp_fraction)),
    )
    return -np.cos(warped)


def _generate_synthetic_infant_video(
    out_path: pathlib.Path,
    duration_s: float = 30.0,
    fps: float = 30.0,
    bpm: float = 38.0,
    phase_diff_deg: float = 8.0,
    insp_fraction: float = 0.40,
    amp_px: float = 3.5,
    camera_shake_px: float = 1.6,
    motion_burst_window: tuple[float, float] | None = None,
    apnea_window: tuple[float, float] | None = None,
) -> pathlib.Path:
    """Render synthetic textured infant chest+abdomen video with handheld shake."""
    h, w = 240, 320
    n_frames = int(round(duration_s * fps))
    rng = np.random.default_rng(42)

    # Rich multi-scale static texture so optical flow tracks sub-pixel motion cleanly
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    base_tex = (
        125.0
        + 35.0 * np.sin(xx * 0.19) * np.cos(yy * 0.17)
        + 22.0 * np.sin(xx * 0.41 + yy * 0.33)
        + rng.normal(0.0, 6.0, size=(h, w))
    ).astype(np.float32)

    # Smooth spatial weights for chest (ROI-1) and abdomen (ROI-2) inside default viewfinder
    chest_mask = (
        np.exp(-(((yy - 0.35 * h) / (0.11 * h)) ** 4))
        * np.exp(-(((xx - 0.50 * w) / (0.22 * w)) ** 4))
    ).astype(np.float32)
    abd_mask = (
        np.exp(-(((yy - 0.65 * h) / (0.11 * h)) ** 4))
        * np.exp(-(((xx - 0.50 * w) / (0.22 * w)) ** 4))
    ).astype(np.float32)

    t = np.arange(n_frames, dtype=np.float64) / fps
    chest_sig = _asymmetric_breath_wave(t, bpm=bpm, phase_deg=0.0, insp_fraction=insp_fraction)
    abd_sig = _asymmetric_breath_wave(
        t, bpm=bpm, phase_deg=-phase_diff_deg, insp_fraction=insp_fraction
    )

    if apnea_window is not None:
        a0, a1 = apnea_window
        fade = np.ones_like(t)
        ap_mask = (t >= a0) & (t <= a1)
        fade[ap_mask] = 0.0
        chest_sig = chest_sig * fade
        abd_sig = abd_sig * fade

    # Handheld tremor (affects entire frame including background)
    shake_x = camera_shake_px * np.sin(2.0 * np.pi * 0.22 * t) + 0.35 * rng.normal(size=n_frames)
    shake_y = camera_shake_px * np.cos(2.0 * np.pi * 0.31 * t) + 0.35 * rng.normal(size=n_frames)

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out_path), fourcc, fps, (w, h))
    if not writer.isOpened():
        raise RuntimeError(f"Failed to create VideoWriter at {out_path}")

    for i in range(n_frames):
        dx_local = np.zeros((h, w), dtype=np.float32)
        dy_local = (
            float(amp_px * chest_sig[i]) * chest_mask
            + float(amp_px * abd_sig[i]) * abd_mask
        )

        if motion_burst_window is not None and motion_burst_window[0] <= t[i] <= motion_burst_window[1]:
            dx_local += float(18.0 * np.sin(2.0 * np.pi * 3.1 * t[i])) * (chest_mask + abd_mask)
            dy_local += float(16.0 * np.cos(2.0 * np.pi * 2.7 * t[i])) * (chest_mask + abd_mask)

        map_x = (xx - float(shake_x[i]) - dx_local).astype(np.float32)
        map_y = (yy - float(shake_y[i]) - dy_local).astype(np.float32)
        warped = cv2.remap(base_tex, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        u8 = np.clip(warped, 0, 255).astype(np.uint8)
        bgr = cv2.merge([u8, np.clip(u8 * 0.96, 0, 255).astype(np.uint8), np.clip(u8 * 1.03, 0, 255).astype(np.uint8)])
        writer.write(bgr)

    writer.release()
    return out_path


def _assert_frontend_schema(res: dict) -> None:
    assert res["severity"] in {"green", "yellow", "red"}
    assert isinstance(res["value"], str) and len(res["value"]) > 0
    assert isinstance(res["summary"], str) and len(res["summary"]) > 0
    assert isinstance(res["action"], str) and len(res["action"]) > 0
    assert isinstance(res["labs"], list) and all(isinstance(x, str) for x in res["labs"])
    assert isinstance(res["metrics"], dict)
    for k, v in res["metrics"].items():
        assert isinstance(v, (str, int, float)), f"metrics[{k}] must be flat str/number"


def test_who_imci_age_cutoffs() -> None:
    assert who_fast_breathing_cutoff(1.0) == 60
    assert who_fast_breathing_cutoff(4.0) == 50
    assert who_fast_breathing_cutoff(18.0) == 40


def test_normal_infant_breathing_with_shake_and_plot(tmp_path: pathlib.Path) -> None:
    vid = _generate_synthetic_infant_video(
        tmp_path / "normal_38bpm.mp4",
        duration_s=30.0,
        bpm=38.0,
        phase_diff_deg=8.0,
        insp_fraction=0.40,
        camera_shake_px=1.6,
    )
    plot_file = tmp_path / "normal_diag.png"
    res = analyze_breathing(str(vid), baby_age_months=4.0, save_plot_path=str(plot_file))
    _assert_frontend_schema(res)

    assert abs(res["metrics"]["rr"] - 38) <= 2
    assert res["metrics"]["phase"] <= 25
    assert res["metrics"]["indrawing"] == "None"
    assert res["metrics"]["sqi"] >= 70
    assert res["severity"] == "green"
    assert res["details"]["fast_breathing"] is False
    assert res["details"]["apnea_detected"] is False
    assert plot_file.exists() and plot_file.stat().st_size > 10_000


def test_chest_indrawing_fast_breathing_pneumonia(tmp_path: pathlib.Path) -> None:
    vid = _generate_synthetic_infant_video(
        tmp_path / "indrawing_62bpm.mp4",
        duration_s=30.0,
        bpm=62.0,
        phase_diff_deg=170.0,
        camera_shake_px=1.4,
    )
    res = analyze_breathing(str(vid), baby_age_months=4.0)
    _assert_frontend_schema(res)

    assert abs(res["metrics"]["rr"] - 62) <= 2
    assert res["metrics"]["phase"] >= 140
    assert res["metrics"]["indrawing"] == "Detected"
    assert res["details"]["fast_breathing"] is True
    assert res["severity"] == "red"
    assert "IMCI Pediatric Exam" in res["labs"]


def test_macro_motion_burst_gating(tmp_path: pathlib.Path) -> None:
    vid = _generate_synthetic_infant_video(
        tmp_path / "motion_burst_44bpm.mp4",
        duration_s=30.0,
        bpm=44.0,
        phase_diff_deg=10.0,
        motion_burst_window=(12.0, 17.0),
    )
    res = analyze_breathing(str(vid), baby_age_months=4.0)
    _assert_frontend_schema(res)

    assert res["details"]["motion_artifact_s"] >= 3.0
    assert abs(res["metrics"]["rr"] - 44) <= 2
    assert res["metrics"]["indrawing"] == "None"


def test_apnea_pause_over_15_seconds(tmp_path: pathlib.Path) -> None:
    vid = _generate_synthetic_infant_video(
        tmp_path / "apnea_pause.mp4",
        duration_s=35.0,
        bpm=40.0,
        phase_diff_deg=10.0,
        apnea_window=(10.0, 27.5),
    )
    res = analyze_breathing(str(vid), baby_age_months=3.0)
    _assert_frontend_schema(res)

    assert res["details"]["apnea_detected"] is True
    assert res["details"]["longest_pause_s"] >= 15.0
    assert res["severity"] == "red"


def test_low_sqi_triggers_retake_needed() -> None:
    rng = np.random.default_rng(7)
    n = 450  # 30s at 15 Hz
    chest_vel = rng.normal(0.0, 2.0, size=(n, 2))
    abd_vel = rng.normal(0.0, 2.0, size=(n, 2))
    bg_shake = np.zeros(n, dtype=np.float64)
    disp = rng.uniform(0.05, 0.25, size=n)

    res = analyze_from_velocities(chest_vel, abd_vel, bg_shake, disp, fps=15.0, baby_age_months=4.0)
    _assert_frontend_schema(res)

    assert res["metrics"]["sqi"] < MIN_RELIABLE_SQI
    assert res["details"]["apnea_detected"] is False
    assert res["value"] == "Retake Needed"
    assert res["severity"] == "yellow"
