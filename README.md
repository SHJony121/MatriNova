# MatriNova — মা ও শিশুর যত্ন

**Offline-first, zero-hardware maternal and infant screening & care-continuity platform for rural Bangladesh.**

> **Aethermind 2026 National Innovation Challenge** (BRAC University Computer Club)  
> **Track:** Section 2.2 — Medical & Healthcare · **Primary UN SDG:** **Target 3.8** *(accelerating Targets 3.1, 3.2 & 3.4)*  
> **Team:** Sleepy Pandas · University of Dhaka · **License:** [MIT](LICENSE)

> **Clinical & Research Notice:** **Research-based screening estimation only — not a clinical diagnosis / এটি গবেষণামূলক অনুমান — চূড়ান্ত রোগ নির্ণয় নয়।** Do not use experimental model outputs for clinical triage, reassurance, or prescriptions. Severe symptoms always bypass screening and route directly to `999` or the nearest Upazila Health Complex. Read the [anemia evaluation report](backend/REPORT.md) and [Engines 2 & 3 handoff](ENGINE_2_3_HANDOFF.md) before use.

---

## 1. Problem Statement & Solution Fit (Bangladesh)

Rural mothers and infants in Bangladesh face a compounding clinical and infrastructure gap:

1. **Maternal Anemia + 11–13% Inherited HbE / Thalassemia Burden:** Point-of-care `HemoCue` devices (`~৳45,000`) and disposable cuvettes (`~৳110/test`) suffer chronic rural stockouts. Worse, blindly escalating iron tablets in HbE/thalassemia carriers can cause iron overload.
2. **Gestational Diabetes (GDM) & the HbA1c Trap:** Standard `HbA1c` is **clinically unreliable** in pregnancy and in anemia/HbE. Mothers need timely `75g OGTT` referrals.
3. **Under-5 Pneumonia (Leading Infant Killer):** Manual 1-minute respiratory counts fail in busy clinics and frequently miss **paradoxical lower chest indrawing**.
4. **Connectivity, Literacy & Household Decision Delays:** Rural clinics face 2G/offline zones, low-literacy families cannot read dense medical text, and paper records break continuity between community screenings and hospitals.

**MatriNova** turns a community health worker's existing Android smartphone (`৳0` additional hardware) into a 3-engine physiological screening suite connected to a Bengali-first, offline-capable **Care Continuity Platform** — directly addressing all three **WHO Delays** in maternal mortality:

| WHO Delay | How MatriNova Breaks It |
| :--- | :--- |
| **Delay 1 — Deciding to seek care** | `৳0` doorstep screening + **`শুনুন` Offline Bangla Audio Guide** (pre-generated Bangla MP3s) + **`পরিবারকে শোনান`** voice readout for husbands and mothers-in-law. |
| **Delay 2 — Reaching an EmOC facility** | 3rd-trimester **Delivery Safety & 2 Blood Donors Card** + **10% discount QR Lab Vouchers** (`MN-OGTT-XXXX`, zero PII). |
| **Delay 3 — Receiving adequate care** | **Cross-Engine Priority Queue**, **1-tap WhatsApp + 0-KB pseudonymous GSM `sms:`** UHC escalation, printable **Doctor Summary**, and automatic **`HbE / Pregnancy → 75g OGTT`** safety override. |

---

## 2. Custom AI / CV / DSP Engines (Zero Prompt Wrappers)

Every screening engine uses domain-grounded computer vision, digital signal processing, and peer-reviewed physiological features — **no LLM prompt wrappers**:

