# MatriNova anemia detection | Research decision report

**13 December 2026 · Development audit · Research use only**

## Decision

**Keep adult LightGBM as a frozen benchmark. Prioritize adult data collection and a controlled test of color correction and decision rules. Pause pediatric model development until image-to-lab linkage can be verified. Neither model supports clinical screening, triage or reassurance in pregnancy.**

The two failures have different evidence.

* **Adult.** There is useful information in the images. LightGBM reduces mean absolute error (MAE) from 1.981 to 1.254 g/dL versus the training-fold median. Yet the **lowest** out-of-fold estimate is 9.169. All 14 laboratory results below 9 are overestimated, by 2.862 g/dL on average. The entire source has zero measurements below 7. This is the clearest explanation of the low-threshold failure. Sparse low values, overlapping features and a training objective focused on average error are plausible contributors. Their individual causal shares cannot be measured here.
* **Pediatric.** The mirror has confirmed image-to-Hb conflicts. Even before approximate matching, 299 files in 89 byte-identical groups carry discordant Hb. The retained 223 crops have little color signal, no patient key, and only seven values below 7. The hybrid improves MAE by just 0.013 over the fold median and has worse squared error than the fold mean. There is no evidence that a deeper model alone would solve either problem.
* **Most actionable processing result.** In paired adult Ridge diagnostics, white balance increased MAE by 0.083 g/dL with all 36 variables and by 0.187 with tissue color alone. Using the supplied manual regions changed 36-variable MAE by about 0.01. All eight region and color combinations still missed every case below 9. The effect on LightGBM and on handheld photos remains unknown.
* **Strongest warning for deployment.** Adult performance drops sharply when the country is held out. Pregnancy, trimester, Bangladesh field capture and the app's full-face path have no validation cohort here. Existing rules can display a green result despite low laboratory Hb. Keep results out of patient decisions.

The investigation found a combination of data limitations, poor performance at the low end, a measurable processing penalty and evaluation limitations. **No arithmetic, label-join, feature-order or fold-aggregation fault explains the reported headline numbers.** The source conflicts, missing target population and absent severe adult cases deserve priority over architecture changes.

## 1. Scope and evidence

I reconciled the original spreadsheets, image folders, masks and manifests with both sets of saved results. I inspected the [adult report](../backend/REPORT.md), [pediatric report](../backend/CP_REPORT.md), [implementation notes](../backend/README.md), [adult results](../backend/results/EYES-DEFY-ANEMIA/) and [pediatric results](../backend/results/CP-AnemiC-hospital/). The [source and artifact digests](tables/integrity.csv) identify the audited snapshot.

| Question | Verification | Outcome |
|---|---|---|
| Is the input reproducible? | Decode, quality checks, masks, feature order and frozen embedding replay | 218 adult inputs and all 223 pediatric singletons replayed. All statuses matched. Maximum absolute difference was zero for both feature matrices and both embedding arrays. [Replay](tables/replay.csv) |
| Are saved scores faithful? | Reconstruct the splits, match each held-out row to source Hb, recompute pooled, country and fold scores, compare training logs, comparisons and summary statistics | All 14 prediction files, 2,814 out-of-fold rows and 70 fold log entries reconciled. All 28 saved comparison plots opened. [Prediction checks](tables/oof_checks.csv) |
| What was saved? | Read metadata, hashes, fitted dimensions, model parameters and outputs | Adult 90-tree LightGBM, pediatric 607-input standardized Ridge, 31-input pediatric LightGBM reference and three tensor-identical frozen encoder files. Installed metadata-listed package versions matched. [Artifact checks](tables/artifacts.csv) |
| Could training and inference have diverged? | Compare adult estimator output with the inference function for every eligible feature vector. Verify pediatric exclusion and scaler means | All 179 full-refit output comparisons agreed. The maternal loader rejected the pediatric checkpoint. These are parity checks only. No in-sample score enters this report. |
| What cannot be reconstructed? | Inventory of saved results | No per-fold fitted models, country-transfer row predictions, full tuning history, patient linkage register, independent test set or paired RAW captures. The transfer JSONs can be inspected but their scores cannot be independently recomputed from stored predictions. |

**Audit boundaries.** I left the source, datasets, saved experiments and checkpoints intact. All original predictions come from saved out-of-fold (OOF) files. I used temporary training-fold constants, fixed direct classifiers and Ridge preprocessing comparators, including a sclera-only control, only for the requested diagnostics. No tuning, new architecture, saved fit, threshold search, data repairs or post-hoc sample removals. Row-level image review used temporary local panels. Only aggregate outputs and coded observations are included.

## 2. Who enters training?

All Hb measurements below are in g/dL. The columns partition the laboratory range using strict upper bounds. A value of 7.0 belongs to the second band.

| Population or stage | Labeled | <7 | 7–<9 | 9–<11 | 11–<13 | ≥13 | Total <9 | Total <11 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Adult source | 217 | 0 | 15 | 39 | 48 | 115 | 15 | 54 |
| Adult ROI failures | 38 | 0 | 1 | 9 | 6 | 22 | 1 | 10 |
| **Adult eligible** | **179** | **0** | **14** | **30** | **42** | **93** | **14** | **44** |
| India eligible | 81 | 0 | 11 | 22 | 30 | 18 | 11 | 33 |
| Italy eligible | 98 | 0 | 3 | 8 | 12 | 75 | 3 | 11 |
| Pediatric workbook | 710 | 48 | 133 | 243 | 201 | 85 | 181 | 424 |
| Pediatric available images | 708 | 48 | 132 | 243 | 200 | 85 | 180 | 423 |
| Conflicting groups | 435 | 41 | 95 | 179 | 79 | 41 | 136 | 315 |
| Concordant repeats | 50 | 0 | 2 | 6 | 26 | 16 | 2 | 8 |
| **Pediatric eligible** | **223** | **7** | **35** | **58** | **95** | **28** | **42** | **100** |

[Complete counts, including missing records, sex, age and site](tables/hb_distribution.csv) · [Duplicate analysis](tables/duplicates.csv)

![Eligible and source Hb counts](plots/retention.png)

### Adult EYES-DEFY-ANEMIA

* **218 − 33 failed region searches − 5 undersized regions − 1 missing Hb = 179.** Of 95 Indian and 123 Italian source images, 14 and 24 respectively failed region checks. No rows failed the global blur or exposure gates. The Italian workbook's row numbered 93 uses an underscore. Its image passes, so 180 feature and embedding rows exist. The joint validity mask removes the unlabeled row from both matrices before folding. All 15 comma-decimal Italian entries parsed consistently.
* The [source folder](../anemia_resource/archive/dataset%20anemia/) has 218 original JPEGs and 644 PNG derivatives. Each country and workbook number points to one JPEG. No duplicate original file hashes or decoded RGB arrays. The closest pair of 32×32 processed thumbnails differed by 16.55 out of 255 on average. This is a screen for obvious copies. Unknown alternate views and patient aliases cannot be excluded from pixels.
* Country-specific numbering restarts. The 218 country-plus-number keys are distinct. Each eligible key appears once. These are reasonable subject proxies given the release. No independent identity registry exists. No pregnancy status is recorded. The 179 include 75 female and 104 male records, with 36 and 8 positives below 11 respectively. A maternal claim cannot be inferred from the female subset.
* **Coverage matters.** Of 54 measured adult positives below 11, 10 received no estimate, 23 received a negative result and 21 were flagged. That is 21/54 (38.9%) flagged on the first available image. The 10 abstentions are separate from false negatives. There are no retake outcomes. Among measured cases, 44/54 positives and 135/163 negatives passed. Rejection alone does not explain the 23 misses.

