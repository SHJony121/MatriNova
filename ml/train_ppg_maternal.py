"""Train & promote MatriNova Engine 2 v3.2-maternal (Women-Focused PPG + Glucose Aux).

Upgrades over v3.1.0-multiwindow for maternal / female screening:
- Stage 1A (PPG Ensemble): Trains on all clean multi-window VitalDB cases (7,494 windows across
  1,875 cases / 1,832 unique patients) with 2.5x female case weight (`(1/K) * 2.5` for women) so
  the vascular/HRV/PaPaGei-S encoders retain multi-hospital sample size while prioritizing female
  hemodynamics.
- Stage 1B (Multi-Task Continuous Glucose Head): Fits regularized Ridge heads on `log(preop_gluc)`
  across valid training windows (`40 < preop_gluc < 500`) from PPG biomarkers and 512-d PaPaGei-S
  embeddings, extracting a training-fold standardized `gluc_z` signal with zero leakage.
- Stage 2 (Female-Only Late Fusion): Fits `meta_fusion` and `shared_meta_fusion` strictly on clean
  female cases (`sex_m == 0`) using `[logit(p_ppg_ens), gluc_z, age, bmi, preop_htn]`.
- Calibrated 2-Cutoff Triage Operating Points (for maternal screening):
  - Rule-Out (`Green -> Yellow`): calibrated to >= 90% Recall (safety first / high NPV).
  - Rule-In (`Yellow -> Red`): calibrated to >= 80% Specificity (high precision urgent referral).

Evaluates leak-free 5-fold `StratifiedGroupKFold(groups=subjectid)` on VitalDB Women (N=877),
Women <55y (N=325), All Adults (N=1,875), and Zero-Shot External PPG-BP Women (N=115) & All (N=219).
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any

import joblib
import matplotlib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.ppg_signal import ALL_PPG_FEATURE_NAMES, MORPH_FEATURE_NAMES
from ml.train_ppg import (
    CLINICAL_FULL,
    TARGET_PREVALENCE,
    _logit,
    make_lgbm_pipe,
    make_logreg_pipe,
    make_papagei_pipe,
)

CLINICAL_WOMEN = ["age", "bmi", "preop_htn"]
FEMALE_WEIGHT = 2.5


def _resolve_data_dir(explicit: str | None) -> pathlib.Path:
    if explicit:
        return pathlib.Path(explicit)
    for cand in (ROOT / "data", ROOT.parent / "data"):
        if (cand / "vitaldb" / "vitaldb_features.csv").exists():
            return cand
    return ROOT / "data"


def _fit_weighted(pipe: Pipeline, X: np.ndarray, y: np.ndarray, sample_weight: np.ndarray) -> Pipeline:
    step_name = pipe.steps[-1][0]
    return pipe.fit(X, y, **{f"{step_name}__sample_weight": sample_weight})


def _make_gluc_tab_pipe(alpha: float = 50.0) -> Pipeline:
    return Pipeline(
        [
            ("imp", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("reg", Ridge(alpha=alpha)),
        ]
    )


def _make_gluc_emb_pipe(alpha: float = 500.0) -> Pipeline:
    return Pipeline(
        [
            ("scaler", StandardScaler()),
            ("reg", Ridge(alpha=alpha)),
        ]
    )


def _fit_gluc_aux_bundle(
    X_feat: np.ndarray,
    E_emb: np.ndarray,
    gluc_vals: np.ndarray,
    sample_weight: np.ndarray,
    alpha_tab: float = 50.0,
    alpha_emb: float = 500.0,
) -> tuple[Pipeline, Pipeline, float, float]:
    ok = np.isfinite(gluc_vals) & (gluc_vals > 40.0) & (gluc_vals < 500.0)
    y_gl = np.log(gluc_vals[ok])
    w_ok = sample_weight[ok]
    reg_tab = _fit_weighted(_make_gluc_tab_pipe(alpha_tab), X_feat[ok], y_gl, w_ok)
    reg_emb = _fit_weighted(_make_gluc_emb_pipe(alpha_emb), E_emb[ok], y_gl, w_ok)
    raw_tr = 0.6 * reg_tab.predict(X_feat) + 0.4 * reg_emb.predict(E_emb)
    mu = float(np.mean(raw_tr))
    sd = float(max(np.std(raw_tr), 1e-6))
    return reg_tab, reg_emb, mu, sd


def _predict_gluc_z(
    reg_tab: Pipeline, reg_emb: Pipeline, mu: float, sd: float, X_feat: np.ndarray, E_emb: np.ndarray
) -> np.ndarray:
    raw = 0.6 * reg_tab.predict(X_feat) + 0.4 * reg_emb.predict(E_emb)
    return (raw - mu) / sd


def _metrics_at_threshold(y_true: np.ndarray, probs: np.ndarray, thr: float) -> dict[str, Any]:
    pred = (probs >= thr).astype(int)
    tp = int(((pred == 1) & (y_true == 1)).sum())
    fn = int(((pred == 0) & (y_true == 1)).sum())
    tn = int(((pred == 0) & (y_true == 0)).sum())
    fp = int(((pred == 1) & (y_true == 0)).sum())
    rec = tp / max(1, tp + fn)
    spec = tn / max(1, tn + fp)
    prec = tp / max(1, tp + fp)
    npv = tn / max(1, tn + fn)
    f1 = 2 * tp / max(1, 2 * tp + fp + fn)
    acc = (tp + tn) / max(1, len(y_true))
    return {
        "threshold": round(float(thr), 4),
        "recall": round(rec, 4),
        "specificity": round(spec, 4),
        "precision": round(prec, 4),
        "npv": round(npv, 4),
        "f1": round(f1, 4),
        "accuracy": round(acc, 4),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
    }


def compute_full_cohort_metrics(y_true: np.ndarray, probs: np.ndarray) -> dict[str, Any]:
    auroc = float(roc_auc_score(y_true, probs))
    auprc = float(average_precision_score(y_true, probs))
    brier = float(brier_score_loss(y_true, probs))
    fpr, tpr, thr = roc_curve(y_true, probs)

    youden_i = int(np.argmax(tpr - fpr))
    youden_thr = float(thr[youden_i])

    rec90_candidates = np.where(tpr >= 0.90)[0]
    rec90_thr = float(thr[int(rec90_candidates[0])]) if len(rec90_candidates) else 0.0

    spec_arr = 1.0 - fpr
    spec80_candidates = np.where(spec_arr >= 0.80)[0]
    spec80_thr = float(thr[int(spec80_candidates[-1])]) if len(spec80_candidates) else 1.0

    return {
        "n": int(len(y_true)),
        "n_dm": int(y_true.sum()),
        "auroc": round(auroc, 4),
        "auprc": round(auprc, 4),
        "brier": round(brier, 4),
        "youden": _metrics_at_threshold(y_true, probs, youden_thr),
        "at_90_recall": _metrics_at_threshold(y_true, probs, rec90_thr),
        "at_80_spec": _metrics_at_threshold(y_true, probs, spec80_thr),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Train & promote MatriNova Engine 2 v3.2-maternal")
    parser.add_argument("--data-dir", type=str, default=None, help="Override dataset root directory")
    parser.add_argument("--promote", action="store_true", help="Save promoted bundle + ablation outputs")
    args = parser.parse_args()

    data_dir = _resolve_data_dir(args.data_dir)
    out_dir = ROOT / "outputs"
    model_dir = ROOT / "backend" / "models"
    out_dir.mkdir(parents=True, exist_ok=True)
    model_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load VitalDB case-level & multi-window datasets
    cdf = pd.read_csv(data_dir / "vitaldb" / "vitaldb_features.csv")
    cdf["sex_m"] = (cdf["sex"].astype(str).str.upper() == "M").astype(float)
    y_c = cdf["preop_dm"].to_numpy(dtype=np.int32)
    groups_c = cdf["subjectid"].to_numpy()
    gluc_c = pd.to_numeric(cdf["preop_gluc"], errors="coerce").to_numpy(dtype=np.float64)
    clean_c = ~((y_c == 0) & np.isfinite(gluc_c) & (gluc_c >= 140.0))

    mdf = pd.read_csv(data_dir / "vitaldb" / "vitaldb_multi_features.csv")
    E_multi = np.load(data_dir / "vitaldb" / "vitaldb_multi_papagei_s.npy")
    assert len(mdf) == len(E_multi)
    mdf["sex_m"] = (mdf["sex"].astype(str).str.upper() == "M").astype(float)

    case_win_counts = mdf.groupby("caseid").size().to_dict()
    mdf["w_base"] = mdf["caseid"].map(lambda c: 1.0 / case_win_counts[int(c)]).astype(np.float64)
    mdf["w_fem"] = mdf["w_base"] * np.where(mdf["sex_m"] == 0, FEMALE_WEIGHT, 1.0)

    case_to_midx = {int(cid): grp.index.to_numpy(dtype=int) for cid, grp in mdf.groupby("caseid", sort=False)}
    win0_idx = np.array([case_to_midx[int(c)][0] for c in cdf["caseid"]], dtype=int)

    X_ppg_m = mdf[ALL_PPG_FEATURE_NAMES].to_numpy(dtype=np.float64)
    X_morph_m = mdf[MORPH_FEATURE_NAMES].to_numpy(dtype=np.float64)
    y_m = mdf["preop_dm"].to_numpy(dtype=np.int32)
    gluc_m = pd.to_numeric(mdf["preop_gluc"], errors="coerce").to_numpy(dtype=np.float64)
    w_fem_m = mdf["w_fem"].to_numpy(dtype=np.float64)

    X_clin_w = cdf[CLINICAL_WOMEN].to_numpy(dtype=np.float64)
    X_clin_full = cdf[CLINICAL_FULL].to_numpy(dtype=np.float64)

    # External validation cohort (PPG-BP N=219, 115 Women)
    pdf = pd.read_csv(data_dir / "ppg_bp" / "ppg_bp_features.csv")
    E_p = np.load(data_dir / "ppg_bp" / "ppg_bp_papagei_s.npy")
    pdf["sex_m"] = (pdf["sex"].astype(str).str.lower().str.startswith("m")).astype(float)
    y_p = pdf["diabetes"].to_numpy(dtype=np.int32)
    X_morph_p = pdf[MORPH_FEATURE_NAMES].to_numpy(dtype=np.float64)
    X_clin_pw = pdf[CLINICAL_WOMEN].to_numpy(dtype=np.float64)

    fem_c = cdf["sex_m"].to_numpy() == 0
    fem55_c = fem_c & (cdf["age"].to_numpy() < 55)
    pfem = pdf["sex_m"].to_numpy() == 0

    w_ppg = {"lr": 0.40, "lgb": 0.35, "papagei": 0.25}
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)

    oof_ppg_win0 = np.zeros(len(cdf))
    oof_ppg_mavg = np.zeros(len(cdf))
    oof_gluc_win0 = np.zeros(len(cdf))
    oof_fus_win0 = np.zeros(len(cdf))
    oof_fus_mavg = np.zeros(len(cdf))
    oof_clin_w = np.zeros(len(cdf))

    oof_lr_win0 = np.zeros(len(cdf))
    oof_lgb_win0 = np.zeros(len(cdf))
    oof_pg_win0 = np.zeros(len(cdf))

    # Shared morph+PaPaGei OOF for PPG-BP zero-shot meta
    oof_sh_ppg = np.zeros(len(cdf))
    oof_sh_gluc = np.zeros(len(cdf))

    for fold, (tr_c_idx, va_c_idx) in enumerate(sgkf.split(X_clin_full, y_c, groups_c), start=1):
        tr_clean_c = tr_c_idx[clean_c[tr_c_idx]]
        tr_fem_clean_c = tr_clean_c[fem_c[tr_clean_c]]
        tr_win_idx = np.concatenate([case_to_midx[int(cdf.loc[i, "caseid"])] for i in tr_clean_c])
        va_win_idx = np.concatenate([case_to_midx[int(cdf.loc[i, "caseid"])] for i in va_c_idx])
        va_w0 = win0_idx[va_c_idx]

        # Clinical baseline on women
        m_cl_w = make_logreg_pipe(C=0.5).fit(X_clin_w[tr_fem_clean_c], y_c[tr_fem_clean_c])
        oof_clin_w[va_c_idx] = m_cl_w.predict_proba(X_clin_w[va_c_idx])[:, 1]

        # Stage 1A: Female-weighted PPG models
        m_lr = _fit_weighted(make_logreg_pipe(C=0.03), X_ppg_m[tr_win_idx], y_m[tr_win_idx], w_fem_m[tr_win_idx])
        m_lgb = _fit_weighted(make_lgbm_pipe(), X_ppg_m[tr_win_idx], y_m[tr_win_idx], w_fem_m[tr_win_idx])
        m_pg = _fit_weighted(make_papagei_pipe(C=0.004), E_multi[tr_win_idx], y_m[tr_win_idx], w_fem_m[tr_win_idx])

        # Morphology-only outer OOF for shared zero-shot meta
        sh_lr = _fit_weighted(make_logreg_pipe(C=0.03), X_morph_m[tr_win_idx], y_m[tr_win_idx], w_fem_m[tr_win_idx])
        sh_lgb = _fit_weighted(make_lgbm_pipe(), X_morph_m[tr_win_idx], y_m[tr_win_idx], w_fem_m[tr_win_idx])
        oof_sh_ppg[va_c_idx] = (
            w_ppg["lr"] * sh_lr.predict_proba(X_morph_m[va_w0])[:, 1]
            + w_ppg["lgb"] * sh_lgb.predict_proba(X_morph_m[va_w0])[:, 1]
            + w_ppg["papagei"] * m_pg.predict_proba(E_multi[va_w0])[:, 1]
        )

        # Stage 1B: Multi-task log(preop_gluc) Ridge heads
        rg_tab, rg_emb, g_mu, g_sd = _fit_gluc_aux_bundle(
            X_ppg_m[tr_win_idx], E_multi[tr_win_idx], gluc_m[tr_win_idx], w_fem_m[tr_win_idx]
        )
        rg_mtab, rg_memb, gm_mu, gm_sd = _fit_gluc_aux_bundle(
            X_morph_m[tr_win_idx], E_multi[tr_win_idx], gluc_m[tr_win_idx], w_fem_m[tr_win_idx]
        )
        oof_sh_gluc[va_c_idx] = _predict_gluc_z(rg_mtab, rg_memb, gm_mu, gm_sd, X_morph_m[va_w0], E_multi[va_w0])

        # Single-window (earliest clean window) Stage-1 predictions
        p_lr_w0 = m_lr.predict_proba(X_ppg_m[va_w0])[:, 1]
        p_lgb_w0 = m_lgb.predict_proba(X_ppg_m[va_w0])[:, 1]
        p_pg_w0 = m_pg.predict_proba(E_multi[va_w0])[:, 1]
        oof_lr_win0[va_c_idx] = p_lr_w0
        oof_lgb_win0[va_c_idx] = p_lgb_w0
        oof_pg_win0[va_c_idx] = p_pg_w0
        oof_ppg_win0[va_c_idx] = w_ppg["lr"] * p_lr_w0 + w_ppg["lgb"] * p_lgb_w0 + w_ppg["papagei"] * p_pg_w0
        oof_gluc_win0[va_c_idx] = _predict_gluc_z(rg_tab, rg_emb, g_mu, g_sd, X_ppg_m[va_w0], E_multi[va_w0])

        # Multi-window averaged Stage-1 predictions
        p_va_all = (
            w_ppg["lr"] * m_lr.predict_proba(X_ppg_m[va_win_idx])[:, 1]
            + w_ppg["lgb"] * m_lgb.predict_proba(X_ppg_m[va_win_idx])[:, 1]
            + w_ppg["papagei"] * m_pg.predict_proba(E_multi[va_win_idx])[:, 1]
        )
        g_va_all = _predict_gluc_z(rg_tab, rg_emb, g_mu, g_sd, X_ppg_m[va_win_idx], E_multi[va_win_idx])
        pos = 0
        va_mavg = np.zeros(len(va_c_idx))
        g_mavg = np.zeros(len(va_c_idx))
        for k_i, ci in enumerate(va_c_idx):
            nw = len(case_to_midx[int(cdf.loc[ci, "caseid"])])
            va_mavg[k_i] = float(np.mean(p_va_all[pos : pos + nw]))
            g_mavg[k_i] = float(np.mean(g_va_all[pos : pos + nw]))
            pos += nw
        oof_ppg_mavg[va_c_idx] = va_mavg

        # Stage 2: Leak-free 4-fold inner group CV strictly on clean female training cases
        inner_cv = StratifiedGroupKFold(n_splits=4, shuffle=True, random_state=100 + fold)
        in_ppg_w = np.zeros(len(tr_fem_clean_c))
        in_gluc_w = np.zeros(len(tr_fem_clean_c))
        tr_male_clean_c = tr_clean_c[~fem_c[tr_clean_c]]

        for itr, iva in inner_cv.split(X_clin_w[tr_fem_clean_c], y_c[tr_fem_clean_c], groups_c[tr_fem_clean_c]):
            g_tr_c = np.concatenate([tr_fem_clean_c[itr], tr_male_clean_c])
            g_va_c = tr_fem_clean_c[iva]
            g_tr_w = np.concatenate([case_to_midx[int(cdf.loc[i, "caseid"])] for i in g_tr_c])

            ilr = _fit_weighted(make_logreg_pipe(C=0.03), X_ppg_m[g_tr_w], y_m[g_tr_w], w_fem_m[g_tr_w])
            ilgb = _fit_weighted(make_lgbm_pipe(), X_ppg_m[g_tr_w], y_m[g_tr_w], w_fem_m[g_tr_w])
            ipg = _fit_weighted(make_papagei_pipe(C=0.004), E_multi[g_tr_w], y_m[g_tr_w], w_fem_m[g_tr_w])
            irg_tab, irg_emb, imu, isd = _fit_gluc_aux_bundle(
                X_ppg_m[g_tr_w], E_multi[g_tr_w], gluc_m[g_tr_w], w_fem_m[g_tr_w]
            )
            vw0 = win0_idx[g_va_c]
            in_ppg_w[iva] = (
                w_ppg["lr"] * ilr.predict_proba(X_ppg_m[vw0])[:, 1]
                + w_ppg["lgb"] * ilgb.predict_proba(X_ppg_m[vw0])[:, 1]
                + w_ppg["papagei"] * ipg.predict_proba(E_multi[vw0])[:, 1]
            )
            in_gluc_w[iva] = _predict_gluc_z(irg_tab, irg_emb, imu, isd, X_ppg_m[vw0], E_multi[vw0])

        X_meta_tr = np.column_stack([_logit(in_ppg_w), in_gluc_w, X_clin_w[tr_fem_clean_c]])
        meta_fem = make_logreg_pipe(C=0.5).fit(X_meta_tr, y_c[tr_fem_clean_c])

        oof_fus_win0[va_c_idx] = meta_fem.predict_proba(
            np.column_stack([_logit(oof_ppg_win0[va_c_idx]), oof_gluc_win0[va_c_idx], X_clin_w[va_c_idx]])
        )[:, 1]
        oof_fus_mavg[va_c_idx] = meta_fem.predict_proba(
            np.column_stack([_logit(oof_ppg_mavg[va_c_idx]), g_mavg, X_clin_w[va_c_idx]])
        )[:, 1]

    # Full-train fit on all clean multi-window data + Zero-Shot External Evaluation on PPG-BP
    all_clean_c = np.where(clean_c)[0]
    all_fem_clean_c = all_clean_c[fem_c[all_clean_c]]
    all_clean_w = np.concatenate([case_to_midx[int(cdf.loc[i, "caseid"])] for i in all_clean_c])

    full_lr = _fit_weighted(make_logreg_pipe(C=0.03), X_ppg_m[all_clean_w], y_m[all_clean_w], w_fem_m[all_clean_w])
    full_lgb = _fit_weighted(make_lgbm_pipe(), X_ppg_m[all_clean_w], y_m[all_clean_w], w_fem_m[all_clean_w])
    full_pg = _fit_weighted(make_papagei_pipe(C=0.004), E_multi[all_clean_w], y_m[all_clean_w], w_fem_m[all_clean_w])
    full_morph_lr = _fit_weighted(make_logreg_pipe(C=0.03), X_morph_m[all_clean_w], y_m[all_clean_w], w_fem_m[all_clean_w])
    full_morph_lgb = _fit_weighted(make_lgbm_pipe(), X_morph_m[all_clean_w], y_m[all_clean_w], w_fem_m[all_clean_w])

    full_rg_tab, full_rg_emb, full_g_mu, full_g_sd = _fit_gluc_aux_bundle(
        X_ppg_m[all_clean_w], E_multi[all_clean_w], gluc_m[all_clean_w], w_fem_m[all_clean_w]
    )
    full_rg_mtab, full_rg_memb, full_gm_mu, full_gm_sd = _fit_gluc_aux_bundle(
        X_morph_m[all_clean_w], E_multi[all_clean_w], gluc_m[all_clean_w], w_fem_m[all_clean_w]
    )

    # Fit female-focused Stage-2 meta on outer OOF female Stage-1 predictions
    meta_fusion = make_logreg_pipe(C=0.5).fit(
        np.column_stack([_logit(oof_ppg_win0[all_fem_clean_c]), oof_gluc_win0[all_fem_clean_c], X_clin_w[all_fem_clean_c]]),
        y_c[all_fem_clean_c],
    )
    shared_meta_fusion = make_logreg_pipe(C=0.5).fit(
        np.column_stack([_logit(oof_sh_ppg[all_fem_clean_c]), oof_sh_gluc[all_fem_clean_c], X_clin_w[all_fem_clean_c]]),
        y_c[all_fem_clean_c],
    )

    # External Zero-Shot on PPG-BP (strictly untouched!)
    p_ext_ppg = (
        w_ppg["lr"] * full_morph_lr.predict_proba(X_morph_p)[:, 1]
        + w_ppg["lgb"] * full_morph_lgb.predict_proba(X_morph_p)[:, 1]
        + w_ppg["papagei"] * full_pg.predict_proba(E_p)[:, 1]
    )
    g_ext_z = _predict_gluc_z(full_rg_mtab, full_rg_memb, full_gm_mu, full_gm_sd, X_morph_p, E_p)
    p_ext_fus = shared_meta_fusion.predict_proba(
        np.column_stack([_logit(p_ext_ppg), g_ext_z, X_clin_pw])
    )[:, 1]

    # Collect comprehensive cohort metrics
    m_women = compute_full_cohort_metrics(y_c[fem_c], oof_fus_win0[fem_c])
    m_women_4win = compute_full_cohort_metrics(y_c[fem_c], oof_fus_mavg[fem_c])
    m_women_lt55 = compute_full_cohort_metrics(y_c[fem55_c], oof_fus_win0[fem55_c])
    m_women_lt55_4win = compute_full_cohort_metrics(y_c[fem55_c], oof_fus_mavg[fem55_c])
    m_women_clin = compute_full_cohort_metrics(y_c[fem_c], oof_clin_w[fem_c])
    m_women_lt55_clin = compute_full_cohort_metrics(y_c[fem55_c], oof_clin_w[fem55_c])
    m_all = compute_full_cohort_metrics(y_c, oof_fus_win0)
    m_ext_women = compute_full_cohort_metrics(y_p[pfem], p_ext_fus[pfem])
    m_ext_all = compute_full_cohort_metrics(y_p, p_ext_fus)

    print("\n=== MATRINOVA ENGINE 2 v3.2-maternal (WOMEN-FOCUSED) ===")
    print(f"Women (N={m_women['n']}, DM={m_women['n_dm']}): AUROC={m_women['auroc']} (Clin-only={m_women_clin['auroc']}, 4-win={m_women_4win['auroc']}) | AUPRC={m_women['auprc']}")
    print(f"  @90% Recall Rule-Out : Rec={m_women['at_90_recall']['recall']*100:.1f}% | Spec={m_women['at_90_recall']['specificity']*100:.1f}% | Prec={m_women['at_90_recall']['precision']*100:.1f}% | NPV={m_women['at_90_recall']['npv']*100:.1f}%")
    print(f"  @80% Spec   Rule-In  : Rec={m_women['at_80_spec']['recall']*100:.1f}% | Spec={m_women['at_80_spec']['specificity']*100:.1f}% | Prec={m_women['at_80_spec']['precision']*100:.1f}%")
    print(f"\nWomen <55y Maternal Target (N={m_women_lt55['n']}, DM={m_women_lt55['n_dm']}): AUROC={m_women_lt55['auroc']} (Clin-only={m_women_lt55_clin['auroc']}, 4-win={m_women_lt55_4win['auroc']}) | AUPRC={m_women_lt55['auprc']}")
    print(f"  @90% Recall Rule-Out : Rec={m_women_lt55['at_90_recall']['recall']*100:.1f}% | Spec={m_women_lt55['at_90_recall']['specificity']*100:.1f}% | Prec={m_women_lt55['at_90_recall']['precision']*100:.1f}% | NPV={m_women_lt55['at_90_recall']['npv']*100:.1f}%")
    print(f"  @80% Spec   Rule-In  : Rec={m_women_lt55['at_80_spec']['recall']*100:.1f}% | Spec={m_women_lt55['at_80_spec']['specificity']*100:.1f}% | Prec={m_women_lt55['at_80_spec']['precision']*100:.1f}%")
    print(f"\nZero-Shot External PPG-BP Women (N={m_ext_women['n']}, DM={m_ext_women['n_dm']}): AUROC={m_ext_women['auroc']} | AUPRC={m_ext_women['auprc']} | @90%Rec Spec={m_ext_women['at_90_recall']['specificity']*100:.1f}% (NPV={m_ext_women['at_90_recall']['npv']*100:.1f}%)")
    print(f"Zero-Shot External PPG-BP All   (N={m_ext_all['n']}, DM={m_ext_all['n_dm']}): AUROC={m_ext_all['auroc']} | AUPRC={m_ext_all['auprc']}")

    meta_coefs = dict(zip(["ppg_logit", "gluc_aux_z", "age", "bmi", "preop_htn"], np.round(meta_fusion.named_steps["clf"].coef_[0], 4).tolist()))
    print("Female Meta-Fusion Standardized Coefs:", meta_coefs)

    if args.promote:
        bundle = {
            "version": "3.2.0-maternal",
            "female_focused_meta": True,
            "ppg_lr": full_lr,
            "ppg_lgb": full_lgb,
            "papagei_lr": full_pg,
            "morph_lr": full_morph_lr,
            "morph_lgb": full_morph_lgb,
            "gluc_ppg_ridge": full_rg_tab,
            "gluc_papagei_ridge": full_rg_emb,
            "gluc_mu": full_g_mu,
            "gluc_sd": full_g_sd,
            "gluc_morph_ridge": full_rg_mtab,
            "gluc_morph_papagei_ridge": full_rg_memb,
            "gluc_morph_mu": full_gm_mu,
            "gluc_morph_sd": full_gm_sd,
            "meta_fusion": meta_fusion,
            "shared_meta_fusion": shared_meta_fusion,
            "ppg_weights": w_ppg,
            "target_prevalence": TARGET_PREVALENCE,
            "maternal_thresholds": {
                "rule_out_90rec_women": m_women["at_90_recall"]["threshold"],
                "rule_in_80spec_women": m_women["at_80_spec"]["threshold"],
                "rule_out_90rec_women_lt55": m_women_lt55["at_90_recall"]["threshold"],
                "rule_in_80spec_women_lt55": m_women_lt55["at_80_spec"]["threshold"],
            },
        }
        bundle_path = model_dir / "ppg_diabetes_model.joblib"
        joblib.dump(bundle, bundle_path, compress=3)
        bundle_mb = round(bundle_path.stat().st_size / (1024 * 1024), 3)

        # Preserve prior v3.1 ablation keys while upgrading women & maternal metrics cleanly
        prev_path = out_dir / "ppg_ablation_results.json"
        ablation = json.loads(prev_path.read_text()) if prev_path.exists() else {}
        ablation["version"] = "3.2.0-maternal"
        ablation["vitaldb_train_windows"] = int(len(mdf))
        ablation["model_bundle_mb"] = bundle_mb
        ablation["female_meta_fusion_coefs"] = meta_coefs
        ablation["maternal_v32_women"] = {
            "women_all": m_women,
            "women_all_4win": m_women_4win,
            "women_clinical_only": m_women_clin,
            "women_lt55": m_women_lt55,
            "women_lt55_4win": m_women_lt55_4win,
            "women_lt55_clinical_only": m_women_lt55_clin,
            "all_adults": m_all,
            "ppgbp_women_zeroshot": m_ext_women,
            "ppgbp_all_zeroshot": m_ext_all,
        }
        # Update vitaldb_subgroups and ppgbp external summary
        ablation.setdefault("vitaldb_subgroups", {})
        ablation["vitaldb_subgroups"]["female"] = {
            "n": m_women["n"],
            "n_dm": m_women["n_dm"],
            "ppg_only_ensemble_auroc": round(float(roc_auc_score(y_c[fem_c], oof_ppg_win0[fem_c])), 4),
            "clinical_full_auroc": m_women_clin["auroc"],
            "fusion_full_auroc": m_women["auroc"],
            "recall_at_rule_out": m_women["at_90_recall"]["recall"],
            "spec_at_90_recall": m_women["at_90_recall"]["specificity"],
            "npv_at_90_recall": m_women["at_90_recall"]["npv"],
        }
        ablation["vitaldb_subgroups"]["female_lt_55"] = {
            "n": m_women_lt55["n"],
            "n_dm": m_women_lt55["n_dm"],
            "ppg_only_ensemble_auroc": round(float(roc_auc_score(y_c[fem55_c], oof_ppg_win0[fem55_c])), 4),
            "clinical_full_auroc": m_women_lt55_clin["auroc"],
            "fusion_full_auroc": m_women_lt55["auroc"],
            "recall_at_rule_out": m_women_lt55["at_90_recall"]["recall"],
            "spec_at_90_recall": m_women_lt55["at_90_recall"]["specificity"],
            "npv_at_90_recall": m_women_lt55["at_90_recall"]["npv"],
        }
        (out_dir / "ppg_ablation_results.json").write_text(json.dumps(ablation, indent=2))

        # Plot Women-Focused ROC & Two-Tier Triage Operating Points
        fig, axes = plt.subplots(1, 2, figsize=(12.2, 5.2), dpi=140)
        ax0 = axes[0]
        for label, mask, probs, col in [
            (f"Women <55y Maternal (N={m_women_lt55['n']}, AUROC={m_women_lt55['auroc']:.3f})", fem55_c, oof_fus_win0, "#DC2626"),
            (f"All Women (N={m_women['n']}, AUROC={m_women['auroc']:.3f})", fem_c, oof_fus_win0, "#0F766E"),
            (f"All Women PPG-Only (AUROC={roc_auc_score(y_c[fem_c], oof_ppg_win0[fem_c]):.3f})", fem_c, oof_ppg_win0, "#2563EB"),
            (f"Women Clinical-Only (AUROC={m_women_clin['auroc']:.3f})", fem_c, oof_clin_w, "#6B7280"),
        ]:
            fpr, tpr, _ = roc_curve(y_c[mask], probs[mask])
            ax0.plot(fpr, tpr, lw=2.0, color=col, label=label)
        # Mark 90% Recall Rule-Out and 80% Spec Rule-In on Women <55y
        ax0.plot(1.0 - m_women_lt55["at_90_recall"]["specificity"], m_women_lt55["at_90_recall"]["recall"], "o", color="#D97706", ms=8,
                 label=f"Rule-Out >=90% Rec ({m_women_lt55['at_90_recall']['recall']*100:.1f}% Rec, {m_women_lt55['at_90_recall']['specificity']*100:.1f}% Spec)")
        ax0.plot(1.0 - m_women_lt55["at_80_spec"]["specificity"], m_women_lt55["at_80_spec"]["recall"], "s", color="#7C3AED", ms=8,
                 label=f"Rule-In >=80% Spec ({m_women_lt55['at_80_spec']['recall']*100:.1f}% Rec, {m_women_lt55['at_80_spec']['specificity']*100:.1f}% Spec)")
        ax0.plot([0, 1], [0, 1], "--", color="#9CA3AF", lw=1.0)
        ax0.set_title("VitalDB Female 5-Fold Group-CV (v3.2-maternal)", fontsize=10.5, fontweight="bold")
        ax0.set_xlabel("False Positive Rate (1 - Specificity)")
        ax0.set_ylabel("True Positive Rate (Recall)")
        ax0.legend(loc="lower right", fontsize=7.5)
        ax0.grid(alpha=0.25)

        ax1 = axes[1]
        fpr_ew, tpr_ew, _ = roc_curve(y_p[pfem], p_ext_fus[pfem])
        fpr_ep, tpr_ep, _ = roc_curve(y_p[pfem], p_ext_ppg[pfem])
        ax1.plot(fpr_ew, tpr_ew, lw=2.2, color="#0F766E", label=f"PPG-BP Women Fusion (N={m_ext_women['n']}, AUROC={m_ext_women['auroc']:.3f}, AUPRC={m_ext_women['auprc']:.3f})")
        ax1.plot(fpr_ep, tpr_ep, lw=1.8, color="#2563EB", label=f"PPG-BP Women PPG-Only (AUROC={roc_auc_score(y_p[pfem], p_ext_ppg[pfem]):.3f})")
        ax1.plot(1.0 - m_ext_women["at_90_recall"]["specificity"], m_ext_women["at_90_recall"]["recall"], "o", color="#D97706", ms=8,
                 label=f"@90% Rec ({m_ext_women['at_90_recall']['recall']*100:.1f}% Rec, {m_ext_women['at_90_recall']['specificity']*100:.1f}% Spec, NPV={m_ext_women['at_90_recall']['npv']*100:.1f}%)")
        ax1.plot([0, 1], [0, 1], "--", color="#9CA3AF", lw=1.0)
        ax1.set_title("Zero-Shot External Validation: PPG-BP Women", fontsize=10.5, fontweight="bold")
        ax1.set_xlabel("False Positive Rate (1 - Specificity)")
        ax1.set_ylabel("True Positive Rate (Recall)")
        ax1.legend(loc="lower right", fontsize=8)
        ax1.grid(alpha=0.25)

        fig.suptitle("MatriNova Engine 2 v3.2-maternal: Female-Weighted PPG + Multi-Task Glucose + Female Stage-2", fontsize=11.5, fontweight="bold")
        fig.tight_layout()
        fig.savefig(out_dir / "ppg_roc_ablation.png")
        plt.close(fig)
        print(f"\nPromoted bundle saved to {bundle_path} ({bundle_mb:.3f} MB)")


if __name__ == "__main__":
    main()
