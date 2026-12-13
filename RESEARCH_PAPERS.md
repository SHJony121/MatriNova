# MatriNova — Verified Peer-Reviewed Research Dossier & Technical Planning Guide

**Team Sleepy Pandas · University of Dhaka | BRAC Aethermind Hackathon (Top 40)**  
**Prototype URL:** `https://matri-nova-93xv50j2f-shamiunferdous.vercel.app`

> **PubMed / NCBI Attribution & License Notice:**  
> Bibliographic metadata, PMIDs, DOIs, and abstracts in this dossier were retrieved via NCBI PubMed (`pubmed-database` skill). Please review the NCBI/PubMed terms and disclaimers at <https://pubmed.ncbi.nlm.nih.gov/disclaimer/> and <https://www.ncbi.nlm.nih.gov/home/about/policies/>, and always verify the individual copyright/license terms of each paper before redistributing full texts or derivative assets.

---

## Summary Comparison Matrix (3 Modules)

| MatriNova Module | Backend Endpoint | Primary Anchor Papers (PMID) | Open Datasets / Benchmarks | Key Evaluation & Safety Targets |
| :--- | :--- | :--- | :--- | :--- |
| **1. Maternal Anemia (5s Eye)** | `/api/anemia/analyze` | Suner 2021 (`34260592`), Zhao 2024 (`38739605`), Collings 2016 (`27070544`), Dimauro 2023 (`36710064`), Wemyss 2025 (`41336428`), Wendt 2023 (`37468973`), Hossain 2025 (`40640823`) | **EYES-DEFY-ANEMIA** (Italy + India cohorts); **CP-AnemiC** (710 pediatric subjects) | Patient-grouped CV (zero leakage); Hb regression MAE & ROC-AUC at `<7` / `<9` / `<11 g/dL`; Sclera WB + **HbE/Thalassemia carrier flag** |
| **2. Diabetes & GDM Risk (30s PPG)** | `/api/ppg/analyze` | Avram 2020 (`32807931`), Abdullah 2026 (`43061261`), Liang 2018 (`29485624`), Elgendi 2018 (`29534495`), Sharifi-Heris 2023 (`37276013`) | **PPG-BP Database** (Figshare `10.6084/m9.figshare.5459299`, 219 subjects / 657 segments, diabetes & HTN labels) | Subject-level ROC-AUC (PPG-only vs. PPG + South Asian clinical intake); SQI gating; HR & RMSSD extraction; **non-diagnostic HbA1c / OGTT triage** |
| **3. Baby Breathing & Pneumonia (30s Video)** | `/api/breathing/analyze` | Khan/Projahnmo 2025 (`40969717`), Khan 2022 (`36379660`), Huang 2026 (`39418142`), Ahani 2024 (`39559825`), Yoon 2026 (`42981606`), Foster 2023 (`37338113`), CIPM 2024 (`38904143`) | **AIR-125 / AIR-400** infant respiration benchmark; **WHO IMCI** clinical training videos | RR MAE `< 3 bpm` (`±2 bpm` agreement); Thoraco-abdominal phase angle ($\theta$) chest indrawing separation; `60s WHO` mode option |

---

## Section 1: Maternal Anemia + Bangladesh HbE / Thalassemia Flag (`/api/anemia/analyze`)