Evidence comes from [dataset_loader.py](../backend/app/training/dataset_loader.py) lines 34–99, [prepare_dataset.py](../backend/app/training/prepare_dataset.py) lines 79–167, [evaluate.py](../backend/app/training/evaluate.py) lines 27–48, the [manifest](../backend/datasets/manifest.csv) and [quality log](../backend/results/EYES-DEFY-ANEMIA/quality.csv).

### Pediatric CP-AnemiC

**710 − 2 missing images − 435 in conflicting components − 50 other repeated files = 223.** Image_188 and Image_310 are absent. All 710 workbook Hb cells are populated. All 708 files matched their SHA-256 manifest, unique image keys and folder classification (423 below 11, 285 at least 11). All 223 retained RGBA crops passed alpha checks.

| Grouping evidence | Distinct groups | Repeated groups | Files in repeats | Groups with different Hb | Files in those groups | Groups spanning hospitals |
|---|---:|---:|---:|---:|---:|---:|
| Identical file bytes | 497 | 90 | 301 | 89 | 299 | 85 |
| Identical decoded RGBA and shape | 484 | 86 | 310 | 85 | 308 | 82 |
| Existing crop-matching rule | 373 | 150 | 485 | 125 | 435 | 140 |

These are successive groupings of the same 708 files. Merging groups can reduce the number of conflicting groups while increasing the number of affected files. Identical files can differ by **7.1 g/dL** in their assigned Hb. No exact group crosses the binary threshold of 11. One broader component does. Folder agreement therefore cannot establish continuous-label validity.

I replayed the original algorithm and reproduced every saved group and status. Exact grouping precedes masked 32×32 thumbnail matching (478 groups), then patch translation, overlap and texture checks. The thumbnail branch can link crops on similarity alone. Connected components can also link through intermediates. This leaves uncertainty about some approximate matches. The existing filter excludes every member of repeated groups, including first copies. It does not average labels or keep convenient cases. The 50 concordant files form 25 groups. Recovery would require provenance review.

Only **7 of 48** workbook records below 7 survive. The other 41 are in conflicting components. Prevalence below 11 moves from 424/710 (59.7%) to 100/223 (44.8%). These are record frequencies. The number of unique children is unknown. The paper describes 6–59 months, whereas 90 workbook rows and 27 eligible rows say 60 months. I retained them. Among the other 196 predictions MAE was 1.676, close to 1.684 overall. Age recording alone is an unlikely explanation.

