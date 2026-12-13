# MatriNova implementation and evaluation report

13 December 2026 · Research build `eye-v1-lightgbm-9022c66d25da`

**Do not use this model to triage patients.** At the 9 g/dL cutoff it missed every one of the 14 low-Hb cases in the held-out folds. At 11 g/dL it missed 23 of 44. No measured Hb was below 7 g/dL. There is no evidence here that the engine can detect urgent cases, distinguish anemia causes or safely rule out anemia during pregnancy.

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
