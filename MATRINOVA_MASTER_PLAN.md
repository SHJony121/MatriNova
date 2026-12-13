# MatriNova — Team Master Research & Engineering Blueprint

**Team Sleepy Pandas · University of Dhaka | BRAC Aethermind Hackathon (Top 40)**  
**Team Members:** Sharfraz Khan Hridue · Md. Rushan Jamil · Md. Shahriar Hasan Jony · S M Shamiun Ferdous  
**Live Frontend Prototype:** <https://matri-nova-93xv50j2f-shamiunferdous.vercel.app>  
**Core Stack:** React 19 + TypeScript + IndexedDB (Frontend) · FastAPI + OpenCV + MediaPipe + SciPy + scikit-learn + LightGBM + PyTorch/ONNX (Backend)

> **PubMed / NCBI Terms & License Notice:**  
> Bibliographic metadata, PMIDs, DOIs, and abstract metrics in this document were retrieved via NCBI PubMed (`pubmed-database`). Please review NCBI terms and disclaimers at <https://pubmed.ncbi.nlm.nih.gov/disclaimer/> and <https://www.ncbi.nlm.nih.gov/home/about/policies/>, and verify individual copyright/license terms for every paper and dataset before redistributing full texts or derivative assets.

---

## 0. Master Overview & Prototype Quick-Fix

### 3-Module Architecture at a Glance

| Module | Endpoint | Sensor & Capture | Core Method | Public Datasets (Size) | Primary Output & Clinical Action |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Maternal Anemia + HbE Flag** | `/api/anemia/analyze` | **5s Eye Photo** *(Lower eyelid + white sclera)* | Sclera White-Balance + Colorimetry (`EI`, `L*a*b*`, `HHR`) + LightGBM/MobileNetV3 + 3-Q Rule | **EYES-DEFY-ANEMIA** (`218`: `95` India + `123` Italy); **CP-AnemiC** (`710` subjects) | `Estimated Hb (g/dL)` + WHO tier (`<7.0`, `<11.0`, `≥11.0`) + **IDA vs. HbE/Thalassemia Flag** (`CBC` vs `CBC + Hb Electrophoresis/HPLC`) |
| **2. Diabetes & GDM Risk** | `/api/ppg/analyze` | **30s Fingertip Video** *(Camera + Flash)* | `30 Hz` Red-channel PPG + `SQI` + `HR / RMSSD` + APG stiffness (`b/a`, dicrotic notch) + Step 1 Intake Fusion | **PPG-BP** (`219` subjects, `38` diabetic); **VitalDB** (`6,388` cases, continuous finger PPG + `preop_dm`) | `Low / Moderate / High Risk` + `SQI / HR / RMSSD` + **Adaptive Lab Referral** (`HbA1c` or `OGTT`) |
| **3. Baby Breathing & Pneumonia** | `/api/breathing/analyze` | **30s / 60s Torso Video** *(Dual-ROI: Chest + Abdomen)* | **Zero-Shot** Shake Cancellation + Dual-ROI Optical Flow + PCA + Bandpass (`0.25–1.8 Hz`) + Hilbert Phase Angle (`θ`) | **Projahnmo BD** (`332` videos); **AIR-400** (`400` videos); **WHO IMCI** clips *(Validation, not training)* | `RR (BPM)` vs. WHO IMCI age cutoff + **Phase Angle `θ`** (`In-sync` vs `Chest Indrawing`) + `I:E` + Apnea check |

### Action Priority: What to Actually Build & Download vs. Cite / Q&A Only

Not every paper or dataset in this dossier needs to be downloaded or coded — use this shortlist so nobody wastes time:

| Section | Included Totals | Datasets to **Actually Download & Use** | Datasets to **Skip / Optional** | Papers to **Code From** vs. **Cite / Q&A Only** |
| :--- | :--- | :--- | :--- | :--- |
| **1. Maternal Anemia** | **7 papers** · **2 datasets** *(+ 3 repos)* | **Use BOTH (2/2):** `EYES-DEFY-ANEMIA` (`218` — Sclera WB + India split) & `CP-AnemiC` (`710` — Hb MAE boost) | None *(both are useful)* | **Code from (3):** Suner 2021, Zhao 2024, Collings 2016 · **Cite/Q&A (4):** Dimauro 2023, Wendt 2023, Hossain 2025, Wemyss 2025 |
| **2. Diabetes PPG** | **5 papers** · **3 datasets** *(+ 2 repos)* | **Use 2 of 3:** `VitalDB` (`30s` finger PPG + `preop_dm` — main training) & `PPG-BP` (`219` — fast test + external validation) | **Skip `BIG IDEAs Lab`** *(only 16 non-diabetics — listed only so nobody wastes time on it)* | **Code from (2):** Avram 2020, Elgendi 2018 · **Cite/Q&A (3):** Liang 2018, Abdullah 2026, Sharifi-Heris 2023 |
| **3. Baby Breathing** | **7 papers** · **3 video sets** *(+ 1 repo)* | **Use 2–3 (Validation & Demo only, zero ML training):** **WHO IMCI clips** *(live demo)* + **Projahnmo BD (`332`)** and/or **`AIR-400`** *(RR MAE proof)* | If short on time, pick **either** `Projahnmo BD` **or** `AIR-400` *(Projahnmo BD is stronger for Bangladesh judges)* | **Code from (3):** Huang 2026, Ahani 2024, Yoon 2026 · **Cite/Q&A (4):** Khan 2025, Khan 2022, Foster 2023, CIPM 2024 |

**6-Item Download Shortlist:** `(1) EYES-DEFY-ANEMIA` · `(2) CP-AnemiC` · `(3) VitalDB (30s subset)` · `(4) PPG-BP` · `(5) Projahnmo BD (and/or AIR-400)` · `(6) WHO IMCI clips`.

