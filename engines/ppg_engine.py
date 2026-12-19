"""MatriNova Engine 2 v3 — Non-Invasive Diabetes & GDM Risk Screening via 30s Fingertip PPG.

Architecture:
1. Extract 30 Hz Red-channel PPG & finger-contact QC from 30s smartphone video (`ppg_signal.py`)
2. Compute SQI (beat-to-template correlation + beat coverage + cardiac SNR)
3. Extract 30 physiological biomarkers (HR, parabolic 30s HRV, Elgendi VPG/APG/harmonics)
   AND live 512-d PaPaGei-S (ICLR 2025, 57k-hr pretraining) foundation PPG embeddings
4. Run VitalDB-trained Ensemble (PaPaGei-S Linear Probe + Elgendi APG LogReg + LightGBM),
   validated under strict subjectid-grouped 5-fold CV (N=1,875 / 1,832 unique patients)
   and zero-shot externally on PPG-BP (N=219, Guilin Hospital)
5. Fuse age-invariant PPG vascular log-odds with South Asian maternal clinical priors
   (Age, WHO Asia-Pacific BMI, Family Diabetes, High BP/Gestational HTN, Pregnancy, awake HRV)
   and emit per-patient explainability (`risk_drivers`, `top_driver`)
6. Cross-Module Adaptive Referral: if pregnant OR Engine 1 Anemia/HbE flag -> strictly 75g OGTT.

Strictly screening risk tiers (Low / Moderate / High Risk) — never claims exact HbA1c % or mg/dL.
"""

from __future__ import annotations

import math
import pathlib
from typing import Any

