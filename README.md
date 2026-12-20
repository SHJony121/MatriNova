# MatriNova · মাতৃনোভা

**মা ও শিশুর যত্ন** · Offline-first maternal and child health screening for rural Bangladesh.

MatriNova turns a community health worker's Android phone into a screening tool. It checks mothers for **anemia** from an eyelid photo and for **gestational diabetes risk** from a fingertip pulse video. It checks babies for **pneumonia danger signs** from a breathing video. Results are kept in a digital health passport, and the app helps make sure every warning ends in a clinic visit.

- **Competition:** Aethermind 2026 National Innovation Challenge (BUCC)
- **Category:** 2.2 Medical and Healthcare
- **UN SDG:** Target 3.8 (universal health coverage), also supporting 3.1, 3.2 and 3.4
- **Team:** Sleepy Pandas, University of Dhaka

> **Note:** MatriNova gives screening estimates, not a diagnosis. It never suggests medicines or doses. Danger signs always go to `999` or the nearest Upazila Health Complex.

---

## Features

**Screening (AI)**
- **Anemia:** an eyelid photo plus 3 questions. It also flags possible HbE / thalassemia.
- **Diabetes / GDM risk:** a 30-second fingertip video with the flash on.
- **Baby breathing:** a torso video. It counts breathing rate and detects chest indrawing, using WHO age cut-offs.
- **Lab report OCR:** reads Hb, glucose and OGTT values from a photo of a lab slip.

**Care**
- **Health passport:** pregnancy weeks, ANC visits, EPI vaccine schedule and lab results.
- **Visit list:** a daily home-visit list ranked by risk across all three screenings.
- **HbE → OGTT rule:** a mother flagged for HbE is always referred for a 75 g OGTT instead of HbA1c.
- **Delivery-safety card:** two blood donors from week 28.
- **Home checks:** mothers can screen themselves at home, and their health worker sees the result.
- **Birth records:** a mother records her delivery, which starts newborn screening and vaccine reminders.

**Communication**
- **Play for Family (পরিবারকে শোনান):** a Bangla voice message for the husband and mother-in-law.
- **Audio guide:** offline Bangla chapters and Q&As for mothers who can't read.
- **Referrals:** one-tap WhatsApp or SMS to the Upazila Health Complex, using a patient code instead of a name.
- **SOS:** a `999` emergency button.

**Partners and programmes**
- **QR lab vouchers:** each code can be redeemed only once, by a signed-in partner lab.
- **Admin dashboard:** SDG numbers, AI vs lab accuracy, referral completion, supply planning and cost calculator.
- **Exports:** CSV and DHIS2-ready CSV, without personal data.

**Platform**
- **Works offline:** data syncs when the phone is back online.
- **Four roles:** mother, health worker, lab and admin, each with its own login.
- **Language:** Bangla first, with English alongside.

---

## Screenshots

These are real captures of the running app in demo mode, using fictional test families.

### Health worker

<table>
  <tr>
    <td align="center" width="33%"><img src="docs/screenshots/01-login.jpg" width="250" alt="Login screen"><br><b>Login and registration</b></td>
    <td align="center" width="33%"><img src="docs/screenshots/02-visit-priority-list.jpg" width="250" alt="Home-visit priority list"><br><b>Today's visit list</b><br><sub>Ranked 0–100 across all screenings and care gaps</sub></td>
    <td align="center" width="33%"><img src="docs/screenshots/07-health-passport.jpg" width="250" alt="Health passport"><br><b>Health passport</b><br><sub>Shows the HbE → OGTT warning</sub></td>
  </tr>
</table>

### Screening results

<table>
  <tr>
    <td align="center" width="33%"><img src="docs/screenshots/03-anemia-result.jpg" width="250" alt="Anemia result"><br><b>Anemia screening</b><br><sub>Hb estimate from an eyelid photo</sub></td>
    <td align="center" width="33%"><img src="docs/screenshots/06-diabetes-result.jpg" width="250" alt="Diabetes risk result"><br><b>Diabetes / GDM risk</b><br><sub>From a 30-second fingertip video</sub></td>
    <td align="center" width="33%"><img src="docs/screenshots/08-baby-breathing-indrawing.jpg" width="250" alt="Baby breathing result"><br><b>Baby breathing</b><br><sub>Fast breathing + chest indrawing → urgent</sub></td>
  </tr>