### Smart Cross-Module Clinical Link (Section 1 → Section 2)
- Lab **HbA1c** assumes red blood cells live ~120 days. In Bangladesh, **Anemia** and **HbE / Thalassemia** traits alter red-blood-cell lifespan and can make HbA1c inaccurate; additionally, WHO guidelines require **75g OGTT** for **pregnant women (GDM)**.
- Because MatriNova stores the mother's Section 1 and Section 2 results in one unified **Local Care Passport**:
  - **Normal Hb + Not Pregnant** → Section 2 recommends confirmatory **HbA1c**.
  - **Anemic / HbE Flagged in Section 1 OR Pregnant** → Section 2 automatically adapts its referral to **75g OGTT / Fasting Blood Glucose**.

### Urgent Frontend Prototype Fix Before Onsite Demo
- Direct URL loads to sub-routes (e.g., `/screen/anemia`) currently return Vercel `404 NOT_FOUND` (missing SPA fallback rewrite), even though in-app navigation from `/` works. Add a 3-line `vercel.json` rewrite (`/(.*) -> /index.html`) before finals.

---

## 1. Section 1 — Maternal Anemia + Bangladesh HbE / Thalassemia Flag (`/api/anemia/analyze`)

### 1.1 Why 5s Eye Photo Beats Fingertip PPG for Anemia in Rural Bangladesh
1. **Immune to Skin Melanin, Calluses, and Mehedi (Henna):** Fingertip PPG passes light through pigmented/calloused skin or henna; the inner lower eyelid (**palpebral conjunctiva**) has zero melanin and exposes capillary blood directly (*Suner 2021* showed accuracy was unaffected by skin tone).
2. **Works on Cheap Smartphones (BDT 0 Hardware):** Requires only visible Red/Green camera channels, not blocked Near-Infrared (NIR) sensors.
3. **Built-in White Reference & 6× Faster:** The white **sclera** acts as an automatic card-free color reference under harsh indoor bulbs or sunlight, and capture takes **5 seconds** instead of 30s.
4. **Open South Asian Training Data:** Public datasets include Indian eye cohorts (`EYES-DEFY-ANEMIA`) closely matching Bangladeshi ocular phenotypes.

### 1.2 Step-by-Step Technical Pipeline
1. **Quality Gate:** Reject blurry frames (Laplacian variance), under/over-exposure, or tiny ROI area before running ML; return actionable retake tip.
2. **Dual-ROI Segmentation:** Use **MediaPipe Face Mesh** eye landmarks (with OpenCV GrabCut/contour refinement inside `LOWER EYELID ALIGNMENT`) to extract:
    - `ROI-A`: **White Sclera** mask (excluding specular glare `V > 0.95, S < 0.08` and eyelashes).
    - `ROI-B`: **Palpebral Conjunctiva** mask (inner lower eyelid).
3. **Card-Free Sclera White-Balance (Von Kries Normalization) + Jaundice Check:**
    - Compute median `(Rs, Gs, Bs)` on the clean sclera mask and apply diagonal channel scaling `C' = C · (Y_s / C_s)` before converting to linearized RGB and CIE `L*a*b*`.
    - **Safety check:** If raw sclera `b*` is unusually high (yellowish), flag possible **scleral icterus / jaundice** (common in hemolytic HbE/thalassemia) and skip forced white-balance distortion.
4. **Interpretable Colorimetry Feature Extraction:**
    - **Erythema Index:** `EI = log(R') − log(G')` (*Collings 2016*)
    - **CIE `L*a*b*` redness (`a*`)**, `a*/b*` ratio, **High-Hue Ratio (`HHR`)** (*Zhao 2024*), red chromaticity `R' / (R' + G' + B')`, and `25th / 50th / 75th` percentiles (mitigating vascular-structure confounding highlighted by *Wemyss 2025*).
5. **Trained Hemoglobin (`Hb`) Regression & Classification:**
    - Train **LightGBM / Ridge** (and benchmark against **MobileNetV3-Small** embeddings) using **strict patient-grouped 5-fold CV** (zero image leakage!).
    - Output `Estimated Hb (g/dL)`, uncertainty band (`± MAE`), and WHO pregnancy tiers: `< 7.0 g/dL` (**Urgent**), `7.0–10.9 g/dL` (**Anemia**), `≥ 11.0 g/dL` (**Normal**).
6. **Bangladesh IDA vs. HbE / Thalassemia Decision Rule (3 UI Questions):**
    - Visual conjunctiva images cannot separate nutritional Iron Deficiency Anemia (IDA) from genetic HbE/thalassemia traits.
    - If `Estimated Hb < 11.0 g/dL` AND (`regular_iron_tablets == Yes` [iron-refractory] OR `long_term_paleness == Yes` OR `family_transfusion_history == Yes`):
        - Emit **`HbE / Thalassemia Screening Flag`** → Recommend **CBC + Hb Electrophoresis / HPLC** before escalating iron dosage.
    - Else if `Estimated Hb < 11.0 g/dL` with all 3 answers `No`:
        - Emit **Suspected Iron-Deficiency Anemia (IDA)** → Recommend **CBC** + standard ANC iron/folic acid counseling.
7. **Visual Explainability for Demo:** Return a debug image overlay showing the detected sclera mask, conjunctiva mask, and before/after white-balance color patch.

### 1.3 Verified Peer-Reviewed Research Papers (Section 1)