The [mirror workbook and source manifest](../anemia_resource/CP-AnemiC%20dataset/) contain image keys and hospitals without verified patient IDs. The [mirror pathway](../backend/app/training/cp_mirror.py) lines 66–227 leaves patient IDs empty and assigns normalized hospital codes. The separate [patient-key loader](../backend/app/training/dataset_loader.py) lines 102–141 was **not** used. [Photo decisions](../backend/results/CP-AnemiC-hospital/photo_audit.csv) and [release summary](../backend/results/CP-AnemiC-hospital/audit.json) refer to [mirror revision bda51525](https://huggingface.co/datasets/dawahealth/anaemia-conjunctival/tree/bda51525e1d4eb3a0516974fb27558b5b2398035/data/CP-AnemiC%20dataset). The origin of the conflicts and the accuracy of the retained pairings are unresolved. This finding applies to the audited mirror.

**Labels and units.** Measured ranges are 7.0–17.4 adult and 3.1–15.0 pediatric (4.2–14.9 retained). The papers, source description and numeric scales support g/dL. The spreadsheets use short headers Hgb and HB_LEVEL. Independent lab reports and measurement timing are unavailable. No evidence of a tenfold conversion error. The adult manifest's ≤10.5 benchmark gives 43 source and 34 eligible positives. The separate <11 question gives 54 and 44. The regression target is continuous Hb throughout. The CP paper's <11 definition is a study benchmark. Neither dataset provides a validated maternal endpoint.

## 3. What the camera pipeline keeps and loses

### Localization and direct visual review

The [image reader and quality gates](../backend/app/anemia/image_quality.py) lines 17–81 check format, size, exposure, whole-image focus and minimum area. The [segmenter](../backend/app/anemia/roi_extraction.py) lines 35–65 and 79–195 attempts Face Mesh, then uses an eye close-up when no complete face is found. It finds a bright, relatively neutral component near a dark iris candidate, suppresses glare, tracks the lower arc, requires pink pixels relative to the reference and follows a drop in redness. Its narrow interior strip aims for purity. The pink requirement can favor more saturated pixels within a pale lid. The observed gate counts alone do not demonstrate preferential rejection of anemia.

All 180 adult passes used the close-up branch. The [reference-mask comparison](../backend/app/training/prepare_dataset.py) lines 21–69 uses the nonwhite, opaque part of annotated PNGs, including 16-bit masks, resized by nearest neighbor. I recomputed all overlaps. Median precision was **86.3%**, median recall **45.8%**, median intersection over union **0.410**. Thus the typical strip includes much of its area inside the reference but samples less than half the annotated region. Nine had precision below 50%, three had no overlap. Reference annotations are human interpretations. Their boundaries do not define every tissue type.

I visually examined **37 adult and 10 pediatric examples**. The adult sample includes all nine low-precision cases, five rejections and 23 seeded examples across the remaining populated country and Hb strata. The pediatric sample contains two per band. I compared the original, manual outline, automatic sclera and lid, corrected adult image and masked crop wherever available. Rejections have no corrected image. CP provides the alpha crop alone. This deliberately enriched review is qualitative, unblinded and has no second reader. [Review sample](tables/review_sample.csv) · [Case observations](tables/review_notes.csv)

| Review codes | What was visible | Interpretation |
|---|---|---|
| A01–A03 | Automatic strip above the outlined crescent, sometimes in disconnected pieces | Consistent with an adjacent inner fold or forniceal tissue. All three have zero overlap and Hb ≥13. |
| A04–A09 | Low, oblique or marginal arcs extending beyond the lower outline | Outer lid or skin spill is plausible. Only A06 is below 9. |
| A10–A14 | Manual tissue remains visible despite failed localization or size checks | Potential value of recapture or independent segmentation. No way to assess a retake from one image. |
| A15, A22, A23, A27, A33 | Reference near pink border or lashes, small but well-contained fragments, a glare hole, visible warm shifts | Color-reference quality varies. No independent sclera annotations. No clear pattern of major iris or lash inclusion in the selected tissue. |
| P01–P10 | Isolated arcs from pale through deep red and orange, irregular edges, illumination gradients | Alpha boundaries can be inspected. Missing full-eye views prevent anatomical verification or sclera correction. |

Of 180 adult passes, three sclera masks touch the manual palpebral annotation, at most 1.17% of the sclera area. Automatic lid and sclera masks must be disjoint by construction. This does not prove anatomical purity. LightGBM MAE was 1.752 for the nine low-precision cases, 1.290 for the 53 at 50–<80%, and 1.199 for the 117 at ≥80%. These groups have different Hb distributions. **13 of 14** low-Hb cases had at least 50% precision and were still missed. [Image measurements](tables/image_processing.csv) · [Subgroups](tables/subgroups.csv)

### JPEG, balance and feature definitions

* **Decode.** All originals were RGB JPEGs without embedded ICC profiles. 217 had EXIF orientation 6, one orientation 1. The reader applies orientation once, reduces the maximum side to 960 and retains RGB ordering. I compared its draft path to full decoding followed by EXIF and Lanczos resizing on all 218 fixed manual masks. Mean absolute RGB difference was 0.282/255, mean absolute change in EI was 0.00086, and HHR changed by 0.00113 on average. A gross decoding error is unlikely. This cannot test prior JPEG compression, sensor processing, the effect of resizing on segmentation, or RAW equivalence. [JPEG comparison](tables/jpeg.csv)
* **Capture mismatch.** The [EYES description](../anemia_resource/archive/dataset%20anemia/Dataset%20anemia.docx) specifies a magnifying, fixed-distance Samsung S6 setup with white LED lighting. The [browser camera](../src/hooks/useCameraTorch.ts) lines 71–85 encodes the entire video frame as JPEG quality 0.85. The alignment guide is visual. The [API](../backend/app/api/anemia.py) lines 15–43 passes the upload to the shared pipeline. A real full-face field cohort, camera profiles and repeatability data are missing.
* **White balance.** [white_balance.py](../backend/app/anemia/white_balance.py) lines 8–40 and [config.py](../backend/app/config.py) lines 11–27 compute the weighted sum of median **encoded** scleral RGB, use its ratio to each channel as a gain, cap at reciprocal 1.45 through 1.45, then round to eight bits. Raw median b\* above 18 bypasses correction. Neither bypass nor gain cap activated. Mean absolute change was 5.86 levels per lid channel. One image acquired any channel at 255, affecting under 0.005% of that lid. Broad clipping cannot explain the loss. Reference normalization can remove information or introduce variability even without clipping. In CP, 40/223 crops already have a channel at 255 somewhere, averaging 0.62% of pixels across all crops. No correction is applied.
* **Color.** [feature_extraction.py](../backend/app/anemia/feature_extraction.py) lines 7–54 uses pixelwise natural log red minus log green with floors of one. Float OpenCV Lab uses normalized sRGB. The a\*/b\* ratio is zeroed for absolute b\* below one. Red chromaticity divides R by max(R+G+B, 1). These six quantities each contribute mean, population standard deviation and three quartiles. HHR adds one. Adults also include three uncorrected scleral medians, reference b\* and the yellow flag. That flag is constant in this cohort. No clinical covariates enter the matrices.
* **Hue.** HHR is the fraction of all tissue pixels with normalized HSI polar hue strictly above 0.95. Gray pixels contribute only to the denominator. This one-sided convention is sensitive to small channel changes around the red wrap point. It follows [Dimauro et al., equation 2](https://iris.cnr.it/retrieve/670c5fcb-ffd7-47c2-b3e5-81d55c27f886/1-s2.0-S0933365722002299-main.pdf#page=5). The supplied Suner and Zhao main papers do not establish an identical numerical cutoff or RAW pipeline. I could not verify their supplementary implementation.
* **Independent formula checks.** On 100,005 deterministic RGB test values including black, white and primaries, the arccosine form of HSI produced the same high-hue fraction. Log-ratio EI agreed within 10⁻¹⁵. OpenCV Lab differed from an independent sRGB/D65 calculation by a median 0.079 per coordinate and a 99th percentile of 0.212. These numerical checks establish implementation consistency only. [Formula check](tables/formula_check.csv)

### Does white balance help? Does the ROI explain the error?

The requested diagnostic uses exactly the same 179 subjects and five folds. Ridge uses training-fold StandardScaler and fixed alpha 25. Original RGB means the decoded JPEG before correction. Manual means the released palpebral mask applied to the same resized JPEG. The automatic reference is held fixed. The 31-variable comparison isolates tissue features. The 36-variable comparison restores the five unaltered reference terms. The saved automatic balanced Ridge supplies the original 36-variable arm. The 38 rejected photos remain in flow statistics and cannot enter this paired analysis.

| ROI | Color input | Features | MAE | MAE below 9 | AUC below 11 | Detected below 11 |
|---|---|---:|---:|---:|---:|---:|
| Automatic | Original | 31 | 1.291 | 2.763 | .914 | 26/44 |
| Automatic | Balanced | 31 | 1.478 | 3.435 | .835 | 16/44 |
| Manual | Original | 31 | 1.268 | 2.602 | .909 | 29/44 |
| Manual | Balanced | 31 | 1.448 | 3.438 | .858 | 14/44 |
| Automatic | Original | 36 | 1.232 | 2.553 | .926 | 27/44 |
| Automatic | Balanced | 36 | 1.316 | 2.823 | .903 | 21/44 |
| Manual | Original | 36 | 1.223 | 2.454 | .921 | 29/44 |
| Manual | Balanced | 36 | 1.306 | 2.826 | .903 | 23/44 |

![Paired preprocessing differences](plots/preprocessing.png)

With the automatic ROI, balanced minus original MAE was **+0.187** (paired 95% interval +0.089 to +0.281) for 31 variables and **+0.083** (+0.019 to +0.146) for 36. With the manual ROI the corresponding penalties were +0.180 and +0.083. Manual minus automatic with balanced 36 features was −0.010 (−0.073 to +0.054). Changing the region may help individuals. There is little evidence here for a large average improvement among accepted images. All eight arms detected **0/14** at <9. A reference-only Ridge yielded MAE 1.553 and AUC .804, indicating that the reference carries predictive information of uncertain origin. [Diagnostic arms](tables/roi_balance.csv) · [Paired differences](tables/paired_mae.csv)

### What signal survives?

Spearman correlations with measured Hb are descriptive. Within-site results correlate ranks computed and centered separately inside each site. They help distinguish pooled effects from associations inside a location.

| Feature | Adult original | Adult balanced | Adult balanced within country | Pediatric | Pediatric within hospital |
|---|---:|---:|---:|---:|---:|
| Mean EI | .624 | .509 | .469 | .087 | .103 |
| Mean a\* | .688 | .533 | .453 | .158 | .155 |
| Median b\* | .661 | .605 | .266 | .038 | .013 |
| Red chromaticity mean | .684 | .594 | .423 | .073 | .072 |
| HHR | .569 | −.331 | .038 | .052 | .071 |

Adult EI and a\* retain a meaningful association. Balanced HHR is almost unrelated to Hb within India (.021) or Italy (.048). Its mean moves from .295 to .866 in India and from .828 to .525 in Italy after correction. The pooled sign change is partly driven by location. Country explains 55.4% of variance in median balanced b\* and 51.1% in scleral red. Median b\* had the highest split gain in the full adult model. Split gain cannot identify a biological mechanism. The largest absolute pediatric rank correlation among the 31 features is only .1585. A nonlinear association remains possible. [Feature correlations](tables/feature_signal.csv) · [Location effects](tables/site_signal.csv) · [Tree splits](tables/tree_splits.csv)

## 4. Which models actually beat baselines?

[Model definitions](../backend/app/training/models.py) lines 5–53 select fixed feature families. EI alone contains five summaries, EI + Lab adds 20 including the guarded ratio, then HHR adds one. Full color adds red chromaticity and, where available, the five reference terms. The [encoder](../backend/app/anemia/embeddings.py) uses ImageNet MobileNetV3-Small with its classifier removed, frozen in evaluation mode. The black-masked crop is resized proportionally onto 224×224 and ImageNet normalized. “CNN” here is a 576-dimensional embedding with a Ridge head. The hybrid concatenates color for 612 adult or 607 pediatric inputs. No network fine-tuning occurs.

Ridge uses a training-fold scaler and alpha 25 for color or 300 with embeddings. LightGBM uses squared-error regression with 90 trees, learning rate .035, seven leaves, minimum ten observations per leaf and seed 42. [Selection](../backend/app/training/evaluate.py) lines 97–186 minimizes pooled OOF MAE over Ridge, LightGBM, CNN and hybrid. The EI ablations are outside that set. Fold constants use only their training subset.

| Model | Adult MAE | RMSE | R² | AUC <11 | Pediatric MAE | RMSE | R² | AUC <11 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Fold mean | 1.981 | 2.354 | −.001 | .491 | 1.700 | 2.038 | −.014 | .424 |
| Fold median | 1.981 | 2.391 | −.032 | .511 | 1.697 | 2.091 | −.067 | .415 |
| EI Ridge | 1.666 | 2.090 | .211 | .797 | 1.679 | 2.048 | −.024 | .514 |
| EI + Lab | 1.476 | 1.830 | .395 | .837 | 1.705 | 2.103 | −.079 | .503 |
| EI + Lab + HHR | 1.478 | 1.833 | .394 | .834 | 1.710 | 2.112 | −.089 | .496 |
| Full color Ridge | 1.316 | 1.613 | .530 | .903 | 1.713 | 2.118 | −.095 | .495 |
| LightGBM | **1.254** | 1.618 | .527 | .889 | 1.696 | 2.122 | −.099 | .578 |
| Frozen CNN + Ridge | 1.771 | 2.222 | .108 | .698 | 1.692 | 2.064 | −.040 | .599 |
| Hybrid | 1.560 | 1.936 | .323 | .830 | **1.684** | 2.070 | −.046 | .602 |

![Model errors and uncertainty](plots/baselines.png)

**Adult.** LightGBM MAE 95% interval 1.108–1.405, R² .413–.620. Its paired MAE difference versus the fold median is −0.727 (−0.912 to −0.532), versus Ridge −0.062 (−0.168 to +0.043). Ridge has slightly better RMSE, R², AUC and specificity at 11. No decisive winner across objectives. EI gains from Lab. The incremental HHR result is flat. Neither frozen embedding approach improves on full color.

**Pediatric.** Hybrid MAE interval 1.611–1.786, R² −.239 to .089. Paired MAE difference versus the median is −0.013 (−0.184 to +0.156), versus CNN −0.008 (−0.019 to +0.004). EI alone narrowly beats the selected hybrid on MAE. All seven learned regressors have negative pooled R², indicating more squared error than the overall evaluation mean. That mean is a descriptive reference. The separate deployable fold-mean comparator also beats the hybrid on RMSE. Constant predictions can have pooled AUC different from .5 because each fold produces a different constant.

[Regression table and intervals](tables/regression.csv) · [Paired errors](tables/paired_mae.csv)

### Regression toward the center and calibration

Residuals are prediction minus laboratory Hb. Positive values signify overestimation.

| Laboratory band | Adult n | Mean prediction | Bias | MAE | Pediatric n | Mean prediction | Bias | MAE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| <7 | 0 | — | — | — | 7 | 10.56 | +4.52 | 4.52 |
| 7–<9 | 14 | 11.08 | +2.86 | 2.86 | 35 | 10.59 | +2.51 | 2.51 |
| 9–<11 | 30 | 11.02 | +0.92 | 1.05 | 58 | 10.88 | +0.87 | 1.11 |
| 11–<13 | 42 | 12.13 | +0.16 | 0.96 | 95 | 11.19 | −0.91 | 1.16 |
| ≥13 | 93 | 13.91 | −0.76 | 1.21 | 28 | 10.79 | −2.90 | 2.90 |

![Laboratory Hb, predictions and residual distributions](plots/errors.png)

* Adult predictions span 9.17–15.46 versus laboratory 7.0–17.4. Their standard deviation is 1.69 versus 2.35. Mean error +0.025 conceals a central 95% empirical residual range of −3.31 to +3.55. 32/179 errors exceed 2 in absolute value. All 14 below 9 are overestimated, seven even receive estimates ≥11.
* Pediatric predictions span 8.20–13.54 versus 4.2–14.9. Standard deviations are 0.93 versus 2.02. Mean error +0.011 coexists with an empirical range of −3.54 to +4.01 and 80/223 errors over 2. All 42 below 9 are overestimated. One remains below 9. All 28 at or above 13 are underestimated.
* **Compression and calibration differ.** Descriptive slopes of prediction against laboratory Hb are .521 and .082. This shows strong compression, especially in CP. Some compression is expected when estimating conditional means from noisy predictors. Conditioning on extreme measured values alone cannot establish global miscalibration. Regressing laboratory Hb on predictions gives calibration slopes 1.011 adult and .391 pediatric, with 1 ideal. Adult global calibration is close to linear, but 17 of 31 predictions from 11 to <12 have Hb below 11, and 15 of 26 from 10 to <11 do too. Neighboring predictions overlap substantially. The pediatric slope and weak correlation (.179) indicate poor quantitative calibration and limited information.
* **The uncertainty display fails in the low tail.** Within one pooled MAE lie 105/179 adult and 126/223 pediatric values. Replaying the adult display's one-decimal center and rounded endpoints covers 112/179 overall and **0/14 below 9**. This is an empirical check using the same evaluation errors. A cohort MAE has no specified prediction-interval coverage.

[Errors for every model and range](tables/by_lab_hb.csv) · [Calibration bins](tables/calibration.csv) · [Coverage](tables/coverage.csv)

## 5. Ranking, decisions and uncertainty

The saved [threshold code](../backend/app/training/metrics.py) lines 18–65 compares unrounded estimates to the same numerical limit used on the laboratory value. It ranks by negative predicted Hb. No probability calibration or separate operational cutoff was learned. Sensitivity equals recall. A dash denotes an undefined quantity, including precision when no positives were called.

| Dataset and rule | TN | FP | FN | TP | Sensitivity / recall, 95% Wilson | Specificity | Precision | F1 | AUC, 95% bootstrap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Adult <7 | 179 | 0 | 0 | 0 | — | 100% | — | — | — |
| Adult <9 | 165 | 0 | 14 | 0 | 0% (0–21.5) | 100% | — | 0 | .814 (.723–.897) |
| Adult ≤10.5 | 138 | 7 | 22 | 12 | 35.3% (21.5–52.1) | 95.2% | 63.2% | .453 | .887 (.830–.934) |
| Adult <11 | 124 | 11 | 23 | 21 | 47.7% (33.8–62.1) | 91.9% | 65.6% | .553 | .889 (.832–.936) |
| Pediatric <7 | 216 | 0 | 7 | 0 | 0% (0–35.4) | 100% | — | 0 | .614 (.283–.885) |
| Pediatric <9 | 179 | 2 | 41 | 1 | 2.4% (0.4–12.3) | 98.9% | 33.3% | .044 | .635 (.504–.725) |
| Pediatric <11 | 63 | 60 | 41 | 59 | 59.0% (49.2–68.1) | 51.2% | 49.6% | .539 | .602 (.524–.665) |

![Ranking curves with the actual operating points](plots/operating_points.png)

**Why can AUC be high while sensitivity is low?** AUC asks how often a randomly chosen positive gets a lower estimate than a negative, with ties counting half. It can be high even if both estimates exceed the decision limit. At 9, adult AUC is .814, but every estimate exceeds 9. At 11, 32 adults are flagged and only 21 are actual positives. Good ordering does not guarantee enough positive calls at a fixed boundary. With no adult positives below 7, 100% accuracy contains no information about detection.

**Clinical-rule mismatch.** [engine.py](../backend/app/anemia/engine.py) lines 32–61 rounds once before [clinical_rules.py](../backend/app/anemia/clinical_rules.py) lines 6–47. The [frontend](../src/services/clinical.ts) lines 3–14 mirrors <7 and <11 for positive pregnancy weeks and <8 and <12 for week zero. The internal Python default also follows maternal tiers. The endpoint requires weeks. <9 is an evaluation endpoint, not a separate app tier. Rounding changes none of the adult <7, <9 or <11 decisions here. It would change the separate ≤10.5 counts. No threshold was optimized in this audit.

The [WHO 2024 guideline, Table 3](https://www.ncbi.nlm.nih.gov/books/NBK602183/table/fm-ch1.tab2/?report=objectonly) gives pregnancy anemia boundaries of 11.0, 10.5 and 11.0 g/dL by trimester, and 10.5 for ages 6–23 months versus 11.0 for 24–59 months. Strictly below 10.5 differs from ≤10.5. Four retained younger children fall in the 10.5–<11 interval. I preserved all original benchmarks. No gestational data can validate the app's maternal thresholds here. The three answer flags only change follow-up text and suggested labs after prediction. There are no iron-status, hemoglobinopathy or jaundice reference labels. They cannot validate differential diagnosis or rescue missed Hb cases.

### Direct classification as a diagnostic control

I used the original held-out assignments and independent binary targets per cutoff. The fixed logistic comparator uses a training-fold scaler, L2 regularization, C=1, no class weights and a 0.50 decision point. The adult tree classifier keeps the regressor's tree settings with a binary objective. Pediatric hybrid logistic uses the same 607 inputs as hybrid regression. No adult <7 classifier can be trained. No threshold, hyperparameter or feature search was conducted.

| <11 method | TN | FP | FN | TP | Recall | Specificity | Precision | F1 | AUC | Brier score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Adult LightGBM regression | 124 | 11 | 23 | 21 | .477 | .919 | .656 | .553 | .889 | — |
| Adult tree classifier | 119 | 16 | 20 | 24 | .545 | .881 | .600 | .571 | .854 | .134 |
| Adult color logistic | 120 | 15 | 16 | 28 | .636 | .889 | .651 | .644 | .898 | .113 |
| Pediatric hybrid regression | 63 | 60 | 41 | 59 | .590 | .512 | .496 | .539 | .602 | — |
| Pediatric color logistic | 82 | 41 | 59 | 41 | .410 | .667 | .500 | .451 | .561 | .259 |
| Pediatric hybrid logistic | 85 | 38 | 44 | 56 | .560 | .691 | .596 | .577 | .672 | .290 |

Adult logistic detects seven additional positives in aggregate at the cost of four additional false positives. Recall interval 48.9–76.2%. At <9, adult logistic detects 1/14 and the tree 2/14. Pediatric hybrid logistic detects 10/42 below 9 with 19 false positives and 0/7 below 7. Its AUC at 11 improves, yet its Brier score of .290 exceeds the training-prevalence baseline .251 (lower is better). In its highest probability bin mean predicted risk is .946 versus observed .676. Adult color logistic beats prevalence (.113 versus .186), though its .60–.80 bin averages .708 versus .476 observed. These comparisons motivate a controlled decision experiment. They do not select a replacement.

**Intervals.** [Complete classification results](tables/classification.csv) include Wilson intervals for sensitivity, specificity and precision, plus 4,000 percentile bootstrap resamples of adult keys or whole pediatric hospitals with fixed OOF scores, seed 20261213, for sensitivity, specificity, precision, F1 and AUC. The [regression](tables/regression.csv) and [paired](tables/paired_mae.csv) tables use the same units. At 11, cluster intervals for sensitivity, specificity and F1 are .333–.629, .871–.962 and .406–.678 adult, and .480–.679, .389–.610 and .432–.620 pediatric. Wilson bounds assume independent rows and illustrate small-denominator uncertainty, particularly when observed detection is zero. With only ten hospitals neither method provides precise population inference. Undefined replicates are omitted and counted. A resampled zero-hit rate can remain zero in every draw. That does not imply certainty. Shared training folds, model selection, label errors and unseen populations add uncertainty outside these intervals.

## 6. Leakage and reliability

[Split construction](../backend/app/training/cross_validation.py) lines 5–56 and [evaluation](../backend/app/training/evaluate.py) lines 51–186 reproduce the [adult](../backend/results/EYES-DEFY-ANEMIA/leakage.json) and [pediatric](../backend/results/CP-AnemiC-hospital/leakage.json) split logs. Counts are shown for the selected regressors. “Hits” refers to true positives at the corresponding cutoff.

| Set | Fold | Train / held out | Held-out groups | Train positives <7 / <9 / <11 | Held-out positives <7 / <9 / <11 | Hits <9 / <11 | MAE | AUC <11 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Adult | 1 | 143 / 36 | 36 | 0 / 12 / 34 | 0 / 2 / 10 | 0 / 6 | 1.437 | .823 |
| Adult | 2 | 143 / 36 | 36 | 0 / 10 / 35 | 0 / 4 / 9 | 0 / 4 | 1.079 | .918 |
| Adult | 3 | 144 / 35 | 35 | 0 / 11 / 35 | 0 / 3 / 9 | 0 / 3 | 1.285 | .915 |
| Adult | 4 | 143 / 36 | 36 | 0 / 11 / 37 | 0 / 3 / 7 | 0 / 4 | 1.016 | .892 |
| Adult | 5 | 143 / 36 | 36 | 0 / 12 / 35 | 0 / 2 / 9 | 0 / 4 | 1.451 | .918 |
| Pediatric | 1 | 178 / 45 | 1 | 6 / 37 / 83 | 1 / 5 / 17 | 0 / 12 | 1.557 | .655 |
| Pediatric | 2 | 172 / 51 | 2 | 5 / 31 / 72 | 2 / 11 / 28 | 1 / 14 | 1.707 | .641 |
| Pediatric | 3 | 180 / 43 | 3 | 6 / 37 / 86 | 1 / 5 / 14 | 0 / 4 | 1.705 | .411 |
| Pediatric | 4 | 181 / 42 | 2 | 5 / 30 / 79 | 2 / 12 / 21 | 0 / 14 | 1.731 | .678 |
| Pediatric | 5 | 181 / 42 | 2 | 6 / 33 / 80 | 1 / 9 / 20 | 0 / 15 | 1.723 | .618 |

[All fold metrics](tables/folds.csv) · [OOF consistency](tables/oof_checks.csv)

**Checks that passed**

1. Adult grouped splits use patient-median Hb quintiles and shuffled StratifiedGroupKFold with seed 42. Some joint country–quintile strata were too small, so the simpler Hb strata were used. Label-based stratification organizes splits. Hb, IDs, folders, sex, hospital and questionnaires do not enter features. CP uses five GroupKFold splits by ten hospitals. Each eligible row appears exactly once as held out per model, with zero overlap of the specified group and identical assignments across candidates.
2. Fixed per-image transforms and a frozen external encoder run before CV. No fitted population normalization is used there. Feature families are predefined by column names. No supervised feature ranking or learned feature selection occurs. Each learned scaler, regression head or booster fits on training rows only. No tuning loop or threshold optimization appears in the reviewed path. Any prior informal exploration is unlogged.
3. The reports pool each held-out estimate once. Fold means are separately summarized. Full refits occur after selection and are excluded from OOF metrics. CP's additional booster is a reference refit. The [inference guard](../backend/app/anemia/inference.py) lines 29–84 checks dataset, feature order, preprocessing configuration and checkpoint hashes. [Shared preprocessing](../backend/app/anemia/preprocessing.py) lines 29–48 explains the intentionally separate adult and CP paths.

**Limits on interpretation**

* The same folds select and describe the winner. This creates potential selection optimism. There is no final independent test, and this audit also uses the development folds. The original adult report states that inspection of these masks informed geometry changes. Segmentation performance is a development estimate. The manual-mask diagnostic has the same limitation. No evidence of Hb entering automatic masks was found.
* The duplicate screen used all images before splitting. Its similarity step is label-blind. The exclusion rule removes all repeated groups regardless of whether Hb agrees. It changes the case mix. No retained exact duplicates cross folds. Similar crops or alternate photos of the same person can evade this rule. The 85 byte-identical groups spanning hospitals in the source explain why site grouping alone would have been insufficient.
* Country and case mix matter. Mean eligible Hb is 11.41 India and 13.88 Italy. The pooled adult AUC compares 5,940 positive-negative pairs. Of these, 57.2% cross countries, with AUC .925 versus .840 for same-country pairs. Within-sex AUC is .842. The pooled value is partly driven by easier cross-group comparisons. In CP, within-hospital AUC .608 resembles cross-hospital .602. Site mixing alone does not explain its weak ranking. [Pair decomposition](tables/auc_pairs.csv)
* Training exclusively in Italy and evaluating India produces adult LightGBM MAE **1.837** and R² −.443. Reversing direction produces **2.098** and −.465. Ridge produces 1.575 and 2.128 respectively. All seven models have negative R² in both transfer directions. The transfer models also have less training data. This is evidence of unreliable transport, without isolating country, device or biology. These sites were already used in development. [Country results](tables/country_transfer.csv)
* Cohort differences are visible even inside the pooled evaluation. Female adult MAE is 1.404 versus 1.145 male. Pediatric MAE is 2.078 at 6–23 months versus 1.462 at 24–59 months. Case mix and small denominators preclude attributing these differences to sex, age or a particular camera. [Subgroup results](tables/subgroups.csv)

## 7. Comparison with the research record

The research papers answer different questions with different equipment, labels and sampling units. The following page numbers refer to the local PDFs in [anemia_resource](../anemia_resource/).

| Source | What the study did | What MatriNova reproduces or changes | Consequence for comparison |
|---|---|---|---|
| [Suner et al. 2021](https://doi.org/10.1371/journal.pone.0253495), pp. 3–6, 9, 12–13 | Multiple bilateral RAW images, manually seeded region growth, human quality assessment, 26 image parameters and stepwise regression. 142 derivation participants and 202 new participants. Methods also describe pooled model refinement. | Shares conjunctival Hb regression and high-hue fraction. Uses one processed JPEG, automatic geometry, different features, automated quality proxies and different regressors. | Table 1 phase 2 accuracy 94.4% at <7 accompanies **9.3% sensitivity**. At <9, 86% accuracy accompanies 39.6% sensitivity. Quoting accuracy alone creates a misleading benchmark. The paper also describes low-Hb overestimation. |
| [Collings et al. 2016](https://doi.org/10.1371/journal.pone.0153286), pp. 3–7 | Color card, per-channel scaling to a white-square reference, ImageJ scaled log subtraction, separate manual palpebral and forniceal polygons. Compact RAW and phone JPEG. Device-specific EI thresholds derived in 47 people and checked in 47 at <110 g/L. | Correct log-red minus log-green structure and target tissue. Different reference, scaling, quantization, sampling and classifier. The app never reproduces the card-calibrated EI scale. | Their EI cutoffs are not transferable. Their compact-camera sensitivity fell from 93% to 57% in internal validation. The local paired result makes reference choice worth testing. It cannot establish a benefit of a card without paired data. |
| [Zhao et al. 2024](https://doi.org/10.1371/journal.pone.0302883), pp. 1, 3–7, 9 | 435 emergency department participants, dedicated iPhone X app, at least four bilateral RAW images, operator placement and prior HHR mapping. The app capped Hb estimates at 14. | HHR is one feature here. The RAW conversion, prior fitted relationship, repeat protocol, staff-selected region and output cap are absent. | At <9 and <7 reported sensitivities were 58.3% and 69.6%, despite AUCs around .90 and .92. Differences in capture, calibration, study design and available positives preclude assigning the gap to HHR code. |
| [Appiahene et al. 2023, CP-AnemiC](https://doi.org/10.1016/j.medntd.2023.100244), pp. 3–6 | Ghana, 710 records, stated ages 6–59 months, ambient tablet capture, triangle and entropy-based extraction, Lab characterization, geometric augmentation, joint classification and Hb regression, end-to-end training, five folds. | Shares the paper's binary cutoff and continuous target. Starts with supplied alpha crops. Uses 223 singletons, held-out hospitals and frozen features with a separate regression head. No original fold mapping available. | Paper ViT MAE 1.50 and AUC .841, ResNet50 accuracy 84.79%. Different data, splits, objectives and training make a direct deficit calculation inappropriate. Local mirror problems do not establish leakage in the published study. |
| [MatriNova master plan](file:///D:/MATRINOVA_MASTER_PLAN.pdf), §1.2 pp. 2–3 | Quality gate, dual regions, diagonal correction and yellow bypass, EI, Lab, HHR, chromaticity, grouped evaluation, uncertainty display and follow-up rules. | Most planned components exist. Contour heuristics handle close-ups. No explicit lash classifier or independently validated sclera mask. No patient-level CP split, maternal validation, calibrated individual interval or separately trained deployed classifier. | The plan is a design proposal. Its card-free reference, universal pregnancy tier and follow-up interpretation each require evidence. Findings here challenge the reference assumption on controlled JPEGs. |

**Bangladesh context.** [Wendt et al. 2023](https://doi.org/10.1186/s13023-023-02821-3), p. 1, assessed inherited disorders using blood samples from 900 women and 395 children in Sylhet. [Hossain et al. 2025](https://doi.org/10.1186/s13023-025-03744-x), p. 1, reviewed regional variation and prevention in Bangladesh. Both support the relevance of local evaluation. Neither validates inferring cause from conjunctival color or the three answers.

**Implementation verdict.** The mathematical EI and adapted HHR formulas are defensible for the specified inputs. Treating them as exact reproductions of the camera-specific studies would be incorrect. The same applies to calling the frozen encoder a reproduction of the CP paper's end-to-end training, or describing the plan's uniform <11 pregnancy threshold as universally current WHO guidance. The source provides no ground truth for the three-question distinction. No verified code defect justifies immediately replacing a model.

## 8. Findings by cause and severity

**Critical** means the issue blocks the intended safety claim or undermines the validity of the data. **High** can materially change measured performance or generalization. **Medium** limits interpretation or affects a subset. **Low** concerns reporting or reproducibility with little evidence of present numerical harm. “Confirmed” describes an observed result or limitation. “Hypothesis” identifies an untested causal explanation. Severity reflects research priority. The code references below are relative to [backend/app](../backend/app/) with T for [training](../backend/app/training/) and V for [anemia](../backend/app/anemia/). A covers datasets, B image quality and segmentation, C feature extraction, D model training and architecture, E evaluation, and F classification and clinical interpretation. [Machine-readable findings](tables/findings.csv)

| ID | Severity | Status | Evidence and location | Expected impact | Corrective action after review |
|---|---|---|---|---|---|
| A1 | Critical | Confirmed | 89 exact-file groups with discordant Hb, 125 broader groups. T/cp_mirror.py 134–198 and duplicates.csv | The full mirror cannot serve as trustworthy quantitative supervision. Errors among singletons remain unknown. | Obtain a versioned original photo, visit, lab and subject crosswalk. Quarantine unresolved pairs and preserve their counts. |
| A2 | Critical | Confirmed | Zero adult Hb <7, only 14 eligible <9, seven pediatric <7. T/dataset_loader.py 67–99 and hb_distribution.csv | Severe adult detection cannot be trained or estimated from these rows. Tail estimates are unstable. | Obtain measured low-Hb cases in independent development and evaluation cohorts. |
| A3 | Critical | Confirmed | No recorded pregnancy, trimester or target-site capture. 104/179 adult records male. T/dataset_loader.py 67–99 and source description | Maternal validity is unknown. Country and sex case mix affect aggregate results. | Prioritize authorized maternal data with subject IDs, gestation, device and contemporaneous lab Hb. |
| A4 | High | Confirmed | CP has no subject key, two absent files and 485 grouped exclusions. 41/48 lowest records lost. T/cp_mirror.py 103–218 | Unknown patient overlap and altered case mix limit applicability. | Verify patient identity and missingness against custodial records before any new training. |
| A5 | Medium | Confirmed | CP ages include 90 source and 27 retained at 60 months. One adult Hb absent. T/dataset_loader.py 34–42, T/cp_mirror.py 188–206 | Uncertain cohort definitions. Small observed MAE difference for the age subgroup. | Verify units, dates and age coding. Keep a discrepancy log and never infer the missing Hb. |
| A6 | Medium | Hypothesis | Crop alignment and transitive matching can overmerge or miss copies. T/cp_mirror.py 66–132 | Some discarded files could be distinct, or latent repeats could remain. | Adjudicate uncertain groups against originals with Hb hidden. Report linkage uncertainty. |
| B1 | High | Confirmed | 38/218 ROI failures, 10 of them <11. V/image_quality.py 57–81, V/roi_extraction.py 79–195 | Lower first-attempt coverage. Accepted-only scores omit this cost. | Measure first attempt, retake and final abstention by lab band prospectively. |
| B2 | Medium | Confirmed | Nine low-precision strips, three complete misses, median recall .458. T/prepare_dataset.py 42–69 and review_notes.csv | Individual contamination and error. Paired manual masks show limited average rescue. | Blindly annotate failures and matched successes on new data before revising geometry. |
| B3 | High | Confirmed | All 180 passes use close-up. Browser uses full-frame JPEG. V/roi_extraction.py 35–65, 175–195 and src/hooks/useCameraTorch.ts 71–85 | Real capture and Face Mesh performance unmeasured. | Validate the actual capture path on target phones and lighting. Record failed attempts. |
| B4 | Medium | Hypothesis | Relative pink and brightness gates plus unverified reference purity. V/roi_extraction.py 93–171 | Pale mucosa could be undersampled or reference color biased. | Compare region color distributions with independent anatomical masks, including rejected photos. |
| C1 | High | Confirmed | Balanced versus original automatic Ridge MAE +.083 with 36 variables. V/white_balance.py 15–40 and roi_balance.csv | Predictive signal decreases under this specific correction on controlled adult JPEGs. | Test locked original and balanced arms across held-out sites. Keep reference variables identical. |
| C2 | Medium | Confirmed | HHR sign reverses after correction, small within-country signal. V/feature_extraction.py 7–45, config.py 11 | Hue instability and little incremental benefit. Literature thresholds cannot be transferred directly. | Keep the precise HSI definition documented. Check repeatability before any new cutoff search. |
| C3 | High | Confirmed | Largest pediatric absolute rank correlation .1585. Alpha-only input. V/preprocessing.py 38–48 and feature_signal.csv | Weak simple color relationships in retained pediatric data. Missing acquisition context. | Recheck signal on verified full-source records before expanding features. |
| C4 | High | Hypothesis | Country explains 55% of median b* variance. That feature leads split gain. V/feature_extraction.py 22–54 and tree_splits.csv | Site-related color may substitute for transferable physiology. | Test fixed models across devices and sites with overlapping Hb distributions. |
| D1 | High | Confirmed | Squared-error fits and minimum pooled MAE selection. Every true <9 overestimated by both selected models. T/models.py 27–53, T/evaluate.py 178–186 | Good average errors can coexist with many low-end misses. Exact contribution of the loss is unknown. | Separate continuous estimation and screening objectives. Prespecify sensitivity and false-positive constraints. |
| D2 | Medium | Hypothesis | Frozen 576-vector plus Ridge, pediatric 607 inputs versus 172–181 training rows per fold. V/embeddings.py 8–52 and T/models.py 9–45 | Representation mismatch or variance may limit transfer. Added features show no reliable gain. | Retain simple baselines. Require verified incremental value before architecture work. |
| E1 | High | Confirmed | Identical development folds select and report the winner. T/evaluate.py 97–186 | Post-selection optimism and uncertain model ranking. | Nest all choices and reserve an untouched patient and site test cohort. |
| E2 | High | Confirmed | Mask review informed development. No independent segmentation set. V/roi_extraction.py 79–195 and backend/REPORT.md | Optimistic mask metrics are possible even without Hb leakage. | Freeze geometry and evaluate on unseen masked images with blinded readers. |
| E3 | High | Confirmed | All country-transfer R² values negative. CP isolates hospitals only. T/cross_validation.py 5–56, T/evaluate.py 155–166 | Pooled scores are unreliable estimates of new-site performance. | Report per-site, patient-level and external results separately with uncertainty. |
| E4 | Low | Confirmed | No fold checkpoints or transfer prediction rows. Embeddings lack a separate saved row digest. T/evaluate.py 27–48, 116–166, 186–242 | Limits forensic replay. Current feature and embedding replay matched exactly. | Archive versioned fold assignments, aligned row digests, settings and transfer predictions. |
| F1 | Critical | Confirmed | 0/14 and 1/42 detected below 9, zero adult positives below 7. T/metrics.py 18–65, V/clinical_rules.py 6–26 | False reassurance and unsupported urgent detection. | Keep research-only. Evaluate a locked operating rule with enough positive cases before use. |
| F2 | High | Confirmed | Rounded interval covers 0/14 adults below 9. V/engine.py 40–61 | A global MAE band can convey misleading individual certainty. | Identify it as cohort error. Validate prediction intervals on separate data before displaying individual coverage. |
| F3 | High | Confirmed | Single pregnancy threshold, unvalidated cause and yellow flags. V/clinical_rules.py 6–47, V/white_balance.py 15–40 | Risk of misleading clinical interpretation even with an accurate Hb estimate. | Obtain clinical review of intended endpoints and reference labels. Avoid etiological claims. |
| F4 | Low | Confirmed | T/metrics.py 27–52 uses zero_division=0 for classification summaries | Undefined precision or recall may look like an observed zero. | Show counts and mark undefined values explicitly, as in this audit. |

## 9. Smallest useful next research program

**First decision after review.** Freeze these artifacts and declare the adult research endpoint, acceptable miss rate and false-positive burden with the clinical research team. Prioritize access to additional authorized maternal data. Do not wait for a new algorithm to start resolving data access. Keep CP separate and request original patient-to-image-to-lab linkage. If no crosswalk exists, retire this mirror as evidence for supervised performance. Do not recover cases by selecting a preferred conflicting Hb.

### Experiment 1 · Does the white-balance penalty persist outside pooled Ridge?

* **Question and hypothesis.** Does the current correction discard useful variation across sites, or did original RGB benefit from site-specific color? The paired Ridge effect suggests a penalty, while the site analysis predicts possible reversal.
* **Data and changes.** After approval, use the same 179 adult rows for development, automatic masks and identical five reference variables. Compare only original versus corrected 36-variable input for fixed LightGBM and Ridge. Add a research-only preprocessing switch, fold-specific output storage and country-held-out scoring. Keep original case flow. No new geometry or feature search.
* **Measures.** Paired MAE and low-Hb bias, <11 AUC and sensitivity at fixed rules, <9 counts and country-specific changes. Separate the two transfer directions and document smaller training sets.
* **Decision.** A consistent gain across heads and both directions warrants taking the original-input arm into a new capture study. A pooled-only gain suggests site association. A Ridge-only gain suggests an interaction with the estimator. With conflicting results keep both hypotheses open. Do not change live balance based on these development folds.

### Experiment 2 · Can a screening objective reduce misses at comparable false-positive cost?

* **Question and hypothesis.** Is poor adult recall mainly a decision-rule problem? Existing ranking suggests potential at <11. The sparse <9 results suggest much less evidence there.
* **Data and changes.** Use adult development subjects only. Compare a fixed color logistic classifier with the frozen-specification regression approach. Predeclare the endpoint and acceptable specificity or referral burden before scoring. Generate inner grouped OOF scores to fit any calibrator and choose a cutoff solely inside each outer training set. Repeat any choice of color arm there, or lock one in advance. Keep the outer subjects unseen. No pediatric pooling.
* **Measures.** At matched prespecified specificity, report sensitivity, precision, false positives per 100, misses, AUC, Brier score for probabilities, reliability bins and group-based intervals. Keep regression MAE and abstentions separate. Treat <9 as exploratory and <7 as unestimable until new positives exist.
* **Decision.** Similar sensitivity at equal cost would favor the simpler existing score. A reproducible direct-classification gain would justify a separate research screening head. If both miss too many, stop threshold work and improve the data. These reused adult records cannot supply confirmatory evidence.

### Experiment 3 · Can the locked workflow transfer to maternal capture?

* **Question and hypothesis.** Does performance survive the transition to the intended population, devices and first-attempt workflow? Existing country transfer and missing face-path evidence suggest degradation.
* **Data and changes.** Use ethically approved, patient-linked maternal images and contemporaneous laboratory Hb, with trimester, site, phone, lighting and retake history. Include low-Hb cases in both development and evaluation. Keep repeat views of each patient together. Separate an untouched site or time period before any method selection. Use a representative consecutive cohort to estimate prevalence-dependent metrics and separately identify any low-Hb enrichment. Obtain blinded lid and sclera annotations on a prespecified subset spanning failures and successes. Add capture logging and a locked evaluation runner only after approval.
* **Measures.** First-attempt yield, retake success, final abstention, region precision and recall, MAE and signed error by band, sensitivity and specificity with intervals by site and trimester, and performance with abstentions explicitly counted. Plan sample sizes from required interval precision and expected positive counts before enrollment. For scale, even 90 hits in 100 independent positives give a two-sided Wilson interval of roughly 83–94%. That example is not a clinical target or a complete sample-size plan.
* **Decision.** If manual regions substantially rescue new-device errors, prioritize capture and segmentation. If both regions fail, examine acquisition and label linkage before adding complexity. If the workflow transfers and meets predeclared research criteria, advance to independent validation. An underpowered or failing stratum remains unresolved.

**What to defer.** The EI, Lab, HHR, Ridge, LightGBM, CNN-only and hybrid comparisons already exist. Repeating them without a new question adds little. A larger CNN, new calibration formula, relaxed exclusion rules and pooled adult–child training have no demonstrated priority.

**Realistic next milestone.** A reproducible adult benchmark with a locked color choice and decision rule, explicit missed-case and retake counts, and a documented independent maternal evaluation plan with sufficient low-Hb observations. This would justify a prospective research evaluation. It would not establish clinical readiness.

## 10. Reproducibility and files

The [audit scripts](./) use the existing project virtual environment. From the repository root, run each module as `.venv\Scripts\python.exe -B -m anemia_audit.MODULE` in the order below. The scripts use the local data and checkpoint paths in the existing manifests. They do not call the project's training or deployment entry points.

1. `core` records or checks the source, data, model and result digests.
2. `data` audits both workbooks and replays mirror grouping. `vision` recreates features, embeddings and temporary coded review panels. `jpeg` checks decoding.
3. `check` reconciles saved predictions and artifacts. `analysis` uses [fixed diagnostic estimators and statistics](measures.py). `context` checks formulas and site composition. `plots` renders the five aggregate figures.
4. Run `core` again for integrity. The [review notes](tables/review_notes.csv) and interpretation are human-readable qualitative audit records, separate from computed quantities. The working directory `tmp/anemia_audit_review` contains sensitive temporary panels and arrays during replay. Keep it private and clear only the generated files after inspection. No patient photographs are embedded here.

CSV columns use fractions for rates, g/dL for Hb and errors, and blank cells for undefined results. In paired_mae.csv the sign is first minus second. In classification.csv “lt” means strictly below and “le” includes equality. In calibration.csv score intervals are left-closed with the final probability bin including 1. Site codes are anonymous. Results are rounded for readability here. Use the linked tables for numerical work.

**Priority order for approval**

1. Preserve the current benchmark and keep it out of clinical decisions.
2. Secure maternal reference data and resolve pediatric provenance.
3. Test adult white balance across sites.
4. Compare decision strategies at a fixed false-positive burden.
5. Evaluate the locked workflow on new maternal subjects before considering any architecture change.
