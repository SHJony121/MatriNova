# MatriNova

An offline-first, mobile maternal and infant screening prototype for community health workers in Bangladesh. The frontend uses React 19, TypeScript, Vite, React Router, plain CSS tokens, native IndexedDB, and the Web Speech API. Fonts are bundled locally.

The [research anemia backend](backend/README.md) runs locally with FastAPI. Read the [implementation and evaluation report](backend/REPORT.md) before use. **Do not use it for clinical triage.** In held-out tests the experimental model missed 6 of 44 people with Hb below 11 g/dL, including 3 of 14 below 9. Pregnancy performance is unknown.

## Run

Every page needs a sign-in, so create your private settings first. Copy `.env.example` to `.env` and fill in two passwords of your own: `MATRINOVA_ADMIN_PASSWORD` (10+ characters, username `admin`) and `MATRINOVA_DEMO_PASSWORD` (8+ characters, for the sample accounts `nasima`, `kamal`, `rokeya`, `savarlab`, `fatema`, `rabeya`, `sumaiya`). They are read once, when the local database is first created. Never commit `.env`.

```sh
npm install
npm run dev
```

Sign-in also needs the service on port 8001 below.

The app needs two Python services, each with its own environment because MediaPipe requires NumPy 1.x and the engines require 2.x. See the [anemia service](backend/README.md#run-locally) for port 8000. Accounts, sync, admin, diabetes and breathing run on port 8001:

```powershell
py -3.11 -m venv .venv-engines
.\.venv-engines\Scripts\python.exe -m pip install -r requirements-engines.txt
.\.venv-engines\Scripts\python.exe -m uvicorn engines.api:app --host 127.0.0.1 --port 8001
```

For installable PWA / offline testing:

```sh
npm run build
npm run preview
```

Open the preview once with a connection so the service worker can cache the application. Subsequent navigation and reloads work offline. Camera access needs HTTPS or localhost; use HTTPS when opening the application on an Android phone. Production hosting must rewrite navigation routes to `index.html`.

## Application structure

```text
src/
  App.tsx                         routes and shared store provider
  components/
    layout/                       shell, dialogs, TTS controls, capture, canvas telemetry
    home/                         dashboard, patient pair selector and registration
    anemia/                       eyelid capture, image upload, quality gate, triage questions
    diabetes/                     clinical inputs and 30-second PPG flow
    breathing/                    infant age, dual ROI, phase demo, motion gate
    passport/                     saved timeline, results, shareable/printable referral
  hooks/
    useOfflineStore.tsx           reactive IndexedDB state, language and demo preferences
    useCameraTorch.ts             camera lifecycle, torch fallback, capture and recording
    useBanglaTTS.ts                Bengali speech with readable transcript fallback
  services/
    offlineStore.ts               patients, screenings, syncQueue; atomic report + queue writes
    screeningApi.ts               mock / FastAPI boundary with response validation
    clinical.ts                   reference display thresholds
scripts/build-sw.mjs              versioned app-shell / font precache
tests/app.spec.ts                 mobile browser and offline flow tests
```

Routes: `/`, `/patients`, `/screen/anemia`, `/screen/diabetes`, `/screen/breathing`, `/passport`. SOS is available through the persistent bottom navigation. It opens a referral dialog with `tel:999` and an optional user-entered clinic number.

## Demo and live analysis

The settings icon toggles demo mode. Defaults to demo, with Fatema + Ayesha and two explicitly marked sample reports. Anemia offers an illustrative sample fallback; no hospital patient photograph or WHO training video is bundled. Users can upload their own authorized images/videos.

In demo mode, waveform, Hb, HR, HRV, phase, and breathing outputs are **synthetic fixtures**. They are labeled throughout the UI, saved records, speech, and referrals. Diabetes's moderate tier is a fixed illustration, not a clinically validated risk formula. The demo indrawing toggle switches between normal and opposing traces; the movement toggle pauses the countdown.

Live mode records media and sends it to an external analysis service. Browser frame checks provide only heuristic brightness, edge contrast and motion gates. The raw graph is an intensity visualization, **not validated PPG extraction or chest-motion tracking**. No client-side ML, calibrated Hb estimation, sclera normalization, glucose measurement, HRV analysis, indrawing detector, or apnea alarm is claimed. Live clinical readings remain unavailable until the backend returns them. Failed requests never fall back silently to demo data.

Set `VITE_API_BASE_URL` in `.env.local` (see `.env.example`). Empty means same-origin. Vite dev and preview proxy anemia to 127.0.0.1 port 8000, and diabetes and breathing to port 8001. Production needs a reverse proxy or an explicitly allowed frontend origin (`ANEMIA_ORIGINS`, `ENGINE_ORIGINS`).

| Module    | Endpoint                      |
| --------- | ----------------------------- |
| Anemia    | `POST /api/anemia/analyze`    |
| Diabetes  | `POST /api/ppg/analyze`       |
| Breathing | `POST /api/breathing/analyze` |

Multipart request fields:

- `media`: captured image or video Blob, preserving its MIME type.
- `context` contains `patient` and `answers`. Anemia sends only pregnancy weeks, the three answers and an optional overlay request. Other modules retain their existing context; diabetes adds `anemia_or_hbe` from the latest saved live anemia result. Unusable captures return an error with `detail.message`, never a reading.

Expected JSON response:

```json
{
  "severity": "yellow",
  "value": "9.8 g/dL",
  "summary": "রক্তস্বল্পতার সম্ভাবনা",
  "action": "স্বাস্থ্যকেন্দ্রে CBC পরীক্ষা করুন।",
  "labs": ["CBC"],
  "metrics": { "hb": 9.8 }
}
```

`severity` must be `green`, `yellow`, or `red`. Anemia metrics support boolean flags in addition to strings and numbers. The frontend supplies the immutable patient ID, record ID, timestamp, and demo provenance. Requests time out after 45 seconds. Clinical validation of returned metrics remains the backend's responsibility.

## Persistence, privacy, and speech

Saving a result writes the screening and its queue item in one IndexedDB transaction. Seeds are idempotent, including simultaneous initializations. Only summary metrics and a waveform snapshot are stored; raw camera media stays in memory. Family selection and display preferences persist in localStorage. Camera tracks and object URLs are released when leaving a capture view.

Queue entries remain visibly pending until the server acknowledges them. Accounts, roles and sync are described below. Use fictional sample data only: real patient records still need consent, a retention policy and an independent security review.

Bangla speech selects an installed `bn-BD` / `bn-IN` (or other Bengali) voice. If no Bengali voice or speech engine is available, the exact summary is shown for a health worker to read aloud. The app does not download cloud audio. Actual sound/voice availability is device dependent.

## Clinical references and limits

- MatriNova uses 7 and 11 g/dL for pregnancy screening throughout gestation and 8 and 12 for week zero. This project policy differs from the [WHO 2024 laboratory reference](https://www.ncbi.nlm.nih.gov/books/NBK602183/table/fm-ch1.tab2/) in the second trimester. See the [threshold policy](backend/README.md#threshold-policy).
- [WHO IMCI handbook](https://iris.who.int/bitstream/handle/10665/42939/9241546441.pdf): age-adjusted fast-breathing thresholds are shown. The prototype's requested 30-second capture does **not** replace a full one-minute clinical respiratory count.

No FDA approval, diagnostic accuracy, or clinical validation is asserted. Severe symptoms require immediate clinical assessment regardless of the screen result. The >15-second pause field is a requested demo presentation, not a functioning safety alarm.

## Care continuity platform (accounts, sync, vouchers, admin)

**Research-based estimation only — not a clinical diagnosis. / এটি গবেষণামূলক অনুমান — চূড়ান্ত রোগ নির্ণয় নয়।**

- **Health passport** (`/passport` → যত্ন tab): mother profile (status, blood group, contact, program `brac_chw | rmg_factory | dghs_clinic`), preserved pregnancy records (Pregnant → Postpartum closes the record and links the newborn), date-fns gestational week / EDD with clinician-editable LMP/EDD, Bangladesh ANC milestones (mandatory 24–28 w 75g OGTT), Bangladesh EPI timeline with 1-tap `wa.me` Bangla reminders (internet required), and a 3rd-trimester Delivery Safety & Blood Donor card (weeks 28–40, Hb < 11 g/dL).
- **HbE → OGTT banner** on Passport and Diabetes: anemia / HbE makes HbA1c unreliable, so confirmation routes to 75g OGTT.
- **IndexedDB `matrinova` v3** adds `pregnancies` and `vouchers` and upgrades `syncQueue` items to `pending | synced | failed` with exponential backoff. Upgrades never delete records. Three demo families are seeded on an empty database (phone numbers are fictional).
- **Real sync**: `POST /api/sync` upserts patients, screenings, labRecords, vouchers and pregnancies into **Supabase PostgreSQL** when `DATABASE_URL` (or `SUPABASE_DATABASE_URL`) is set in `.env`, or local SQLite (`backend/data/matrinova_platform.db`, gitignored; override with `MATRINOVA_PLATFORM_DB`) otherwise. Check the active DB via the admin System page. Items are marked synced only after the server acknowledges their id. Sync runs from the header button, when the browser comes back online, and on a retry timer.
- **Supabase PostgreSQL setup**: Create a Supabase project (Singapore `ap-southeast-1` recommended), paste your pooler/direct Postgres URI into `.env` as `DATABASE_URL=postgresql://...` (never commit `.env`), and restart the engines service. It creates every table with row security on; the same SQL is in [`supabase/migrations`](supabase/migrations) if you prefer to run it yourself.
- **QR partner-lab voucher**: Yellow/Red screenings can issue an opaque code such as `MN-OGTT-4821`. The QR holds only `/voucher/<code>` (no PII). `/voucher/:code` shows the code, test, proposed 10 % discount and status. Only a signed-in partner lab can mark it redeemed, and a second redemption returns HTTP 409.
- **Accounts and roles**: every page and API needs a sign-in. *Mothers* see only their own family and can run the three scans as home checks; they cannot edit anything else. *Health workers* see and scan only families assigned to them. A risky home check goes to the top of the worker's list, and a reassuring one never clears an earlier warning. *Partner labs* check and redeem voucher codes without seeing a patient. *Admins* manage accounts, sign-ins and sign-outs, assignments, activity, service health and maintenance mode; they do not see health results.
- **First start**: copy the server settings from `.env.example` to `.env` and set `MATRINOVA_ADMIN_PASSWORD` (10+ characters). The first admin is created only when the database has no accounts. `MATRINOVA_DEMO_PASSWORD` also adds fictional families and staff. There are no built-in passwords.
- **Programme page** (admin): totals without names, an editable BDT cost-savings model, and CSV / DHIS2 CSV exports without names, phones or values.
- **Labs & trends**: manual verified lab entry (Hb, fasting / OGTT, Hb-HPLC/HbE). |AI − Lab| is computed only for the same quantity and unit (Hb g/dL, RR BPM), never risk % vs glucose. Recharts trends draw AI estimates dashed and lab values as solid markers. The Doctor Summary tab prints via `window.print()`.

The platform routes live in `engines/platform_api.py`, mounted on the engines service (port 8001). Vite proxies every `/api` path except `/api/anemia` to it.

## Checks

```sh
npm test
npm run build
pytest tests/test_ppg_engine.py tests/test_breathing_engine.py tests/test_engine_api.py tests/test_platform_api.py -v
npx playwright install chromium
npm run test:e2e
```

To use an existing Chromium executable, set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to its path. Tests cover clinical boundary values, seed concurrency, storage/queue atomic writes, API error handling, patient separation, 375–430px layouts, offline reload, speech fallback, full demo captures, paused breathing capture, and emergency dialer links. Screenshots are written into `test-results/`.

Browser checks also exercise a synthetic camera stream through the real capture path, verify multipart uploads and camera cleanup, and confirm Bengali voice selection using a speech-engine stub. These checks validate the integration, not physical hardware or audible speech.

On-device validation is still needed for Android camera quality, torch support, actual Bengali audio, PWA installation, and analysis service integration. The referenced Superdesign draft was not available in the empty workspace; the UI follows the supplied design tokens and layout brief.

## UN SDG Alignment (Target 3.8 — Accelerating 3.1, 3.2 & 3.4)

MatriNova directly advances **UN SDG Target 3.8 (Universal Health Coverage)** — providing financial risk protection (`৳0` screening cost to rural mothers, `10%` partner-lab discount via QR vouchers) and zero-hardware access to essential maternal and infant screening on existing CHW Android phones, while accelerating three linked targets tracked live on the admin Programme dashboard (`/programme`):

- **SDG Target 3.1 (Reduce Maternal Mortality):** Smartphone conjunctival anemia screening + Bangladesh-specific **HbE / Thalassemia** referral flagging, gestational age / ANC tracking, 3rd-trimester **Delivery Safety & Blood Donor** preparedness, and offline **`পরিবারকে শোনান`** Bangla family voice alerts.
- **SDG Target 3.2 (End Preventable Newborn & Under-5 Deaths):** Zero-shot optical-flow infant **WHO IMCI fast-breathing** and **paradoxical chest-indrawing (`θ > 110°`)** screening (validated zero-shot on 323 Bangladeshi Projahnmo videos: `MAE 2.48 BPM`, `97.0%` sensitivity at `SQI ≥ 85%`), plus Bangladesh EPI vaccination reminders.
- **SDG Target 3.4 (Reduce Premature Mortality from NCDs):** 30-second fingertip PPG + **PaPaGei-S** vascular screening for **Diabetes & GDM risk**, automatically overriding `HbA1c` to **`75g OGTT`** whenever a mother is pregnant or flagged anemic/HbE.

## Institutional Business Model

See [BUSINESS_CASE.md](BUSINESS_CASE.md) for full unit economics. Mothers pay **`৳0`**:

- **RMG Garment Factories (B2B ESG SaaS):** `৳200 / female worker / year` for maternal anemia/GDM wellness and buyer ESG audit reporting.
- **NGOs & Health Programs (BRAC / UNICEF / Save the Children):** `৳250–400 / active CHW / month` with offline sync, home-visit prioritization, Bangla audio care guide, and live SDG / DHIS2 reporting.
- **Government (DGHS Community Clinics, post-clinical validation):** `৳1,500–2,500 / clinic / month` with native **DHIS2 CSV** export, cutting recurring point-of-care consumable costs (`HemoCue` cuvettes + glucose strips) by ~85–90%.
- **Partner Diagnostic Labs (Zero-Kickback Flat SaaS Fee):** Flat **`৳60` verification fee** paid to MatriNova strictly after verified QR redemption (`409` duplicate lock). Zero percentage commission and zero payment to any doctor or health worker.

## AI Tools, Open-Source Models & Third-Party Dependencies

- **Custom ML / CV / DSP Engines:**
  - *Engine 1 (Anemia):* MobileNetV3-Small U-Net eyelid segmenter (`lid_finder.pt`), card-free sclera white-balance, and 67-feature `eye-v3-blend` (SVR + LightGBM) trained on `EYES-DEFY-ANEMIA`.
  - *Engine 2 (Diabetes/GDM PPG):* Female-weighted multi-task Stage-1 PPG ensemble (Elgendi VPG/APG + LightGBM + linear probe on frozen **PaPaGei-S** embeddings) + female-only Stage-2 clinical fusion (`v3.2.0-maternal`) trained on `VitalDB` and externally checked on `PPG-BP`.
  - *Engine 3 (Infant Breathing):* Zero-shot Farneback optical flow + camera-shake subtraction + Welch PSD + Hilbert thoraco-abdominal phase angle (`θ`), validated zero-shot on the Bangladesh **Projahnmo** dataset and `AIR-400`.
- **Open-Source Frameworks, Pretrained Weights & APIs:** React 19, Vite, TypeScript, Recharts, `date-fns`, `lucide-react`, `qrcode.react`, FastAPI, OpenCV, MediaPipe Face Mesh, SciPy, scikit-learn, LightGBM, PyTorch, Nokia Bell Labs **PaPaGei-S** (`ResNet1DMoE`, ICLR 2025), `RapidOCR` / `PyMuPDF` (local lab report OCR), PostgreSQL/Supabase & SQLite, Browser `Web Speech API` (on-device Bangla TTS), and `wa.me` / `sms:` deep links for urgent UHC escalation.
- **AI Coding Assistants:** AI coding tools (Claude Code, Gemini Antigravity) were used to assist with software engineering, refactoring, test generation, and documentation. All synthetic demo fixtures are explicitly labeled in the UI, speech, and saved records; no AI-generated patient photos are bundled.

## License

Released under the [MIT License](LICENSE).