import joblib
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from engines.papagei_embedder import extract_papagei_embedding
from engines.ppg_signal import (
    ALL_PPG_FEATURE_NAMES,
    MORPH_FEATURE_NAMES,
    TARGET_FS,
    extract_ppg_features,
    extract_ppg_from_video,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_MODEL_PATH = ROOT / "backend" / "models" / "ppg_diabetes_model.joblib"

BMI_CLASS_MAP = {
    "normal": 21.5,
    "elevated": 25.2,
    "high": 29.5,
    "unknown": 23.0,
}

_MODEL_CACHE: dict[str, dict[str, Any]] = {}


def _logit_scalar(p: float) -> float:
    pc = float(np.clip(p, 1e-4, 1.0 - 1e-4))
    return math.log(pc / (1.0 - pc))


def _patch_sklearn_compat(obj: Any) -> None:
    """Bridge scikit-learn 1.8+/1.9.1 LogisticRegression pickles when run on <=1.7.x."""
    if hasattr(obj, "coef_") and not hasattr(obj, "multi_class") and obj.__class__.__name__ == "LogisticRegression":
        obj.multi_class = "auto"
    steps = getattr(obj, "named_steps", None)
    if isinstance(steps, dict):
        for step in steps.values():
            _patch_sklearn_compat(step)


def _load_bundle(model_path: str | pathlib.Path | None = None) -> dict[str, Any]:
    path = pathlib.Path(model_path) if model_path else DEFAULT_MODEL_PATH
    key = str(path.resolve())
    if key not in _MODEL_CACHE:
        if not path.exists():
            raise FileNotFoundError(
                f"Trained PPG model not found at {path}. Run `python ml/train_ppg.py` first."
            )
        bundle = joblib.load(path)
        for val in bundle.values():
            _patch_sklearn_compat(val)
        _MODEL_CACHE[key] = bundle
    return _MODEL_CACHE[key]


def _classify_pulse_morphology(
    notch_prom: float, aging_idx: float, rmssd: float, dicrotic_curv: float = 0.0
) -> str:
    """Plain-language arterial elasticity summary for CHW result screen."""
    if notch_prom >= 0.035:
        return "Elastic / Clear Notch"
    stiff_score = 0
    if notch_prom < 0.012:
        stiff_score += 2
    elif notch_prom < 0.035:
        stiff_score += 1
    if dicrotic_curv < 0.0025:
        stiff_score += 1
    if aging_idx > -0.25:
        stiff_score += 1
    if np.isfinite(rmssd) and rmssd < 20.0:
        stiff_score += 1

    if stiff_score >= 3:
        return "Stiff / Blunted Notch"
    if stiff_score >= 1:
        return "Mild Vascular Stiffness"
    return "Elastic / Clear Notch"


def _compute_maternal_screening_risk(
    p_ppg_ens: float,
    target_prev: float,
    age: float,
    bmi: float,
    family_diabetes: bool,
    is_pregnant: bool,
    has_hypertension: bool,
    rmssd_ms: float,
    gluc_z: float = 0.0,
) -> tuple[float, list[dict[str, Any]]]:
    """Fuse VitalDB-trained PPG vascular + glycemic log-odds with South Asian maternal priors."""
    base_logit = math.log(target_prev / (1.0 - target_prev))  # ~ -1.946 at 12.5%
    ppg_contrib = 0.65 * _logit_scalar(p_ppg_ens)
    gluc_contrib = 0.22 * float(np.clip(gluc_z, -2.5, 2.5))
    age_contrib = 0.055 * (age - 25.0)
    bmi_contrib = 0.13 * (bmi - 21.5)
    fam_contrib = 0.72 if family_diabetes else 0.0
    htn_contrib = 0.55 if has_hypertension else 0.0
    preg_contrib = (0.35 if (bmi >= 23.0 or age >= 30.0) else 0.15) if is_pregnant else 0.0
    hrv_contrib = 0.0
    if np.isfinite(rmssd_ms):
        if rmssd_ms < 20.0:
            hrv_contrib = 0.35
        elif rmssd_ms >= 38.0:
            hrv_contrib = -0.20

    total_logit = float(
        np.clip(
            base_logit
            + ppg_contrib
            + gluc_contrib
            + age_contrib
            + bmi_contrib
            + fam_contrib
            + htn_contrib
            + preg_contrib
            + hrv_contrib,
            -8.0,
            8.0,
        )
    )
    prob = float(1.0 / (1.0 + math.exp(-total_logit)))

    # Structured per-patient explainability (sorted by positive risk contribution)
    raw_drivers = [
        ("PPG Arterial Stiffness", ppg_contrib),
        ("Glycemic PPG Signature", gluc_contrib),
        ("Low Autonomic HRV", hrv_contrib),
        ("Elevated BMI", bmi_contrib),
        ("Maternal Age", age_contrib),
        ("Family Diabetes History", fam_contrib),
        ("High BP History", htn_contrib),
        ("Pregnancy GDM Risk", preg_contrib),
    ]
    drivers = [
        {
            "factor": name,
            "log_odds_delta": round(float(val), 3),
            "direction": "increases_risk" if val > 0.08 else ("protective" if val < -0.08 else "neutral"),
        }
        for name, val in sorted(raw_drivers, key=lambda kv: kv[1], reverse=True)
    ]
    return prob, drivers


def _save_diagnostic_plot(
    save_path: str,
    filtered: np.ndarray,
    peaks: np.ndarray,
    template: np.ndarray,
    apg: np.ndarray,
    res: dict[str, Any],
) -> None:
    fig, axes = plt.subplots(3, 1, figsize=(10.5, 8.2), dpi=135)
    t = np.arange(len(filtered)) / TARGET_FS

    ax0 = axes[0]
    ax0.plot(t, filtered, color="#0F766E", lw=1.2, label="Filtered Fingertip PPG (0.5-8 Hz)")
    if len(peaks) > 0:
        ax0.plot(peaks / TARGET_FS, filtered[peaks], "o", color="#DC2626", ms=3.5, label="Systolic Peaks")
    ax0.set_title(
        f"MatriNova Engine 2 v3 (PaPaGei-S + APG) | HR={res['metrics']['hr']} BPM | "
        f"HRV(RMSSD)={res['metrics']['hrv']} ms | SQI={res['metrics']['sqi']}%",
        fontsize=10.5,
        fontweight="bold",
    )
    ax0.set_xlabel("Time (s)")
    ax0.set_ylabel("Amplitude (a.u.)")
    ax0.legend(loc="upper right", fontsize=8.5)
    ax0.grid(alpha=0.25)

    ax1 = axes[1]
    x_pct = np.linspace(0.0, 100.0, len(template))
    ax1.plot(x_pct, template, color="#2563EB", lw=2.2, label="Ensemble Beat Template (64-pt)")
    ax1_r = ax1.twinx()
    ax1_r.plot(x_pct, apg, color="#D97706", lw=1.5, ls="--", label="2nd-Derivative APG (Elgendi 2018)")
    ax1.set_title(
        f"Arterial Pulse Morphology: {res['metrics']['pulse']} | "
        f"Notch Prom={res['metrics']['notch_prominence']:.3f} | Aging Index={res['metrics']['aging_index']:.2f}",
        fontsize=10.5,
        fontweight="bold",
    )
    ax1.set_xlabel("Normalized Cardiac Cycle (%)")
    ax1.set_ylabel("PPG Norm Amplitude", color="#2563EB")
    ax1_r.set_ylabel("APG (d²PPG/dt²)", color="#D97706")
    ax1.grid(alpha=0.25)

    ax2 = axes[2]
    ppg_pct = res["details"]["ppg_vascular_score_pct"]
    cal_pct = res["metrics"]["risk_pct"]
    sev_color = {"green": "#15803D", "yellow": "#D97706", "red": "#DC2626"}[res["severity"]]
    bars = ax2.barh(
        ["Calibrated Screening Risk", "PPG-Only Vascular Score"],
        [cal_pct, ppg_pct],
        color=[sev_color, "#3B82F6"],
        height=0.45,
    )
    ax2.axvline(18.0, color="#D97706", ls="--", lw=1.2, label="Moderate Cutoff (18%)")
    ax2.axvline(35.0, color="#DC2626", ls="--", lw=1.2, label="High Risk Cutoff (35%)")
    ax2.set_xlim(0, 100)
    ax2.set_xlabel("Probability (%)")
    ax2.set_title(
        f"Result: {res['value']} | Top Driver: {res['metrics']['top_driver']} | "
        f"Referral: {', '.join(res['labs']) if res['labs'] else 'Routine ANC'}",
        fontsize=10,
        fontweight="bold",
    )
    for bar in bars:
        w = bar.get_width()
        ax2.text(min(w + 1.5, 92.0), bar.get_y() + bar.get_height() / 2, f"{w:.1f}%", va="center", fontweight="bold")
    ax2.legend(loc="upper right", fontsize=8.5)
    ax2.grid(axis="x", alpha=0.25)

    plt.tight_layout()
    out = pathlib.Path(save_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out)
    plt.close(fig)


def analyze_ppg(
    video_path: str,
    age: float = 28.0,
    bmi_class: str = "normal",
    is_pregnant: bool = False,
    family_diabetes: bool = False,
    anemia_or_hbe_flag: bool = False,
    has_hypertension: bool = False,
    sex: str = "F",
    bmi: float | None = None,
    save_plot_path: str | None = None,
    model_path: str | pathlib.Path | None = None,
) -> dict[str, Any]:
    """Analyze a 30s smartphone fingertip PPG video for Diabetes / GDM screening risk."""
    vid = extract_ppg_from_video(video_path)
    bmi_val = float(bmi) if bmi is not None else BMI_CLASS_MAP.get(str(bmi_class).lower().strip(), 23.0)
    age_val = float(np.clip(float(age), 15.0, 95.0))
    sex_m = 1.0 if str(sex).strip().upper().startswith("M") else 0.0
    htn_val = 1.0 if has_hypertension else 0.0

    feat_res = extract_ppg_features(vid["signal_30hz"], fs=TARGET_FS, allow_short=False)
    sqi = int(feat_res["sqi"])

    if (not vid["finger_contact_ok"]) or (not feat_res["valid"]) or (sqi < 50):
        reason = (
            "Fingertip did not cover camera lens and flash evenly."
            if not vid["finger_contact_ok"]
            else f"Signal quality too noisy (SQI {sqi}% < 50%). Hold finger gently still for 30s."
        )
        return {
            "severity": "yellow",
            "value": "Retake Required",
            "summary": f"PPG capture rejected for quality control. {reason}",
            "action": "Place index fingertip gently over rear camera & torch without pressing hard, and record 30 seconds again.",
            "labs": [],
            "metrics": {
                "hr": 0,
                "hrv": 0,
                "sqi": sqi,
                "risk": "Retake",
                "pulse": "Poor Signal",
                "risk_pct": 0.0,
                "aging_index": 0.0,
                "notch_prominence": 0.0,
                "top_driver": "Poor Signal Quality",
                "referral": "Retake Capture",
            },
            "details": {
                "finger_contact_ok": bool(vid["finger_contact_ok"]),
                "mean_r": round(vid["mean_r"], 1),
                "mean_b": round(vid["mean_b"], 1),
                "clip_frac": round(vid["clip_frac"], 3),
                "duration_s": round(vid["duration_s"], 1),
                "ppg_vascular_score_pct": 0.0,
                "risk_drivers": [],
            },
        }

    feats = feat_res["features"]
    bundle = _load_bundle(model_path)

    hr_val = int(round(feats["hr_bpm"]))
    rmssd_raw = feats.get("rmssd_ms", np.nan)
    hrv_ok = bool(np.isfinite(rmssd_raw))
    hrv_display: int | str = int(round(rmssd_raw)) if hrv_ok else "N/A"
    notch_prom = float(feats.get("notch_prominence", 0.0))
    dicrotic_curv = float(feats.get("dicrotic_curv", 0.0))
    aging_idx = float(feats.get("aging_index", 0.0))
    pulse_label = _classify_pulse_morphology(notch_prom, aging_idx, rmssd_raw, dicrotic_curv)

    # Stage 1: PPG-Only Vascular-Autonomic Ensemble (APG LogReg + LightGBM + PaPaGei-S Foundation Model)
    w = bundle.get("ppg_weights", {"lr": 0.40, "lgb": 0.35, "papagei": 0.25})
    row_ppg = np.array([[feats.get(f, np.nan) for f in ALL_PPG_FEATURE_NAMES]], dtype=np.float64)
    row_morph = np.array([[feats.get(f, np.nan) for f in MORPH_FEATURE_NAMES]], dtype=np.float64)

    if hrv_ok:
        p_lr = float(bundle["ppg_lr"].predict_proba(row_ppg)[0, 1])
        p_lgb = float(bundle["ppg_lgb"].predict_proba(row_ppg)[0, 1])
        meta_model = bundle["meta_fusion"]
    else:
        p_lr = float(bundle["morph_lr"].predict_proba(row_morph)[0, 1])
        p_lgb = float(bundle["morph_lgb"].predict_proba(row_morph)[0, 1])
        meta_model = bundle["shared_meta_fusion"]

    if "papagei_lr" in bundle:
        emb_512 = extract_papagei_embedding(feat_res["filtered"], orig_fs=TARGET_FS)[None, :]
        p_pg = float(bundle["papagei_lr"].predict_proba(emb_512)[0, 1])
        p_ppg_ens = w["lr"] * p_lr + w["lgb"] * p_lgb + w.get("papagei", 0.25) * p_pg
    else:
        emb_512 = None
        p_pg = p_lr
        denom = w["lr"] + w["lgb"]
        p_ppg_ens = (w["lr"] * p_lr + w["lgb"] * p_lgb) / max(denom, 1e-6)

    # Multi-task continuous glucose auxiliary signature (z-scored from VitalDB training fold)
    gluc_z = 0.0
    if emb_512 is not None and "gluc_ppg_ridge" in bundle and "gluc_papagei_ridge" in bundle:
        if hrv_ok:
            g_raw = float(
                0.6 * bundle["gluc_ppg_ridge"].predict(row_ppg)[0]
                + 0.4 * bundle["gluc_papagei_ridge"].predict(emb_512)[0]
            )
            gluc_z = (g_raw - float(bundle["gluc_mu"])) / max(float(bundle["gluc_sd"]), 1e-6)
        elif "gluc_morph_ridge" in bundle and "gluc_morph_papagei_ridge" in bundle:
            g_raw = float(
                0.6 * bundle["gluc_morph_ridge"].predict(row_morph)[0]
                + 0.4 * bundle["gluc_morph_papagei_ridge"].predict(emb_512)[0]
            )
            gluc_z = (g_raw - float(bundle["gluc_morph_mu"])) / max(float(bundle["gluc_morph_sd"]), 1e-6)

    # Stage 2: Hospital-validated VitalDB meta-fusion (audit score) + South Asian Maternal Calibration
    if bundle.get("female_focused_meta"):
        z_meta = np.array([[_logit_scalar(p_ppg_ens), gluc_z, age_val, bmi_val, htn_val]], dtype=np.float64)
    else:
        z_meta = np.array([[_logit_scalar(p_ppg_ens), age_val, bmi_val, sex_m, htn_val]], dtype=np.float64)
    p_bal = float(meta_model.predict_proba(z_meta)[0, 1])

    p_risk, risk_drivers = _compute_maternal_screening_risk(
        p_ppg_ens=p_ppg_ens,
        target_prev=float(bundle.get("target_prevalence", 0.125)),
        age=age_val,
        bmi=bmi_val,
        family_diabetes=bool(family_diabetes),
        is_pregnant=bool(is_pregnant),
        has_hypertension=bool(has_hypertension),
        rmssd_ms=float(rmssd_raw),
        gluc_z=gluc_z,
    )
    risk_pct = round(p_risk * 100.0, 1)

    pos_drivers = [d["factor"] for d in risk_drivers if d["log_odds_delta"] > 0.12]
    top_driver_str = " + ".join(pos_drivers[:2]) if pos_drivers else "Reassuring Vascular Profile"

    # Cross-Module Adaptive Confirmatory Lab Referral Rule
    must_use_ogtt = bool(is_pregnant) or bool(anemia_or_hbe_flag)
    if p_risk >= 0.35:
        severity = "red"
        risk_tier = "High"
        value_str = f"High Risk ({risk_pct:.0f}%)"
        labs = ["75g OGTT"] if must_use_ogtt else ["HbA1c / 75g OGTT"]
        if must_use_ogtt:
            action = (
                "Refer promptly to Upazila Health Complex for 75g OGTT "
                "(Pregnancy / Anemia or HbE trait detected — HbA1c is unreliable; confirmatory 75g OGTT is mandatory)."
            )
        else:
            action = "Refer promptly to nearest clinic for confirmatory HbA1c or 75g OGTT blood glucose testing."
        summary = (
            f"Elevated diabetes/GDM risk from 30s fingertip PPG ({pulse_label}, HR {hr_val} BPM, "
            f"HRV {hrv_display} ms; primary drivers: {top_driver_str}). Screening risk only — confirm via lab testing."
        )
    elif p_risk >= 0.16:
        severity = "yellow"
        risk_tier = "Moderate"
        value_str = f"Moderate Risk ({risk_pct:.0f}%)"
        labs = ["75g OGTT"] if must_use_ogtt else ["HbA1c / 75g OGTT"]
        if must_use_ogtt:
            action = "Schedule a 75g OGTT at the next ANC visit (75g OGTT chosen over HbA1c due to pregnancy or anemia/HbE flag)."
        else:
            action = "Schedule confirmatory HbA1c or fasting/OGTT screening at next clinic visit and counsel on diet/activity."
        summary = (
            f"Moderate diabetes/GDM screening risk ({pulse_label}, HR {hr_val} BPM, HRV {hrv_display} ms; "
            f"drivers: {top_driver_str}). PPG is a non-invasive triage indicator, not a blood glucose reading."
        )
    else:
        severity = "green"
        risk_tier = "Low"
        value_str = f"Low Risk ({risk_pct:.0f}%)"
        labs = ["Routine 24-28w 75g OGTT"] if is_pregnant else []
        action = (
            "Continue standard antenatal care; perform routine 75g OGTT at 24-28 weeks gestation per WHO/Bangladesh ANC guidelines."
            if is_pregnant
            else "Low vascular-autonomic diabetes risk today. Maintain healthy nutrition and repeat screening at next checkup."
        )
        summary = (
            f"Reassuring pulse morphology ({pulse_label}, HR {hr_val} BPM, HRV {hrv_display} ms, SQI {sqi}%). "
            f"No elevated PPG vascular stiffness or autonomic risk pattern detected."
        )

    result: dict[str, Any] = {
        "severity": severity,
        "value": value_str,
        "summary": summary,
        "action": action,
        "labs": labs,
        "metrics": {
            "hr": hr_val,
            "hrv": hrv_display,
            "sqi": sqi,
            "risk": risk_tier,
            "pulse": pulse_label,
            "risk_pct": risk_pct,
            "aging_index": round(aging_idx, 3),
            "notch_prominence": round(notch_prom, 4),
            "top_driver": top_driver_str,
            "referral": labs[0] if labs else "Routine ANC",
        },
        "details": {
            "age": age_val,
            "bmi": bmi_val,
            "sex": str(sex).upper(),
            "has_hypertension": bool(has_hypertension),
            "is_pregnant": bool(is_pregnant),
            "family_diabetes": bool(family_diabetes),
            "anemia_or_hbe_flag": bool(anemia_or_hbe_flag),
            "ogtt_override_active": must_use_ogtt,
            "model_version": str(bundle.get("version", "3.1.0")),
            "ppg_vascular_score_pct": round(p_ppg_ens * 100.0, 1),
            "risk_drivers": risk_drivers,
            "model_components": {
                "apg_logreg": round(p_lr, 4),
                "apg_lgbm": round(p_lgb, 4),
                "papagei_s": round(p_pg, 4),
                "gluc_aux_z": round(float(gluc_z), 3),
                "ppg_ensemble": round(p_ppg_ens, 4),
                "hospital_meta_bal": round(p_bal, 4),
                "calibrated_risk": round(p_risk, 4),
            },
            "duration_s": round(vid["duration_s"], 1),
            "n_beats": feat_res["n_beats"],
            "n_good_beats": feat_res["n_good_beats"],
            "rg_ac_dc_ratio": round(vid["rg_ac_dc_ratio"], 3),
            "features": {k: (round(float(v), 4) if np.isfinite(v) else None) for k, v in feats.items()},
        },
    }

    if save_plot_path:
        _save_diagnostic_plot(
            save_path=save_plot_path,
            filtered=feat_res["filtered"],
            peaks=feat_res["peaks"],
            template=feat_res["template"],
            apg=feat_res["apg"],
            res=result,
        )

    return result