| Module | Endpoint | Capture | Core AI / DSP Pipeline | Validation & Safety Rules |
| :--- | :--- | :--- | :--- | :--- |
| **1. Maternal Anemia + HbE Flag** | `POST /api/anemia/analyze` (port `8000`) | 5s inner lower-eyelid photo + 3 triage questions | Quality gate → MediaPipe/OpenCV sclera detection → learned MobileNetV3-Small U-Net eyelid segmenter (`lid_finder.pt`) → card-free sclera white-balance (with icterus warning) → 67 raw+balanced colorimetry features (`EI`, CIE `L*a*b*`, `HHR`) → **`eye-v3-blend`** (tint-trained SVR + LightGBM). | Trained on `EYES-DEFY-ANEMIA` (`179` eligible India/Italy adults; `MAE 1.23 g/dL`, `AUC 0.906` at `<11`; `12.5 g/dL` high-sensitivity referral cutoff). 3-question Bangladesh rule flags suspected **HbE / Thalassemia** for `CBC + Hb-HPLC`. *(Research-only; pregnancy unvalidated — see [REPORT.md](backend/REPORT.md).)* |
| **2. Diabetes & GDM Risk** | `POST /api/ppg/analyze` (port `8001`) | 30s fingertip camera + flash video (`30 Hz` Red PPG) | Contact & `SQI` gate → HR / HRV (`RMSSD`) + Elgendi VPG/APG arterial stiffness + 512-d **PaPaGei-S** (`ResNet1DMoE`, ICLR 2025) vascular embeddings → **`v3.2.0-maternal`** female-weighted ensemble + auxiliary glucose head + female-only South Asian fusion. | Trained on `7,494` clean VitalDB windows (`1,832` unique subjects): **`0.7479` AUROC** on women `<55y` (`91.5%` Recall / `96.6%` NPV at rule-out tier); zero-shot checked on `PPG-BP`. **Cross-Module Safety Rule:** automatically routes to **`75g OGTT`** (never `HbA1c`) if pregnant or flagged Anemic/HbE in Engine 1. |
| **3. Infant Breathing & Chest Indrawing** | `POST /api/breathing/analyze` (port `8001`) | 30s / 60s infant torso video + baby age (months) | **Zero-shot** dense Farneback optical flow + border shake subtraction + shared-SVD respiratory axis + Welch PSD + **Hilbert thoraco-abdominal phase angle (`θ`)** + `>15s` apnea check + apnea-safe `SQI ≥ 85` retake gate + WHO IMCI age cutoffs (`<2m: 60`, `2–11m: 50`, `12–59m: 40 BPM`). | Validated zero-shot on **323 Bangladeshi pediatric videos** (Projahnmo dataset): at `SQI ≥ 85%` (`91.6%` kept), **`MAE = 2.48 BPM`**, `r = 0.956`, WHO fast-breathing **Accuracy `93.2%`** (**`97.0%` sensitivity**, `92.2%` specificity, `99.1%` NPV). |
| **4. Lab Report OCR** | `POST /api/ocr/lab-report` (port `8001`) | Lab slip photo or PDF | Local `RapidOCR` / `PyMuPDF` extraction of Hb, HbA1c, Fasting Glucose, 2h OGTT, and RR strictly for human verification (raw files never persisted). | Feeds verified lab ground truth into the **Closed-Loop `\|AI − Lab\|` Calibration Monitor** in `/programme`. |

---

## 3. Care-Continuity Platform & Features

- **4-Role Authentication & Ownership (`engines/auth.py`, `engines/guard.py`):** Server-enforced `HttpOnly` cookie sessions with `mother`, `health_worker`, `lab`, and `admin` roles, backed by **Supabase PostgreSQL + Row-Level Security** (`supabase/migrations/`) or local SQLite fallback.
  - **Self-Registration (`POST /api/auth/register`):** Public sign-up on `/` for **Mothers** (with optional pregnancy weeks & baby profile) and **Health Workers** (`brac_chw`, `dghs_clinic`, `rmg_factory`); `admin` and `lab` accounts remain strictly admin-provisioned.
  - **Mother Birth Transition (`POST /api/mother/delivery`):** A pregnant mother who gives birth can record her delivery and newborn directly from her Home screen, preserving pregnancy history and immediately unlocking `/screen/breathing` (with the `<2m: ≥60 BPM` WHO cutoff) and the **Bangladesh EPI Vaccination Timeline**.