</table>

### Family message and referral

<table>
  <tr>
    <td align="center" width="33%"><img src="docs/screenshots/04-family-message-and-referral.jpg" width="250" alt="Play for family and referral"><br><b>Play for Family + referral</b><br><sub>Bangla voice message, WhatsApp / SMS without names</sub></td>
    <td align="center" width="33%"><img src="docs/screenshots/06b-diabetes-hbe-ogtt-referral.jpg" width="250" alt="HbE to OGTT referral code"><br><b>HbE → OGTT rule</b><br><sub>Referral code asks for OGTT, not HbA1c</sub></td>
    <td align="center" width="33%"><img src="docs/screenshots/09-bangla-audio-guide.jpg" width="250" alt="Bangla audio guide"><br><b>Bangla audio guide</b><br><sub>Chapters picked for the mother's stage</sub></td>
  </tr>
</table>

### Mother and partner lab

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/screenshots/10-mother-home.jpg" width="250" alt="Mother home"><br><b>Mother's home</b><br><sub>Pregnancy progress and home checks</sub></td>
    <td align="center" width="50%"><img src="docs/screenshots/12-lab-voucher-redeem.jpg" width="250" alt="Lab voucher page"><br><b>Partner lab</b><br><sub>Voucher check and redeemed list</sub></td>
  </tr>
</table>

### Programme admin

<p align="center"><img src="docs/screenshots/13-admin-programme-dashboard.jpg" width="820" alt="Programme dashboard"><br><b>Programme dashboard</b>: screening totals, SDG numbers, AI vs lab accuracy</p>

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/screenshots/14-ai-vs-lab-calibration.jpg" width="400" alt="AI vs lab calibration"><br><b>AI vs lab accuracy</b><br><sub>Warns when recent accuracy drifts</sub></td>
    <td align="center" width="50%"><img src="docs/screenshots/15-supply-planning.jpg" width="400" alt="Supply planning"><br><b>Upazila supply planning</b><br><sub>30-day test demand + 20 % buffer</sub></td>
  </tr>
</table>

---

## Tech stack

| Part | Technology |
| :--- | :--- |
| Frontend | React 19, TypeScript, Vite, PWA (IndexedDB, service worker) |
| Backend | Python, FastAPI (two services: ports 8000 and 8001) |
| AI / ML | PyTorch, OpenCV, MediaPipe, LightGBM, scikit-learn, SciPy, PaPaGei-S |
| Database | PostgreSQL (Supabase) or SQLite |
| Testing | Vitest, Pytest, Playwright |
| Hosting | Docker, Hugging Face Spaces, Vercel |

---

## How the AI works

We built our own computer vision and signal processing pipelines. **No ChatGPT or other LLM prompts are used for screening.**

| Engine | How it works | Tested on |
| :--- | :--- | :--- |
| Anemia | Finds the eyelid with a U-Net model, corrects the colour, extracts 67 colour features, then predicts Hb with SVR + LightGBM. | EYES-DEFY-ANEMIA: MAE 1.23 g/dL, AUC 0.906 |
| Diabetes risk | Cleans the pulse signal, takes heart-rate, HRV and artery-stiffness features plus PaPaGei-S embeddings, then runs a female-weighted model. | VitalDB: AUROC 0.748, NPV 96.6 % (women under 55) |
| Baby breathing | Optical flow on the video measures chest and belly movement and the breathing rate; the phase between them detects indrawing. | 323 Bangladeshi child videos: MAE 2.48 breaths/min, 97 % sensitivity |

Details and limits are in [backend/REPORT.md](backend/REPORT.md) and [ENGINE_2_3_HANDOFF.md](ENGINE_2_3_HANDOFF.md).

---

## Project structure

```text
MatriNova/
├── src/                    React frontend
│   ├── components/
│   │   ├── account/        login, registration, account settings
│   │   ├── admin/          admin pages and programme dashboard
│   │   ├── anemia/         anemia screening
│   │   ├── diabetes/       diabetes screening
│   │   ├── breathing/      baby breathing screening
│   │   ├── care/           pregnancy, delivery safety, vaccines
│   │   ├── guide/          Bangla audio guide
│   │   ├── home/           home screens and visit priority list
│   │   ├── passport/       health passport, results, referrals
│   │   └── voucher/        lab voucher pages
│   ├── hooks/              session, offline store, speech, camera
│   └── services/           API calls, sync, clinical rules (with tests)
├── backend/                anemia engine service (port 8000)
├── engines/                diabetes + breathing engines, OCR, login, data API (port 8001)
├── ml/                     dataset preparation and validation scripts
├── public/audio/           offline Bangla audio files
├── supabase/migrations/    database schema
├── tests/                  server tests and browser tests
├── .env.example            settings template
├── DEPLOYMENT.md           hosting guide
├── BUSINESS_CASE.md        business model and costs
└── LICENSE                 MIT license
```

