# MatriNova Sample Test Media

Lightweight, metadata-stripped test files (**~1 MB total**) so anyone can immediately test all 3 AI screening engines on the [live app](https://matrinova-production.up.railway.app/) or a local instance.

> **Disclaimer:** These files are for software evaluation and research demos only — not medical diagnosis.

## Verified Sample Files

All outputs below were verified directly against the live MatriNova production API (`https://matrinova-production.up.railway.app/`).

### 1. Engine 1 — Maternal Anemia & HbE (`/api/anemia/analyze`)

Recommended inputs: **24 weeks pregnant**, three HbE screening questions = **No** (set them to **Yes** on the yellow sample to test the `Hb-HPLC` + `75g OGTT` safety override).

| File | Size | Resolution | Verified Result |
| :--- | :--- | :--- | :--- |
| [`anemia/anemia_normal_green.jpg`](anemia/anemia_normal_green.jpg) | 125 KB | 1024×720 | **GREEN** · `13.4 g/dL` (normal estimate) |
| [`anemia/anemia_low_hb_yellow.jpg`](anemia/anemia_low_hb_yellow.jpg) | 80 KB | 575×768 | **YELLOW** · `10.6 g/dL` · Suspected IDA → `CBC` |

### 2. Engine 2 — Diabetes / GDM Fingertip PPG (`/api/ppg/analyze`)

Compressed, anonymous fingertip pulse videos (320 px wide, 30 fps, H.264, no audio, no EXIF/metadata).

| File | Size | Recommended Inputs | Verified Result |
| :--- | :--- | :--- | :--- |
| [`diabetes_ppg/ppg_low_risk.mp4`](diabetes_ppg/ppg_low_risk.mp4) | 215 KB | Age `26`, BMI `normal`, Pregnant `Yes`, Family `No` | **GREEN** · `Low Risk (14%)` · HR `66`, SQI `91` |
| [`diabetes_ppg/ppg_elevated_risk.mp4`](diabetes_ppg/ppg_elevated_risk.mp4) | 82 KB | Age `34`, BMI `high`, Pregnant `Yes`, Family `Yes` | **RED** · `High Risk (73%)` · HR `100`, SQI `65` → `75g OGTT` |

*(With identical neutral inputs — age `30`, normal BMI, pregnant, no family history — the pure PPG difference scores `19%` vs. `27%`.)*

### 3. Engine 3 — Infant Breathing & Chest Indrawing (`/api/breathing/analyze`)

Recommended input: **Baby age `4` months** (WHO IMCI fast-breathing cutoff: `50 BPM`).

| File | Size | Phantom Signal | Verified Result |
| :--- | :--- | :--- | :--- |
| [`baby_breathing/breathing_normal_28bpm.mp4`](baby_breathing/breathing_normal_28bpm.mp4) | 232 KB | 28 BPM, `0°` phase lag | **GREEN** · `28 BPM • In-sync` · Phase `0°`, Indrawing `None`, SQI `100` |
| [`baby_breathing/breathing_urgent_indrawing_60bpm.mp4`](baby_breathing/breathing_urgent_indrawing_60bpm.mp4) | 281 KB | 60 BPM, `145°` phase lag | **RED** · `60 BPM • Indrawing` · Phase `145°`, Indrawing `Detected`, SQI `100` → `IMCI Pediatric Exam` |

## Privacy & Ethics Note

- All images and videos are stripped of EXIF/metadata and audio tracks.
- The two infant breathing files are **synthetic thoraco-abdominal optical-flow phantoms** (no real child appears). Real Bangladeshi clinical videos from the **Projahnmo** validation study (*Khan et al., BMC Digital Health 2025, PMID: 40969717*) are intentionally excluded from this public repository to protect patient privacy and comply with dataset licensing.