- **Offline-First Bengali PWA (`IndexedDB v3` + Sync):** Atomic local writes with exponential-backoff sync (`POST /api/sync`), versioned Service Worker precache, and per-user isolated local storage.
- **Zero-Reading Bangla Audio (`100% Free`):**
  - **Offline Audio Hub (`/guide`):** 7 pre-generated Bangla MP3 chapters (`public/audio/*.mp3`) prioritized by pregnancy week + 12 guardrailed WHO/DGHS Q&A cards (zero prescriptions).
  - **`পরিবারকে শোনান` (Play for Family):** Deterministic, non-prescriptive Bangla voice alerts on Yellow/Red results addressing husbands and mothers-in-law.
  - **3-Tier Playback (`useBanglaTTS.ts`):** Local offline MP3 → native device `bn` Web Speech voice → free server fallback (`POST /api/tts/speak` via `gTTS`) → readable transcript fallback.
- **Urgent Escalation (`Escalate.tsx`):** 1-tap structured **WhatsApp (`wa.me`)** UHC handoff + **0-KB pseudonymous GSM `sms:`** fallback (Android/iOS compatible, zero patient name/address in SMS) + persistent `tel:999` SOS dialog.
- **Zero-PII QR Partner-Lab Vouchers (`/voucher/:code`):** Opaque codes (`MN-OGTT-4821`) exposing only test name and 10% discount; only a signed-in partner lab can redeem, and duplicate redemptions return **`HTTP 409`**.
- **Admin Programme Console (`/programme`):** Live **UN SDG 3.8 / 3.1 / 3.2 / 3.4** strip, **Closed-Loop `|AI − Lab|` Calibration & 30-day Drift Monitor**, **Consented Research Dataset Counter**, **Flat `৳60` Partner-Lab Settlement Ledger**, **Upazila Supply Demand Planning** (clinician-confirmed buffer only), editable **BDT Cost-Savings Calculator**, and PII-free **CSV & DHIS2 CSV** exports.

---

## 4. UN SDG Alignment (Section 2.0)

MatriNova directly targets **UN SDG Target 3.8 (Universal Health Coverage)** — delivering `৳0` screening for rural mothers, `10%` lab discounts, and zero-hardware access on existing Android phones — while accelerating three linked targets measured live on `/programme`:

- **SDG Target 3.1 (Maternal Mortality):** Early maternal anemia + HbE/thalassemia flagging, ANC milestones, EmOC blood-donor readiness, and family voice escalation.
- **SDG Target 3.2 (Newborn & Under-5 Mortality):** Zero-shot infant fast-breathing & chest-indrawing detection (`97.0%` sensitivity on Bangladesh Projahnmo) + EPI vaccination reminders.
- **SDG Target 3.4 (NCDs):** Non-invasive 30s PPG Diabetes/GDM screening routed safely to confirmatory `75g OGTT`.

---

## 5. Sustainable Business Model (Section 6.3)

Mothers pay **`৳0`**. Full unit economics (`COGS < ৳3/scan`, `~82%` gross margin) are documented in [BUSINESS_CASE.md](BUSINESS_CASE.md):

| Buyer Segment | Pricing | Value Proposition |
| :--- | :--- | :--- |
| **RMG Garment Factories (Year 1 Cashflow)** | `৳200 / female worker / year` | Reduces anemia-driven absenteeism across `2.5M+` female workers and exports 1-click buyer ESG audit reports (H&M / ILO Better Work). |
| **NGOs & Donors (BRAC, UNICEF, Save the Children)** | `৳250–400 / active CHW / month` | Replaces naked-eye pallor & paper logs with offline screening, home-visit prioritization, Bangla audio counseling, and live SDG reporting. |
| **DGHS Community Clinics (Year 2–3 Scale)** | `৳1,500–2,500 / clinic / month` | Cuts recurring `HemoCue` cuvette + glucose strip costs by ~85–90% while exporting clean, PII-free **DHIS2 CSV** into the national MIS. |
| **Partner Diagnostic Labs (Transaction Layer)** | **Flat `৳60` / redeemed QR** | Paid strictly after verified QR redemption (`409` lock). **Zero `%` commission and zero payment to any doctor or health worker** (zero kickbacks). |

