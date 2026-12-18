# MatriNova implementation and evaluation report

16 December 2026 · Research build `eye-v3-blend-c35d768c73ef`. The sections from [What changed](#what-changed) onward describe the 13 December build `eye-v1-lightgbm-9022c66d25da` and are kept for comparison.

**Do not use this model to triage patients.** In nested validation it still missed 6 of 44 people with Hb below 11, including 3 of 14 below 9, and asked 41 of 135 people without anemia to take a blood test. No measured Hb was below 7 g/dL. There is no evidence here that the engine can detect urgent cases, distinguish anemia causes or safely rule out anemia during pregnancy.

## Version 3: learned eyelid finder and blended model

**What.** A small network (MobileNetV3-Small encoder, U-Net decoder, `anemia/lid_finder.py`) now outlines the inner lower eyelid. It was trained on the 218 manual EYES outlines and never sees Hb. The earlier rules still decide whether a photo is usable and find the sclera, so the same 38 photos are rejected as before. Hb is the average of the tint-trained SVR and a LightGBM fitted on the photos as taken, both on 67 colors.

**Fair testing.** Training colors come from five cross-fitted copies of the network, so nobody's colors come from a copy that saw their outline. The app uses one further copy trained on all 218, which has no held-out score of its own. Mean held-out IoU of the network is 0.72 before the edge is trimmed. The trimmed strip used for color scores 0.69, against 0.41 for the rules.

**Compared with v2.** Same 179 people, ten random five-fold splits, nested cutoffs:

| Mean of ten splits | v2 | v3 |
| --- | ---: | ---: |
| Anemic found, of 44 | 38.5 | **39.9** |
| Healthy cleared, of 135 | 94.2 | **96.5** |
| MAE, normal light | 1.312 | **1.231** |
| MAE, simulated light | 1.399 | **1.379** |
| AUC below 11 | 0.867 | **0.906** |

The MAE change is -0.08 g/dL with a 95% bootstrap interval of -0.18 to +0.01, so a small part of the plausible range is no improvement. The simulated-light change is well within chance. On the single reference split v3 finds 38/44 and clears 94/135, against 39/44 and 92/135 for v2.

With a country held out from the Hb model, MAE is 1.40 for India (v2 2.26) and 1.51 for Italy (v2 1.70). AUC rises for Italy (0.90 to 0.96) and falls for India (0.86 to 0.80). The eyelid network had seen outlines from both countries, so these are slightly generous.

**Selection.** Candidates are scored on ten random splits by the mean of normal-light and simulated-light MAE. Models within 0.03 g/dL count as tied and the higher AUC wins. LightGBM alone scored 1.294 and the blend 1.313, a tie that the blend won on AUC (0.868 against 0.862, averaged over all lights). The tie rule was added after seeing that LightGBM had the lower error, so treat the choice between those two as a judgment call. The referral cutoff is now **12.5**.

## Version 2: light-robust model and referral cutoff

**Why.** Every EYES photo was lit by the same LED. When the stored photos were recolored to imitate other light, Ridge on original colors went from 1.25 to more than 2.3 g/dL MAE under a warm or cool cast. The v1 LightGBM was steadier, but its rule (estimate below 11) found only 5% of anemic people in the worst simulated light.

**What.** An SVR sees the lid colors both before and after white balance (67 variables). It trains on each photo plus eight copies with random color casts of about 10% and exposure changes (`training/tint.py`). Copies stay in their person's fold. `evaluate` now selects the lowest held-out MAE averaged over normal and simulated light.

| Model, same five folds | MAE, normal light | MAE across light |
| --- | ---: | ---: |
| Ridge | 1.316 | 1.768 |
| LightGBM (v1) | **1.254** | 1.458 |
| **SVR, tint trained (v2)** | 1.339 | **1.392** |

The Hb number itself is slightly less accurate in LED light than v1 (RMSE 1.737, R² 0.455, AUC below 11 0.876). Country transfer is still poor: MAE 2.26 for India and 1.70 for Italy when that country is held out.

**Referral cutoff.** Estimates shrink toward the average, so anemic people often land just above 11. The app now recommends a CBC below **12.6 g/dL**, chosen to find 85% of people with Hb below 11 (`training/screening_cutoff.py`). It only widens the yellow tier. The urgent tier is unchanged. In the nested check, neither a person's model nor their cutoff saw that person:

| Nested result | Anemic found | Healthy cleared |
| --- | ---: | ---: |
| v1 LightGBM, below 11 | 21/44 (48%) | 124/135 (92%) |
| **v2, learned cutoff** | **39/44 (89%)** | **92/135 (68%)** |
| v2, India only | 31/33 | 15/48 |
| v2, Italy only | 8/11 | 77/87 |
| v2, simulated light, mean of eight | 84% | 70% |

Most of the gain in anemic people found comes from the cutoff, and more healthy people are sent for a test in exchange. The sensitivity is measured on 44 anemic people, and the model family was picked on the same data, so expect somewhat worse results on new patients. Simulated casts are not a substitute for real phone photos.

## What changed

The repository already had React camera capture and upload, Bengali questions, demo mode, a configurable multipart client, passport, referrals and IndexedDB storage. It had no Python backend, trained checkpoint or local live inference. The working project is `D:\Aether\MatriNova`. The master plan was found at `D:\MATRINOVA_MASTER_PLAN.pdf`.

| Files | Work |
| --- | --- |
| `backend/app/main.py`, `api/anemia.py`, `config.py`, `schemas.py` | FastAPI, request and response types, controlled errors, no-store responses, worker thread and upload cleanup |
| `backend/app/anemia/` | Engine, quality checks, face landmarks and close-up contour segmentation, scleral correction and yellow warning, EI, CIE Lab, HSI HHR, chromaticity, feature statistics, frozen embeddings, inference, clinical rules and six-panel overlay |
| `backend/app/training/` | Spreadsheet and CSV loaders, manifest, automatic preprocessing and mask audit, model heads, patient-grouped evaluation, ablations, geographic transfer, plots, predictions and refit |
| `backend/tests/`, `backend/requirements.txt`, `backend/README.md` | Python tests, installation, training, research mapping and reproducibility |
| `src/components/anemia/Anemia.tsx`, `src/components/passport/ResultView.tsx` | Processing and retake feedback, research warnings, Hb error band, follow-up flags and optional in-memory overlay |
| `src/types.ts`, `src/services/{screeningApi,clinical,offlineStore}.ts` and associated tests | Strict live response checks, minimized context, consistent thresholds and overlay exclusion at the IndexedDB boundary |
| `tests/anemia-live.spec.ts`, `playwright.config.ts`, `vite.config.ts`, root README, environment example and Git ignore rules | Local end-to-end test, anemia-only proxy, restricted source directories, setup and privacy |

The diabetes and breathing components, routes, camera hook, patient selection and referral component are unchanged. Existing referrals carry the screening summary, recommended tests and action. Explicit demo mode is the only source of synthetic Hb. Live failure never creates a report.

## Data and quality

The source release contains 218 original JPEGs, 644 PNG derivatives, two XLSX workbooks and a dataset description. Each row has one original eye. The numbered folders are cohort-local. No separate annotated sclera masks or pregnancy status were present. The study used a fixed-distance attachment with controlled LED light, a material difference from the intended handheld workflow.

| Cohort | Original | Hb available | Lab range, g/dL | F / M | Age, years | Lab Hb <11 | Included in CV |
| --- | ---: | ---: | --- | --- | --- | ---: | ---: |
| India | 95 | 95 | 7.6–17.1 | 46 / 49 | 19–75 | 40 | 81 |
| Italy | 123 | 122 | 7.0–17.4 | 40 / 83 | 20–88 | 14 | 98 |
| Total | 218 | 217 | 7.0–17.4 | 86 / 132 | 19–88 | 54 | 179 |

The source-specific ≤10.5 g/dL benchmark has 31 Indian and 12 Italian positives in these workbooks. The Italian row numbered 93 has a missing lab value. Its feature vector remains available and it never enters training. 33 images failed the region checks and five failed the area gate. Of 180 accepted images, 179 had lab measurements. Ten of 54 available lab results below 11 were outside the accepted set. The performance estimates below are conditional on successful preprocessing.

All accepted EYES inputs took the close-up path. The full-face path has a geometric unit test, without real-world validation. Comparing the selected inner strip with the annotated palpebral region gave median pixel precision **86.3%** and median intersection over union **0.410**. Nine of 180 selected regions had less than 50% overlap by pixel precision, including three with zero overlap. These failures remain in the audit. Mask inspection informed geometric refinements, so these segmentation figures are development measurements. A second independent execution reproduced the feature CSV, embedding array and quality CSV byte for byte. Damaged PNG profile metadata was skipped when reading reference masks. The source files stayed unchanged.

**CP-AnemiC** was unavailable during this initial EYES run. A later [pediatric experiment](CP_REPORT.md) uses the downloaded Hugging Face mirror and holds out entire hospitals. Its photos, labels and checkpoint remain separate from the maternal service.

## Model comparison

The 179 eligible patient groups were divided by Hb quintile in five stratified group folds. The cohort-by-quintile alternative had too few groups in at least one stratum. Held-out counts were 36, 36, 35, 36 and 36. [The split audit](results/EYES-DEFY-ANEMIA/leakage.json) found **zero shared patient groups in every fold**. Each row was held out once with identical assignments across candidates. The comparison used the original, unrounded continuous estimates. The live rule rounds to one decimal place, which left the selected model's 7, 9 and 11 confusion counts unchanged in this run.

| Model | Pooled MAE | Fold MAE ± SD | RMSE | R² | AUC <11 | India MAE | Italy MAE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ridge, EI only | 1.666 | 1.667 ± 0.122 | 2.090 | 0.211 | 0.797 | 1.715 | 1.626 |
| Ridge, EI + Lab | 1.476 | 1.477 ± 0.105 | 1.830 | 0.395 | 0.837 | 1.490 | 1.465 |
| Ridge, EI + Lab + HHR | 1.478 | 1.478 ± 0.102 | 1.833 | 0.394 | 0.834 | 1.496 | 1.462 |
| Ridge, all color features | 1.316 | 1.317 ± 0.148 | 1.613 | 0.530 | 0.903 | 1.286 | 1.340 |
| **LightGBM, all color features** | **1.254** | **1.254 ± 0.200** | 1.618 | 0.527 | 0.889 | 1.249 | 1.257 |
| Frozen MobileNetV3-Small + Ridge | 1.771 | 1.771 ± 0.159 | 2.222 | 0.108 | 0.698 | 1.699 | 1.831 |
| MobileNetV3-Small + color + Ridge | 1.560 | 1.560 ± 0.063 | 1.936 | 0.323 | 0.830 | 1.435 | 1.664 |

MAE and RMSE are in g/dL. Ridge achieved a slightly better RMSE and AUC at 11. LightGBM won on the predefined pooled MAE objective. Its fold MAEs were 1.437, 1.079, 1.285, 1.016 and 1.451. The final joblib estimator was refitted on all 179 samples. Selecting on these folds introduces selection optimism. No prospective test cohort or clinical clearance is implied.

For the [separate geographic transfer check](results/EYES-DEFY-ANEMIA/lightgbm/held_out_country.json), training only on Italy and evaluating on India raised LightGBM MAE to **1.837**. Training only on India and evaluating on Italy gave **2.098**. The corresponding Ridge errors were 1.575 and 2.128. These results warn against extrapolating the pooled estimate to Bangladesh.

### LightGBM threshold results

| Hb rule | TN / FP / FN / TP | Accuracy | Precision | Sensitivity | Specificity | F1 | ROC-AUC |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| <7 | 179 / 0 / 0 / 0 | 100% | — | — | 100% | — | — |
| <9 | 165 / 0 / 14 / 0 | 92.2% | — | **0%** | 100% | 0 | 0.814 |
| <11 | 124 / 11 / 23 / 21 | 81.0% | 65.6% | **47.7%** | 91.9% | 0.553 | 0.889 |
| EYES ≤10.5 | 138 / 7 / 22 / 12 | 83.8% | 63.2% | 35.3% | 95.2% | 0.453 | 0.887 |

Dashes denote undefined quantities. With no predicted positives at 9 and no laboratory positives at 7, accuracy can be misleading. Ranking by ROC-AUC also does not guarantee useful decisions at a fixed cutoff. At 11, India detected 16 of 33 positives and Italy detected 5 of 11.

[Comparison](results/EYES-DEFY-ANEMIA/comparison.json) · [Fold and cohort metrics](results/EYES-DEFY-ANEMIA/lightgbm/metrics.json) · [Regression, agreement, ROC and confusion plots](results/EYES-DEFY-ANEMIA/lightgbm/all.png) · [Checkpoint metadata](models/model_metadata.json)

## Integration and remaining work

The final run passed **33 Python tests, 13 frontend unit tests and 10 browser tests**. Ruff and the TypeScript/Vite production build passed. Starlette emitted one test-client deprecation warning about httpx. The local Python 3.11 virtual environment reused system packages for large dependencies, with project-specific OpenCV, NumPy, MediaPipe, LightGBM and FastAPI installed inside the environment. The run exercised the installed packages on Windows. A clean installation on a second machine remains unverified.

The browser test uploads through React, Vite and FastAPI using a real local EYES image. It verifies a low-resolution rejection first, then a measured model response, the optional decoded JPEG overlay and a persisted report without the image. This is an integration test on a training input. The camera test uses a browser stream fixture. No physical Android camera, field lighting, production deployment or independent patient cohort was tested.

See [setup and research mapping](README.md) for commands, thresholds, the HHR adaptation and privacy controls. Evaluation outputs, manifests and trained artifacts are kept locally and excluded from Git. Restrict access to the working directory. The three-question rule has no validated cause labels in this dataset. Before considering any clinical use, resolve the remaining mask errors, obtain authorized patient-grouped data including urgent cases and pregnant participants in Bangladesh, validate camera-specific preprocessing and independently measure sensitivity, calibration and retake rates. The observed miss rate makes the current checkpoint unsuitable for clinical use.