---

## Getting started

### Requirements
- Node.js 20 or newer
- Python 3.11

### 1. Settings

Copy `.env.example` to `.env`. Then set:

- `MATRINOVA_ADMIN_PASSWORD`: at least 10 characters. The admin username is `admin`.
- `MATRINOVA_DEMO_PASSWORD`: at least 8 characters. It creates demo accounts:
  - health workers `nasima`, `kamal`, `rokeya`
  - lab `savarlab`
  - mothers `fatema`, `rabeya`, `sumaiya`
- `DATABASE_URL` (optional): for Supabase. Without it, a local SQLite file is used.

Never commit your `.env` file.

### 2. Run

Open three terminals:

```powershell
# Terminal 1: engines and data API (port 8001)
py -3.11 -m venv .venv-engines
.\.venv-engines\Scripts\python.exe -m pip install -r requirements-engines.txt
.\.venv-engines\Scripts\python.exe -m uvicorn engines.api:app --host 127.0.0.1 --port 8001
```

```powershell
# Terminal 2: anemia engine (port 8000), setup in backend/README.md
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

```powershell
# Terminal 3: web app (port 5173)
npm install
npm run dev
```

Open <http://localhost:5173> and sign in with a demo account, or register a new one.

For online hosting, see [DEPLOYMENT.md](DEPLOYMENT.md).

---

## Usage

1. **Health worker:** sign in → see today's visit list → pick a mother → run a screening → play the family message or send a referral.
2. **Mother:** sign in → view her passport → run a home check → listen to the audio guide.
3. **Lab:** sign in → scan or type the voucher code → redeem it and enter the result.
4. **Admin:** sign in → open **Programme** to see results, accuracy and reports.

**Demo mode** works without a camera, and all its results are marked as samples.

---

## Test results

Results from the latest run on the current code (21 Dec 2026).

**Frontend unit tests: 84 / 84 passed** (`npm test`, Vitest, 12 files)

| Test file | What it checks | Passed |
| :--- | :--- | :---: |
| `escalation.test.ts` | WhatsApp / SMS referral codes, no names, HbE → OGTT, 160-character limit | 14 / 14 |
| `careSchedule.test.ts` | ANC and EPI vaccine schedule, phone number format | 13 / 13 |
| `familyMessage.test.ts` | Bangla family message, no doses, donor reminder | 12 / 12 |
| `syncService.test.ts` | Offline sync and retry | 9 / 9 |
| `audioGuide.test.ts` | Audio chapters picked by pregnancy week and child age | 8 / 8 |
| `priorities.test.ts` | Home-visit score and badges | 8 / 8 |
| `screeningApi.test.ts` | Screening API calls and demo results | 7 / 7 |
| `careCalculations.test.ts` | Pregnancy week and due date | 4 / 4 |
| `offlineStore.test.ts` | Offline storage | 4 / 4 |
| `clinical.test.ts` | Clinical thresholds | 3 / 3 |
| `offlineStore.migration.test.ts` | Storage upgrade | 1 / 1 |
| `supervisorMetrics.test.ts` | Programme cost calculator | 1 / 1 |

**Production build: passed** (`npm run build`: type check, Vite build, service worker)

**Server tests: 70 / 70 passed** (Pytest)

| Test file | What it checks | Passed |
| :--- | :--- | :---: |
| `test_access.py` | Login, roles, who can see and change what | 28 / 28 |
| `test_platform_api.py` | Sync, vouchers, programme analytics, exports | 14 / 14 |
| `test_engine_api.py` | Diabetes and breathing API endpoints | 8 / 8 |
| `test_care_gap_scenarios.py` | Fictional families from start to finish | 7 / 7 |
| `test_breathing_engine.py` | Breathing rate and indrawing detection | 6 / 6 |
| `test_ppg_engine.py` | Pulse signal processing | 5 / 5 |
| `test_ocr_api.py` | Lab report reading | 2 / 2 |

**Anemia engine tests: 41 passed, 6 skipped** (`pytest backend/tests`). The 6 skipped tests need the research datasets (EYES-DEFY-ANEMIA, CP-AnemiC) and trained model files, which are not stored in the repository.

**Browser end-to-end tests:** `npm run test:e2e` (Playwright)

`tests/care_gap_scenarios.py` creates five **fictional** families. They are used to check the visit score, AI vs lab accuracy, the referral ledger, supply planning, and that exports contain no personal data.

### Run the tests yourself

```powershell
npm test
npm run build
.\.venv-engines\Scripts\python.exe -m pytest tests -q --ignore=tests/container_check.py
.\.venv\Scripts\python.exe -m pytest backend/tests -q
npm run test:e2e
```

---

## UN SDG alignment

| Target | How MatriNova helps | Measured on the dashboard |
| :--- | :--- | :--- |
| **3.8** Universal health coverage (main target) | Free screening on phones people already have, working offline | Mothers and children screened, referral completion rate |
| **3.1** Maternal mortality | Early anemia and HbE detection, delivery preparation | Red and yellow alerts for mothers |
| **3.2** Newborn and child mortality | Pneumonia danger-sign screening for babies | Children screened, breathing referrals |
| **3.4** Non-communicable diseases | Gestational diabetes risk sent for OGTT | OGTT referrals in the last 30 days |

---

## Business model

Mothers always use MatriNova for free. Organisations pay:

| Customer | Price |
| :--- | :--- |
| NGO health programmes | ৳250–400 per health worker per month |
| Garment factories | ৳200 per female worker per year |
| Verified completed referrals | ৳60 per referral, paid by the programme |
| Government clinics (later) | Per-district yearly contract |

Full details: [BUSINESS_CASE.md](BUSINESS_CASE.md).

---

## Privacy and safety

- Photos and videos are deleted after analysis.
- Referral messages and QR codes carry no names or addresses.
- Exports contain no personal data.
- Lab results are used for research only with the mother's consent.
- No medicine or dose is ever suggested.

---

## AI tools and third-party credits

As required by rulebook section 7.2:

- **AI coding assistants:** Claude Code and Gemini Antigravity. They helped with code, tests, fictional test data (`tests/care_gap_scenarios.py`) and documentation. The team reviewed and tested all of it.
- **AI-generated audio:** the Bangla audio files in `public/audio/` were made with gTTS (Google Text-to-Speech). The phone's own voice is used through the Web Speech API.
- **Pretrained model:** PaPaGei-S by Nokia Bell Labs.
- **Open-source libraries:**
  - **Backend and ML:** PyTorch, OpenCV, MediaPipe, LightGBM, scikit-learn, SciPy, NumPy, FastAPI, RapidOCR, PyMuPDF
  - **Frontend:** React, Vite, TypeScript, Recharts, date-fns, lucide-react, qrcode.react
- **Services:** Supabase / PostgreSQL, WhatsApp click-to-chat links (`wa.me`).
- **Datasets** (for training and testing only, not included in the repository): EYES-DEFY-ANEMIA, CP-AnemiC, VitalDB, PPG-BP, Projahnmo (Bangladesh), AIR-400.
- **Demo media:** the demo-mode eyelid image is drawn by code, and every demo result is labelled as a sample.

Medical references are in [RESEARCH_PAPERS.md](RESEARCH_PAPERS.md).

---

## Limitations

- The anemia and diabetes models still need testing on pregnant Bangladeshi women.
- Screening needs internet. Records, vouchers and the audio guide work offline.
- **Next steps:** an ethics-approved pilot with an NGO, on-device models for full offline use, and DGDA approval.

---

## Team

**Sleepy Pandas, University of Dhaka**

| Name | GitHub |
| :--- | :--- |
| Sharfraz Khan Hridue | [@blueblood897](https://github.com/blueblood897) |
| Md. Rushan Jamil | [@Rushu41](https://github.com/Rushu41) |
| Md. Shahriar Hasan Jony | [@SHJony121](https://github.com/SHJony121) |
| S M Shamiun Ferdous | Shamiun Ferdous |

---

## License

This project is licensed under the [MIT License](LICENSE).
