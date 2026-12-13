# CP-AnemiC pediatric training results

13 December 2026 · Hospital-held-out research experiment

**The models are unsuitable for clinical screening.** The selected hybrid missed 41 of 100 lab results below 11 g/dL and all seven below 7 g/dL. It reduced mean absolute error by only 0.013 g/dL compared with predicting the training-fold median. The original EYES LightGBM checkpoint and its metadata have unchanged SHA-256 hashes.

## Models and results

Each candidate was trained to predict continuous laboratory Hb. The four main models used identical hospital folds. The selection rule was lowest pooled out-of-fold mean absolute error (MAE). AUC here uses the negative estimate to rank cases with laboratory Hb <11 g/dL, the [CP study's](https://doi.org/10.1016/j.medntd.2023.100244) pediatric benchmark.

| Candidate | MAE, g/dL | RMSE, g/dL | R² | ROC-AUC |
| --- | ---: | ---: | ---: | ---: |
| Hybrid, frozen MobileNetV3-Small plus color features and a Ridge head | 1.684 | 2.070 | −0.046 | 0.602 |
| MobileNetV3-Small embeddings plus Ridge | 1.692 | 2.064 | −0.040 | 0.599 |
| LightGBM on color features | 1.696 | 2.122 | −0.099 | 0.579 |
| Ridge on color features | 1.713 | 2.118 | −0.095 | 0.495 |
| Training-fold median baseline | 1.697 | 2.091 | −0.067 | 0.415 |

The additional feature ablations were outside candidate selection. Ridge using EI alone had MAE **1.679** and AUC 0.514. EI plus CIE Lab gave 1.705, and adding HHR gave 1.710. The EI-only ablation had slightly lower MAE than the selected hybrid. The small differences do not establish superiority. Negative R² means these predictions have more squared error than a constant equal to the overall evaluation mean.

The ImageNet encoder remained frozen. Training fitted the scaler and regularized regression head on each fold, then refitted the chosen model on all 223 eligible crops. The final hybrid uses 576 image features and 31 color features. The alpha mask identifies the conjunctiva. These images contain no usable reference sclera. No age, sex, hospital, filenames, questionnaire results or folder labels are predictors.

## Threshold checks

| Hb cutoff | True positives | False negatives | False positives | True negatives | Sensitivity | Specificity |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| <7 | 0 | 7 | 0 | 216 | 0% | 100% |
| <9 | 1 | 41 | 2 | 179 | 2.4% | 98.9% |
| <11 | 59 | 41 | 60 | 63 | 59.0% | 51.2% |

At 11 the hybrid's accuracy was 54.7%, precision 49.6% and F1 0.539. These figures describe accepted crops only. This is a separate pediatric experiment with no evidence of validity in pregnancy.

## Data audit

The [Hugging Face snapshot](https://huggingface.co/datasets/dawahealth/anaemia-conjunctival/tree/bda51525e1d4eb3a0516974fb27558b5b2398035/data/CP-AnemiC%20dataset) contained 423 anemic and 285 non-anemic RGBA PNGs. The workbook had 710 rows with image IDs and Hb. Images 188 and 310 were absent. All 708 available images matched the workbook's <11 split. The files were verified against the download manifest and left unchanged.

- 497 distinct file hashes became 484 unique decoded RGBA arrays, then 478 thumbnail groups and 373 candidate photograph groups after alignment.
- 435 files belonged to 125 groups with differing Hb entries. Another 50 files belonged to 25 repeated groups without Hb disagreement. All files in both categories were excluded, including the first copy. No labels were averaged or inferred.
- 223 singleton images from ten hospitals remained, with 100 below 11 g/dL and 123 at or above it. Lab Hb ranged from 4.2 to 14.9 g/dL. The workbook lists 27 retained records at 60 months, outside the paper's stated 6–59 months. Their recorded ages were retained. Among the other 196 held-out predictions the MAE was 1.676 g/dL.
- Duplicate screening compares masked thumbnails at 32 × 32, then tests translation of a central patch and overlap covering at least half the smaller mask. It links near-identical RGB regions or sufficiently similar regions with correlated fine texture. The algorithm uses no Hb labels when forming groups. Matching is heuristic, so false matches and missed copies remain possible.

The workbook contains no verified patient key. The manifest leaves patient IDs blank. Five GroupKFold splits kept each hospital in exactly one test fold and had zero hospital overlap. This does **not** verify patient separation. The test folds contained 45, 51, 43, 42 and 42 samples. Hybrid fold MAEs were 1.557, 1.707, 1.705, 1.731 and 1.723 g/dL, with mean ± sample SD of 1.685 ± 0.072. These same folds were used for selection. An independent cohort and verified identifiers would be required for patient-level evaluation.

## Files and reproduction

Use the [training instructions](README.md#cp-anemic). The separate pediatric model directory contains the [Ridge pipeline](models/CP-AnemiC-hospital/anemia_model.joblib), [frozen encoder](models/CP-AnemiC-hospital/encoder.pt) and [model metadata](models/CP-AnemiC-hospital/model_metadata.json). All three belong together. A [full-data LightGBM comparison model](results/CP-AnemiC-hospital/lightgbm/pediatric_lightgbm.txt) and its [feature order](results/CP-AnemiC-hospital/lightgbm/reference_metadata.json) are also saved. Live maternal inference rejects the pediatric checkpoint.

[Data audit](results/CP-AnemiC-hospital/audit.json) · [Hospital split check](results/CP-AnemiC-hospital/leakage.json) · [Model comparison](results/CP-AnemiC-hospital/comparison.json) · [Hybrid metrics](results/CP-AnemiC-hospital/hybrid/metrics.json) · [Plots](results/CP-AnemiC-hospital/hybrid/all.png)
