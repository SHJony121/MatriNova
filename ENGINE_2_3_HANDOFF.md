# MatriNova — Engine 2 (Diabetes PPG) & Engine 3 (Baby Breathing) Handoff

This document summarizes the standalone **Section 2** and **Section 3** AI/DSP engines, trained models, verified benchmarks, and exact Python interfaces so teammates and AI agents can inspect and improve them. `engines/api.py` serves both on port 8001, separately from `backend/app/main.py` because the two need different NumPy versions.

> **Note:** Raw datasets (`data/`) are gitignored (5.8 GB Projahnmo videos + VitalDB + PPG-BP + AIR-400) due to GitHub file size limits. Every dataset can be reproduced using the scripts in `ml/`.

---

## 1. Engine 2 — Non-Invasive Diabetes & GDM Risk (`engines/ppg_engine.py`)

- **Input:** 30s smartphone fingertip camera video (`30 Hz` Red-channel PPG) + maternal intake (`age`, `bmi_class` or `bmi`, `is_pregnant`, `family_diabetes`, `has_hypertension`, `sex`, `anemia_or_hbe_flag`).
- **Models (`backend/models/`):**
  - `papagei_s.pt` (`23.34 MB`): Nokia Bell Labs **PaPaGei-S** (`ResNet1DMoE`, ICLR 2025, pre-trained on 57,000+ hrs PPG) extracting 512-d vascular embeddings (`engines/papagei_embedder.py`).
  - `ppg_diabetes_model.joblib` (`0.111 MB`, `v3.2.0-maternal`): Female-weighted (`2.5x`) Stage-1 PPG ensemble (Elgendi VPG/APG/Harmonic LogReg `40%` + LightGBM `35%` + PaPaGei-S Linear Probe `25%`) + multi-task continuous `log(preop_gluc)` Ridge auxiliary head (`gluc_aux_z`), fused via female-only Stage-2 late fusion (`Age + BMI + High BP + PPG + gluc_aux_z`) with South Asian maternal calibration.
- **Training & Validation (`outputs/ppg_ablation_results.json`, `outputs/ppg_roc_ablation.png`):**
  - Trained on **7,494 clean 30s windows across 1,875 VitalDB cases (1,832 unique `subjectid`s; 877 women / 247 DM)** under strict `StratifiedGroupKFold(groups=subjectid)` with hyperglycemic control cleaning (`preop_gluc >= 140` excluded from training folds only).
  - **All Women (`N=877`, `247` DM):** `0.7152` AUROC (`4-win: 0.7163`, `AUPRC 0.4456`) · **Rule-Out (`≥90% Recall`):** **`90.3%` Recall / `40.9%` Spec / `91.5%` NPV** · **Rule-In (`≥80% Spec`):** **`47.0%` Recall / `80.0%` Spec / `47.9%` Prec**.
  - **Women `<55y` Maternal Target (`N=325`, `47` DM):** **`0.7479` AUROC** (`4-win: 0.7594`, `AUPRC 0.3609`) · **Rule-Out (`≥90% Recall`):** **`91.5%` Recall / `40.6%` Spec (`+4.3%`) / `96.6%` NPV** · **Rule-In (`≥80% Spec`):** **`55.3%` Recall / `84.2%` Spec / `37.1%` Prec**.
  - **Zero-Shot External (`PPG-BP` China Women, `N=115`, `20` DM):** **`0.5889` AUROC**, **`0.2454` AUPRC** (`@90% Recall`: `31.6%` Spec, **`93.8%` NPV**); All `N=219`: `0.5563` AUROC.
- **Clinical Safety Rule:** If `is_pregnant=True` OR `anemia_or_hbe_flag=True` (from Section 1 Anemia/HbE engine), lab referral automatically overrides to **`75g OGTT`** (never `HbA1c`).

```python
from engines.ppg_engine import analyze_ppg

res = analyze_ppg(
    video_path="fingertip_30s.mp4",
    age=29,
    bmi_class="elevated",       # "normal" | "elevated" | "high" | "unknown"
    is_pregnant=True,
    family_diabetes=True,
    has_hypertension=False,
    anemia_or_hbe_flag=False,   # pass True if Section 1 flags Anemia / HbE
)
# Returns flat frontend-compatible dict: severity, value, summary, action, labs, metrics, details
```

---

## 2. Engine 3 — Zero-Shot Infant Breathing & Chest Indrawing (`engines/breathing_engine.py`)

- **Method (Zero-Shot Classical CV + DSP, no ML training):**
  - Dense Farneback optical flow (`target_h=180` default for fast <15s API latency on 30s mobile clips) + outer-border handheld camera-shake subtraction + shared-SVD respiratory axis + balanced mechanical-power Welch PSD (`f * P_disp(f)` coarse + untitled `P_disp` refinement) + Hilbert thoraco-abdominal phase angle (`θ` for chest indrawing) + `>15s` apnea detector + apnea-safe `SQI >= 85` retake gate (`MIN_RELIABLE_SQI = 85`, preserving red apnea alerts) + WHO IMCI age cutoffs (`<2m: 60`, `2–11m: 50`, `12–59m: 40 BPM`).
- **Bangladesh Projahnmo Validation (`outputs/projahnmo_benchmark.json`, `outputs/projahnmo_validation_plot.png`):**
  - Evaluated zero-shot on **323 readable Bangladeshi pediatric videos** (`332` in Mendeley `72dd3rkttf/2`; `9` truncated `moov atom` files skipped) across 3 facilities:
    - **All Readable (`N=323`):** `MAE = 3.65 BPM`, `MedAE = 1.28 BPM`, `r = 0.854`, WHO Fast-Breathing **Acc `90.7%` (Sens `91.4%` / Spec `90.5%`)**.
    - **`SQI >= 75%` (`N=316`, `97.8%` kept):** `MAE = 3.47 BPM`, `MedAE = 1.25 BPM`, **Acc `90.8%` (Sens `92.1%` / Spec `90.4%`)**.
    - **`SQI >= 85%` (`N=296`, `91.6%` kept):** **`MAE = 2.48 BPM`**, `MedAE = 1.12 BPM`, `r = 0.956`, **Acc `93.2%` (Sens `97.0%` / Spec `92.2%`, NPV `99.1%`)**.
    - **Community Clinics (`N=103`):** `MAE = 2.01 BPM`, **Acc `94.2%` (Sens `100.0%` / Spec `93.4%`)**.
    - **Upazila Health Complex (`N=89`):** `MAE = 2.65 BPM`, **Acc `92.1%` (Sens `100.0%` / Spec `88.3%`)**.

```python
from engines.breathing_engine import analyze_breathing

res = analyze_breathing(video_path="infant_60s.mp4", baby_age_months=4.0, auto_roi=False)
# Returns flat frontend-compatible dict: severity, value, summary, action, labs, metrics, details, waveforms
```

---

## 3. Running Tests & Reproducing Datasets

```bash
# Run Engine 2 & Engine 3 unit/integration tests
pytest tests/test_ppg_engine.py tests/test_breathing_engine.py -v

# Reproduce datasets (downloads into data/, which is gitignored)
python ml/prepare_ppg_datasets.py --target-per-class 350 --workers 10
python ml/extract_papagei_embeddings.py
python ml/prepare_vitaldb_multiwindow.py
python ml/eval_multiwindow_ppg.py --promote

python ml/download_air400.py
python ml/eval_projahnmo.py --workers 6 --target-h 180
```
