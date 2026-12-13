"""Benchmark MatriNova Engine 3 (breathing_engine.py) on real AIR-400 infant clips."""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

import cv2
import h5py
import numpy as np
from scipy import signal

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.breathing_engine import analyze_breathing


def ground_truth_bpm_from_hdf5(h5_path: pathlib.Path, duration_s: float) -> float:
    """Compute true breaths/min from AIR-400 Gaussian-impulse respiration annotation.

    Note: AIR-400 .hdf5 respiration tracks are uniformly resampled to 600 samples (~10 Hz)
    over the full video duration even when video FPS differs (e.g. S07 at 15 fps).
    """
    with h5py.File(h5_path, "r") as f:
        resp = np.asarray(f["respiration"][()], dtype=np.float64)
    ann_fs = len(resp) / max(duration_s, 1.0)
    peaks, _ = signal.find_peaks(resp, distance=max(2, int(round(0.4 * ann_fs))), prominence=0.02)
    return float(len(peaks) * (60.0 / max(duration_s, 1.0)))


def run_benchmark(
    data_dir: pathlib.Path,
    auto_roi: bool = False,
    out_json: pathlib.Path | None = None,
    max_clips: int | None = None,
) -> dict:
    mp4_files = sorted(data_dir.glob("*/*.mp4"))
    if max_clips is not None:
        mp4_files = mp4_files[:max_clips]

    rows: list[dict] = []
    for mp4_path in mp4_files:
        h5_path = mp4_path.parent / "out" / f"{mp4_path.stem}.hdf5"
        if not h5_path.exists():
            continue

        cap = cv2.VideoCapture(str(mp4_path))
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 10.0)
        n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 600)
        cap.release()
        if fps < 1.0:
            fps = 10.0
        duration_s = n_frames / fps

        ref_rr = ground_truth_bpm_from_hdf5(h5_path, duration_s)
        res = analyze_breathing(str(mp4_path), baby_age_months=4.0, auto_roi=auto_roi)
        est_rr = float(res["details"]["rr_exact_bpm"])
        abs_err = abs(est_rr - ref_rr)
        sqi = int(res["metrics"]["sqi"])
        rows.append(
            {
                "clip": f"{mp4_path.parent.name}/{mp4_path.name}",
                "ref_rr": round(ref_rr, 2),
                "est_rr": round(est_rr, 2),
                "abs_err": round(abs_err, 2),
                "within_2bpm": abs_err <= 2.0,
                "within_3bpm": abs_err <= 3.0,
                "sqi": sqi,
                "phase_deg": res["metrics"]["phase"],
                "indrawing": res["metrics"]["indrawing"],
                "latency_ms": res["details"]["latency_ms"],
            }
        )
        print(
            f"{rows[-1]['clip']:14s} | ref={rows[-1]['ref_rr']:5.1f} | est={rows[-1]['est_rr']:5.1f} "
            f"| err={rows[-1]['abs_err']:5.2f} | SQI={sqi:3d}% | phase={rows[-1]['phase_deg']:3d}° | {rows[-1]['latency_ms']}ms"
        )

    errs = np.array([r["abs_err"] for r in rows], dtype=np.float64)
    hi = [r for r in rows if r["sqi"] >= 60]
    hi_errs = np.array([r["abs_err"] for r in hi], dtype=np.float64)
    summary = {
        "auto_roi": auto_roi,
        "n_clips": len(rows),
        "mae_all_bpm": round(float(np.mean(errs)), 2) if len(errs) else None,
        "median_ae_all_bpm": round(float(np.median(errs)), 2) if len(errs) else None,
        "within_2bpm_all_pct": round(float(np.mean([r["within_2bpm"] for r in rows])) * 100.0, 1) if rows else None,
        "within_3bpm_all_pct": round(float(np.mean([r["within_3bpm"] for r in rows])) * 100.0, 1) if rows else None,
        "n_high_sqi_ge_60": len(hi),
        "mae_high_sqi_bpm": round(float(np.mean(hi_errs)), 2) if len(hi_errs) else None,
        "within_2bpm_high_sqi_pct": round(float(np.mean([r["within_2bpm"] for r in hi])) * 100.0, 1) if hi else None,
        "within_3bpm_high_sqi_pct": round(float(np.mean([r["within_3bpm"] for r in hi])) * 100.0, 1) if hi else None,
        "mean_latency_ms": round(float(np.mean([r["latency_ms"] for r in rows])), 0) if rows else None,
        "per_clip": rows,
    }
    print("\nSUMMARY:", json.dumps({k: v for k, v in summary.items() if k != "per_clip"}, indent=2))
    if out_json:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark Engine 3 on AIR-400.")
    parser.add_argument("--data-dir", type=pathlib.Path, default=pathlib.Path("data/air400"))
    parser.add_argument("--auto-roi", action="store_true", help="Enable periodicity-driven auto torso ROI localization")
    parser.add_argument("--out-json", type=pathlib.Path)
    parser.add_argument("--max-clips", type=int)
    args = parser.parse_args()
    run_benchmark(args.data_dir, auto_roi=args.auto_roi, out_json=args.out_json, max_clips=args.max_clips)


if __name__ == "__main__":
    main()