| # | Authors & Year | Title & Journal | PMID / DOI | Key Verified Methods & Numbers | Role in MatriNova |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | **Suner et al. (2021)** | *Prediction of anemia and estimation of hemoglobin concentration using a smartphone camera.* PLoS One | [PMID 34260592](https://pubmed.ncbi.nlm.nih.gov/34260592/) · `10.1371/journal.pone.0253495` | `N=344` ED patients (`142` deriv + `202` valid; Hb `4.7–19.6 g/dL`). Card-free palpebral conjunctiva: accuracy `94.4%` (`<7 g/dL`) & `86.0%` (`<9 g/dL`); **unaffected by skin tone**. | Core justification for card-free smartphone conjunctival Hb screening & quality gating. |
| 2 | **Zhao, Suner, Jay et al. (2024)** | *Prediction of anemia in real-time using a smartphone camera processing conjunctival images.* PLoS One | [PMID 38739605](https://pubmed.ncbi.nlm.nih.gov/38739605/) · `10.1371/journal.pone.0302883` | `N=435` ED patients; real-time smartphone RAW + **high-hue ratio (`HHR`)**: overall accuracy `75.4%`, bias `0.10 g/dL`, **`AUC 0.92` (`<7 g/dL`)** & **`AUC 0.90` (`<9 g/dL`)**. | Provides `HHR` feature and supports severe-anemia referral thresholds. |
| 3 | **Collings et al. (2016)** | *Non-Invasive Detection of Anaemia Using Digital Photographs of the Conjunctiva.* PLoS One | [PMID 27070544](https://pubmed.ncbi.nlm.nih.gov/27070544/) · `10.1371/journal.pone.0153286` | Introduced **Erythema Index (`EI`)** (`CV 2.96%`). Proved **palpebral** conjunctiva correlates better with Hb than forniceal and beats clinician gestalt. | Justifies lower-eyelid targeting & `EI` colorimetry feature. |
| 4 | **Dimauro et al. (2023)** | *An intelligent non-invasive system for automated diagnosis of anemia exploiting a novel dataset.* Artif Intell Med | [PMID 36710064](https://pubmed.ncbi.nlm.nih.gov/36710064/) · `10.1016/j.artmed.2022.102477` | Releases public multi-ethnic **Italian + Indian** conjunctiva dataset (*EYES-DEFY-ANEMIA*); RUSBoost achieved robust cross-ethnicity classification. | Primary South Asian-inclusive dataset for training + sclera WB validation. |
| 5 | **Wemyss, Rajendram & Leung (2025)** | *Pitfalls in Using Pallor of the Eye to Detect Anaemia with Digital Cameras.* IEEE EMBC | [PMID 41336428](https://pubmed.ncbi.nlm.nih.gov/41336428/) · `10.1109/EMBC58623.2025.11253991` | Monte-Carlo tissue optics simulation: vessel depth/density/diameter alone can yield similar redness at `2.35` vs `15 g/dL`. | Judge Q&A safeguard: proves why multi-feature colorimetry + WB + triage questions are required. |
| 6 | **Wendt et al. (2023)** | *Thalassemia and hemoglobinopathy prevalence in a community-based sample in Sylhet, Bangladesh.* Orphanet J Rare Dis | [PMID 37468973](https://pubmed.ncbi.nlm.nih.gov/37468973/) · `10.1186/s13023-023-02821-3` | Rural Sylhet (`n=900` women, `n=395` children): **11% of women & 10% of children** carry an inherited blood disorder (`7%`/`5%` α-thal, `2–3%` β-thal & HbE). | Clinical epidemiology justifying Bangladesh-specific hemoglobinopathy screening. |
| 7 | **Hossain et al. (2025)** | *Thalassemia in Bangladesh: progress, challenges, and a strategic blueprint for prevention.* Orphanet J Rare Dis | [PMID 40640823](https://pubmed.ncbi.nlm.nih.gov/40640823/) · `10.1186/s13023-025-03744-x` | Nationwide carrier rate **`10.9–13.3%`** (`17–22M` carriers); **HbE-Beta Thalassemia** causes most transfusion-dependent cases; `74%` out-of-pocket burden. | Directly justifies MatriNova's 3 triage questions + `HbE / Thalassemia Flag`. |

### 1.4 Public Datasets & Open-Source Codebases (Section 1)

| Resource | Type | Exact Size & Contents | Direct Access / Link | How We Use It |
| :--- | :--- | :--- | :--- | :--- |
| **EYES-DEFY-ANEMIA** | Dataset **[MUST USE]** | **218 patients** (**95 India** + **123 Italy**); full eye *(includes sclera)* + segmented conjunctiva + lab Hb (g/dL), age, sex | Kaggle (`EYES-DEFY-ANEMIA`, ~666 MB): <https://www.kaggle.com/datasets> (Paper: [PMID 36710064](https://pubmed.ncbi.nlm.nih.gov/36710064/)) | Train/test **Sclera White-Balance** + Hb model on South Asian (India) split. |
| **CP-AnemiC** | Dataset **[MUST USE]** | **710 pediatric patients** (Ghana, 6–59 mo); cropped conjunctiva photos + lab Hb (g/dL) | Mendeley Data: <https://doi.org/10.17632/m53vz6b7fx.1> | Expand training/benchmarking for continuous Hb MAE & anemia AUC. |
| **Pai-88/pallor-hb** | **[REFERENCE CODE]** | Reproducibility scripts + **patient-level data-leakage audit** for CP-AnemiC | <https://github.com/Pai-88/pallor-hb> | Adopt strict patient-grouped splits so zero leakage occurs. |
| **Bhagyansh07/hemolux** | **[REFERENCE CODE]** | Smartphone conjunctiva Hb screening + ONNX inference + skin-tone fairness audit | <https://github.com/Bhagyansh07/hemolux> | Reference for fairness auditing & ONNX deployment. |
| **sagnikgh1899/sHEMO** | **[REFERENCE CODE]** | Conjunctiva ROI extraction (FANIAD) + color spectroscopy pipeline | <https://github.com/sagnikgh1899/sHEMO> | Reference for automated lower-eyelid ROI masking. |

#### Additional Section 1 Datasets / Notes *(Team Log — Add Future Finds Here)*
| Dataset / Paper Name | Link | Sample Size & Labels | Status / Notes |
| :--- | :--- | :--- | :--- |
| *Example: Local Clinic Validation Set* | *TBD* | *TBD* | *Add new datasets found during build here* |

---

## 2. Section 2 — Diabetes & GDM Risk via 30s Smartphone PPG (`/api/ppg/analyze`)

### 2.1 Scientific Positioning & Judge-Proof Truth
- **What Section 2 detects:** **Diabetes / GDM Risk Tier (`Low / Moderate / High Risk`)**, NOT a fake exact lab `HbA1c %` or live mg/dL finger-prick glucose number.
- **Why not exact `HbA1c %` from a phone?** Standard smartphone cameras have broad RGB filters, block Near-Infrared (`>700 nm`) via IR-cut filters, and use 8-bit quantization — even a 2026 hospital camera CNN (*Abdullah 2026*) had `±1.081%` HbA1c MAE (wider than the entire `5.6% → 6.5%` clinical gap), and no large open PPG dataset provides diabetic `HbA1c %` labels.
- **Why fingertip PPG DOES work for Diabetes Risk:** Chronic hyperglycemia stiffens microvasculature (flattening the **dicrotic notch**, shifting 2nd-derivative **APG stiffness ratios**) and reduces parasympathetic **HRV (`RMSSD`)**. *Avram et al. (Nature Medicine, 2020)* validated this across `61,000+` people (`AUC 0.77` PPG-only → **`AUC 0.83`** fused with Age + BMI).
- **Why refer for `HbA1c / OGTT` instead of a glucometer?** A finger-prick glucometer gives a 1-second meal-dependent snapshot (and requires ongoing strips/needles); `HbA1c` measures 3-month glycemic control and `75g OGTT` is required to diagnose GDM in pregnancy.
- **How `.mp4` Video Matches 1D Waveform Datasets:** A 30s fingertip video at `30 fps` = `900` frames → averaging the Red channel per frame yields a **`30 Hz` 1D PPG waveform** identical in format to `VitalDB` / `PPG-BP` downsampled to `30 Hz`!

### 2.2 Step-by-Step Technical Pipeline
1. **Video-to-1D PPG Extraction:** Read 30s fingertip video (`~30 fps`), compute per-frame mean **Red** (primary pulsatile wave), **Green**, and **Blue** channels; verify finger-on-flash contact (high Red, low Blue, low clipping ratio).
2. **Preprocessing:** Apply zero-phase 4th-order Butterworth bandpass filter (`0.5–8.0 Hz`) + detrending (Asymmetric Least Squares / high-pass baseline removal).
3. **Real Signal Quality Index (`SQI`, 0–100%):** Detect systolic peaks, align individual heartbeats to compute an **ensemble-averaged beat template**, and score SQI using mean beat-to-template Pearson correlation + skewness/perfusion index. If `SQI < 60%`, return `Low` and prompt retake.
4. **Physiological Biomarkers (Matching Prototype Readouts):**
    - **Heart Rate (`HR`, BPM)** and **HRV (`RMSSD`, `SDNN`, `pNN50` in ms)** from outlier-filtered inter-beat intervals.
    - **Vascular Morphology (Ensemble Beat + 1st/2nd Derivatives VPG/APG):** APG `b/a` arterial stiffness ratio, Aging Index `(b − c − d − e) / a`, Reflection Index (diastolic/systolic amplitude ratio), Crest Time, Dicrotic Notch prominence, plus optional normalized Red/Green `AC/DC` ratio `(AC_R/DC_R) / (AC_G/DC_G)`.
5. **Trained Risk Classifier + South Asian Clinical Fusion:**
    - Train **LightGBM / Regularized Logistic Regression** on **`VitalDB`** (`30s` finger PPG windows at `30 Hz` with `preop_dm` labels) using subject-level stratified CV, and **externally validate** pulse-morphology transfer on **`PPG-BP`** (`219` subjects, `38` diabetic).
    - Fuse `P_PPG` with Step 1 South Asian clinical priors (**Age**, **South Asian BMI `<23` / `23–27.4` / `≥27.5`**, **Pregnancy/GDM**, **Family History**) and benchmark against a **Clinical-Only baseline** to prove PPG adds real lift!
6. **Adaptive Referral Output:** Return `Low / Moderate / High Risk` + `SQI`, `HR`, `RMSSD`, clean PPG waveform points, and adaptive referral (**`HbA1c`** by default, switching automatically to **`75g OGTT`** if pregnant or flagged Anemic/HbE in Section 1).

### 2.3 Verified Peer-Reviewed Research Papers (Section 2)

| # | Authors & Year | Title & Journal | PMID / DOI | Key Verified Methods & Numbers | Role in MatriNova |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | **Avram et al. (2020)** | *A digital biomarker of diabetes from smartphone-based vascular signals.* Nature Medicine | [PMID 32807931](https://pubmed.ncbi.nlm.nih.gov/32807931/) · `10.1038/s41591-020-1010-5` | `53,870` primary + `7,806` contemporary + `181` clinic cohorts. Smartphone PPG DNN: `AUC 0.766 / 0.740` alone → **`AUC 0.830`** with age, sex, race, BMI; correlated with HbA1c (`p ≤ 0.001`). | Core scientific foundation & justification for PPG + Step 1 clinical fusion. |
| 2 | **Abdullah et al. (2026)** | *Camera-based HbA1c estimation using remote photoplethysmography: development, independent evaluation, and baseline comparator analysis.* Front Digit Health | [PMID 43061261](https://pubmed.ncbi.nlm.nih.gov/43061261/) · `10.3389/fdgth.2026.1978726` | `N=254` prospective hospital cohort: CNN MAE `1.081%` vs `1.237%` demographics-only (`p=0.008–0.042`); exposed **webcam-to-smartphone domain shift** (`AUROC 1.000`). | Explains why we avoid claiming exact `% HbA1c`, enforce SQI, and compare against a demographics-only baseline. |
| 3 | **Liang, Chen, Liu & Elgendi (2018)** | *A new, short-recorded photoplethysmogram dataset for blood pressure monitoring in China.* Scientific Data | [PMID 29485624](https://pubmed.ncbi.nlm.nih.gov/29485624/) · `10.1038/sdata.2018.20` | Open Figshare dataset: **`219` subjects** (`657` segments, ages `20–89`) with **diabetes** & hypertension records for PPG SQI and non-invasive screening. | Clean, lightweight external benchmark dataset for pulse morphology. |
| 4 | **Elgendi, Liang & Ward (2018)** | *Toward Generating More Diagnostic Features from Photoplethysmogram Waveforms.* Diseases | [PMID 29534495](https://pubmed.ncbi.nlm.nih.gov/29534495/) · `10.3390/diseases6010020` | Standardizes PPG & 2nd-derivative APG feature definitions (systolic/diastolic peaks, dicrotic notch, `a–e` waves) for global health apps. | Exact mathematical definitions for our waveform feature extractor. |
| 5 | **Sharifi-Heris et al. (2023)** | *Heart Rate Variability and Pregnancy Complications: Systematic Review.* Interact J Med Res | [PMID 37276013](https://pubmed.ncbi.nlm.nih.gov/37276013/) · `10.2196/44430` | PRISMA review (`12` studies, `N=6,656`): resting HRV alone did **not** show independent GDM evidence across heterogeneous studies. | Enforces honest GDM framing: `RMSSD` is fused with PPG vascular stiffness + South Asian BMI/family history. |

### 2.4 Public Datasets & Open-Source Codebases (Section 2)

| Resource | Type | Exact Size & Contents | Direct Access / Link | How We Use It |
| :--- | :--- | :--- | :--- | :--- |
| **VitalDB** *(PhysioNet / SNU)* | Dataset **[MUST USE]** | **6,388 clinical cases**; continuous fingertip PPG (`SNUADC/PLETH`) + **`preop_dm`** diabetes label, age, sex, BMI | Portal: <https://vitaldb.net/> · Cases CSV: <https://api.vitaldb.net/cases> · `pip install vitaldb` | Slice balanced `30s` finger PPG windows (`30 Hz`) to train **both 30s HRV (`RMSSD`) + Pulse Morphology + Age/BMI**. |
| **PPG-BP Database** *(Liang 2018)* | Dataset **[MUST USE]** | **219 subjects** (`657` `2.1s` segments at `1 kHz`); **`38` confirmed diabetics** + age, sex, BMI, HR | Figshare: <https://doi.org/10.6084/m9.figshare.5459299> | Fast initial prototyping + **independent external validation** of pulse-shape diabetes features. |
| **BIG IDEAs Lab** *(Exploratory Only)* | Dataset **[SKIP — EXPLORATORY ONLY]** | `16` adults (`35–65 yrs`, wristband BVP `64 Hz`, HbA1c `5.2–6.4%`, **no `≥6.5%` diabetics**) | PhysioNet: <https://physionet.org/> (search `BIG IDEAs Lab Glycemic Variability`) | Skip for main build — listed only so teammates don't waste time on it. |
| **Spidy104/PPG_DIABETES_CLASSIFICATION** | **[REFERENCE CODE]** | Open PPG preprocessing, feature extraction & diabetes classification pipeline | <https://github.com/Spidy104/PPG_DIABETES_CLASSIFICATION> | Reference implementation for PPG preprocessing & ML baselines. |
| **chirathyh/ClardiaResearch** | **[REFERENCE CODE]** | Short-recorded PPG + physiological features for Type 2 Diabetes prediction | <https://github.com/chirathyh/ClardiaResearch> | Reference for `PPG-BP` diabetes feature engineering. |

#### Additional Section 2 Datasets / Notes *(Team Log — Add Future Finds Here)*
| Dataset / Paper Name | Link | Sample Size & Labels | Status / Notes |
| :--- | :--- | :--- | :--- |
| *Example: Type-2 Diabetes Dataset Bangladesh (Mendeley)* | <https://data.mendeley.com/> | *1,000+ tabular clinical T2D records* | *Optional South Asian clinical risk-prior calibration* |

---

## 3. Section 3 — Baby Breathing, Chest Indrawing & Pneumonia (`/api/breathing/analyze`)

### 3.1 Why Zero-Shot Classical CV + DSP Works Here (No ML Training Needed)
- Unlike Hb colorimetry or diabetic arterial stiffness, **infant breathing is direct physical motion**.
- **Zero-shot** means our algorithm works immediately using physics/math (Optical Flow + Bandpass Filter + Peak/FFT Counting + Hilbert Phase Angle) with **zero supervised training data**.
- We still use **public pediatric respiratory video datasets** strictly for **quantitative validation (`MAE < 3 bpm`) and live WHO IMCI demo proof** on stage!

### 3.2 Step-by-Step Technical Pipeline
1. **Camera-Shake Stabilization + Macro-Motion Gating:**
    - Compute global background motion outside the torso ROIs (border optical flow or ECC affine alignment) and subtract it to remove handheld phone tremor.
    - Detect large body-movement bursts (crying, kicking, camera jump) → pause measurement / flag artifact windows and reduce `SQI` (matching the prototype's motion-pause behavior).
2. **Dual-ROI Optical Flow (`ROI-1: Lower Chest`, `ROI-2: Abdomen`):**
    - Compute dense **Farneback Optical Flow** (or tracked Lucas-Kanade points) inside both viewfinder guide boxes.
    - Project 2D `(dx, dy)` flow vectors onto the **dominant 1st Principal Component (PCA)** per ROI (making measurement invariant to phone tilt/angle), integrate displacement, and apply a 4th-order Butterworth bandpass filter (`0.25–1.8 Hz` = `15–108 breaths/min`).
3. **Respiratory Rate (`BPM`) & `SQI`:**
    - Compute RR via **two independent estimators**: (a) **Welch Power Spectral Density (PSD)** peak frequency and (b) **prominence-filtered time-domain peak intervals** (`scipy.signal.find_peaks`).
    - Combine spectral SNR + Welch-vs-Peak agreement into `SQI (0–100%)`.
    - Apply **WHO IMCI fast-breathing age cutoffs** (pulled from the active baby profile): `< 2 months: ≥ 60 BPM`, `2–11 months: ≥ 50 BPM`, `12–59 months: ≥ 40 BPM`.
4. **Chest Indrawing Phase Angle (`θ`):**
    - Compute instantaneous phase of `x_chest(t)` and `x_abd(t)` via the **Hilbert Transform** (`scipy.signal.hilbert`): `θ = median | wrap( arg(H(x_chest)) − arg(H(x_abd)) ) |` over high-coherence breathing windows (`coherence > 0.6`).
    - Classify synchrony: **`< 45°`** = Normal In-sync (e.g., `8°`), **`45°–110°`** = Borderline / Mixed, **`> 110°`** = **Paradoxical Breathing / Lower Chest Indrawing Alert** (e.g., `170°`).
5. **I:E Ratio, Apnea Pause (`>15s`) & `60s WHO Standard` Toggle:**
    - Measure median rise time (inspiration) vs. fall time (expiration) for `I:E` ratio (e.g., `1:1.5`).
    - Flag apnea pause if sliding RMS breathing amplitude drops below noise floor for `> 15s` while macro-motion is low.
    - Add a **`30s Quick / 60s WHO Standard`** toggle in the UI so CHWs and clinical judges can run full 1-minute WHO-compliant counts when desired.

### 3.3 Verified Peer-Reviewed Research Papers (Section 3)

| # | Authors & Year | Title & Journal | PMID / DOI | Key Verified Methods & Numbers | Role in MatriNova |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | **Khan et al. / Projahnmo (2025)** | *Evaluating the performance of an automated respiratory rate counter in detecting fast breathing pneumonia in children using a reference video expert panel.* BMC Digit Health | [PMID 40969717](https://pubmed.ncbi.nlm.nih.gov/40969717/) · `10.1186/s44247-025-00175-3` | **Bangladesh** (`N=339`, `0–59 mo`): automated counter (ChARM) vs. **Video Expert Panel (VEP)** reached `95.8%` sens / `93.5%` spec (`κ=0.86`), median `66 s`, `68.1%` within `±2 bpm`, but failed in ~1 in 8 hard cases. | Anchors MatriNova in Bangladesh IMCI reality & justifies `BDT 0` phone camera + `60s` mode. |
| 2 | **Khan et al. (2022)** | *Developing a video expert panel as a reference standard to evaluate respiratory rate counting in paediatric pneumonia diagnosis.* BMJ Open | [PMID 36379660](https://pubmed.ncbi.nlm.nih.gov/36379660/) · `10.1136/bmjopen-2022-067389` | Dhaka & Sylhet protocol defining Video Expert Panel (`±2 bpm` agreement) for pediatric pneumonia diagnostics. | Defines our `±2 bpm` / `<3 bpm MAE` validation protocol. |
| 3 | **Huang et al. (2026)** | *Camera-Based Respiratory Imaging System for Monitoring Infant Thoracoabdominal Patterns of Respiration.* IEEE JBHI | [PMID 39418142](https://pubmed.ncbi.nlm.nih.gov/39418142/) · `10.1109/JBHI.2024.3482569` | Uses **optical flow** on RGB video to compare **infant chest vs. abdominal motion** and classify synchronous vs. asynchronous respiration (`N=44` infants: `70%` sens, `80.21%` spec). | Direct architectural match to `ROI-1 Lower Chest` + `ROI-2 Abdomen` + `PHASE`. |
| 4 | **Ahani et al. (2024)** | *Video-Based Respiratory Rate Estimation for Infants in the NICU.* IEEE JTEHM | [PMID 39559825](https://pubmed.ncbi.nlm.nih.gov/39559825/) · `10.1109/JTEHM.2024.3488523` | `N=13` NICU infants (`19–25` 1-min clips each): Eulerian Video Magnification + adaptive peak threshold handled dark lighting & swaddling (`ICC 0.91` manual / `0.88` auto ROI). | Supports low-light preprocessing & adaptive peak detection. |
| 5 | **Yoon (2026)** | *Participant-level cross-fit ensemble disagreement for reliability-aware vision-based infant respiratory-rate estimation.* Med Eng Phys | [PMID 42981606](https://pubmed.ncbi.nlm.nih.gov/42981606/) · `10.1088/1873-4030/aebd9a` | Evaluated `AIR-125 / AIR-400` (`15` infants, `374` ~60s clips): rejecting the lowest-confidence 30% of clips dropped MAE from `3.62–4.00` to **`2.00–2.27 bpm`**. | Proves quality gating (`SQI`) reliably keeps MAE below our `<3 bpm` target. |
| 6 | **Foster, Smith & Ellwein Fix (2023)** | *Thoracoabdominal asynchrony in a virtual preterm infant: computational modeling and analysis.* AJP Lung | [PMID 37338113](https://pubmed.ncbi.nlm.nih.gov/37338113/) · `10.1152/ajplung.00123.2022` | Mechanistically links compliant infant chest wall & airway loading to increased **phase angle (`θ`)** and falling tidal volume. | Explains the respiratory physics behind `8°` vs `170°` phase angle. |
| 7 | **CIPM Study Group (2024)** | *Understanding the outcome and management of children aged 2-59 months with chest indrawing pneumonia.* BMJ Open | [PMID 38904143](https://pubmed.ncbi.nlm.nih.gov/38904143/) · `10.1136/bmjopen-2024-084350` | Multi-country LMIC cohort (`N=310/site`) aligned with WHO IMCI outpatient chest-indrawing pneumonia management (`2–59 mo`). | Aligns referral wording with current WHO IMCI guidelines. |

### 3.4 Public Validation Datasets & Open-Source Codebases (Section 3)

| Resource | Type | Exact Size & Contents | Direct Access / Link | How We Use It |
| :--- | :--- | :--- | :--- | :--- |
| **Bangladesh Under-5 Chest-Wall Video Dataset** *(Projahnmo / Edinburgh, 2026)* | Validation Dataset **[MUST USE]** | **332 clinical ~60s videos** of children `<5 yrs` chest wall movements scored by a Video Expert Panel | Paper: <https://doi.org/10.1186/s13104-026-07677-x> · Host: <https://data.mendeley.com/> | **Gold-standard Bangladesh validation** for RR MAE & `±2 bpm` agreement! |
| **AIR-400 / AIR-125** | Validation Dataset **[OPTIONAL]** | **400 infant videos** with frame-by-frame respiration waveforms + ROI detectors & checkpoints | GitHub: <https://github.com/michaelwwan/air-400> | Secondary optical-flow RR benchmark across infant positions & lighting (optional if Projahnmo BD is used). |
| **WHO IMCI Clinical Training Videos** | Demo Clips **[MUST USE]** | Standardized pediatric clips showing **normal breathing, fast breathing, and lower chest indrawing** | WHO: <https://www.who.int/> (Search: `WHO IMCI training video chest indrawing`) | Upload directly into MatriNova's `WHO ভিডিও আপলোড` tab to demo live `170°` indrawing detection! |
| **brycedrennan/eulerian-magnification** | **[REFERENCE CODE]** | Python Eulerian Video Magnification (`0.4–3 Hz` bandpass) | <https://github.com/brycedrennan/eulerian-magnification> | Optional motion-amplification fallback for faint/swaddled infant breathing. |

#### Additional Section 3 Datasets / Notes *(Team Log — Add Future Finds Here)*
| Dataset / Video Source | Link | Sample Size & Labels | Status / Notes |
| :--- | :--- | :--- | :--- |
| *Example: Custom Team Test Clips* | *TBD* | *TBD* | *Add new test clips or validation benchmarks here* |

---

## 4. Engine-First Execution Plan, Deployment & Judge Q&A

### 4.1 Engine-First Build Methodology & Function Contracts
Build and validate the **3 standalone AI/CV/DSP engines first** (proving real accuracy on public datasets before touching UI glue), then wrap them in FastAPI and connect to the existing React 19 PWA (**do NOT rebuild the frontend in Flutter/React Native**):

1. **Order of Build:**
    - **Phase A — Engine 3 (`breathing_engine.py`):** Fastest win (zero ML training). Validate optical flow + Hilbert Phase Angle (`θ`) directly on `Projahnmo BD` / `AIR-400` / `WHO IMCI` clips.
    - **Phase B — Engine 1 (`anemia_engine.py` + `anemia_model.joblib`):** Build Sclera WB + colorimetry extractor; train & cross-validate on `EYES-DEFY-ANEMIA` + `CP-AnemiC`.
    - **Phase C — Engine 2 (`ppg_engine.py` + `ppg_model.joblib`):** Extract `30 Hz` PPG/APG + HRV features from `VitalDB` `30s` windows; train & externally validate on `PPG-BP`.
    - **Phase D — Thin FastAPI Wrapper & PWA Integration (`backend/` + `frontend/`):** Expose the 3 engines via FastAPI (~50 lines of router glue), deploy to Hugging Face Spaces, fix Vercel SPA `404` rewrite, and wire `LIVE` mode + visual overlays + `60s WHO` toggle + `Anemia/HbE → OGTT` Care Passport link.
2. **Clean Standalone Python Contracts (Write Engines to This Exact Signature From Day 1):**

```python
analyze_anemia(image_path, regular_iron, long_term_paleness, family_transfusion) -> dict
analyze_ppg(video_path, age, bmi_class, is_pregnant, family_diabetes, anemia_flag) -> dict
analyze_breathing(video_path, baby_age_months) -> dict
```

### 4.2 Paper-to-Model Adaptation, Ablation Study & Hosting Blueprint

We do **not** have to guess between classical ML and Deep Learning (CNN): huge CNNs (e.g., *Avram 2020*'s 39-layer CNN) need `50,000+` patients and overfit small datasets, whereas **lightweight CNNs** train in `1–3 min` on our **RTX 3050 GPU**. So we benchmark **Feature ML vs. Lightweight CNN vs. Hybrid** and ship whichever wins cross-validation:

| Engine | Classical / Feature ML Baseline | Lightweight Deep Learning (CNN) | Winning Hybrid / Ship Decision |
| :--- | :--- | :--- | :--- |
| **Engine 1: Anemia** (`928` eye images) | Sclera WB + Colorimetry (`EI`, `L*a*b*`, `HHR`) + **LightGBM / Ridge** | Pretrained **`MobileNetV3-Small` / `EfficientNet-B0` CNN** *(transfer learning)* | **Hybrid Fusion:** Concatenate CNN embeddings + Sclera Colorimetry features under strict patient-grouped CV. |
| **Engine 2: Diabetes PPG** (`VitalDB` + `PPG-BP`) | **Clinical-Only** baseline vs. Elgendi 2018 APG stiffness + `30s` HRV (`RMSSD`) + **LightGBM / LogReg** | **Compact 1D-CNN / Mini-ResNet** directly on the `30 Hz` raw PPG wave *(scaled-down Avram 2020)* | **Benchmark & Ensemble:** Ship highest subject-level CV ROC-AUC (`Clinical` vs `LightGBM` vs `1D-CNN` vs `Ensemble`) + external `PPG-BP` check. |
| **Engine 3: Baby Breathing** (Optical Flow) | **Zero-Shot Dual-ROI Optical Flow + PCA + Hilbert Phase Angle (`θ`) + SQI gating** | *(Optional only: pretrained MediaPipe/YOLO torso ROI detector to auto-place chest/abdomen boxes)* | **Zero-Shot Physics Wins:** Keep classical CV/DSP for RR & `θ` — 100% explainable, zero overfitting, fast on CPU. |

**Training & Deployment Environments:**

- **Training / Benchmarking:** **Local Laptop** (`i5-12450H`, `16 GB RAM`, `RTX 3050 GPU`: `< 15s` LightGBM, `~1–3 min` lightweight CNNs) — plus optional **Kaggle / Google Colab** only for fast dataset fetching (`EYES-DEFY-ANEMIA` or `VitalDB` slices).
- **Cloud Hosting:** **Vercel** (Frontend React 19 PWA — HTTPS required by Android Chrome for camera + torch) + **Hugging Face Spaces** (FastAPI Docker — free `16 GB RAM`, `2 vCPU`, HTTPS).
- **Onsite Hackathon Backup:** Local `uvicorn` on laptop + Phone Hotspot + `cloudflared` HTTPS tunnel (pasted into MatriNova Settings `Server Base URL`).

### 4.3 4-Person Team Split (Team Sleepy Pandas)

| Owner | Primary Deliverable | Key Validation Target to Put on Final Slide |
| :--- | :--- | :--- |
| **Member 1 (CV — Anemia)** | `anemia_engine.py` + `EYES-DEFY-ANEMIA` & `CP-AnemiC` training + Sclera WB + Debug Mask Overlay | Patient-grouped CV `Hb MAE (g/dL)` + ROC-AUC at `<7 / <9 / <11 g/dL` + Bangladesh HbE flag demo |
| **Member 2 (DSP/ML — PPG)** | `ppg_engine.py` + `VitalDB` (`30s` windows) training + `PPG-BP` external validation + South Asian Clinical Fusion | Subject-level CV ROC-AUC (`Clinical-Only` vs `PPG-Only` vs `PPG + Clinical`) + live waveform & beat template |
| **Member 3 (CV/DSP — Breathing)** | `breathing_engine.py` + Dual-ROI Optical Flow + Hilbert Phase Angle (`θ`) + `SQI` motion gating | `RR MAE (< 3 bpm)` & `±2 bpm` agreement on Bangladesh Projahnmo / `AIR-400` + live WHO IMCI chest-indrawing clip |
| **Member 4 (Full-Stack & Integration)** | FastAPI Gateway + HF Spaces Docker deploy + connect React PWA (`DEMO`/`LIVE` toggle) + fix Vercel `404` rewrite + `60s WHO` option + Care Passport link | End-to-end `< 3 min` live workflow + Bengali TTS + Print/Share Referral Slip |

### 4.4 Top 5 Hackathon Judge Q&A Cheat Sheet
1. **Why eye photo instead of fingertip PPG for Anemia?**  
   Inner lower eyelid has zero melanin, zero calluses, zero henna interference, works with visible RGB on cheap Android phones, and provides the white sclera for card-free lighting normalization.
2. **Why doesn't Section 2 output an exact `HbA1c %` number?**  
   Phone cameras block Near-Infrared (`>700 nm`) and have 8-bit quantization; even 2026 camera rPPG research has `±1.08%` error (wider than the `5.6–6.5%` diagnostic gap). Following *Nature Medicine* (Avram 2020), we output vascular/HRV Diabetes Risk + refer for official `HbA1c` or `OGTT`.
3. **Why refer for `HbA1c / OGTT` when glucometers exist?**  
   Random finger-prick glucometers only reflect a 1-second meal snapshot and require recurring test strips/needles; MatriNova screens at **BDT 0 per scan** and adapts automatically to `75g OGTT` when the mother is pregnant or flagged Anemic/HbE.
4. **Why doesn't Section 3 train a deep neural network from scratch?**  
   Breathing is direct physical oscillation — Dual-ROI Optical Flow + Bandpass + Welch/Peak RR + Hilbert Phase Angle (`θ`) is explainable, runs offline zero-shot without black-box overfitting, and is quantitatively validated on real Bangladesh pediatric videos (`Projahnmo`) and `AIR-400`.
5. **What about the 30s capture vs. WHO 1-minute breathing count?**  
   The prototype keeps a fast 30s demo mode with an explicit clinical scope disclaimer AND adds a **`60s WHO Standard`** toggle for field compliance.

### 4.5 How Any Teammate Can Update & Rebuild This PDF
Whenever the team discovers a new dataset, records new validation metrics, or adjusts an algorithm:
1. Open `MATRINOVA_MASTER_PLAN.md` and edit the relevant section or **"Additional Datasets / Notes"** table.
2. Run one command in `c:\Users\JONY\Documents\Matrinova`:

```powershell
python build_pdf.py
```

This immediately regenerates `MATRINOVA_MASTER_PLAN.pdf` with updated clickable links, clean tables, and MatriNova branding.
