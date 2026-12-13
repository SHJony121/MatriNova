"""Train, ablate, and externally validate MatriNova Engine 2 v3 (PaPaGei-S + APG + Clinical).

Strict leak-free StratifiedGroupKFold (grouped by `subjectid` across 1,875 VitalDB cases /
1,832 unique patients) with Clean-Control training (excluding undiagnosed preop_gluc >= 140
controls from training folds only; evaluating honestly on ALL 1,875 validation cases).

Models benchmarked:
  1. Clinical-Only (Age + BMI)
  2. Clinical-Only (Age + BMI + Sex + High BP History)
  3. PPG-Only Handcrafted Elgendi APG/VPG + Parabolic HRV (LogReg)
  4. PPG-Only LightGBM
  5. PPG-Only Scratch Compact 1D-CNN (PyTorch)
  6. PPG-Only PaPaGei-S Foundation Model (ICLR 2025, 57k hrs pretraining, 512-d)
  7. PPG-Only Ensemble (PaPaGei-S + APG LogReg + LightGBM)
  8. Full 2-Stage Avram Late Fusion (Nested-OOF PPG Ensemble + Age + BMI + Sex + High BP)

Zero-Shot Independent External Validation on PPG-BP (N=219, 38 DM, Guilin Hospital)
with zero PPG-BP data used in training or hyperparameter selection.
"""

from __future__ import annotations

import json
import math
import pathlib
import sys
from typing import Any

import joblib
import lightgbm as lgb
import matplotlib
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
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

CLINICAL_BASIC = ["age", "bmi"]
CLINICAL_FULL = ["age", "bmi", "sex_m", "preop_htn"]
TARGET_PREVALENCE = 0.125  # South Asian / Bangladesh maternal screening base prevalence


def set_seed(seed: int = 42) -> None:
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def _logit(p: np.ndarray) -> np.ndarray:
    pc = np.clip(p, 1e-4, 1.0 - 1e-4)
    return np.log(pc / (1.0 - pc))


def build_beat_channels(X_beat: np.ndarray) -> np.ndarray:
    n, L = X_beat.shape
    out = np.zeros((n, 3, L), dtype=np.float32)
    for i in range(n):
        b = X_beat[i].astype(np.float64)
        d1 = np.gradient(b)
        d2 = np.gradient(d1)
        out[i, 0] = (b - b.mean()) / (b.std() + 1e-6)
        out[i, 1] = (d1 - d1.mean()) / (d1.std() + 1e-6)
        out[i, 2] = (d2 - d2.mean()) / (d2.std() + 1e-6)
    return out


class CompactPPG1DCNN(nn.Module):
    """Lightweight scratch 1D-CNN baseline for comparison against PaPaGei-S foundation model."""

    def __init__(self, use_wave_branch: bool = True) -> None:
        super().__init__()
        self.use_wave_branch = use_wave_branch
        self.beat_net = nn.Sequential(
            nn.Conv1d(3, 16, kernel_size=5, padding=2),
            nn.BatchNorm1d(16),
            nn.GELU(),
            nn.MaxPool1d(2),
            nn.Conv1d(16, 32, kernel_size=5, padding=2),
            nn.BatchNorm1d(32),
            nn.GELU(),
            nn.MaxPool1d(2),
            nn.Conv1d(32, 32, kernel_size=3, padding=1),
            nn.BatchNorm1d(32),
            nn.GELU(),
            nn.AdaptiveAvgPool1d(1),
        )
        feat_dim = 32
        if use_wave_branch:
            self.wave_net = nn.Sequential(
                nn.Conv1d(1, 12, kernel_size=15, stride=3, padding=7),
                nn.BatchNorm1d(12),
                nn.GELU(),
                nn.MaxPool1d(2),
                nn.Conv1d(12, 24, kernel_size=9, stride=2, padding=4),
                nn.BatchNorm1d(24),
                nn.GELU(),
                nn.MaxPool1d(2),
                nn.Conv1d(24, 24, kernel_size=5, padding=2),
                nn.BatchNorm1d(24),
                nn.GELU(),
                nn.AdaptiveAvgPool1d(1),
            )
            feat_dim += 24
        self.head = nn.Sequential(
            nn.Dropout(0.40),
            nn.Linear(feat_dim, 16),
            nn.GELU(),
            nn.Dropout(0.25),
            nn.Linear(16, 1),
        )

    def forward(self, x_beat: torch.Tensor, x_wave: torch.Tensor | None = None) -> torch.Tensor:
        hb = self.beat_net(x_beat).squeeze(-1)
        if self.use_wave_branch and x_wave is not None:
            hw = self.wave_net(x_wave).squeeze(-1)
            h = torch.cat([hb, hw], dim=1)
        else:
            h = hb
        return self.head(h).squeeze(-1)


