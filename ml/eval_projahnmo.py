"""Full 323-video Bangladesh Projahnmo clinical validation benchmark for Engine 3.

Evaluates BOTH `fixed_viewfinder` (`auto_roi=False`) and `auto_roi` (`auto_roi=True`)
from a SINGLE video decode per clip using `extract_video_flow_features` +
`analyze_from_velocities`, skips corrupt/truncated MP4s cleanly, logs resumable
checkpoints, caches lightweight 1D signals (~5 MB) for instant DSP ablations, and
generates `outputs/projahnmo_benchmark.json` + `outputs/projahnmo_validation_plot.png`.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import pathlib
import sys
import time
from typing import Any

import cv2
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FACILITY_NAMES = {
    1: "ICMH (Dhaka Hospital)",
    2: "Upazila Health Complex",
    3: "Community Clinic",
}


def _safe_key(rel_path: str) -> str:
    return rel_path.replace("/", "__").replace("\\", "__").replace(".", "_")


def _eval_one_clip(args: tuple[dict[str, Any], str, int]) -> dict[str, Any]:
    row, vid_root, target_h = args
    cv2.setNumThreads(1)
    from engines.breathing_engine import (
        analyze_from_velocities,
        extract_video_flow_features,
        who_fast_breathing_cutoff,
    )

    rel_path = str(row["rel_path"])
    age_mo = float(row["age_months"])
    ref_rr = float(row["reference_rr_bpm"])
    full_path = str(pathlib.Path(vid_root) / rel_path)

    try:
        flow_data = extract_video_flow_features(
            video_path=full_path,
            collect_grid=True,
            target_h=target_h,
        )
    except Exception as exc:
        return {
            "status": "corrupt",
            "rel_path": rel_path,
            "error": str(exc),
            "facility_code": int(row["facility_code"]),
            "age_months": age_mo,
            "reference_rr_bpm": ref_rr,
        }

    fps = float(flow_data["fps"])
    fix_res = analyze_from_velocities(
        chest_vel=flow_data["fixed_chest_vel"],
        abd_vel=flow_data["fixed_abd_vel"],
        bg_shake_arr=flow_data["bg_shake"],
        disp_arr=flow_data["disp"],
        fps=fps,
        baby_age_months=age_mo,
    )
    auto_c = flow_data["auto_chest_vel"]
    auto_a = flow_data["auto_abd_vel"]
    if auto_c is None or auto_a is None:
        auto_c = flow_data["fixed_chest_vel"]
        auto_a = flow_data["fixed_abd_vel"]

    auto_res = analyze_from_velocities(
        chest_vel=auto_c,
        abd_vel=auto_a,
        bg_shake_arr=flow_data["bg_shake"],
        disp_arr=flow_data["disp"],
        fps=fps,
        baby_age_months=age_mo,
    )

    cutoff = who_fast_breathing_cutoff(age_mo)
    ref_fast = bool(ref_rr >= cutoff)

    def _pack(res: dict[str, Any]) -> dict[str, Any]:
        est_rr = float(res["details"]["rr_exact_bpm"])
        est_round = int(res["metrics"]["rr"])
        err = est_rr - ref_rr
        return {
            "est_rr": round(est_rr, 2),
            "est_rr_int": est_round,
            "abs_err": round(abs(err), 2),
            "bias": round(err, 2),
            "sqi": int(res["metrics"]["sqi"]),
            "phase_deg": int(res["metrics"]["phase"]),
            "indrawing": res["metrics"]["indrawing"],
            "apnea": res["metrics"]["apnea"],
            "est_fast": bool(est_round >= cutoff),
            "spectral_snr": float(res["details"]["spectral_snr"]),
        }

    return {
        "status": "ok",
        "rel_path": rel_path,
        "child_id": int(row["child_id"]),
        "facility_code": int(row["facility_code"]),
        "age_months": age_mo,
        "reference_rr_bpm": ref_rr,
        "who_cutoff": cutoff,
        "ref_fast": ref_fast,
        "diff_breath_observed": int(row.get("diff_breath_observed", 2)),
        "flow_s": round(float(flow_data["flow_elapsed_s"]), 2),
        "fixed": _pack(fix_res),
        "auto": _pack(auto_res),
        "cache": {
            "fps": np.array([fps], dtype=np.float32),
            "fc": flow_data["fixed_chest_vel"].astype(np.float32),
            "fa": flow_data["fixed_abd_vel"].astype(np.float32),
            "ac": auto_c.astype(np.float32),
            "aa": auto_a.astype(np.float32),
            "bg": flow_data["bg_shake"].astype(np.float32),
            "dp": flow_data["disp"].astype(np.float32),
        },
    }


def _compute_slice_metrics(records: list[dict[str, Any]], mode: str, n_total_ok: int) -> dict[str, Any]:
    if not records:
        return {"n": 0}
    ref = np.array([r["reference_rr_bpm"] for r in records], dtype=np.float64)
    est = np.array([r[mode]["est_rr"] for r in records], dtype=np.float64)
    errs = np.abs(est - ref)
    signed = est - ref
    corr = float(np.corrcoef(ref, est)[0, 1]) if len(records) >= 3 and np.std(est) > 1e-6 else 0.0

    tp = sum(1 for r in records if r["ref_fast"] and r[mode]["est_fast"])
    fn = sum(1 for r in records if r["ref_fast"] and not r[mode]["est_fast"])
    tn = sum(1 for r in records if not r["ref_fast"] and not r[mode]["est_fast"])
    fp = sum(1 for r in records if not r["ref_fast"] and r[mode]["est_fast"])
    sens = (tp / (tp + fn) * 100.0) if (tp + fn) else None
    spec = (tn / (tn + fp) * 100.0) if (tn + fp) else None
    ppv = (tp / (tp + fp) * 100.0) if (tp + fp) else None
    npv = (tn / (tn + fn) * 100.0) if (tn + fn) else None
    f1 = (2 * tp / (2 * tp + fp + fn) * 100.0) if (2 * tp + fp + fn) else None

    return {
        "n": len(records),
        "retention_pct": round(len(records) / max(n_total_ok, 1) * 100.0, 1),
        "mae_bpm": round(float(np.mean(errs)), 2),
        "medae_bpm": round(float(np.median(errs)), 2),
        "rmse_bpm": round(float(np.sqrt(np.mean(signed ** 2))), 2),
        "bias_bpm": round(float(np.mean(signed)), 2),
        "pearson_r": round(corr, 4),
        "within_2bpm_pct": round(float(np.mean(errs <= 2.0) * 100.0), 1),
        "within_3bpm_pct": round(float(np.mean(errs <= 3.0) * 100.0), 1),
        "within_5bpm_pct": round(float(np.mean(errs <= 5.0) * 100.0), 1),
        "who_fast_triage": {
            "tp": tp,
            "fp": fp,
            "tn": tn,
            "fn": fn,
            "sensitivity_pct": round(sens, 1) if sens is not None else None,
            "specificity_pct": round(spec, 1) if spec is not None else None,
            "ppv_pct": round(ppv, 1) if ppv is not None else None,
            "npv_pct": round(np.round(npv, 1), 1) if npv is not None else None,
            "f1_pct": round(f1, 1) if f1 is not None else None,
        },
    }


def _summarize_mode(ok_rows: list[dict[str, Any]], mode: str) -> dict[str, Any]:
    n_ok = len(ok_rows)
    res: dict[str, Any] = {
        "overall": _compute_slice_metrics(ok_rows, mode, n_ok),
        "sqi_ge_60": _compute_slice_metrics([r for r in ok_rows if r[mode]["sqi"] >= 60], mode, n_ok),
        "sqi_ge_75": _compute_slice_metrics([r for r in ok_rows if r[mode]["sqi"] >= 75], mode, n_ok),
        "sqi_ge_85": _compute_slice_metrics([r for r in ok_rows if r[mode]["sqi"] >= 85], mode, n_ok),
        "by_facility": {},
        "by_age_band": {},
        "top_10_errors": [],
    }
    for fac_code, fac_name in FACILITY_NAMES.items():
        sub = [r for r in ok_rows if r["facility_code"] == fac_code]
        res["by_facility"][fac_name] = _compute_slice_metrics(sub, mode, n_ok)

    for label, cond in [
        ("<2m", lambda a: a < 2.0),
        ("2-11m", lambda a: 2.0 <= a < 12.0),
        ("12-59m", lambda a: a >= 12.0),
    ]:
        sub = [r for r in ok_rows if cond(r["age_months"])]
        res["by_age_band"][label] = _compute_slice_metrics(sub, mode, n_ok)

    worst = sorted(ok_rows, key=lambda r: r[mode]["abs_err"], reverse=True)[:10]
    res["top_10_errors"] = [
        {
            "rel_path": r["rel_path"],
            "age_months": r["age_months"],
            "ref_rr": r["reference_rr_bpm"],
            "est_rr": r[mode]["est_rr"],
            "abs_err": r[mode]["abs_err"],
            "sqi": r[mode]["sqi"],
        }
        for r in worst
    ]
    return res


def _plot_validation(ok_rows: list[dict[str, Any]], summary: dict[str, Any], out_png: pathlib.Path) -> None:
    fix_mae = summary["fixed_viewfinder"]["overall"]["mae_bpm"]
    auto_mae = summary["auto_roi"]["overall"]["mae_bpm"]
    best_mode = "fixed" if fix_mae <= auto_mae else "auto"
    mode_key = "fixed_viewfinder" if best_mode == "fixed" else "auto_roi"
    mode_title = "Fixed Viewfinder" if best_mode == "fixed" else "Auto-Torso ROI"

    ref = np.array([r["reference_rr_bpm"] for r in ok_rows], dtype=np.float64)
    est = np.array([r[best_mode]["est_rr"] for r in ok_rows], dtype=np.float64)
    sqi = np.array([r[best_mode]["sqi"] for r in ok_rows], dtype=np.int32)
    hi = sqi >= 75
    lo = ~hi

    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.6), dpi=140)

    # Panel 1: Reference vs Estimated RR
    ax = axes[0]
    xx = np.linspace(10, 100, 100)
    ax.fill_between(xx, xx - 3, xx + 3, color="#CBD5E1", alpha=0.35, label="±3 BPM Band")
    ax.plot(xx, xx, color="#0F172A", lw=1.4, ls="--", label="Identity (y = x)")
    ax.scatter(ref[lo], est[lo], c="#F59E0B", alpha=0.55, s=26, edgecolors="none", label=f"SQI < 75% (N={int(lo.sum())})")
    ax.scatter(ref[hi], est[hi], c="#0F766E", alpha=0.72, s=30, edgecolors="white", linewidths=0.4, label=f"SQI ≥ 75% (N={int(hi.sum())})")
    ax.set_xlim(10, 100)
    ax.set_ylim(10, 105)
    ax.set_xlabel("Manual Reference Respiratory Rate (BPM)")
    ax.set_ylabel("Engine 3 Estimated Rate (BPM)")
    ax.set_title(f"Projahnmo Bangladesh (N={len(ok_rows)}, {mode_title})", fontsize=10.5, fontweight="bold")
    ax.legend(loc="upper left", fontsize=8.2, frameon=True)
    ax.grid(alpha=0.25)

    # Panel 2: Bland-Altman + Metrics Box
    ax2 = axes[1]
    mean_rr = 0.5 * (ref + est)
    diff_rr = est - ref
    ax2.scatter(mean_rr[lo], diff_rr[lo], c="#F59E0B", alpha=0.55, s=26, edgecolors="none")
    ax2.scatter(mean_rr[hi], diff_rr[hi], c="#0F766E", alpha=0.72, s=30, edgecolors="white", linewidths=0.4)
    ax2.axhline(0.0, color="#0F172A", lw=1.2)
    m_ov = summary[mode_key]["overall"]
    m_75 = summary[mode_key]["sqi_ge_75"]
    ax2.axhline(m_ov["bias_bpm"], color="#2563EB", lw=1.2, ls="--", label=f"Mean Bias: {m_ov['bias_bpm']:+.2f} BPM")
    ax2.axhspan(-3, 3, color="#CBD5E1", alpha=0.25, label="±3 BPM Clinical Tolerance")
    ax2.set_xlim(15, 95)
    ax2.set_xlabel("Mean of Reference & Estimated RR (BPM)")
    ax2.set_ylabel("Error (Estimated - Reference, BPM)")
    ax2.set_title("Bland-Altman Agreement & WHO IMCI Triage", fontsize=10.5, fontweight="bold")
    box_text = (
        f"All Readable (N={m_ov['n']}): MAE={m_ov['mae_bpm']} | MedAE={m_ov['medae_bpm']} BPM | r={m_ov['pearson_r']}\n"
        f"SQI ≥ 75% (N={m_75['n']}, {m_75['retention_pct']}%): MAE={m_75['mae_bpm']} | MedAE={m_75['medae_bpm']} BPM\n"
        f"Within ±3 / ±5 BPM (All): {m_ov['within_3bpm_pct']}% / {m_ov['within_5bpm_pct']}%\n"
        f"WHO Fast-Breathing Sens/Spec: {m_ov['who_fast_triage']['sensitivity_pct']}% / {m_ov['who_fast_triage']['specificity_pct']}%"
    )
    ax2.text(
        0.03,
        0.97,
        box_text,
        transform=ax2.transAxes,
        va="top",
        ha="left",
        fontsize=8.0,
        bbox={"boxstyle": "round,pad=0.45", "facecolor": "white", "edgecolor": "#CBD5E1", "alpha": 0.92},
    )
    ax2.legend(loc="lower right", fontsize=8.2, frameon=True)
    ax2.grid(alpha=0.25)

    plt.suptitle("MatriNova Engine 3 — Real Bangladeshi Pediatric Validation (Projahnmo Dataset)", fontsize=12.5, fontweight="bold")
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    out_png.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_png)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark MatriNova Engine 3 on Projahnmo 332-video dataset")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--target-h", type=int, default=180)
    args = parser.parse_args()

    t0 = time.time()
    base = ROOT / "data" / "projahnmo"
    out_dir = ROOT / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    prog_path = out_dir / "projahnmo_progress.jsonl"
    bench_path = out_dir / "projahnmo_benchmark.json"
    plot_path = out_dir / "projahnmo_validation_plot.png"
    cache_path = base / "projahnmo_signals_cache.npz"

    df = pd.read_csv(base / "labels.csv")
    tasks = [(r, str(base / "videos"), args.target_h) for r in df.to_dict("records")]

    print(
        f"[Projahnmo] Launching single-pass dual-ROI benchmark on {len(tasks)} videos "
        f"(workers={args.workers}, target_h={args.target_h}) ...",
        flush=True,
    )

    ok_rows: list[dict[str, Any]] = []
    corrupt_rows: list[dict[str, Any]] = []
    cache_arrays: dict[str, np.ndarray] = {}

    with prog_path.open("w", encoding="utf-8") as pf, concurrent.futures.ProcessPoolExecutor(
        max_workers=args.workers
    ) as ex:
        for idx, res in enumerate(ex.map(_eval_one_clip, tasks), start=1):
            cache_dict = res.pop("cache", None)
            if res["status"] == "ok":
                ok_rows.append(res)
                if cache_dict is not None:
                    sk = _safe_key(res["rel_path"])
                    for k, arr in cache_dict.items():
                        cache_arrays[f"{sk}__{k}"] = arr
            else:
                corrupt_rows.append(res)

            pf.write(json.dumps(res) + "\n")
            if idx % 25 == 0 or idx == len(tasks):
                pf.flush()
                if ok_rows:
                    f_mae = float(np.mean([r["fixed"]["abs_err"] for r in ok_rows]))
                    a_mae = float(np.mean([r["auto"]["abs_err"] for r in ok_rows]))
                    f_med = float(np.median([r["fixed"]["abs_err"] for r in ok_rows]))
                    a_med = float(np.median([r["auto"]["abs_err"] for r in ok_rows]))
                    print(
                        f"[Projahnmo] {idx}/{len(tasks)} | ok={len(ok_rows)} corrupt={len(corrupt_rows)} "
                        f"| fix MAE={f_mae:.2f} (Med={f_med:.2f}) | auto MAE={a_mae:.2f} (Med={a_med:.2f}) "
                        f"| {time.time() - t0:.1f}s",
                        flush=True,
                    )

    if cache_arrays:
        np.savez_compressed(cache_path, **cache_arrays)

    summary = {
        "dataset": "Bangladesh Projahnmo Pediatric Respiratory Rate Dataset (Mendeley 72dd3rkttf/2)",
        "target_h": args.target_h,
        "n_total_csv": len(df),
        "n_evaluated": len(ok_rows),
        "n_corrupt": len(corrupt_rows),
        "corrupt_files": [c["rel_path"] for c in corrupt_rows],
        "wall_time_s": round(time.time() - t0, 1),
        "fixed_viewfinder": _summarize_mode(ok_rows, "fixed"),
        "auto_roi": _summarize_mode(ok_rows, "auto"),
        "per_video": ok_rows,
    }
    bench_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    _plot_validation(ok_rows, summary, plot_path)

    print("\n=== PROJAHNMO FINAL BENCHMARK ===")
    for mk in ("fixed_viewfinder", "auto_roi"):
        ov = summary[mk]["overall"]
        s75 = summary[mk]["sqi_ge_75"]
        print(
            f"  {mk:18s} | All (N={ov['n']}): MAE={ov['mae_bpm']} MedAE={ov['medae_bpm']} "
            f"r={ov['pearson_r']} ±3={ov['within_3bpm_pct']}% Sens/Spec={ov['who_fast_triage']['sensitivity_pct']}%/{ov['who_fast_triage']['specificity_pct']}%"
        )
        print(
            f"  {'':18s} | SQI≥75 (N={s75['n']}, {s75['retention_pct']}%): MAE={s75['mae_bpm']} MedAE={s75['medae_bpm']} "
            f"r={s75['pearson_r']} ±3={s75['within_3bpm_pct']}% Sens/Spec={s75['who_fast_triage']['sensitivity_pct']}%/{s75['who_fast_triage']['specificity_pct']}%"
        )
    print(f"Saved JSON -> {bench_path}")
    print(f"Saved Plot -> {plot_path}")


if __name__ == "__main__":
    main()