---

## 6. Quick Start (Run Locally)

### 1. Environment Setup
Copy `.env.example` to `.env` and set your own passwords (never commit `.env`):
- `MATRINOVA_ADMIN_PASSWORD` (10+ characters, username `admin`)
- `MATRINOVA_DEMO_PASSWORD` (8+ characters, seeds sample accounts `nasima`, `kamal`, `rokeya`, `savarlab`, `fatema`, `rabeya`, `sumaiya`)
- Optional: `DATABASE_URL` / `SUPABASE_DATABASE_URL` for Supabase PostgreSQL (falls back to local SQLite `backend/data/matrinova_platform.db`).

### 2. Start Services
MatriNova runs two isolated Python services (MediaPipe on port `8000` uses NumPy 1.x; Engines + Platform on port `8001` use NumPy 2.x) plus the Vite frontend:

```powershell
# Terminal 1 — Engines, Auth, Platform, OCR & TTS (port 8001)
py -3.11 -m venv .venv-engines
.\.venv-engines\Scripts\python.exe -m pip install -r requirements-engines.txt
.\.venv-engines\Scripts\python.exe -m uvicorn engines.api:app --host 127.0.0.1 --port 8001

# Terminal 2 — Anemia Engine v3 (port 8000, see backend/README.md)
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

# Terminal 3 — React 19 PWA Frontend (port 5173)
npm install
npm run dev
```

Open **http://localhost:5173/**. You can sign in with a seeded account or click **`নিবন্ধন · Register`** to create a new Mother or Health Worker account. For Docker / Hugging Face Spaces + Vercel deployment, see [DEPLOYMENT.md](DEPLOYMENT.md).

---

## 7. Project Structure & Key Endpoints

```text
src/
  App.tsx                     Role-gated routes (mother, health_worker, lab, admin)
  components/
    account/                  Login + Self-Registration, Account & password management
    admin/                    Overview, People, SignIns, Families, Programme, Insights, Activity, System
    anemia/ diabetes/ breathing/  Live & Demo capture flows with quality gates
    care/                     Mother profile, PregnancyCard, DeliverySafetyCard, EpiTimeline, HbeOgttBanner
    guide/                    AudioGuide (7 offline Bangla MP3 chapters + 12 Q&A cards)
    home/                     CHW Home, PriorityList, MotherHome (with birth transition), PatientCard
    passport/                 Passport, ResultView, Escalate (WhatsApp + GSM SMS), LabEntry, Trends, VoucherCard
    voucher/                  LabHome & zero-PII VoucherVerify
  hooks/                      useSession, useOfflineStore, useBanglaTTS, useCameraTorch, useLanguage
  services/                   platformApi, screeningApi, offlineStore, syncService, clinical, priorities,
                              familyMessage, audioGuide, escalation, supervisorMetrics
backend/                      Engine 1 FastAPI service (port 8000), training scripts, REPORT.md
engines/                      Engines 2 & 3, OCR, TTS, Auth, Guard, Platform & Admin APIs (port 8001)
ml/                           Dataset prep & validation scripts (VitalDB, PPG-BP, PaPaGei-S, Projahnmo, AIR-400)
public/audio/                 7 pre-generated offline Bangla MP3 chapters
supabase/migrations/          PostgreSQL + RLS schema migrations
tests/                        Pytest (engines, platform, OCR, RBAC access) & Playwright E2E tests
```

