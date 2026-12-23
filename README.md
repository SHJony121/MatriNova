# MatriNova · মাতৃনোভা

**মা ও শিশুর যত্ন** · Offline-first maternal and child health screening for rural Bangladesh.

MatriNova turns a community health worker's Android phone into a screening tool. It checks mothers for **anemia** from an eyelid photo and for **gestational diabetes risk** from a fingertip pulse video. It checks babies for **pneumonia danger signs** from a breathing video. Results are kept in a digital health passport, and the app helps make sure every warning ends in a clinic visit.

- **Competition:** Aethermind 2026 National Innovation Challenge (BUCC)
- **Category:** 2.2 Medical and Healthcare
- **UN SDG:** Target 3.8 (universal health coverage), also supporting 3.1, 3.2 and 3.4
- **Team:** Sleepy Pandas, University of Dhaka
- **Live app:** [matrinova-production.up.railway.app](https://matrinova-production.up.railway.app/) · **Test media:** [`samples/`](samples/README.md) (`< 1 MB` total, all 3 AI engines)

> **Try it live (demo accounts, password `DemoPass2026`):** Health worker `nasima` · Mother `fatema` · Partner lab `savarlab` — then upload any file from [`samples/`](samples/README.md) to test all three AI engines right away.

> **Note:** MatriNova gives screening estimates, not a diagnosis. It never suggests medicines or doses. Danger signs always go to `999` or the nearest Upazila Health Complex.

---

## Key features

**Screening (AI)**
- **Anemia:** an eyelid photo (with an in-app touch/mouse eye cropper and iPhone HEIC/HEIF support) plus 3 questions. It also flags possible HbE / thalassemia.
- **Diabetes / GDM risk:** a 30-second fingertip video with the flash on.
- **Baby breathing:** a torso video. It counts breathing rate and detects chest indrawing, using WHO age cut-offs.
- **Lab report OCR:** reads Hb, glucose and OGTT values from a photo of a lab slip.

**Care**
- **Health passport:** pregnancy weeks, ANC visits, EPI vaccine schedule and lab results.
- **Visit list:** a daily home-visit list ranked by risk across all three screenings.
- **HbE → OGTT rule:** a mother flagged for HbE is always referred for a 75 g OGTT instead of HbA1c.
- **Delivery-safety card:** blood group, two donors and a C-section hospital for anemic mothers from week 28.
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
| Hosting | Single-Origin Docker + Nginx (Railway), Supabase PostgreSQL |

---

## How the AI works

We built our own computer vision and signal processing pipelines. **No ChatGPT or other LLM prompts are used for screening.**

| Engine | How it works | Tested on |
| :--- | :--- | :--- |
| Anemia | Finds the eyelid with a U-Net model, corrects the colour, extracts 67 colour features, then predicts Hb with SVR + LightGBM. | EYES-DEFY-ANEMIA: MAE 1.23 g/dL, AUC 0.906 |
| Diabetes risk | Cleans the pulse signal, takes heart-rate, HRV and artery-stiffness features plus PaPaGei-S embeddings, then runs a female-weighted model. | VitalDB: AUROC 0.748, NPV 96.6 % (women under 55). On outside hospital data (PPG-BP, 115 women) AUROC was only 0.589, so this engine is experimental. |
| Baby breathing | Optical flow on the video measures chest and belly movement and the breathing rate; the phase between them detects indrawing. | 323 Bangladeshi child videos: 91.4 % sensitivity, 90.5 % specificity, MAE 3.65 breaths/min. On the 296 clearest: 97.0 %, 92.2 % and 2.48. |

Details and limits are in [backend/REPORT.md](backend/REPORT.md) and [docs/ENGINE_2_3_HANDOFF.md](docs/ENGINE_2_3_HANDOFF.md).

### AI integration: more than a prompt wrapper

AI in MatriNova is the measuring instrument itself. It replaces a haemoglobin meter, a glucose strip and a manual breath count. There is no chatbot and no call to an outside AI API anywhere in screening.

| Engine | Our own model and data processing | What the AI decides | Safety rule applied afterwards |
| :--- | :--- | :--- | :--- |
| **Anemia** | Our trained U-Net finds the eyelid and the white of the eye. The white is used to correct the camera's colour, so no colour card is needed. 67 colour features feed an SVR + LightGBM + Ridge blend. | Haemoglobin estimate in g/dL | Below 12.5 → CBC; below 7 → urgent. Hb below 11 plus any "yes" to the three HbE questions → Hb-HPLC, not more iron. |
| **Diabetes / GDM** | Pulse signal from the red channel, with a quality score. 30 heart-rate, HRV and artery-stiffness features plus 512 PaPaGei-S embeddings go into a three-model ensemble (logistic regression, LightGBM, PaPaGei probe). The result is combined with maternal risk factors. | Risk tier and the factor that raised it most | Pregnancy or an anemia/HbE flag → always a 75 g OGTT, never HbA1c. |
| **Baby breathing** | Optical flow on the chest and belly, with camera shake removed. Spectral analysis gives the breathing rate, and the chest–belly phase angle reveals indrawing. | Breaths per minute, indrawing, breathing pause | WHO IMCI age cut-offs (60 / 50 / 40). A pause longer than 15 seconds is always red. |

**How the AI is built into the whole product, not just one screen:**

1. **Quality first.** Every engine rejects unusable input (blurry or dark photos, no finger on the camera, too much movement) and asks for a retake in Bangla, instead of guessing.
2. **Explainable output.** Results show the measured values, the diabetes risk drivers and an optional eyelid overlay, so the health worker can see why.
3. **Engines inform each other.** An anemia or HbE flag from the eyelid engine changes the diabetes referral to a 75 g OGTT.
4. **AI drives the workflow.** Each result feeds the 0–100 visit priority score, the Bangla family message, the SMS or WhatsApp referral code, the lab voucher and supply planning.
5. **Closed feedback loop.** Lab results entered from a slip (read by local OCR) are paired with the AI estimate. The admin dashboard tracks average error and bias, and warns when the last 30 days are more than 25 % worse. With the mother's consent, these pairs become a Bangladeshi re-training set.
6. **No language model in clinical text.** Family messages and the audio guide use fixed, reviewed Bangla text that works offline. The question assistant (প্রশ্ন করুন) matches the mother's question to reviewed answers on the phone itself, using text similarity, and sends danger words such as bleeding or convulsions straight to the 999 emergency screen. Nothing is generated, so it never invents medical advice or names a medicine dose.
7. **Low cost by design.** All models run on standard CPUs (about 23 seconds of computing per three-part screening). The models total under 28 MB and can move onto the phone later.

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
├── samples/                lightweight verified test media for all 3 AI engines
├── deploy/                 Nginx config and container startup script
├── docs/                   screenshots, master plan, handoff notes, and references
├── research/               model audits, benchmarks, and validation plots
├── Dockerfile              single-origin multi-stage production container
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

### 3. Run the tests

```powershell
npm test               # frontend unit tests
npm run build          # type check and production build
.\.venv-engines\Scripts\python.exe -m pytest tests -q --ignore=tests/container_check.py
.\.venv\Scripts\python.exe -m pytest backend/tests -q
```

---

## Usage

1. **Health worker:** sign in → see today's visit list → pick a mother → run a screening → play the family message or send a referral.
2. **Mother:** sign in → view her passport → run a home check → listen to the audio guide.
3. **Lab:** sign in → scan or type the voucher code → redeem it and enter the result.
4. **Admin:** sign in → open **Programme** to see results, accuracy and reports.

**Demo mode** works without a camera, and all its results are marked as samples.

---

## Sample test media

Want to test all 3 AI screening engines right away? Lightweight, metadata-stripped test files (**~1 MB total** — including synthetic infant-breathing phantoms with zero real child data) are ready in [`samples/`](samples/README.md) with verified expected outputs for every file.

---

## Features in detail

### 1. AI screening engines

**Anemia screening with HbE awareness**
- **What it does:** estimates a mother's haemoglobin (Hb) from a photo of the inner lower eyelid, with no needle and no blood test.
- **How it works:**
  1. An in-app touch/mouse eye cropper frames the lower eyelid; JPEG, PNG, WebP and iPhone HEIC/HEIF uploads are accepted, and a quality check rejects blurry or badly lit photos.
  2. A U-Net model outlines the eyelid, and the white of the eye is used to correct the camera's colour.
  3. An SVR + LightGBM model predicts Hb from 67 colour features.
  4. Three short questions flag a possible inherited **HbE / thalassemia** trait, which is common in Bangladesh.
- **Why it matters:** in HbE carriers, extra iron tablets don't fix the anemia and can cause iron overload. Flagged mothers are referred for **CBC + Hb-HPLC** instead.

**Gestational diabetes (GDM) risk**
- **What it does:** flags diabetes risk from a 30-second fingertip video taken with the phone's flash.
- **How it works:** the app extracts the pulse waveform and checks its quality. It then computes heart rate, heart-rate variability and arterial-stiffness features, and combines them with **PaPaGei-S** pulse embeddings in a model weighted for women.
- **Why it matters:** the model is built to rule out low-risk mothers (high NPV), so confirmatory lab tests go to the women who need them most.

**Infant breathing and pneumonia danger signs**
- **What it does:** counts a baby's breathing rate from a 30–60 second video and detects **chest indrawing**, a WHO danger sign for severe pneumonia.
- **How it works:**
  - Optical flow tracks chest and belly movement, with camera shake removed.
  - Spectral analysis gives the breathing rate.
  - The phase angle between chest and belly reveals indrawing.
  - Results are compared with WHO IMCI age cut-offs: 60, 50 and 40 breaths per minute.
  - A pause of more than 15 seconds is always treated as urgent.
- **Why it matters:** manual one-minute counting is error-prone in busy clinics. This engine was tested on videos of **323 Bangladeshi children** (91.4 % sensitivity; 97.0 % on the 296 clearest videos).

**Lab report reading (OCR)**
- **What it does:** reads Hb, HbA1c, glucose, OGTT and breathing-rate values from a photo or PDF of a lab slip.
- **How it works:** extraction runs locally on the server, and a person always confirms the values before they are saved.
- **Why it matters:** verified lab results close the loop and measure how accurate the AI is in the field.

### 2. Clinical decision support

**Home-visit priority score (0–100)**
- **What it does:** ranks every family a health worker covers, so the most urgent visits come first.
- **How it scores:**

  | Situation | Points |
  | :--- | :--- |
  | Latest red result | +60 (any red result is marked urgent) |
  | Latest yellow result | +25 |
  | Each additional screening that isn't green | +10 (up to +20) |
  | HbE flag without an OGTT result | +15 |
  | Week 28 or later with fewer than two blood donors | +15 |
  | Overdue follow-up | +10 each (up to +20) |
  | Week 36 or later | +5 |

- **Safeguard:** a mother's own normal home check never hides an earlier warning from her health worker.

**HbE → 75 g OGTT safety rule**
- **What it does:** when an HbE flag is on record (from screening or an abnormal Hb-HPLC), every diabetes referral asks for a **75 g OGTT** instead of HbA1c.
- **Why it matters:** HbA1c gives misleading results with HbE and anemia. The rule applies to the result screen, the family message, the SMS code and the WhatsApp referral alike.

**Delivery-safety card**
- For an anemic mother (Hb below 11 g/dL) from week 28 to 40, the passport asks for her blood group, **two local blood donors** and the nearest hospital that can perform a caesarean section. Anemic mothers are the most likely to need a transfusion at birth.

### 3. Care continuity

**Digital health passport**
- One record per family: pregnancy week and due date, ANC visits, the Bangladesh **EPI vaccine schedule**, screening history, trends, lab results, and a printable doctor summary.

**Mother's home checks**
- Mothers can run all three screenings themselves.
- Each result shows clear next steps and goes automatically to the assigned health worker.
- If no health worker is assigned, the mother is told to contact a clinic herself.

**Birth transition**
- When a mother records her delivery, the app keeps her pregnancy history, adds the newborn, and starts infant breathing screening and vaccine reminders.

**Offline-first operation**
- Every record is saved on the phone first (IndexedDB) and synced to the server when a connection returns, with automatic retry.
- Each signed-in user's local data is kept separate on shared phones.

### 4. Communication for low-literacy families

**পরিবারকে শোনান (Play for Family)**
- **What it does:** on any yellow or red result, plays a short Bangla message for the **husband and mother-in-law**, who often decide whether she goes to a clinic.
- **What the message says:**
  - what the screening found, and that it is not a diagnosis;
  - how urgently to go;
  - which test to ask for;
  - for an HbE flag, that iron alone won't fix it;
  - in late pregnancy, to arrange two blood donors.
- **Safeguard:** the text is fixed by rules, not generated, and never names a medicine or a dose.

**Bangla audio guide**
- **What it does:** offers 10 offline Bangla audio chapters (danger signs, pre-eclampsia, low-cost iron-rich food, HbE, gestational diabetes, birth preparation, care after birth, newborn care, newborn jaundice, child pneumonia) and 12 spoken questions and answers.
- **How it works:**
  - Chapters relevant to the mother's pregnancy week or child's age are shown first.
  - Playback falls back from offline audio → the phone's Bangla voice → the server → readable text, so it always works.

### 5. Referral and escalation

**WhatsApp and SMS referral**
- **What it does:** one tap sends a structured referral to the Upazila Health Complex.
  - **WhatsApp** carries a bilingual referral slip.
  - **SMS** works without internet. It sends a compact code such as `MN:RED ID:P-c654 Hb6.9 HbE:Y 37w O+`.
- **Privacy:** both carry a pseudonymous patient code, never a name or address. Any lab voucher code is included.

**Emergency button**
- A `999` button is on every screen.

### 6. Partner labs and programme management

**QR lab vouchers**
- **What it does:** each referral can carry a voucher, such as `MN-OGTT-4821`, for a discounted test at a partner lab.
- **How it works:** the code shows only the test name and the discount. Only a signed-in partner lab can redeem it, and a second redemption is refused.

**Programme dashboard (admin)**
- **Screening totals and alerts:** by programme (NGO, garment factory, government clinic).
- **SDG indicators:** numbers for targets 3.1, 3.2, 3.4 and 3.8.
- **AI vs lab accuracy:**
  - average error and bias between AI estimates and lab results;
  - tolerances of ±1 g/dL Hb and ±5 breaths per minute;
  - a **drift warning** when the last 30 days are more than 25 % worse.
- **Consented research records:** lab results available for local re-training, counted only with the mother's consent.
- **Verified referral ledger:** completed referrals per month.
- **Upazila supply planning:** expected CBC, Hb-HPLC, OGTT and IFA demand for the next 30 days, with a 20 % buffer. It never places orders.
- **Cost calculator and exports:** CSV and DHIS2-ready CSV, without names, phone numbers or readings.

### 7. Accounts and security

- **Four roles:** mother, health worker, partner lab and programme admin. Each sees only what their role allows; the server checks every request.
- **Accounts:** mothers and health workers can register themselves (mobile number required). CHW-initiated password resets require a mother-approved 6-digit OTP verification (with mother Deny support). Lab and admin accounts are created by an admin.
- **Sessions:** secure HttpOnly cookie sessions, with rate-limited login and registration.
- **Data handling:** photos and videos are deleted after analysis. Exports and referrals are pseudonymous.

---

## Real problem and SDG impact

### The problem in Bangladesh

| Problem | Approximate scale | Why it is missed today |
| :--- | :--- | :--- |
| Anemia in pregnancy | About 40–50 % of pregnant women | HemoCue meters cost about ৳80,000–1,00,000 and need disposable cuvettes, which run out in rural clinics. |
| HbE / thalassemia trait | About 11–13 % carriers | Looks like iron deficiency, so mothers are given extra iron that does not help. |
| Gestational diabetes | About 10–13 % of pregnancies | HbA1c gives misleading results in women with anemia or HbE. |
| Child pneumonia | The leading infectious killer of children under five | Manual breath counts are error-prone and miss chest indrawing. |
| Out-of-pocket spending | About 74 % of health spending is paid by families | Travel and lab costs delay care; low literacy and family decision-making delay it further. |

Figures are approximate published ranges (see [docs/RESEARCH_PAPERS.md](docs/RESEARCH_PAPERS.md)).

### How MatriNova addresses the three delays behind maternal deaths

| WHO delay | MatriNova response |
| :--- | :--- |
| **1. Deciding to seek care** | Free screening at home; **পরিবারকে শোনান** plays a Bangla message for the husband and mother-in-law; offline audio guide for mothers who cannot read. |
| **2. Reaching care** | Two blood donors and a C-section hospital recorded for anemic mothers from week 28; 10 % lab vouchers; a same-morning CBC + fasting OGTT plan. |
| **3. Receiving the right care** | SMS or WhatsApp referral with the right test (CBC, Hb-HPLC or 75 g OGTT); HbE → OGTT rule; printable doctor summary. |

### SDG targets and indicators

**Main target: SDG 3.8, universal health coverage.**

- **Indicator 3.8.1 (service coverage):** ANC visits, the EPI vaccine schedule, child pneumonia screening and maternal anemia/GDM screening, all on phones health workers already carry.
- **Indicator 3.8.2 (financial protection):** screening costs the mother ৳0; partner labs give 10 % off; low-risk mothers are safely cleared, avoiding about 40 % of unnecessary OGTT trips.

### Alignment table

| Target | How MatriNova helps | Measured on the dashboard |
| :--- | :--- | :--- |
| **3.8** Universal health coverage (main target) | Free screening on phones people already have, working offline | Mothers and children screened, referral completion rate |
| **3.1** Maternal mortality | Early anemia and HbE detection, delivery preparation | Red and yellow alerts for mothers |
| **3.2** Newborn and child mortality | Pneumonia danger-sign screening for babies | Children screened, breathing referrals |
| **3.4** Non-communicable diseases | Gestational diabetes risk sent for OGTT | OGTT referrals in the last 30 days |

---

## Business model, scalability and practicality

Mothers always use MatriNova for free. Organisations pay:

| Customer | Price |
| :--- | :--- |
| NGO health programmes | ৳250–400 per health worker per month |
| Garment factories | ৳200 per female worker per year |
| Verified completed referrals | ৳60 per referral, paid by the programme, counted only when a partner lab redeems the voucher |
| Partner diagnostic labs | Flat fee of about ৳2,000 per branch per month, never per patient |
| Government clinics (later) | Donor-funded district pilots, then a per-district yearly contract (about ৳12 lakh) |

Labs never pay per patient, so MatriNova earns more only when more mothers actually get tested, not when more patients are sent to labs. Full details: [BUSINESS_CASE.md](BUSINESS_CASE.md).

### Why organisations pay

| Customer | Their problem | What MatriNova gives them |
| :--- | :--- | :--- |
| NGOs and donor programmes | Paper registers cannot prove that a referred mother was actually tested. | Verified completed referrals, SDG indicators and a DHIS2-ready export. |
| Garment factories | Anemia causes fatigue and sick days; international buyers ask for worker-health reporting. | Low-cost screening for every female worker and anonymous programme reports. |
| Partner labs | Unpredictable patient flow. | Pre-screened mothers who arrive knowing which test they need. |
| Government (later) | Strip stock-outs and no digital referral trail. | Open-source software with no licence fee, DHIS2 reporting and supply planning. |

### The verified care loop

1. A health worker screens the mother for free. An amber or red result creates a voucher that carries no name or phone number.
2. The mother chooses any partner lab and gets 10 % off.
3. The signed-in lab scans the voucher. A second scan is refused.
4. Only then does the programme pay ৳60, and the completed referral appears on its dashboard.

Labs receive nothing from the ৳60 fee, and health workers and doctors receive no commission.

### Unit economics (estimates)

| | Amount |
| :--- | :--- |
| Revenue per three-part screening | About ৳13.70 (subscription about ৳8.60 + referral fees about ৳5.10) |
| Cost per screening | About ৳2.50 (training and support ৳1.82, hosting ৳0.45, AI computing ৳0.17, SMS ৳0.06) |
| Gross margin | About 80 % |
| Cost per health worker per month, conventional kits | About ৳7,678 (cuvettes, strips and equipment) |
| Cost per health worker per month, MatriNova | About ৳480 (৳300 subscription + ৳180 referral fees) |
| Break-even | Month 14–16, at about ৳8.5 lakh per month (12 factories, 600 health workers, 30 labs) |
| Revenue projection | ৳34.8 lakh (Year 1), ৳2.45 crore (Year 2), ৳7.83 crore (Year 3) |

### Practical in real conditions

- **No new hardware or staff:** runs on low-cost Android phones (about ৳10,000) that health workers and factory nurses already carry.
- **Works with poor connectivity:** records, the passport, audio and the visit list work offline, and sync retries automatically (from 5 seconds up to 15 minutes).
- **Built for low literacy:** Bangla voice, icons and the family message; SMS referrals work without internet.
- **Shared phones:** each signed-in user has a separate local store.
- **Trust and safety:** every result is labelled as screening, not diagnosis; photos and videos are deleted after analysis.

### Scaling to thousands of users

| Stage | Users | Infrastructure | Cloud cost |
| :--- | :--- | :--- | :--- |
| Pilot | 50 health workers, 2,000–10,000 screenings a month | One container + managed PostgreSQL | About ৳3,000–6,000 a month (under 2 % of revenue) |
| Commercial | 1,500 health workers, 60,000–100,000 screenings a month | Stateless containers that scale automatically, connection pooling | About ৳45,000–75,000 a month (3–4 % of revenue) |
| National (Year 3) | About 32 lakh screenings a year | AI moved onto the phone (quantised ONNX models); the server syncs small records only | Under 1.5 % of revenue |

The services are stateless, use a database connection pool and are rate-limited. No GPUs or paid AI APIs are needed, so cost grows slowly with users.

### Go-to-market

1. **Months 1–6:** NGO pilot (target: 50 health workers in 2 upazilas), BMRC ethics approval and a 1,500-mother calibration study, 10 partner labs onboarded free for 3 months, first 6 factory contracts.
2. **Months 7–18:** DGDA clearance, on-device AI, growth to 1,500 health workers, 25 factories and 40 labs, break-even.
3. **Years 2–3:** donor-funded government district pilots (2, then 8 districts), Digital Public Good listing, expansion to countries with the same health problems (India, Nepal, Pakistan, Kenya).

All figures are estimates pending signed partner agreements.

---

## Privacy and safety

- Photos and videos are deleted after analysis.
- Referral messages and QR codes carry no names or addresses.
- If a phone has no Bangla voice, spoken text is made by Google's speech service through our server. The names of the mother and her children are removed first.
- Exports contain no personal data.
- Lab results are used for research only with the mother's consent.
- No medicine or dose is ever suggested.

---

## AI tools and third-party credits

As required by rulebook section 7.2:

- **AI coding assistants:** Claude Code and Gemini Antigravity. They helped with code, tests, fictional test data (`tests/care_gap_scenarios.py`) and documentation. The team reviewed and tested all of it.
- **Care plan and question assistant:** both run on the phone with our own rules and our own reviewed Bangla question list. No outside AI service (no ChatGPT, Gemini or Groq) is used. Voice questions use the browser's speech recognition (Google in Chrome), which needs internet. They never name a medicine or dose.
- **AI-generated audio:** the Bangla audio files in `public/audio/` were made with gTTS (Google Text-to-Speech). The phone's own voice is used through the Web Speech API.
- **Pretrained model:** PaPaGei-S by Nokia Bell Labs.
- **Open-source libraries:**
  - **Backend and ML:** PyTorch, OpenCV, MediaPipe, LightGBM, scikit-learn, SciPy, NumPy, FastAPI, RapidOCR, PyMuPDF
  - **Frontend:** React, Vite, TypeScript, Recharts, date-fns, lucide-react, qrcode.react
- **Services:** Supabase / PostgreSQL, WhatsApp click-to-chat links (`wa.me`).
- **Datasets** (for training and testing only, not included in the repository): EYES-DEFY-ANEMIA, CP-AnemiC, VitalDB, PPG-BP, Projahnmo (Bangladesh), AIR-400.
- **Demo media:** the demo-mode eyelid image is drawn by code, and every demo result is labelled as a sample.

Medical references are in [docs/RESEARCH_PAPERS.md](docs/RESEARCH_PAPERS.md).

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
| S M Shamiun Ferdous | [@ShamiunFerdous](https://github.com/ShamiunFerdous) |

---

## License

This project is licensed under the [MIT License](LICENSE).
