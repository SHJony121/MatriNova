"""CLI runner & benchmark evaluator for MatriNova Engine 3 (breathing_engine.py).

Single video usage:
  python ml/breathing_eval.py --video path/to/clip.mp4 --age-months 4 --plot outputs/diag.png

Dataset benchmark usage (e.g., Projahnmo BD / AIR-400 / WHO IMCI):
  python ml/breathing_eval.py --dataset-dir data/breathing --labels-csv data/breathing/labels.csv
  (CSV columns: filename, reference_rr_bpm, age_months[, indrawing])
"""

from __future__ import annotations

import argparse
import csv
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.breathing_engine import analyze_breathing, who_fast_breathing_cutoff


def evaluate_dataset(dataset_dir: pathlib.Path, labels_csv: pathlib.Path, out_json: pathlib.Path | None) -> None:
    rows_out: list[dict] = []
    with labels_csv.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            vid_path = dataset_dir / row["filename"]
            if not vid_path.exists():
                print(f"[SKIP] Missing video: {vid_path}")
                continue
            age_mo = float(row.get("age_months", 4.0))
            ref_rr = float(row["reference_rr_bpm"])
            res = analyze_breathing(str(vid_path), baby_age_months=age_mo)
            est_rr = float(res["details"]["rr_exact_bpm"])
            sqi = int(res["metrics"]["sqi"])
            cutoff = who_fast_breathing_cutoff(age_mo)
            rows_out.append(
                {
                    "filename": row["filename"],
                    "age_months": age_mo,
                    "ref_rr": ref_rr,
                    "est_rr": est_rr,
                    "abs_err": abs(est_rr - ref_rr),
                    "within_2bpm": abs(est_rr - ref_rr) <= 2.0,
                    "sqi": sqi,
                    "phase_deg": res["metrics"]["phase"],
                    "indrawing": res["metrics"]["indrawing"],
                    "ref_fast": ref_rr >= cutoff,
                    "est_fast": est_rr >= cutoff,
                }
            )

    if not rows_out:
        print("No valid videos evaluated.")
        return

    abs_errs = np.array([r["abs_err"] for r in rows_out])
    within_2 = float(np.mean([r["within_2bpm"] for r in rows_out])) * 100.0
    high_sqi = [r for r in rows_out if r["sqi"] >= 60]
    tp = sum(1 for r in rows_out if r["ref_fast"] and r["est_fast"])
    fn = sum(1 for r in rows_out if r["ref_fast"] and not r["est_fast"])
    tn = sum(1 for r in rows_out if not r["ref_fast"] and not r["est_fast"])
    fp = sum(1 for r in rows_out if not r["ref_fast"] and r["est_fast"])
    sens = (tp / (tp + fn) * 100.0) if (tp + fn) else None
    spec = (tn / (tn + fp) * 100.0) if (tn + fp) else None

    summary = {
        "n_videos": len(rows_out),
        "mae_all_bpm": round(float(np.mean(abs_errs)), 2),
        "within_2bpm_pct": round(within_2, 1),
        "n_high_sqi_ge_60": len(high_sqi),
        "mae_high_sqi_bpm": round(float(np.mean([r["abs_err"] for r in high_sqi])), 2) if high_sqi else None,
        "fast_breathing_sensitivity_pct": round(sens, 1) if sens is not None else None,
        "fast_breathing_specificity_pct": round(spec, 1) if spec is not None else None,
        "per_video": rows_out,
    }
    print(json.dumps({k: v for k, v in summary.items() if k != "per_video"}, indent=2))
    if out_json:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"Saved detailed results to {out_json}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate MatriNova Engine 3 (Baby Breathing).")
    parser.add_argument("--video", type=pathlib.Path, help="Path to a single video clip")
    parser.add_argument("--age-months", type=float, default=4.0, help="Baby age in months")
    parser.add_argument("--auto-roi", action="store_true", help="Auto-locate respiratory torso ROI")
    parser.add_argument("--plot", type=pathlib.Path, help="Optional diagnostic PNG output path")
    parser.add_argument("--dataset-dir", type=pathlib.Path, help="Directory of labeled benchmark videos")
    parser.add_argument("--labels-csv", type=pathlib.Path, help="CSV with filename,reference_rr_bpm,age_months")
    parser.add_argument("--projahnmo-dta", type=pathlib.Path, help="Stata .dta file from Projahnmo Mendeley dataset")
    parser.add_argument("--out-json", type=pathlib.Path, help="Optional JSON benchmark report output")
    args = parser.parse_args()

    if args.video:
        res = analyze_breathing(
            str(args.video),
            baby_age_months=args.age_months,
            auto_roi=args.auto_roi,
            save_plot_path=str(args.plot) if args.plot else None,
        )
        print(json.dumps({k: v for k, v in res.items() if k != "waveforms"}, indent=2, ensure_ascii=False))
    elif args.dataset_dir and args.projahnmo_dta:
        import pandas as pd

        df = pd.read_stata(args.projahnmo_dta)
        print("Loaded Projahnmo .dta columns:", list(df.columns))
        tmp_csv = args.dataset_dir / "_projahnmo_labels.csv"
        vid_col = next((c for c in df.columns if "video" in c.lower() or "file" in c.lower()), df.columns[0])
        rr_col = next((c for c in df.columns if "rr" in c.lower() or "resp" in c.lower()), df.columns[1])
        age_col = next((c for c in df.columns if "age" in c.lower()), None)
        out_df = pd.DataFrame(
            {
                "filename": df[vid_col].astype(str),
                "reference_rr_bpm": pd.to_numeric(df[rr_col], errors="coerce"),
                "age_months": pd.to_numeric(df[age_col], errors="coerce").fillna(4.0) if age_col else 4.0,
            }
        ).dropna(subset=["reference_rr_bpm"])
        out_df.to_csv(tmp_csv, index=False)
        evaluate_dataset(args.dataset_dir, tmp_csv, args.out_json)
    elif args.dataset_dir and args.labels_csv:
        evaluate_dataset(args.dataset_dir, args.labels_csv, args.out_json)
    else:
        parser.error("Provide --video, (--dataset-dir + --labels-csv), or (--dataset-dir + --projahnmo-dta).")


if __name__ == "__main__":
    main()