**Core API Routes:** `POST /api/auth/login`, `POST /api/auth/register`, `POST /api/anemia/analyze`, `POST /api/ppg/analyze`, `POST /api/breathing/analyze`, `POST /api/ocr/lab-report`, `POST /api/tts/speak`, `POST /api/sync`, `POST /api/mother/delivery`, `GET /api/vouchers/{code}`, `POST /api/vouchers/{code}/redeem`, `GET /api/supervisor/analytics`, `GET /api/supervisor/export`.

---

## 8. Checks & Verification

```sh
npm test                                                                 # 12 suites / 84 frontend unit tests
npm run build                                                            # TypeScript + Vite + Service Worker
pytest tests/test_ppg_engine.py tests/test_breathing_engine.py tests/test_engine_api.py tests/test_platform_api.py tests/test_access.py -v
pytest backend/tests -q                                                  # Anemia engine & training tests
npm run test:e2e                                                         # Playwright mobile browser E2E
```

---

## 9. AI Tools, Open-Source Models & Third-Party Disclosure (Section 7.2)

In full compliance with **Aethermind 2026 Rulebook Section 7.2**:

- **Custom Models & Signal Processing Built by the Team:** MobileNetV3-Small U-Net eyelid segmenter (`lid_finder.pt`), `eye-v3-blend` (SVR + LightGBM), `v3.2.0-maternal` multi-task PPG ensemble, and zero-shot Farneback optical-flow + Hilbert phase-angle respiratory engine.
- **Pretrained Open-Source Weights & Libraries:** Nokia Bell Labs **PaPaGei-S** (`ResNet1DMoE`, ICLR 2025), MediaPipe Face Mesh, PyTorch / Torchvision, LightGBM, scikit-learn, SciPy, OpenCV, `RapidOCR` (`rapidocr-onnxruntime`), `PyMuPDF`, FastAPI, React 19, Vite, TypeScript, Recharts, `date-fns`, `lucide-react`, `qrcode.react`, PostgreSQL/Supabase (`psycopg`), and SQLite.
- **Audio & External Integrations:** `gTTS` (Google Translate TTS) was used to pre-generate the 7 offline Bangla MP3 chapters in `public/audio/` and power the `/api/tts/speak` fallback alongside the browser `Web Speech API`. External deep links use `wa.me`, `sms:`, and `tel:999`.
- **Public Research Datasets (Training / Validation Only — Raw Data Gitignored):** `EYES-DEFY-ANEMIA` (India + Italy), `CP-AnemiC` (audited & paused due to duplicate-label conflicts — see [FINAL_RESEARCH_AUDIT.md](anemia_audit/FINAL_RESEARCH_AUDIT.md)), `VitalDB`, `PPG-BP`, Bangladesh `Projahnmo` Pediatric Chest-Wall Video Dataset, and `AIR-400`.
- **AI Coding Assistants:** AI coding tools (Claude Code and Gemini Antigravity) assisted with software engineering, refactoring, test generation, and documentation.
- **Synthetic Demo Media Disclosure:** All synthetic demo fixtures in Demo Mode are explicitly labeled (`DEMO` / `নমুনা রিপোর্ট`) across the UI, saved records, speech, and referrals. No AI-generated patient photos are bundled.

---

## 10. Clinical References & Team

- **Clinical Policies:** Pregnancy anemia screening tiers (`7` / `11 g/dL`, non-pregnant `8` / `12 g/dL`) are a project referral policy (see [backend/README.md](backend/README.md#threshold-policy)). Fast-breathing thresholds follow the [WHO IMCI Handbook](https://iris.who.int/bitstream/handle/10665/42939/9241546441.pdf). Full literature bibliography is in [RESEARCH_PAPERS.md](RESEARCH_PAPERS.md).
- **Team Sleepy Pandas (University of Dhaka):** Sharfraz Khan Hridue · Md. Rushan Jamil · Md. Shahriar Hasan Jony · S M Shamiun Ferdous.

## License

Released under the [MIT License](LICENSE).