def train_eval_scratch_cnn(
    X_beat_tr: np.ndarray,
    X_wave_tr: np.ndarray | None,
    y_tr: np.ndarray,
    X_beat_va: np.ndarray,
    X_wave_va: np.ndarray | None,
    use_wave_branch: bool = True,
    epochs: int = 24,
    seed: int = 42,
) -> tuple[np.ndarray, CompactPPG1DCNN]:
    set_seed(seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = CompactPPG1DCNN(use_wave_branch=use_wave_branch).to(device)

    xb_tr = torch.tensor(X_beat_tr, dtype=torch.float32)
    y_t = torch.tensor(y_tr, dtype=torch.float32)
    xw_tr = torch.tensor(X_wave_tr[:, None, :], dtype=torch.float32) if (use_wave_branch and X_wave_tr is not None) else None
    xb_va = torch.tensor(X_beat_va, dtype=torch.float32).to(device)
    xw_va = torch.tensor(X_wave_va[:, None, :], dtype=torch.float32).to(device) if (use_wave_branch and X_wave_va is not None) else None

    opt = torch.optim.AdamW(model.parameters(), lr=2.0e-3, weight_decay=3e-2)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    pos_w = torch.tensor([(len(y_tr) - y_tr.sum()) / max(y_tr.sum(), 1.0)], dtype=torch.float32).to(device)
    crit = nn.BCEWithLogitsLoss(pos_weight=pos_w)

    n = len(y_tr)
    model.train()
    for _ in range(epochs):
        perm = torch.randperm(n)
        for i in range(0, n, 48):
            idx = perm[i : i + 48]
            b_in = xb_tr[idx].to(device) + 0.04 * torch.randn_like(xb_tr[idx].to(device))
            w_in = (xw_tr[idx].to(device) + 0.05 * torch.randn_like(xw_tr[idx].to(device))) if xw_tr is not None else None
            opt.zero_grad()
            loss = crit(model(b_in, w_in), y_t[idx].to(device))
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            opt.step()
        sched.step()

    model.eval()
    with torch.no_grad():
        probs = torch.sigmoid(model(xb_va, xw_va)).cpu().numpy()
    return probs.astype(np.float64), model.cpu()


def make_logreg_pipe(C: float = 0.03) -> Pipeline:
    return Pipeline(
        [
            ("imp", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(C=C, max_iter=2000, class_weight="balanced", random_state=42)),
        ]
    )


def make_papagei_pipe(C: float = 0.004) -> Pipeline:
    return Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(C=C, max_iter=2000, class_weight="balanced", random_state=42)),
        ]
    )


def make_lgbm_pipe() -> Pipeline:
    return Pipeline(
        [
            ("imp", SimpleImputer(strategy="median")),
            (
                "clf",
                lgb.LGBMClassifier(
                    n_estimators=120,
                    learning_rate=0.025,
                    max_depth=3,
                    num_leaves=6,
                    min_child_samples=25,
                    subsample=0.75,
                    subsample_freq=1,
                    colsample_bytree=0.70,
                    reg_alpha=2.0,
                    reg_lambda=5.0,
                    class_weight="balanced",
                    random_state=42,
                    verbose=-1,
                ),
            ),
        ]
    )


def compute_metrics(y_true: np.ndarray, probs: np.ndarray) -> dict[str, float]:
    auroc = float(roc_auc_score(y_true, probs))
    auprc = float(average_precision_score(y_true, probs))
    brier = float(brier_score_loss(y_true, probs))
    fpr, tpr, thr = roc_curve(y_true, probs)
    best_i = int(np.argmax(tpr - fpr))
    return {
        "auroc": round(auroc, 4),
        "auprc": round(auprc, 4),
        "brier": round(brier, 4),
        "sens_at_youden": round(float(tpr[best_i]), 4),
        "spec_at_youden": round(float(1.0 - fpr[best_i]), 4),
        "opt_threshold": round(float(thr[best_i]), 4),
    }


