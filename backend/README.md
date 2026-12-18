# MatriNova anemia research service

**Research use only. Do not use the estimate for triage, diagnosis, reassurance or treatment.** The [measured results](REPORT.md) include 3 missed cases out of 14 below 9 g/dL at the referral cutoff. No pregnancy-specific validation exists. The Bengali interface, referral text and live responses identify estimates as experimental. Demo data remains separate.

## Run locally

Run from the repository root in two terminals. Python 3.11 on 64-bit Windows was tested. The pinned MediaPipe legacy Face Mesh wheel and NumPy 1.26 require a compatible interpreter. Use an isolated environment and avoid installing multiple OpenCV distributions into it.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

The current workspace already has a local environment, checkpoint and reports. For a clean checkout follow [training](#training-and-evaluation) before requesting estimates. Without a trained model and `lid_finder.pt` the server returns 503 for every readable image. Add `--reload --reload-dir backend/app` during development.

```powershell
npm ci
npm run dev -- --host 127.0.0.1
```

Open the URL printed by Vite. Leave the base URL empty, turn off demo mode, select an appropriate research record, upload an authorized upright eye photo and answer the three questions. The optional checkbox requests the private visualization. Desktop test photos in this archive need no manual rotation. Keep the dark iris, the white surface below it and the exposed inner lower eyelid in view. Use diffuse light. Never rely on this software to decide whether to seek care.

Vite development and preview forward only `/api/anemia/analyze` to loopback port 8000. A built static app needs a same-origin reverse proxy or a configured base URL in settings or `VITE_API_BASE_URL`. For a separate trusted origin set `ANEMIA_ORIGINS` to an explicit comma-separated list of frontend origins before starting FastAPI. The mobile camera requires HTTPS or localhost. The app shell and saved reports work offline. Live analysis requires a reachable Python service. Diabetes and breathing are served by `engines/api.py`, not here.

### Request and response

`POST /api/anemia/analyze` accepts multipart fields `media` (JPEG, PNG or WebP) and `context` (JSON text). A minimal request context is

```json
{"patient":{"weeks":21},"answers":{"iron":true,"pallor":false,"family":false},"debug_overlay":false}
```

The API accepts the original full patient object and ignores extra patient fields. The new anemia client sends only weeks and answers. All answers must be booleans. The patient ID, record ID, timestamp and demo provenance stay client-side. For a direct Python call use

```python
from pathlib import Path
from backend.app.anemia.engine import analyze_anemia

photo = next(Path("anemia_resource/archive/dataset anemia/India/1").glob("*.jpg"))
result = analyze_anemia(photo, True, False, False, pregnancy_weeks=21)
print(result["value"], result["severity"], result["labs"])
```

This example exercises the pipeline on an archive image. Its question inputs demonstrate the API and have no relationship to the subject. Never use predictions on training inputs as validation.

A successful response carries `severity`, `value`, Bengali `summary` and `action`, `labs`, `metrics` and nullable `debug_overlay`. Metrics include Hb in g/dL, cross-validated MAE, lower and upper display bounds, EI, adapted HHR, measured focus and brightness, ROI method, possible icterus, screening flags and model version. Hb ± MAE summarizes cohort error. It has no individual coverage guarantee. The API returns measured quality features instead of an uncalibrated 0–100 confidence score.

| HTTP | Meaning |
| --- | --- |
| 400 / 415 | Invalid, transparent, unsupported or mismatched image |
| 413 | Image over 15 MiB or 24 million pixels, or request over the multipart allowance |
| 422 | Missing or invalid context, insufficient resolution, lighting, focus or segmentation |
| 503 | Model absent, incompatible, corrupted, unfitted or unable to predict |

Handled errors contain `detail.code` and `detail.message`, with no estimate. Uploads are closed on every exit. Model loading uses local trusted artifacts only. Never deserialize third-party joblib checkpoints. Digests detect file changes but cannot authenticate an untrusted publisher.

## Architecture and research methods

`app/main.py`, `api/anemia.py` and `schemas.py` implement the HTTP boundary. The synchronous `anemia/engine.py` runs in a worker thread. `preprocessing.prepare` is shared by training and inference. `inference.py` has no clinical thresholds; the validated referral cutoff travels in the model metadata and can only widen the CBC tier. `clinical_rules.py` uses the resulting Hb and context. The following steps implement section 1.2 of the local master plan.

1. **Quality.** Pillow checks type, dimensions and EXIF orientation. Images are reduced to a maximum side of 960 px. OpenCV checks intensity, clipped fractions and grayscale Laplacian variance. [Suner et al.](https://doi.org/10.1371/journal.pone.0253495) assessed focus, illumination and conjunctival exposure with human raters. Here the automated checks are engineering proxies.
2. **Dual ROI.** MediaPipe Face Mesh constrains the eye box from canthi and upper/lower lid landmarks. Multiple faces and undersized landmark boxes fail. When a close-up lacks a full face, OpenCV requires a dark iris candidate near a connected bright sclera, then traces its lower arc with median and Gaussian smoothing. Redness relative to the reference, a fall at the skin boundary and contour support decide whether the exposed lid is usable. A small network trained on the manual outlines (`lid_finder.py`) then draws the lid region used for color. Glare, clipped, dark and unreliable pixels are excluded. The masks must be disjoint and large enough. The algorithm can still confuse skin and fornix with palpebral tissue. See the quantitative mask audit in [REPORT.md](REPORT.md).
3. **Balance.** Raw scleral medians define a diagonal gain per RGB channel. The reference is the weighted sum of the median encoded channels with weights 0.2126, 0.7152, 0.0722. Each gain is clipped to [1/1.45, 1.45]. Near-zero references fail. A median raw CIE b* above 18 bypasses correction, preserves the input and flags possible icterus. Lighting can also cause yellow shifts. This flag cannot diagnose jaundice.
4. **Color.** [Collings et al.](https://doi.org/10.1371/journal.pone.0153286) used an in-frame calibration card and scaled ImageJ logs. Here the sclera replaces the card. EI uses natural log of corrected red minus natural log of corrected green, each floored at 1 on the 8-bit scale. OpenCV float RGB-to-Lab decodes the sRGB transfer function. The a*/b* ratio is set to zero when |b*| < 1. Red chromaticity divides red by the sum of the three channels floored at 1. Each channel, ratio and EI yields mean, population SD and quartiles. Five raw reference/flag features plus HHR complete the 36 balanced variables. The SVR and the blend also receive the 31 lid colors measured before balance, prefixed `raw_`.
5. **Regression.** Masked crops and numeric feature order are shared. Inputs contain no patient ID, sex, site, Hb label or mask annotation. LightGBM uses 90 trees, seven leaves and learning rate 0.035. Ridge uses a training-fold scaler and alpha 25. The SVR (RBF, C 3, epsilon 0.3, gamma 0.005) also trains on eight simulated-light copies of each training photo. The live model, `blend`, averages that SVR with a LightGBM fitted on the photos as taken. For transfer learning, ImageNet MobileNetV3-Small is frozen in evaluation mode, with its classifier removed. Each corrected masked strip is aspect-fitted to a black 224 × 224 canvas and normalized using ImageNet statistics. A scaled Ridge head with alpha 300 learns from 576 pooled activations, alone or concatenated with the color and scleral variables. No backbone fine-tuning is claimed.
6. **Follow-up.** Apply the [threshold policy](#threshold-policy) and the three answers. The [community study in Sylhet](https://doi.org/10.1186/s13023-023-02821-3) and the [Bangladesh prevention review](https://doi.org/10.1186/s13023-025-03744-x) motivate referral awareness only. The answers cannot establish iron deficiency, iron refractoriness or carrier status. The images cannot distinguish these causes.
7. **Visualization.** `visualization.py` builds a six-panel JPEG containing the original, two mask overlays, model ROI and before/after views. The checkbox returns it in memory as a JPEG data URL. The server can separately save the masks, comparison and overlay for authorized debugging.

### HHR provenance

[Zhao et al. 2024](https://doi.org/10.1371/journal.pone.0302883) describe RAW acquisition and refer to earlier processing. Their article supplies no numerical high-hue cutoff. [Suner et al. 2021, p. 12](https://doi.org/10.1371/journal.pone.0253495) define the fraction above a threshold. For a reproducible cutoff this implementation follows [Dimauro et al., equation 2](https://iris.cnr.it/retrieve/670c5fcb-ffd7-47c2-b3e5-81d55c27f886/1-s2.0-S0933365722002299-main.pdf#page=4) on EYES-DEFY. Compute HSI polar hue using atan2(√3(G−B), 2R−G−B), divide by 2π, and wrap to [0,1). HHR is the count with H strictly greater than 0.95 divided by all accepted conjunctival pixels. Achromatic pixels contribute only to the denominator. This is a published adaptation on processed sRGB images. The original app's exact RAW implementation is unverified.

### Configuring and calibrating quality checks

`app/config.py` exposes `ANEMIA_` environment overrides for the uppercase names below. Set them before preparing data and starting the server. Mismatched configuration invalidates the model.

| Names | Defaults | Interpretation |
| --- | --- | --- |
| MIN_SIDE, MAX_SIDE | 240, 960 | Pixels before/after resizing |
| DARK, BRIGHT | 40, 229 | Grayscale mean bounds |
| MIN_FOCUS | 12 | Laplacian variance |
| MIN_SCLERA, MIN_LID | 350, 400 | Minimum reliable pixels |
| MIN_AREA_FRACTION | 0.004 | Minimum fraction of the eye box for each mask |
| MAX_GAIN, YELLOW_B | 1.45, 18 | Gain limit and raw b* warning |

These are provisional defaults. Development included visual inspection of the provided mask annotations. For deployment, acquire independent reference images with blinded human quality grades and dual masks across devices, lighting, skin pigmentation and Hb strata. Choose thresholds on a development set for acceptable false acceptance and retake rates. Freeze the configuration, retrain, and independently audit segmentation, exclusions, low-Hb sensitivity and calibration in the intended population. Do not tune against the final evaluation patients.

## Threshold policy

Use one decimal place for both the live display and its actions. This table is a project screening policy.

| Context | Red | Yellow | Green |
| --- | --- | --- | --- |
| Pregnancy weeks 1–42 | <7 | 7 to <11 | ≥11 |
| Week 0, nonpregnant | <8 | 8 to <12 | ≥12 |

The loaded model can widen yellow with its validated `referral_cutoff` (12.5 in the current build), so green starts at the higher of the two values. It never changes red. Estimates between the two ask for a CBC without naming a cause.

The four-argument Python entry point defaults to maternal tiers with unspecified weeks. HTTP requires weeks. These are adult research screens. [WHO 2024 Table 3](https://www.ncbi.nlm.nih.gov/books/NBK602183/table/fm-ch1.tab2/) uses a second-trimester laboratory threshold of 10.5 g/dL. The project deliberately retains the plan's 11 throughout pregnancy for referral consistency. This is not a statement of WHO endorsement. The UI functions in `src/services/clinical.ts` mirror these tiers and reject contradictory live responses.

Below 11, any yes to `iron` (regular tablets), `pallor` (long-term paleness) or `family` (transfusion history) gives the HbE / Thalassemia Screening Flag with CBC and Hb electrophoresis / HPLC. The action cautions against increasing iron before confirmation. All no gives suspected IDA with CBC and professional iron/folate counseling. Urgent advice takes priority. Between 11 and 12 in a nonpregnant screen, advise assessment without the cause flag. The benchmark thresholds below never control maternal advice.

## Training and evaluation

The local input layout is

```text
anemia_resource/archive/dataset anemia/
    Dataset anemia.docx
    India/India.xlsx
    India/<Number>/*.jpg and *_palpebral.png
    Italy/Italy.xlsx
    Italy/<Number>/*.jpg and *_palpebral.png
```

Only the JPEG is a sample. Country plus workbook Number defines the patient group. The loader retains missing Hb as blank and parses decimal commas. It recognizes alternate mask spellings in India 7 and Italy 95, alpha and white backgrounds and 8/16-bit PNGs. Mask decoding ignores corrupt ancillary profile chunks without altering originals. Manual masks train the eyelid finder and never replace the detector at prediction time. Age is years for EYES and months for CP. The EYES benchmark label is derived at Hb ≤10.5 per the [dataset study](https://doi.org/10.1016/j.artmed.2022.102477).

```powershell
$env:TORCH_HOME = "$PWD\.venv\torch"
python -m backend.app.training.dataset_loader
python -m backend.app.training.train_lid_finder
python -m backend.app.training.prepare_dataset
python -m backend.app.training.evaluate
```

Use `--eyes PATH` for a different root containing both country directories. The first full preparation needs torchvision's pretrained weights or its local cache. A separate classical-only run uses `prepare_dataset --no-cnn` followed by `evaluate --classical-only`. Both full and classical-only comparisons replace the research checkpoint. To evaluate a single candidate without promotion run e.g. `python -m backend.app.training.evaluate --model lightgbm`. Other choices are `ridge`, `svr`, `blend`, `cnn` and `hybrid`. Run the complete comparison after changing inputs so every report refers to the same data.

The five folds stratify on patient-median Hb quintiles with cohort if feasible, then Hb quintiles alone, then GroupKFold for sparse strata. The split audit asserts disjoint patient groups and exactly one held-out prediction per row. Fixed preprocessing and frozen embeddings are computed once. Every learned scaler, head and tree ensemble fits only on its fold's training rows. Three Ridge ablations add Lab and HHR to EI in sequence. All four main candidates use the same held-out rows. `train_lid_finder` takes about an hour on a CPU. `--resume` keeps finished folds. Selection uses the mean of normal-light and simulated-light MAE over ten random splits, with ties within 0.03 g/dL settled by AUC, then refits on eligible EYES rows. Without copies (CP-AnemiC) it minimizes pooled out-of-fold MAE. The referral cutoff is then chosen for 85% sensitivity and checked with nested folds. Separate country-transfer fits evaluate geographic shift. These comparisons reuse data for model selection and do not provide an independent clinical validation.

### CP-AnemiC

The local [Hugging Face mirror](https://huggingface.co/datasets/dawahealth/anaemia-conjunctival/tree/bda51525e1d4eb3a0516974fb27558b5b2398035/data/CP-AnemiC%20dataset) has 708 images, 710 spreadsheet rows and no verified participant identifiers. The [pediatric experiment](CP_REPORT.md) uses the paper's <11 g/dL benchmark with hospitals held out. No patient-level validation is claimed. The original [Appiahene et al. study](https://doi.org/10.1016/j.medntd.2023.100244) and the [duplicate audit](https://github.com/Pai-88/pallor-hb/blob/main/data/README.md) give additional context.

To reproduce the hospital benchmark, keep the downloaded `Anemic/`, `Non-anemic/`, `Anemia_Data_Collection_Sheet.xlsx` and `source_manifest.json` in `anemia_resource/CP-AnemiC dataset/`. From the activated project environment run

```powershell
$env:TORCH_HOME = "$PWD\.venv\torch"
python -m backend.app.training.cp_mirror
```

This verifies SHA-256 digests, matches workbook IDs, detects duplicate photos, filters all repeated groups, extracts features, trains and compares the candidates and refits the winner. Use `--audit-only` to stop after writing the audit and manifest. Hospital codes are derived from normalized hospital names. Patient IDs remain blank. The results are in `backend/results/CP-AnemiC-hospital/`. The separate pediatric checkpoint goes in `backend/models/CP-AnemiC-hospital/`. The maternal endpoint rejects this artifact.

For a future authorized, audited release, use RGBA PNG crops under `Anemic/` and `Non-anemic/` and a CSV or XLSX with verified `patient_id`, `image_id` or `filename`, `hb_g_dl`, `age`, `sex`. The default workbook is `Anemia_Data_Collection_Sheet.xlsx`. If the release lacks a verified subject mapping it cannot support this evaluation. Do not substitute image IDs for patients. Exact duplicate decoded inputs halt preparation. Re-encoded and recropped duplicates still need adjudication before benchmarking.

```powershell
python -m backend.app.training.dataset_loader --cp backend/datasets/cp-anemic --metadata backend/datasets/cp-anemic/verified.csv
python -m backend.app.training.prepare_dataset --dataset CP-AnemiC
python -m backend.app.training.evaluate --dataset CP-AnemiC
```

The alpha mask defines the crop. The CP hybrid omits scleral variables because these crops lack a white reference. Neither pediatric workflow replaces the maternal checkpoint. The patient-grouped CP commands require a verified mapping that this mirror does not provide.

### Outputs and privacy

- `backend/datasets/manifest.csv` includes source paths, patient/group keys, dataset, cohort, age, sex, lab Hb, benchmark label and optional reference mask.
- `backend/results/<dataset>/` contains quality and exclusion records, feature vectors, frozen encoder/embeddings when used, preprocessing metadata, leakage audit and comparison. Each model directory includes `oof.csv`, `training_log.csv`, `metrics.json` and plotted results. EYES includes India, Italy and held-out-country evaluations. Matrices use rows for laboratory class and columns for prediction, negative first. ROC uses negative predicted Hb. AUC and sensitivity are null where undefined. Scikit-learn classification reports use zero for undefined precision and recall. Fold summaries include contributing fold counts and sample SD.
- `backend/models/` contains the refitted joblib model and JSON metadata with ordered features, versions, CV, validation MAE, hashes and input formats. Scaling lives inside fitted pipelines. Every live model requires `lid_finder.pt`, and a selected neural model also requires `encoder.pt`. `ANEMIA_MODELS` can point inference at a different trusted local directory.
- `backend/private/<random-id>/features.json` records each processed live feature vector without identifiers. `ANEMIA_PRIVATE` overrides the directory. Only `ANEMIA_SAVE_DEBUG=1` persists image artifacts there. The optional browser overlay is independent of disk retention. There is no public image route, and IndexedDB strips overlays. Requests and responses should never be logged by intermediaries.
- Sensitive inputs, artifacts and outputs are Git-ignored. Use a private machine, access-controlled storage and a defined deletion schedule. This local prototype lacks authentication, encryption, automatic retention enforcement and production rate limiting. Do not publish the working tree or expose the development servers. Only deploy the static build and an authenticated proxy after appropriate review.

## Checks

```powershell
python -m pytest backend/tests -q
npm test
npm run build
$env:PLAYWRIGHT_CHROMIUM_EXECUTABLE = "C:\Program Files\Google\Chrome\Application\chrome.exe"
$env:MATRINOVA_TEST_EYE = (Get-ChildItem 'anemia_resource/archive/dataset anemia/India/1' -Filter '*.jpg').FullName
npm run test:e2e
```

Use the activated environment. Stop any existing local FastAPI server first. The opt-in test launches an isolated server on port 8000, uses the Vite preview proxy, checks a rejection, processes a real archive eye, verifies an overlay and saves a report without the image. It disables recording and screenshots. Without the environment variable it skips the live test. Use the Playwright browser installer if no system Chromium is configured. Data-dependent Python checks skip when the respective files are absent.
