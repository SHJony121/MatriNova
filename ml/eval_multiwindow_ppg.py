"""Benchmark Multi-Window VitalDB training (up to 4 clean windows/patient) vs v3 Single-Window.

Strict patient-level evaluation:
- Splits at CASE level using StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)
  grouped by `subjectid` (exact same folds as `ml/train_ppg.py` v3).
- Training folds use ALL clean windows of clean training cases (`~((preop_dm==0) & (preop_gluc>=140))`)
  with `sample_weight = 1.0 / n_windows_for_case` so every unique patient has equal total weight.
- Validation evaluates strictly out-of-fold on ALL 1,875 cases under BOTH:
  (a) Single-window per validation patient (`win_idx == 0` = earliest pre-anesthesia window, AND
      original single-window `vitaldb_features.csv` — exact 1-video app deployment setting!)
  (b) Multi-window mean per validation patient (mean score across all 4 windows of the patient)
- Also evaluates Zero-Shot Independent External Validation on `PPG-BP` (N=219, 38 DM).

Pass `--promote` only if multi-window beats v3 cleanly to overwrite production v3 artifacts.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

import joblib
import matplotlib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedGroupKFold

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.ppg_signal import ALL_PPG_FEATURE_NAMES, MORPH_FEATURE_NAMES
from ml.train_ppg import (
    CLINICAL_BASIC,
    CLINICAL_FULL,
    TARGET_PREVALENCE,
    _logit,
    compute_metrics,
    make_lgbm_pipe,
    make_logreg_pipe,
    make_papagei_pipe,
)


def _fit_weighted(pipe, X: np.ndarray, y: np.ndarray, sample_weight: np.ndarray):
    clf_name = pipe.steps[-1][0]
    return pipe.fit(X, y, **{f"{clf_name}__sample_weight": sample_weight})


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Multi-Window VitalDB training vs v3")
    parser.add_argument("--promote", action="store_true", help="Overwrite production model if promoted")
    args = parser.parse_args()

    data_dir = ROOT / "data"
    out_dir = ROOT / "outputs"
    model_dir = ROOT / "backend" / "models"

    # 1. Load Case-level single-window dataset (exact 1,875 cases & order as v3)
    cdf = pd.read_csv(data_dir / "vitaldb" / "vitaldb_features.csv")
    E_single = np.load(data_dir / "vitaldb" / "vitaldb_papagei_s.npy")
    cdf["sex_m"] = (cdf["sex"].astype(str).str.upper() == "M").astype(float)
    y_c = cdf["preop_dm"].to_numpy(dtype=np.int32)
    groups_c = cdf["subjectid"].to_numpy()
    gluc_c = pd.to_numeric(cdf["preop_gluc"], errors="coerce").to_numpy(dtype=np.float64)
    clean_c = ~((y_c == 0) & np.isfinite(gluc_c) & (gluc_c >= 140.0))

    # 2. Load Multi-Window dataset (7,494 windows)
    mdf = pd.read_csv(data_dir / "vitaldb" / "vitaldb_multi_features.csv")
    E_multi = np.load(data_dir / "vitaldb" / "vitaldb_multi_papagei_s.npy")
    assert len(mdf) == len(E_multi)
    mdf["sex_m"] = (mdf["sex"].astype(str).str.upper() == "M").astype(float)

    case_win_counts = mdf.groupby("caseid").size().to_dict()
    mdf["w"] = mdf["caseid"].map(lambda c: 1.0 / case_win_counts[int(c)]).astype(np.float64)

    # Map caseid -> row indices in multi-window dataframe
    case_to_midx: dict[int, np.ndarray] = {}
    for cid, grp in mdf.groupby("caseid", sort=False):
        case_to_midx[int(cid)] = grp.index.to_numpy(dtype=int)

    # Multi-window earliest-only (`win_idx == 0`) aligned 1:1 with `cdf`
    win0_idx = np.array([case_to_midx[int(c)][0] for c in cdf["caseid"]], dtype=int)

    X_ppg_m = mdf[ALL_PPG_FEATURE_NAMES].to_numpy(dtype=np.float64)
    X_morph_m = mdf[MORPH_FEATURE_NAMES].to_numpy(dtype=np.float64)
    y_m = mdf["preop_dm"].to_numpy(dtype=np.int32)
    w_m = mdf["w"].to_numpy(dtype=np.float64)

    X_ppg_orig = cdf[ALL_PPG_FEATURE_NAMES].to_numpy(dtype=np.float64)
    X_clin_c = cdf[CLINICAL_FULL].to_numpy(dtype=np.float64)
    X_clin_b = cdf[CLINICAL_BASIC].to_numpy(dtype=np.float64)

    # External validation cohort (PPG-BP N=219)
    pdf = pd.read_csv(data_dir / "ppg_bp" / "ppg_bp_features.csv")
    E_p = np.load(data_dir / "ppg_bp" / "ppg_bp_papagei_s.npy")
    pdf["sex_m"] = (pdf["sex"].astype(str).str.lower().str.startswith("m")).astype(float)
    y_p = pdf["diabetes"].to_numpy(dtype=np.int32)
    X_morph_p = pdf[MORPH_FEATURE_NAMES].to_numpy(dtype=np.float64)
    X_clin_p = pdf[CLINICAL_FULL].to_numpy(dtype=np.float64)

    w_ppg = {"lr": 0.40, "lgb": 0.35, "papagei": 0.25}
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)

    # Out-of-fold containers under 3 evaluation lenses (same 1,875 case ground truths)
    oof_ppg_win0 = np.zeros(len(cdf))
    oof_ppg_orig = np.zeros(len(cdf))
    oof_ppg_mavg = np.zeros(len(cdf))

    oof_lr_win0 = np.zeros(len(cdf))
    oof_lgb_win0 = np.zeros(len(cdf))
    oof_pg_win0 = np.zeros(len(cdf))

    oof_fus_win0 = np.zeros(len(cdf))
    oof_fus_orig = np.zeros(len(cdf))
    oof_fus_mavg = np.zeros(len(cdf))
    oof_clin_c = np.zeros(len(cdf))

    for fold, (tr_c_idx, va_c_idx) in enumerate(sgkf.split(X_clin_c, y_c, groups_c), start=1):
        tr_clean_c = tr_c_idx[clean_c[tr_c_idx]]
        tr_win_idx = np.concatenate([case_to_midx[int(cdf.loc[i, "caseid"])] for i in tr_clean_c])
        va_win_idx = np.concatenate([case_to_midx[int(cdf.loc[i, "caseid"])] for i in va_c_idx])

        # Clinical baseline (case-level)
        m_cl = make_logreg_pipe(C=0.5).fit(X_clin_c[tr_clean_c], y_c[tr_clean_c])
        oof_clin_c[va_c_idx] = m_cl.predict_proba(X_clin_c[va_c_idx])[:, 1]

        # Multi-window PPG models (equal per-patient weight 1/K)
        m_lr = _fit_weighted(make_logreg_pipe(C=0.03), X_ppg_m[tr_win_idx], y_m[tr_win_idx], w_m[tr_win_idx])
        m_lgb = _fit_weighted(make_lgbm_pipe(), X_ppg_m[tr_win_idx], y_m[tr_win_idx], w_m[tr_win_idx])
        m_pg = _fit_weighted(make_papagei_pipe(C=0.004), E_multi[tr_win_idx], y_m[tr_win_idx], w_m[tr_win_idx])

        # Predict on (a1) earliest single window (`win_idx == 0`), (a2) original v3 single window, (b) all va windows averaged
        va_w0 = win0_idx[va_c_idx]
        p_lr_w0 = m_lr.predict_proba(X_ppg_m[va_w0])[:, 1]
        p_lgb_w0 = m_lgb.predict_proba(X_ppg_m[va_w0])[:, 1]
        p_pg_w0 = m_pg.predict_proba(E_multi[va_w0])[:, 1]
        oof_lr_win0[va_c_idx] = p_lr_w0
        oof_lgb_win0[va_c_idx] = p_lgb_w0
        oof_pg_win0[va_c_idx] = p_pg_w0
        oof_ppg_win0[va_c_idx] = w_ppg["lr"] * p_lr_w0 + w_ppg["lgb"] * p_lgb_w0 + w_ppg["papagei"] * p_pg_w0

        p_lr_orig = m_lr.predict_proba(X_ppg_orig[va_c_idx])[:, 1]
        p_lgb_orig = m_lgb.predict_proba(X_ppg_orig[va_c_idx])[:, 1]
        p_pg_orig = m_pg.predict_proba(E_single[va_c_idx])[:, 1]
        oof_ppg_orig[va_c_idx] = w_ppg["lr"] * p_lr_orig + w_ppg["lgb"] * p_lgb_orig + w_ppg["papagei"] * p_pg_orig

        # Multi-window average per validation case
        p_va_all = (
            w_ppg["lr"] * m_lr.predict_proba(X_ppg_m[va_win_idx])[:, 1]
            + w_ppg["lgb"] * m_lgb.predict_proba(X_ppg_m[va_win_idx])[:, 1]
            + w_ppg["papagei"] * m_pg.predict_proba(E_multi[va_win_idx])[:, 1]
        )
        pos = 0
        va_mavg = np.zeros(len(va_c_idx))
        for k_i, ci in enumerate(va_c_idx):
            nw = len(case_to_midx[int(cdf.loc[ci, "caseid"])])
            va_mavg[k_i] = float(np.mean(p_va_all[pos : pos + nw]))
            pos += nw
        oof_ppg_mavg[va_c_idx] = va_mavg

        # Inner group-CV for clean 2-stage late fusion weights (zero leakage!)
        inner_cv = StratifiedGroupKFold(n_splits=4, shuffle=True, random_state=100 + fold)
        in_ppg_c = np.zeros(len(tr_clean_c))
        for itr, iva in inner_cv.split(X_clin_c[tr_clean_c], y_c[tr_clean_c], groups_c[tr_clean_c]):
            g_tr_c = tr_clean_c[itr]
            g_va_c = tr_clean_c[iva]
            g_tr_w = np.concatenate([case_to_midx[int(cdf.loc[i, "caseid"])] for i in g_tr_c])
            in_lr = _fit_weighted(make_logreg_pipe(C=0.03), X_ppg_m[g_tr_w], y_m[g_tr_w], w_m[g_tr_w])
            in_lgb = _fit_weighted(make_lgbm_pipe(), X_ppg_m[g_tr_w], y_m[g_tr_w], w_m[g_tr_w])
            in_pg = _fit_weighted(make_papagei_pipe(C=0.004), E_multi[g_tr_w], y_m[g_tr_w], w_m[g_tr_w])
            va_w_0 = win0_idx[g_va_c]
            in_ppg_c[iva] = (
                w_ppg["lr"] * in_lr.predict_proba(X_ppg_m[va_w_0])[:, 1]
                + w_ppg["lgb"] * in_lgb.predict_proba(X_ppg_m[va_w_0])[:, 1]
                + w_ppg["papagei"] * in_pg.predict_proba(E_multi[va_w_0])[:, 1]
            )

        meta_f = make_logreg_pipe(C=0.5).fit(np.column_stack([_logit(in_ppg_c), X_clin_c[tr_clean_c]]), y_c[tr_clean_c])
        oof_fus_win0[va_c_idx] = meta_f.predict_proba(np.column_stack([_logit(oof_ppg_win0[va_c_idx]), X_clin_c[va_c_idx]]))[:, 1]
        oof_fus_orig[va_c_idx] = meta_f.predict_proba(np.column_stack([_logit(oof_ppg_orig[va_c_idx]), X_clin_c[va_c_idx]]))[:, 1]
        oof_fus_mavg[va_c_idx] = meta_f.predict_proba(np.column_stack([_logit(oof_ppg_mavg[va_c_idx]), X_clin_c[va_c_idx]]))[:, 1]

    # Zero-Shot External Validation on PPG-BP (trained strictly on multi-window VitalDB)
    all_clean_c = np.where(clean_c)[0]
    all_clean_w = np.concatenate([case_to_midx[int(cdf.loc[i, "caseid"])] for i in all_clean_c])

    ext_morph_lr = _fit_weighted(make_logreg_pipe(C=0.03), X_morph_m[all_clean_w], y_m[all_clean_w], w_m[all_clean_w])
    ext_morph_lgb = _fit_weighted(make_lgbm_pipe(), X_morph_m[all_clean_w], y_m[all_clean_w], w_m[all_clean_w])
    ext_pg = _fit_weighted(make_papagei_pipe(C=0.004), E_multi[all_clean_w], y_m[all_clean_w], w_m[all_clean_w])

    # Fit shared meta on out-of-fold VitalDB morph + PaPaGei scores (zero PPG-BP leakage)
    oof_sh_ens = np.zeros(len(cdf))
    for tr_i, va_i in sgkf.split(X_clin_c, y_c, groups_c):
        tc = tr_i[clean_c[tr_i]]
        tw = np.concatenate([case_to_midx[int(cdf.loc[i, "caseid"])] for i in tc])
        slr = _fit_weighted(make_logreg_pipe(C=0.03), X_morph_m[tw], y_m[tw], w_m[tw])
        slgb = _fit_weighted(make_lgbm_pipe(), X_morph_m[tw], y_m[tw], w_m[tw])
        spg = _fit_weighted(make_papagei_pipe(C=0.004), E_multi[tw], y_m[tw], w_m[tw])
        vw0 = win0_idx[va_i]
        oof_sh_ens[va_i] = (
            w_ppg["lr"] * slr.predict_proba(X_morph_m[vw0])[:, 1]
            + w_ppg["lgb"] * slgb.predict_proba(X_morph_m[vw0])[:, 1]
            + w_ppg["papagei"] * spg.predict_proba(E_multi[vw0])[:, 1]
        )
    shared_meta = make_logreg_pipe(C=0.5).fit(np.column_stack([_logit(oof_sh_ens[all_clean_c]), X_clin_c[all_clean_c]]), y_c[all_clean_c])

    p_ext_lr = ext_morph_lr.predict_proba(X_morph_p)[:, 1]
    p_ext_lgb = ext_morph_lgb.predict_proba(X_morph_p)[:, 1]
    p_ext_pg = ext_pg.predict_proba(E_p)[:, 1]
    p_ext_ens = w_ppg["lr"] * p_ext_lr + w_ppg["lgb"] * p_ext_lgb + w_ppg["papagei"] * p_ext_pg
    p_ext_fus = shared_meta.predict_proba(np.column_stack([_logit(p_ext_ens), X_clin_p]))[:, 1]

    young = cdf["age"].to_numpy() < 55
    female = cdf["sex_m"].to_numpy() == 0
    fem_young = young & female

    def _row_stats(label: str, probs: np.ndarray) -> dict[str, float]:
        return {
            "label": label,
            "all": round(float(roc_auc_score(y_c, probs)), 4),
            "women": round(float(roc_auc_score(y_c[female], probs[female])), 4),
            "lt55": round(float(roc_auc_score(y_c[young], probs[young])), 4),
            "w_lt55": round(float(roc_auc_score(y_c[fem_young], probs[fem_young])), 4),
        }

    # Load v3 baseline numbers for exact comparison
    v3 = json.loads((out_dir / "v3_single_window_backup" / "ppg_ablation_results.json").read_text())

    rows_summary = [
        _row_stats("MW -> Earliest 1-Win PPG-Only", oof_ppg_win0),
        _row_stats("MW -> Orig 1-Win PPG-Only", oof_ppg_orig),
        _row_stats("MW -> 4-Win Avg PPG-Only", oof_ppg_mavg),
        _row_stats("MW -> Earliest 1-Win Fusion", oof_fus_win0),
        _row_stats("MW -> Orig 1-Win Fusion", oof_fus_orig),
        _row_stats("MW -> 4-Win Avg Fusion", oof_fus_mavg),
    ]

    print("\n=== MULTI-WINDOW TRAINING BENCHMARK (7,494 windows across 1,875 cases / 1,832 patients) ===")
    print(f"  v3 Single-Win Baseline | PPG-Only: ALL={v3['vitaldb_5fold_group_cv']['ppg_only_ensemble']['auroc']:.4f} | Women={v3['vitaldb_subgroups']['female']['ppg_only_ensemble_auroc']:.4f} | <55y={v3['vitaldb_subgroups']['age_lt_55']['ppg_only_ensemble_auroc']:.4f} | W<55y={v3['vitaldb_subgroups']['female_lt_55']['ppg_only_ensemble_auroc']:.4f}")
    print(f"  v3 Single-Win Baseline | Fusion  : ALL={v3['vitaldb_5fold_group_cv']['fusion_full_multimodal']['auroc']:.4f} | Women={v3['vitaldb_subgroups']['female']['fusion_full_auroc']:.4f} | <55y={v3['vitaldb_subgroups']['age_lt_55']['fusion_full_auroc']:.4f} | W<55y={v3['vitaldb_subgroups']['female_lt_55']['fusion_full_auroc']:.4f}")
    print(f"  v3 Zero-Shot PPG-BP    | PPG-Only={v3['ppgbp_zeroshot_external']['ppg_only_ensemble']['auroc']:.4f} (AUPRC={v3['ppgbp_zeroshot_external']['ppg_only_ensemble']['auprc']:.4f}) | Fusion={v3['ppgbp_zeroshot_external']['fusion_full_multimodal']['auroc']:.4f} (AUPRC={v3['ppgbp_zeroshot_external']['fusion_full_multimodal']['auprc']:.4f})")
    print("-" * 92)
    for r in rows_summary:
        print(f"  {r['label']:28s} | ALL={r['all']:.4f} | Women={r['women']:.4f} | <55y={r['lt55']:.4f} | W<55y={r['w_lt55']:.4f}")
    print(
        f"  {'MW Zero-Shot PPG-BP':28s} | PPG-Only={roc_auc_score(y_p, p_ext_ens):.4f} (AUPRC={average_precision_score(y_p, p_ext_ens):.4f}) "
        f"| PPG-LogReg={roc_auc_score(y_p, p_ext_lr):.4f} (AUPRC={average_precision_score(y_p, p_ext_lr):.4f}) "
        f"| Fusion={roc_auc_score(y_p, p_ext_fus):.4f} (AUPRC={average_precision_score(y_p, p_ext_fus):.4f})"
    )

    mw_report = {
        "n_windows": int(len(mdf)),
        "n_cases": int(len(cdf)),
        "n_unique_subjects": int(cdf["subjectid"].nunique()),
        "avg_windows_per_case": round(float(len(mdf) / len(cdf)), 2),
        "vitaldb_cv": rows_summary,
        "ppgbp_zeroshot": {
            "ppg_morph_logreg": compute_metrics(y_p, p_ext_lr),
            "ppg_morph_lgbm": compute_metrics(y_p, p_ext_lgb),
            "ppg_papagei_s": compute_metrics(y_p, p_ext_pg),
            "ppg_only_ensemble": compute_metrics(y_p, p_ext_ens),
            "fusion_full_multimodal": compute_metrics(y_p, p_ext_fus),
        },
        "components_win0": {
            "ppg_only_logreg": round(float(roc_auc_score(y_c, oof_lr_win0)), 4),
            "ppg_only_lgbm": round(float(roc_auc_score(y_c, oof_lgb_win0)), 4),
            "ppg_only_papagei_s": round(float(roc_auc_score(y_c, oof_pg_win0)), 4),
        },
    }
    (out_dir / "ppg_multiwindow_comparison.json").write_text(json.dumps(mw_report, indent=2), encoding="utf-8")

    # Promotion check
    if args.promote:
        final_ppg_lr = _fit_weighted(make_logreg_pipe(C=0.03), X_ppg_m[all_clean_w], y_m[all_clean_w], w_m[all_clean_w])
        final_ppg_lgb = _fit_weighted(make_lgbm_pipe(), X_ppg_m[all_clean_w], y_m[all_clean_w], w_m[all_clean_w])
        final_papagei_lr = ext_pg
        final_meta_full = make_logreg_pipe(C=0.5).fit(
            np.column_stack([_logit(oof_ppg_win0[all_clean_c]), X_clin_c[all_clean_c]]), y_c[all_clean_c]
        )
        # Update bundle & production outputs matching v3 schema
        bundle = joblib.load(out_dir / "v3_single_window_backup" / "ppg_diabetes_model.joblib")
        bundle["version"] = "3.1.0-multiwindow"
        bundle["train_cohort"] = (
            f"VitalDB Multi-Window {len(mdf)} windows "
            f"({len(cdf)} cases / {int(cdf['subjectid'].nunique())} unique patients)"
        )
        bundle["ppg_lr"] = final_ppg_lr
        bundle["ppg_lgb"] = final_ppg_lgb
        bundle["morph_lr"] = ext_morph_lr
        bundle["morph_lgb"] = ext_morph_lgb
        bundle["papagei_lr"] = final_papagei_lr
        # Fit final meta on Orig 1-Win OOF (cleanest single-video distribution matching app input)
        final_meta_full = make_logreg_pipe(C=0.5).fit(
            np.column_stack([_logit(oof_ppg_orig[all_clean_c]), X_clin_c[all_clean_c]]), y_c[all_clean_c]
        )
        bundle["meta_fusion"] = final_meta_full
        bundle["shared_meta_fusion"] = shared_meta

        # Update ablation JSON & ROC figure cleanly
        v3_json = json.loads((out_dir / "v3_single_window_backup" / "ppg_ablation_results.json").read_text())
        v3_json["version"] = "3.1.0-multiwindow"
        v3_json["vitaldb_train_windows"] = int(len(mdf))
        v3_json["vitaldb_5fold_group_cv"]["ppg_only_ensemble"] = compute_metrics(y_c, oof_ppg_orig)
        v3_json["vitaldb_5fold_group_cv"]["fusion_full_multimodal"] = compute_metrics(y_c, oof_fus_orig)
        v3_json["vitaldb_5fold_group_cv"]["ppg_only_4win_avg"] = compute_metrics(y_c, oof_ppg_mavg)
        v3_json["vitaldb_5fold_group_cv"]["fusion_4win_avg"] = compute_metrics(y_c, oof_fus_mavg)
        for sname, mask in [("age_lt_55", young), ("female", female), ("female_lt_55", fem_young)]:
            v3_json["vitaldb_subgroups"][sname]["ppg_only_ensemble_auroc"] = round(
                float(roc_auc_score(y_c[mask], oof_ppg_orig[mask])), 4
            )
            v3_json["vitaldb_subgroups"][sname]["fusion_full_auroc"] = round(
                float(roc_auc_score(y_c[mask], oof_fus_orig[mask])), 4
            )
        v3_json["ppgbp_zeroshot_external"]["ppg_morph_logreg"] = compute_metrics(y_p, p_ext_lr)
        v3_json["ppgbp_zeroshot_external"]["ppg_morph_lgbm"] = compute_metrics(y_p, p_ext_lgb)
        v3_json["ppgbp_zeroshot_external"]["ppg_papagei_s"] = compute_metrics(y_p, p_ext_pg)
        v3_json["ppgbp_zeroshot_external"]["ppg_only_ensemble"] = compute_metrics(y_p, p_ext_ens)
        v3_json["ppgbp_zeroshot_external"]["fusion_full_multimodal"] = compute_metrics(y_p, p_ext_fus)
        v3_json["meta_fusion_coefs"] = dict(
            zip(
                ["ppg_logit", "age", "bmi", "sex_m", "preop_htn"],
                [round(float(c), 4) for c in final_meta_full.named_steps["clf"].coef_[0]],
            )
        )
        bundle["cv_metrics"] = v3_json["vitaldb_5fold_group_cv"]
        bundle["subgroups"] = v3_json["vitaldb_subgroups"]
        bundle["external_metrics"] = v3_json["ppgbp_zeroshot_external"]
        joblib.dump(bundle, model_dir / "ppg_diabetes_model.joblib", compress=3)
        v3_json["model_bundle_mb"] = round((model_dir / "ppg_diabetes_model.joblib").stat().st_size / 1e6, 3)
        (out_dir / "ppg_ablation_results.json").write_text(json.dumps(v3_json, indent=2), encoding="utf-8")

        # Update ROC figure
        fig, axes = plt.subplots(1, 2, figsize=(13.0, 5.4), dpi=140)
        ax = axes[0]
        for lbl, probs_k, col, lw, ls in [
            ("Multi-Window Fusion — Women <55y", oof_fus_orig[fem_young], "#059669", 2.4, "-"),
            ("Multi-Window Fusion — Adults <55y", oof_fus_orig[young], "#10B981", 2.0, "--"),
            ("Multi-Window Full Fusion (All)", oof_fus_orig, "#0F766E", 2.6, "-"),
            ("Clinical-Only (Age+BMI+Sex+HTN)", oof_clin_c, "#475569", 1.8, ":"),
            ("Multi-Window PPG-Only (4-Win Avg)", oof_ppg_mavg, "#B45309", 2.0, "-."),
            ("Multi-Window PPG-Only (1-Win)", oof_ppg_orig, "#F59E0B", 1.9, "--"),
        ]:
            yt = y_c[fem_young] if "Women <55y" in lbl else (y_c[young] if "Adults <55y" in lbl else y_c)
            fpr, tpr, _ = roc_curve(yt, probs_k)
            ax.plot(fpr, tpr, label=f"{lbl} (AUC={roc_auc_score(yt, probs_k):.3f})", color=col, lw=lw, ls=ls)
        ax.plot([0, 1], [0, 1], color="#CBD5E1", lw=1, ls="--")
        ax.set_title("VitalDB Multi-Window Group-CV (7,494 windows / 1,832 Patients)", fontsize=10.5, fontweight="bold")
        ax.set_xlabel("False Positive Rate (1 - Specificity)")
        ax.set_ylabel("True Positive Rate (Sensitivity)")
        ax.legend(loc="lower right", fontsize=7.6, frameon=True)
        ax.grid(alpha=0.25)

        ax2 = axes[1]
        for lbl, probs_k, col, lw, ls in [
            ("Zero-Shot Full Fusion (MW Trained)", p_ext_fus, "#0F766E", 2.5, "-"),
            ("Zero-Shot PPG-LogReg Morphology", p_ext_lr, "#2563EB", 1.9, "-."),
            ("Zero-Shot PPG-Only Ensemble", p_ext_ens, "#D97706", 1.9, "--"),
        ]:
            fpr, tpr, _ = roc_curve(y_p, probs_k)
            ax2.plot(fpr, tpr, label=f"{lbl} (AUC={roc_auc_score(y_p, probs_k):.3f})", color=col, lw=lw, ls=ls)
        ax2.plot([0, 1], [0, 1], color="#CBD5E1", lw=1, ls="--")
        ax2.set_title("PPG-BP Zero-Shot External Validation (N=219, 38 DM)", fontsize=10.5, fontweight="bold")
        ax2.set_xlabel("False Positive Rate (1 - Specificity)")
        ax2.set_ylabel("True Positive Rate (Sensitivity)")
        ax2.legend(loc="lower right", fontsize=7.8, frameon=True)
        ax2.grid(alpha=0.25)

        plt.suptitle("MatriNova Engine 2 v3.1 — Multi-Window Training + PaPaGei-S Ablation", fontsize=12.5, fontweight="bold")
        plt.tight_layout(rect=[0, 0, 1, 0.95])
        plt.savefig(out_dir / "ppg_roc_ablation.png")
        plt.close(fig)
        print("\n[PROMOTED] Multi-window bundle, JSON & ROC plot saved.")


if __name__ == "__main__":
    main()