def main() -> None:
    set_seed(42)
    data_dir = ROOT / "data"
    out_dir = ROOT / "outputs"
    model_dir = ROOT / "backend" / "models"
    out_dir.mkdir(parents=True, exist_ok=True)
    model_dir.mkdir(parents=True, exist_ok=True)

    # Load VitalDB (1,875 cases / 1,832 unique subjectids) + PaPaGei-S 512-d embeddings
    vdf = pd.read_csv(data_dir / "vitaldb" / "vitaldb_features.csv")
    vnpz = np.load(data_dir / "vitaldb" / "vitaldb_waveforms.npz")
    E_v = np.load(data_dir / "vitaldb" / "vitaldb_papagei_s.npy")
    vdf["sex_m"] = (vdf["sex"].astype(str).str.upper() == "M").astype(float)
    y_v = vdf["preop_dm"].to_numpy(dtype=np.int32)
    groups_v = vdf["subjectid"].to_numpy()
    gluc_v = pd.to_numeric(vdf["preop_gluc"], errors="coerce").to_numpy(dtype=np.float64)
    # Exclude undiagnosed hyperglycemic controls (preop_gluc >= 140) strictly from training folds only!
    clean_train_mask = ~((y_v == 0) & np.isfinite(gluc_v) & (gluc_v >= 140.0))

    X_beat_v = build_beat_channels(vnpz["X_beat"])
    X_wave_v = vnpz["X_wave"].astype(np.float32)

    # Load PPG-BP External Validation (N=219, 38 DM) + PaPaGei-S 512-d embeddings
    pdf = pd.read_csv(data_dir / "ppg_bp" / "ppg_bp_features.csv")
    pnpz = np.load(data_dir / "ppg_bp" / "ppg_bp_templates.npz")
    E_p = np.load(data_dir / "ppg_bp" / "ppg_bp_papagei_s.npy")
    pdf["sex_m"] = (pdf["sex"].astype(str).str.lower().str.startswith("m")).astype(float)
    y_p = pdf["diabetes"].to_numpy(dtype=np.int32)
    X_beat_p = build_beat_channels(pnpz["X_beat"])

    print(
        f"Loaded VitalDB: N={len(vdf)} ({int(vdf['subjectid'].nunique())} unique patients; "
        f"DM={int(y_v.sum())}, non-DM={int((y_v == 0).sum())}) | "
        f"PPG-BP External: N={len(pdf)} (DM={int(y_p.sum())}, non-DM={int((y_p == 0).sum())})",
        flush=True,
    )

    X_clin_basic_v = vdf[CLINICAL_BASIC].to_numpy(dtype=np.float64)
    X_clin_full_v = vdf[CLINICAL_FULL].to_numpy(dtype=np.float64)
    X_ppg_v = vdf[ALL_PPG_FEATURE_NAMES].to_numpy(dtype=np.float64)
    X_morph_v = vdf[MORPH_FEATURE_NAMES].to_numpy(dtype=np.float64)

    X_clin_basic_p = pdf[CLINICAL_BASIC].to_numpy(dtype=np.float64)
    X_clin_full_p = pdf[CLINICAL_FULL].to_numpy(dtype=np.float64)
    X_morph_p = pdf[MORPH_FEATURE_NAMES].to_numpy(dtype=np.float64)

    # Strict Patient-Grouped Stratified 5-Fold CV on VitalDB (zero repeat-subject leakage)
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)
    oof: dict[str, np.ndarray] = {
        "clinical_age_bmi": np.zeros(len(vdf)),
        "clinical_full": np.zeros(len(vdf)),
        "ppg_only_logreg": np.zeros(len(vdf)),
        "ppg_only_lgbm": np.zeros(len(vdf)),
        "ppg_only_scratch_cnn": np.zeros(len(vdf)),
        "ppg_only_papagei_s": np.zeros(len(vdf)),
        "ppg_only_ensemble": np.zeros(len(vdf)),
        "fusion_age_bmi": np.zeros(len(vdf)),
        "fusion_full_multimodal": np.zeros(len(vdf)),
    }

    w_ppg = {"lr": 0.40, "lgb": 0.35, "papagei": 0.25}

    for fold, (tr_idx, va_idx) in enumerate(sgkf.split(X_ppg_v, y_v, groups_v), start=1):
        tr_clean = tr_idx[clean_train_mask[tr_idx]]

        # 1-2. Clinical baselines
        m_cb = make_logreg_pipe(C=0.5).fit(X_clin_basic_v[tr_clean], y_v[tr_clean])
        oof["clinical_age_bmi"][va_idx] = m_cb.predict_proba(X_clin_basic_v[va_idx])[:, 1]

        m_cf = make_logreg_pipe(C=0.5).fit(X_clin_full_v[tr_clean], y_v[tr_clean])
        oof["clinical_full"][va_idx] = m_cf.predict_proba(X_clin_full_v[va_idx])[:, 1]

        # 3-6. PPG-Only models (APG LogReg, LightGBM, Scratch 1D-CNN, PaPaGei-S Foundation Model)
        m_lr = make_logreg_pipe(C=0.03).fit(X_ppg_v[tr_clean], y_v[tr_clean])
        oof["ppg_only_logreg"][va_idx] = m_lr.predict_proba(X_ppg_v[va_idx])[:, 1]

        m_lgb = make_lgbm_pipe().fit(X_ppg_v[tr_clean], y_v[tr_clean])
        oof["ppg_only_lgbm"][va_idx] = m_lgb.predict_proba(X_ppg_v[va_idx])[:, 1]

        p_cnn, _ = train_eval_scratch_cnn(
            X_beat_v[tr_clean], X_wave_v[tr_clean], y_v[tr_clean],
            X_beat_v[va_idx], X_wave_v[va_idx], use_wave_branch=True, epochs=24, seed=42 + fold,
        )
        oof["ppg_only_scratch_cnn"][va_idx] = p_cnn

        m_pg = make_papagei_pipe(C=0.004).fit(E_v[tr_clean], y_v[tr_clean])
        oof["ppg_only_papagei_s"][va_idx] = m_pg.predict_proba(E_v[va_idx])[:, 1]

        va_ppg_ens = (
            w_ppg["lr"] * oof["ppg_only_logreg"][va_idx]
            + w_ppg["lgb"] * oof["ppg_only_lgbm"][va_idx]
            + w_ppg["papagei"] * oof["ppg_only_papagei_s"][va_idx]
        )
        oof["ppg_only_ensemble"][va_idx] = va_ppg_ens

        # 7-8. Nested Group-OOF 2-Stage Avram Late Fusion (zero inner leakage!)
        inner_cv = StratifiedGroupKFold(n_splits=4, shuffle=True, random_state=100 + fold)
        in_lr = np.zeros(len(tr_clean))
        in_lgb = np.zeros(len(tr_clean))
        in_pg = np.zeros(len(tr_clean))
        for itr, iva in inner_cv.split(X_ppg_v[tr_clean], y_v[tr_clean], groups_v[tr_clean]):
            g_tr = tr_clean[itr]
            g_va = tr_clean[iva]
            in_lr[iva] = make_logreg_pipe(C=0.03).fit(X_ppg_v[g_tr], y_v[g_tr]).predict_proba(X_ppg_v[g_va])[:, 1]
            in_lgb[iva] = make_lgbm_pipe().fit(X_ppg_v[g_tr], y_v[g_tr]).predict_proba(X_ppg_v[g_va])[:, 1]
            in_pg[iva] = make_papagei_pipe(C=0.004).fit(E_v[g_tr], y_v[g_tr]).predict_proba(E_v[g_va])[:, 1]
        in_ens = w_ppg["lr"] * in_lr + w_ppg["lgb"] * in_lgb + w_ppg["papagei"] * in_pg

        meta_b = make_logreg_pipe(C=0.5).fit(np.column_stack([_logit(in_ens), X_clin_basic_v[tr_clean]]), y_v[tr_clean])
        oof["fusion_age_bmi"][va_idx] = meta_b.predict_proba(np.column_stack([_logit(va_ppg_ens), X_clin_basic_v[va_idx]]))[:, 1]

        meta_f = make_logreg_pipe(C=0.5).fit(np.column_stack([_logit(in_ens), X_clin_full_v[tr_clean]]), y_v[tr_clean])
        oof["fusion_full_multimodal"][va_idx] = meta_f.predict_proba(np.column_stack([_logit(va_ppg_ens), X_clin_full_v[va_idx]]))[:, 1]

    cv_results = {k: compute_metrics(y_v, p) for k, p in oof.items()}

    # Subgroup analysis (critical for maternal screening: <55y, Female, Female <55y)
    young = vdf["age"].to_numpy() < 55
    female = vdf["sex_m"].to_numpy() == 0
    fem_young = young & female
    subgroups = {}
    for sname, mask in [("age_lt_55", young), ("female", female), ("female_lt_55", fem_young)]:
        if len(np.unique(y_v[mask])) == 2:
            subgroups[sname] = {
                "n": int(mask.sum()),
                "n_dm": int(y_v[mask].sum()),
                "ppg_only_ensemble_auroc": round(float(roc_auc_score(y_v[mask], oof["ppg_only_ensemble"][mask])), 4),
                "clinical_full_auroc": round(float(roc_auc_score(y_v[mask], oof["clinical_full"][mask])), 4),
                "fusion_full_auroc": round(float(roc_auc_score(y_v[mask], oof["fusion_full_multimodal"][mask])), 4),
            }

    # --- ZERO-SHOT EXTERNAL VALIDATION ON PPG-BP (trained strictly on VitalDB) ---
    all_clean = np.where(clean_train_mask)[0]
    ext_cb = make_logreg_pipe(C=0.5).fit(X_clin_basic_v[all_clean], y_v[all_clean])
    ext_cf = make_logreg_pipe(C=0.5).fit(X_clin_full_v[all_clean], y_v[all_clean])
    ext_morph_lr = make_logreg_pipe(C=0.03).fit(X_morph_v[all_clean], y_v[all_clean])
    ext_morph_lgb = make_lgbm_pipe().fit(X_morph_v[all_clean], y_v[all_clean])
    ext_pg = make_papagei_pipe(C=0.004).fit(E_v[all_clean], y_v[all_clean])
    p_ext_cnn, beat_cnn_model = train_eval_scratch_cnn(
        X_beat_v[all_clean], None, y_v[all_clean], X_beat_p, None, use_wave_branch=False, epochs=24, seed=42
    )

    # Fit shared late-fusion meta strictly on VitalDB group-OOF morphology + PaPaGei-S scores
    oof_sh_lr = np.zeros(len(vdf))
    oof_sh_lgb = np.zeros(len(vdf))
    for tr_i, va_i in sgkf.split(X_morph_v, y_v, groups_v):
        tc = tr_i[clean_train_mask[tr_i]]
        oof_sh_lr[va_i] = make_logreg_pipe(C=0.03).fit(X_morph_v[tc], y_v[tc]).predict_proba(X_morph_v[va_i])[:, 1]
        oof_sh_lgb[va_i] = make_lgbm_pipe().fit(X_morph_v[tc], y_v[tc]).predict_proba(X_morph_v[va_i])[:, 1]
    oof_sh_ens = w_ppg["lr"] * oof_sh_lr + w_ppg["lgb"] * oof_sh_lgb + w_ppg["papagei"] * oof["ppg_only_papagei_s"]
    shared_meta_full = make_logreg_pipe(C=0.5).fit(
        np.column_stack([_logit(oof_sh_ens[all_clean]), X_clin_full_v[all_clean]]), y_v[all_clean]
    )

    p_ext_mlr = ext_morph_lr.predict_proba(X_morph_p)[:, 1]
    p_ext_mlgb = ext_morph_lgb.predict_proba(X_morph_p)[:, 1]
    p_ext_pg = ext_pg.predict_proba(E_p)[:, 1]
    p_ext_ens = w_ppg["lr"] * p_ext_mlr + w_ppg["lgb"] * p_ext_mlgb + w_ppg["papagei"] * p_ext_pg

    ext_probs = {
        "clinical_age_bmi": ext_cb.predict_proba(X_clin_basic_p)[:, 1],
        "clinical_full": ext_cf.predict_proba(X_clin_full_p)[:, 1],
        "ppg_morph_logreg": p_ext_mlr,
        "ppg_morph_lgbm": p_ext_mlgb,
        "ppg_scratch_cnn": p_ext_cnn,
        "ppg_papagei_s": p_ext_pg,
        "ppg_only_ensemble": p_ext_ens,
        "fusion_full_multimodal": shared_meta_full.predict_proba(np.column_stack([_logit(p_ext_ens), X_clin_full_p]))[:, 1],
    }
    ext_results = {k: compute_metrics(y_p, p) for k, p in ext_probs.items()}

    # --- FINAL PRODUCTION MODELS FIT ON ALL CLEAN VITALDB PATIENTS ---
    final_ppg_lr = make_logreg_pipe(C=0.03).fit(X_ppg_v[all_clean], y_v[all_clean])
    final_ppg_lgb = make_lgbm_pipe().fit(X_ppg_v[all_clean], y_v[all_clean])
    final_papagei_lr = ext_pg
    final_meta_full = make_logreg_pipe(C=0.5).fit(
        np.column_stack([_logit(oof["ppg_only_ensemble"][all_clean]), X_clin_full_v[all_clean]]), y_v[all_clean]
    )

    meta_coefs = dict(
        zip(
            ["ppg_logit", "age", "bmi", "sex_m", "preop_htn"],
            [round(float(c), 4) for c in final_meta_full.named_steps["clf"].coef_[0]],
        )
    )

    bundle = {
        "version": "3.0.0",
        "architecture": "PaPaGei-S (ICLR 2025) + Elgendi APG + LightGBM + 2-Stage Avram Late Fusion",
        "train_cohort": f"VitalDB N={len(vdf)} ({int(vdf['subjectid'].nunique())} unique patients)",
        "external_cohort": f"PPG-BP N={len(pdf)} ({int(y_p.sum())} DM / {int((y_p == 0).sum())} non-DM)",
        "ppg_feature_names": ALL_PPG_FEATURE_NAMES,
        "morph_feature_names": MORPH_FEATURE_NAMES,
        "clinical_feature_names": CLINICAL_FULL,
        "train_prevalence": float(np.mean(y_v[all_clean])),
        "target_prevalence": TARGET_PREVALENCE,
        "ppg_lr": final_ppg_lr,
        "ppg_lgb": final_ppg_lgb,
        "morph_lr": ext_morph_lr,
        "morph_lgb": ext_morph_lgb,
        "papagei_lr": final_papagei_lr,
        "meta_fusion": final_meta_full,
        "shared_meta_fusion": shared_meta_full,
        "ppg_weights": w_ppg,
        "cv_metrics": cv_results,
        "subgroups": subgroups,
        "external_metrics": ext_results,
    }
    bundle_path = model_dir / "ppg_diabetes_model.joblib"
    joblib.dump(bundle, bundle_path, compress=3)

    report = {
        "version": "3.0.0",
        "vitaldb_n": int(len(vdf)),
        "vitaldb_unique_subjects": int(vdf["subjectid"].nunique()),
        "vitaldb_dm": int(y_v.sum()),
        "clean_controls_excluded_in_train": int((~clean_train_mask).sum()),
        "ppgbp_n": int(len(pdf)),
        "ppgbp_dm": int(y_p.sum()),
        "vitaldb_5fold_group_cv": cv_results,
        "vitaldb_subgroups": subgroups,
        "ppgbp_zeroshot_external": ext_results,
        "meta_fusion_coefs": meta_coefs,
        "model_bundle_mb": round(bundle_path.stat().st_size / 1e6, 3),
    }
    json_path = out_dir / "ppg_ablation_results.json"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    # 2-panel publication-grade ROC ablation plot
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 5.4), dpi=140)
    ax = axes[0]
    cv_specs = [
        ("fusion_full_multimodal", "Full Multimodal Fusion (PaPaGei-S+APG+Clin)", "#0F766E", 2.6, "-"),
        ("clinical_full", "Clinical-Only (Age+BMI+Sex+HTN)", "#475569", 1.8, ":"),
        ("clinical_age_bmi", "Clinical-Only (Age+BMI)", "#94A3B8", 1.6, ":"),
        ("ppg_only_ensemble", "PPG-Only Ensemble (PaPaGei-S+APG+LGB)", "#D97706", 2.1, "-."),
        ("ppg_only_papagei_s", "PPG-Only PaPaGei-S Foundation (ICLR 2025)", "#7C3AED", 1.7, "--"),
        ("ppg_only_scratch_cnn", "PPG-Only Scratch 1D-CNN", "#DC2626", 1.5, "--"),
    ]
    for key, label, col, lw, ls in cv_specs:
        fpr, tpr, _ = roc_curve(y_v, oof[key])
        ax.plot(fpr, tpr, label=f"{label} (AUC={cv_results[key]['auroc']:.3f})", color=col, lw=lw, ls=ls)
    # Also overlay <55y maternal-age stratum curve
    fpr_y, tpr_y, _ = roc_curve(y_v[young], oof["fusion_full_multimodal"][young])
    ax.plot(fpr_y, tpr_y, label=f"Full Fusion — Adults <55y (AUC={subgroups['age_lt_55']['fusion_full_auroc']:.3f})", color="#059669", lw=2.3, ls="-")
    ax.plot([0, 1], [0, 1], color="#CBD5E1", lw=1, ls="--")
    ax.set_title(f"VitalDB Subject-Grouped 5-Fold CV (N={len(vdf)}, 1832 Patients)", fontsize=10.5, fontweight="bold")
    ax.set_xlabel("False Positive Rate (1 - Specificity)")
    ax.set_ylabel("True Positive Rate (Sensitivity)")
    ax.legend(loc="lower right", fontsize=7.6, frameon=True)
    ax.grid(alpha=0.25)

    ax2 = axes[1]
    ext_specs = [
        ("fusion_full_multimodal", "Zero-Shot Full Fusion (PaPaGei-S+APG+Clin)", "#0F766E", 2.5, "-"),
        ("clinical_full", "Clinical-Only (Age+BMI+Sex+HTN)", "#475569", 1.8, ":"),
        ("ppg_morph_logreg", "Zero-Shot PPG-Only APG Morphology", "#2563EB", 1.9, "-."),
        ("ppg_only_ensemble", "Zero-Shot PPG-Only Ensemble (No Clin)", "#D97706", 1.9, "--"),
        ("clinical_age_bmi", "Clinical-Only (Age+BMI)", "#94A3B8", 1.6, ":"),
    ]
    for key, label, col, lw, ls in ext_specs:
        fpr, tpr, _ = roc_curve(y_p, ext_probs[key])
        ax2.plot(fpr, tpr, label=f"{label} (AUC={ext_results[key]['auroc']:.3f})", color=col, lw=lw, ls=ls)
    ax2.plot([0, 1], [0, 1], color="#CBD5E1", lw=1, ls="--")
    ax2.set_title(f"PPG-BP Zero-Shot External Validation (N={len(pdf)}, 38 DM)", fontsize=10.5, fontweight="bold")
    ax2.set_xlabel("False Positive Rate (1 - Specificity)")
    ax2.set_ylabel("True Positive Rate (Sensitivity)")
    ax2.legend(loc="lower right", fontsize=7.8, frameon=True)
    ax2.grid(alpha=0.25)

    plt.suptitle("MatriNova Engine 2 v3 — PaPaGei-S Foundation Model + Multimodal PPG Ablation", fontsize=12.5, fontweight="bold")
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    roc_path = out_dir / "ppg_roc_ablation.png"
    plt.savefig(roc_path)
    plt.close(fig)

    print("\n=== VITALDB SUBJECT-GROUPED 5-FOLD CV (N=1875, 1832 PATIENTS) ===")
    for k, m in cv_results.items():
        print(f"  {k:24s} | AUROC={m['auroc']:.4f} | AUPRC={m['auprc']:.4f} | Sens={m['sens_at_youden']:.3f} | Spec={m['spec_at_youden']:.3f}")
    print("\n=== SUBGROUP PERFORMANCE (MATERNAL TARGET STRATA) ===")
    for sname, svals in subgroups.items():
        print(f"  {sname:14s} (N={svals['n']:4d}, DM={svals['n_dm']:3d}) | PPG-Only={svals['ppg_only_ensemble_auroc']:.4f} | Clin={svals['clinical_full_auroc']:.4f} | FullFusion={svals['fusion_full_auroc']:.4f}")
    print("\n=== PPG-BP ZERO-SHOT EXTERNAL VALIDATION (N=219, 38 DM) ===")
    for k, m in ext_results.items():
        print(f"  {k:24s} | AUROC={m['auroc']:.4f} | AUPRC={m['auprc']:.4f} | Sens={m['sens_at_youden']:.3f} | Spec={m['spec_at_youden']:.3f}")
    print("\n=== META-FUSION COEFFICIENTS ===")
    print(" ", meta_coefs)
    print(f"\nSaved v3 model bundle -> {bundle_path} ({report['model_bundle_mb']} MB)")


if __name__ == "__main__":
    main()