### 1.1 Suner et al. (2021) — *PLOS ONE*
- **Citation:** Suner S, Rayner J, Ozturan IU, Hogan G, Meehan CP, Chambers AB, et al. *Prediction of anemia and estimation of hemoglobin concentration using a smartphone camera.* PLoS One. 2021;16(7):e0253495.
- **PMID:** [34260592](https://pubmed.ncbi.nlm.nih.gov/34260592/) | **DOI:** `10.1371/journal.pone.0253495`
- **Methods & Verified Findings:**
  - Prospective ED study in 2 phases: **Phase 1 derivation ($n = 142$)** and **Phase 2 validation ($n = 202$)**, total **$N = 344$ patients** (lab Hb range `4.7–19.6 g/dL`, mean `12.5 g/dL`).
  - Extracted image-based color parameters from a palpebral conjunctiva ROI using stepwise regression to predict estimated hemoglobin ($\text{HB}_c$).
  - **Phase 1:** Slope `1.07` (95% CI `0.98–1.15`, $p < 0.001$); anemia accuracy `82.9%`, sensitivity `90.7%`, specificity `73.3%`.
  - **Phase 2:** Accuracy `72.6%`, sensitivity `72.8%`, specificity `72.5%`.
  - **Transfusion thresholds:** Accuracy **`94.4%`** for Hb `< 7 g/dL` and **`86.0%`** for Hb `< 9 g/dL`; results were **unaffected when separated by skin tone**, and higher-quality images had smaller bias trends.
- **Mapping to MatriNova:** Validates card-free smartphone conjunctival screening, proves strong accuracy at severe/urgent anemia thresholds (`<7.0 g/dL` tier in MatriNova UI), and motivates explicit image-quality gating before running inference.

### 1.2 Zhao, Suner, Jay et al. (2024) — *PLOS ONE*
- **Citation:** Zhao L, Vidwans A, Bearnot CJ, Rayner J, Lin T, Baird J, et al. *Prediction of anemia in real-time using a smartphone camera processing conjunctival images.* PLoS One. 2024.
- **PMID:** [38739605](https://pubmed.ncbi.nlm.nih.gov/38739605/) | **DOI:** `10.1371/journal.pone.0302883`
- **Methods & Verified Findings:**
  - Prospective study of **$N = 435$ ED patients** using a self-contained real-time smartphone app capturing bilateral palpebral conjunctivae in **RAW format** and computing **tissue surface high-hue ratio**.
  - Overall anemia accuracy: **`75.4%`** (95% CI `71.3–79.4%`); Bland-Altman bias `0.10 g/dL` (limits of agreement `-4.73` to `4.93 g/dL`).
  - **AUC maximized at transfusion thresholds:** **`AUC = 0.92`** for `< 7 g/dL` and **`AUC = 0.90`** for `< 9 g/dL`.
- **Mapping to MatriNova:** Directly supports MatriNova's "5s Eye" real-time pipeline and explains why severe anemia triage (`<7.0 g/dL`) is clinically reliable while milder borderline anemia (`<11.0 g/dL`) requires confirmatory CBC referral rather than standalone diagnosis.

### 1.3 Collings et al. (2016) — *PLOS ONE*
- **Citation:** Collings S, Thompson O, Hirst E, Goossens L, George A, Weinkove R. *Non-Invasive Detection of Anaemia Using Digital Photographs of the Conjunctiva.* PLoS One. 2016.
- **PMID:** [27070544](https://pubmed.ncbi.nlm.nih.gov/27070544/) | **DOI:** `10.1371/journal.pone.0153286`
- **Methods & Verified Findings:**
  - Evaluated consumer camera and **smartphone rear-facing camera (iPhone 5S)** photographs of the eye conjunctiva in ambient lighting, computing the **Conjunctival Erythema Index (EI)**.
  - EI was highly reproducible (average coefficient of variation **`2.96%`**) and **palpebral conjunctiva EI** correlated more strongly with Hb than forniceal conjunctiva.
  - Sensitivity/specificity for anemia (`Hb < 110 g/L` = `< 11.0 g/dL`) on compact camera: `93%/78%` (training) and `57%/83%` (internal validation); smartphone yielded comparable results (requiring device-specific EI cutoffs) and outperformed clinician gestalt in positive likelihood ratio.
- **Mapping to MatriNova:** Establishes why MatriNova targets the **lower eyelid (palpebral conjunctiva)** specifically (`LOWER EYELID ALIGNMENT` viewfinder) and highlights why cross-device white-balance calibration (Sclera WB) is critical across low-end Android phones.

### 1.4 Dimauro et al. (2023) — *Artificial Intelligence in Medicine* (`EYES-DEFY-ANEMIA`)
- **Citation:** Dimauro G, Griseta ME, Camporeale MG, Clemente F, Guarini A, Maglietta R. *An intelligent non-invasive system for automated diagnosis of anemia exploiting a novel dataset.* Artif Intell Med. 2023 Feb.
- **PMID:** [36710064](https://pubmed.ncbi.nlm.nih.gov/36710064/) | **DOI:** `10.1016/j.artmed.2022.102477`
- **Methods & Verified Findings:**
  - Introduces a **publicly available eye conjunctiva dataset** collected from both **Indian and Italian patients** (known as *EYES-DEFY-ANEMIA*) using a low-cost acquisition setup.
  - Compares two eye mucous-membrane regions and trains **RUSBoost** on palpebral conjunctiva features, showing robust anemic vs. non-anemic classification **across different ethnicities**.
- **Mapping to MatriNova:** Gives Team Sleepy Pandas an immediate, open, multi-ethnic training & validation dataset—specifically including a **South Asian (Indian) cohort** closely matching Bangladeshi maternal demographics.

### 1.5 Wemyss, Rajendram & Leung (2025) — *IEEE EMBC* (Critical Methodological Safeguard)
- **Citation:** Wemyss TA, Rajendram R, Leung TS. *Pitfalls in Using Pallor of the Eye to Detect Anaemia with Digital Cameras.* Annu Int Conf IEEE Eng Med Biol Soc. 2025 Jul.
- **PMID:** [41336428](https://pubmed.ncbi.nlm.nih.gov/41336428/) | **DOI:** `10.1109/EMBC58623.2025.11253991`
- **Methods & Verified Findings:**
  - Used Monte-Carlo tissue optics simulations of the scleral conjunctiva to test whether vessel density, depth, and diameter confound optical redness.
  - Showed that physiological vessel-structure variation alone can produce **similar redness between severely anemic (`2.35 g/dL`) and non-anemic (`15 g/dL`) Hb concentrations**.
- **Mapping to MatriNova:** **Hackathon Q&A secret weapon.** Knowing this paper lets you explain to clinical judges *why* MatriNova does **not** rely on naive single-pixel RGB redness alone: you combine **sclera white-balance normalization**, **multi-feature colorimetry + vascular texture/quantile features**, **quality gating**, and **3 clinical triage questions** rather than claiming a lab replacement.

### 1.6 Wendt et al. (2023) & Hossain et al. (2025) — *Orphanet Journal of Rare Diseases* (Bangladesh Context)
- **Citation A:** Wendt AS, Brintrup J, Waid JL, Kader A, Lambrecht NJ, Gabrysch S. *Thalassemia and hemoglobinopathy prevalence in a community-based sample in Sylhet, Bangladesh.* Orphanet J Rare Dis. 2023 Jul 19.
  - **PMID:** [37468973](https://pubmed.ncbi.nlm.nih.gov/37468973/) | **DOI:** `10.1186/s13023-023-02821-3`
- **Citation B:** Hossain MS, Islam F, Akhter S, Al Mossabbir A. *Thalassemia in Bangladesh: progress, challenges, and a strategic blueprint for prevention.* Orphanet J Rare Dis. 2025 Jul 10.
  - **PMID:** [40640823](https://pubmed.ncbi.nlm.nih.gov/40640823/) | **DOI:** `10.1186/s13023-025-03744-x`
- **Verified Findings:**
  - In rural **Sylhet, Bangladesh** ($n = 900$ women, $n = 395$ children), **11% of women and 10% of children** carried at least one inherited blood disorder (~7% women / 5% children alpha-thalassemia; **2–3% beta-thalassemia & HbE**), and pregnant women with beta-thalassemia were more likely to have lower Hb.
  - Nationwide in Bangladesh, carrier prevalence is **10.9–13.3%** (~17–22 million carriers), with **Hb E-Beta Thalassemia** accounting for most transfusion-dependent cases, while patients bear **74% of treatment costs out-of-pocket**.
- **Mapping to MatriNova:** Clinically justifies MatriNova's **3 Triage Questions** (`regular iron tablets?`, `long-term paleness?`, `family transfusion history?`) and the **`Iron / HbE Flag`** recommending **CBC + Hb Electrophoresis/HPLC** rather than blind iron escalation.

---

## Section 2: Diabetes & GDM Risk via 30s Smartphone PPG (`/api/ppg/analyze`)

### 2.1 Avram et al. (2020) — *Nature Medicine* (Landmark Anchor)
- **Citation:** Avram R, Olgin JE, Kuhar P, Hughes JW, Marcus GM, Pletcher MJ, et al. *A digital biomarker of diabetes from smartphone-based vascular signals.* Nat Med. 2020 Oct.
- **PMID:** [32807931](https://pubmed.ncbi.nlm.nih.gov/32807931/) | **DOI:** `10.1038/s41591-020-1010-5`
- **Methods & Verified Findings:**
  - Developed a **deep neural network (DNN)** on smartphone-camera fingertip PPG across **$53,870$ individuals** (primary cohort), validated in **$7,806$** (contemporary cohort) and **$181$** prospectively enrolled clinic patients.
  - **PPG-only DNN AUC:** `0.766` (primary; sensitivity `75%`, specificity `65%`) and `0.740` (contemporary; sensitivity `81%`, specificity `54%`).
  - **PPG DNN Score + Age, Gender, Race/Ethnicity, BMI:** AUC jumped to **`0.830`**, with the DNN score independently predictive and **significantly positively correlated with HbA1c ($p \le 0.001$)**.
- **Mapping to MatriNova:** Exact blueprint for MatriNova's 3-step Diabetes workflow: **Step 1** captures demographics/BMI/family history/pregnancy, **Step 2** captures 30s fingertip PPG, and **Step 3** fuses the PPG biomarker score with clinical priors to refer for **HbA1c / OGTT**.

### 2.2 Abdullah et al. (2026) — *Frontiers in Digital Health* (Recent HbA1c + Cross-Device Warning)
- **Citation:** Abdullah HR, Tan SY, Kalhara I, Wang S, Lee VJQ, Ng RRG, et al. *Camera-based HbA1c estimation using remote photoplethysmography: development, independent evaluation, and baseline comparator analysis.* Front Digit Health. 2026.
- **PMID:** [43061261](https://pubmed.ncbi.nlm.nih.gov/43061261/) | **DOI:** `10.3389/fdgth.2026.1978726`
- **Methods & Verified Findings:**
  - Prospective study at Singapore General Hospital ($N = 254$) predicting laboratory HbA1c from short camera RGB recordings + demographics (`NervoHbA1c` CNN).
  - Achieved **MAE `1.081%`** vs. `1.237%` for demographics-only (`p = 0.008–0.042`, $r = 0.505$; signal-only $r = 0.368$).
  - **Crucial finding:** A model trained on webcam video failed to transfer cleanly to smartphones due to **acquisition-device domain shift** (webcam vs. smartphone AUROC `1.000`).
- **Mapping to MatriNova:** Proves why MatriNova **must** keep `SQI` gating + device-agnostic **physiological/morphological features** (HR, RMSSD, normalized APG stiffness ratios, reflection index) alongside any neural model, and benchmark against a **demographics-only baseline** so judges see the true incremental gain of PPG!

### 2.3 Liang, Chen, Liu & Elgendi (2018) — *Scientific Data* (`PPG-BP` Open Dataset) & Elgendi et al. (2018) — *Diseases*
- **Citation A:** Liang Y, Chen Z, Liu G, Elgendi M. *A new, short-recorded photoplethysmogram dataset for blood pressure monitoring in China.* Sci Data. 2018 Feb 27;5:180020.
  - **PMID:** [29485624](https://pubmed.ncbi.nlm.nih.gov/29485624/) | **DOI:** `10.1038/sdata.2018.20`
- **Citation B:** Elgendi M, Liang Y, Ward R. *Toward Generating More Diagnostic Features from Photoplethysmogram Waveforms.* Diseases. 2018 Mar 11;6(1):20.
  - **PMID:** [29534495](https://pubmed.ncbi.nlm.nih.gov/29534495/) | **DOI:** `10.3390/diseases6010020`
- **Verified Findings:**
  - Open Figshare dataset (`10.6084/m9.figshare.5459299`) containing **657 short-recorded PPG segments from 219 subjects** (ages `20–89`), explicitly including clinical labels for **diabetes** and **hypertension**, designed for **PPG SQI** and **non-invasive diabetes/CVD screening**.
  - Standardizes PPG waveform & derivative feature terminology (systolic/diastolic peaks, dicrotic notch, APG $a\text{–}e$ waves) for global health applications.
- **Mapping to MatriNova:** Ready-to-use open dataset to train/validate `/api/ppg/analyze` (downsample 1 kHz → 30 Hz to match phone cameras) and standardize the morphological feature names displayed in MatriNova's pulse summary.

### 2.4 Sharifi-Heris et al. (2023) — *Interactive Journal of Medical Research* (GDM & HRV Reality Check)
- **Citation:** Sharifi-Heris Z, Rahmani AM, Axelin A, Rasouli M, Bender M. *Heart Rate Variability and Pregnancy Complications: Systematic Review.* Interact J Med Res. 2023 Jun 5;12:e44430.
- **PMID:** [37276013](https://pubmed.ncbi.nlm.nih.gov/37276013/) | **DOI:** `10.2196/44430`
- **Methods & Verified Findings:**
  - PRISMA systematic review across **12 studies ($N = 6,656$ participants)** examining HRV as an autonomic nervous system (ANS) biomarker in pregnancy complications.
  - Found ANS/HRV links with some complications (e.g., fetal growth), **but concluded existing resting HRV studies alone do NOT yet establish an independent association with GDM** due to methodological heterogeneity.
- **Mapping to MatriNova:** Vital scientific honesty for GDM (`গর্ভাবস্থা: গর্ভবতী (GDM মূল্যায়ন)` in MatriNova Step 1): frame `RMSSD` as an **autonomic/cardiovascular wellness signal** fused with **PPG vascular morphology + South Asian clinical risk factors (BMI, age, family history)**—never claiming resting HRV alone diagnoses GDM.

---

## Section 3: Baby Breathing, Chest Indrawing & Pneumonia (`/api/breathing/analyze`)

### 3.1 Khan et al. / Projahnmo Research Foundation (2025 & 2022) — *BMC Digital Health* & *BMJ Open*
- **Citation A:** Khan AM, Islam MS, Chowdhury NH, Ahmed S, Tabassum R, Afrin S, et al. *Evaluating the performance of an automated respiratory rate counter in detecting fast breathing pneumonia in children using a reference video expert panel.* BMC Digit Health. 2025.
  - **PMID:** [40969717](https://pubmed.ncbi.nlm.nih.gov/40969717/) | **DOI:** `10.1186/s44247-025-00175-3`
- **Citation B:** Khan AM, Ahmed S, Chowdhury NH, Islam MS, McCollum ED, King C, et al. *Developing a video expert panel as a reference standard to evaluate respiratory rate counting in paediatric pneumonia diagnosis: protocol for a cross-sectional study.* BMJ Open. 2022 Nov 15.
  - **PMID:** [36379660](https://pubmed.ncbi.nlm.nih.gov/36379660/) | **DOI:** `10.1136/bmjopen-2022-067389`
- **Verified Findings (Bangladesh Cohort):**
  - Cross-sectional study in **Bangladesh** (Dhaka & Sylhet) enrolling **$N = 339$ children aged 0–59 months** with suspected pneumonia; chest movements videotaped and scored by a **Video Expert Panel (VEP)** (consensus defined as `≤ 2 bpm` difference).
  - Automated counter (ChARM) succeeded in `294/339` (`86.7%`) with median count time **`66 s`** (IQR `61–73 s`), `68.1%` agreement within `±2 bpm` vs. VEP (mean diff `1.7 bpm`), and fast-breathing classification **sensitivity `95.8%` / specificity `93.5%` ($\kappa = 0.86$)** — yet still failed in ~1 in 8 clinically challenging cases.
- **Mapping to MatriNova:** Directly anchors MatriNova in **Bangladesh WHO/IMCI clinical reality**, explains why a **pure smartphone camera** (BDT 0 extra hardware vs. dedicated ChARM hardware) is transformative, and justifies adding a **`60s WHO Standard` mode** alongside the 30s quick prototype!

### 3.2 Huang et al. (2026) — *IEEE Journal of Biomedical and Health Informatics* (Exact Dual-ROI Optical Flow Match!)
- **Citation:** Huang D, Zeng Y, Zhu Y, Song X, Pan L, Yang J, et al. *Camera-Based Respiratory Imaging System for Monitoring Infant Thoracoabdominal Patterns of Respiration.* IEEE J Biomed Health Inform. 2026 Apr.
- **PMID:** [39418142](https://pubmed.ncbi.nlm.nih.gov/39418142/) | **DOI:** `10.1109/JBHI.2024.3482569`
- **Methods & Verified Findings:**
  - Exploits spatial redundancy of standard RGB video via **optical flow** to build a spatio-temporal Camera-Based Respiratory Imaging (CRI) system comparing **infant chest vs. abdominal respiratory motion**.
  - Classifies breathing into **abdominal**, **thoracoabdominal synchronous**, and **thoracoabdominal asynchronous** patterns using Multiple-Expert Contrastive Learning (MECL).
  - Clinical validation in **$N = 44$ infants** achieved **`70%` sensitivity** and **`80.21%` specificity**.
- **Mapping to MatriNova:** **Nearly 1-to-1 architectural match** to MatriNova's Module 3 viewfinder (`ROI-1: Lower chest` + `ROI-2: Abdomen` + `CHEST / ABDOMEN PHASE` chart)!

### 3.3 Ahani et al. (2024) — *IEEE JTEHM* & Yoon (2026) — *Medical Engineering & Physics*
- **Citation A:** Ahani S, Niknafs N, Lavoie PM, Holsti L, Dumont GA. *Video-Based Respiratory Rate Estimation for Infants in the NICU.* IEEE J Transl Eng Health Med. 2024.
  - **PMID:** [39559825](https://pubmed.ncbi.nlm.nih.gov/39559825/) | **DOI:** `10.1109/JTEHM.2024.3488523`
- **Citation B:** Yoon H. *Participant-level cross-fit ensemble disagreement for reliability-aware vision-based infant respiratory-rate estimation.* Med Eng Phys. 2026 Nov 12.
  - **PMID:** [42981606](https://pubmed.ncbi.nlm.nih.gov/42981606/) | **DOI:** `10.1088/1873-4030/aebd9a`
- **Verified Findings:**
  - **Ahani 2024 ($N = 13$ NICU infants, 19–25 one-minute clips/infant):** Eulerian Video Magnification (EVM) + adaptive peak prominence thresholding handled **dark environments, shallow breathing, and clothed/swaddled infants**, achieving **`ICC = 0.91`** (manual ROI) and **`ICC = 0.88`** (automatic ROI), outperforming impedance sensors.
  - **Yoon 2026 (Public `AIR-125 / AIR-400` home-recorded infant dataset, 15 infants, 374 ~60s clips):** Participant-level ensemble disagreement correlated strongly with absolute error (Spearman $\rho = 0.742\text{–}0.778$); rejecting the lowest-confidence 30% of recordings cut MAE from **`3.62–4.00 bpm` down to `2.00–2.27 bpm`**!
- **Mapping to MatriNova:** Directly supports MatriNova's **`SQI` rejection / retake workflow** (and shows how rejecting low-SQI/motion clips drives MAE well below the `< 3 bpm` target on Slide 7!).

### 3.4 Foster, Smith & Ellwein Fix (2023) & CIPM Study Group (2024) — *AJP Lung* & *BMJ Open*
- **Citation A:** Foster RR, Smith B, Ellwein Fix L. *Thoracoabdominal asynchrony in a virtual preterm infant: computational modeling and analysis.* Am J Physiol Lung Cell Mol Physiol. 2023 Aug 1;325(2):L199–L213.
  - **PMID:** [37338113](https://pubmed.ncbi.nlm.nih.gov/37338113/) | **DOI:** `10.1152/ajplung.00123.2022`
- **Citation B:** Cipam Study Group CIPM. *Understanding the outcome and management of children aged 2-59 months with chest indrawing pneumonia: a study protocol for an observational study in Ethiopia, India, Nigeria, Pakistan, Uganda and Zambia.* BMJ Open. 2024 Jun 19.
  - **PMID:** [38904143](https://pubmed.ncbi.nlm.nih.gov/38904143/) | **DOI:** `10.1136/bmjopen-2024-084350`
- **Verified Findings:**
  - **Foster 2023:** Mechanistically links weak intercostal muscles, compliant chest wall, and airway/lung loading to **increased thoracoabdominal phase angle ($\theta$)** and **reduced tidal volume** (paradoxical breathing).
  - **CIPM 2024:** Multi-country LMIC primary-care study (`N = 310/site`) aligned with **WHO IMCI revised outpatient chest-indrawing pneumonia guidelines** (`2–59 months`), using clinical video recording for quality verification.
- **Mapping to MatriNova:** Grounds MatriNova's **`PHASE` (`8°` normal vs. `170°` chest indrawing)** readout in respiratory mechanics and aligns referral logic with WHO IMCI `2–59 month` outpatient vs. urgent escalation criteria.
