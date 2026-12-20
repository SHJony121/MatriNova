# MatriNova — Business Case, Unit Economics & Winning Pitch Playbook

**Team Sleepy Pandas · University of Dhaka · BRAC Aethermind Hackathon**

> **Live Production Stack:**
> - **Frontend PWA (HTTPS):** `https://matri-nova-iota.vercel.app/`
> - **Unified AI + Platform API (Docker/Nginx):** `https://matrinova-production.up.railway.app/`
> - **Database:** Supabase PostgreSQL (`ap-southeast-1`, Singapore, RLS enabled)
> - **Repository:** `https://github.com/blueblood897/MatriNova`

---

## 1. Core Philosophy

> **"We NEVER charge rural pregnant mothers."**
>
> B2C subscriptions fail in rural Bangladesh. MatriNova is **free for mothers**. It is paid for by organisations that already spend money on maternal and child health and need **proof that their money reaches mothers**.
>
> **Our rule:** every payer gets something they can measure, and the app already produces that measurement. We earn more only when more mothers actually get care, never when more patients are sent to labs.

---

## 2. Revenue Model — Who Pays, and Why (5 Streams)

| # | Customer | Price (BDT `৳`) | Billing | Why they pay | Proof built into the app |
| :-: | :--- | :--- | :--- | :--- | :--- |
| **1** | **NGOs & maternal-health programmes** *(primary wedge; e.g. BRAC HNPP, Surjer Hashi, Friendship, Save the Children, UNFPA-funded programmes)* | **`৳250–400 / active health worker / month`** *(base case `৳300`)* | Monthly or annual subscription | Their donors fund **outcomes**: mothers screened, referred and actually tested. Today these are reported on paper and are hard to verify. MatriNova also replaces field kits (`HemoCue` + glucometer + pulse oximeter) and disposable strips. | Programme dashboard, SDG 3.1 / 3.2 / 3.4 / 3.8 indicators, DHIS2-ready CSV export |
| **2** | **Completed-referral fee — paid by the programme** | **`৳60 / completed referral`** | Monthly, results-based | Donors already use **results-based financing**. The programme pays only when a referred mother actually reaches a lab and is tested. | Counted **only when a signed-in partner lab redeems the one-time voucher**. The lab confirms it, not the health worker; a second redemption is refused. |
| **3** | **Partner diagnostic labs** *(Upazila and private labs, e.g. Popular, Ibn Sina, Praava, Labaid)* | **`৳2,000 / lab branch / month`** *(flat fee, estimate)* | Flat monthly software fee | Steady flow of pre-screened mothers who arrive knowing the right test (CBC, Hb-HPLC or `75g OGTT`). The `10%` discount they give the mother is paid back by volume. | Lab portal for voucher checking and redemption |
| **4** | **Garment (RMG) factories & buyer wellness funds** *(4,000+ factories; most workers are women)* | **`৳200 / female worker / year`** *(2,500-worker factory = `৳5 Lakh / yr`)* | Annual subscription | Anemia drives fatigue, sick days and pregnancy complications. International buyers increasingly ask suppliers to report on worker-health programmes. | Programme dashboard with a factory programme view, private and anonymous exports |
| **5** | **Government (DGHS) — scale-up path, not the first customer** *(14,000+ community clinics)* | **Donor-funded district pilots → `~৳12 Lakh / district / year` contract** *(estimate)* | Annual per-district contract for hosting, training and support | Bangladesh already reports through DHIS2. MatriNova is open source (MIT), so it can be registered as a **Digital Public Good** and adopted without licence fees. | DHIS2-ready export, Upazila supply planning |

**Why labs pay a flat fee, not a per-patient fee:** a per-patient payment from a lab is a referral kickback and gives us a reason to over-refer. A flat fee keeps our income independent of how many mothers are sent to a lab. The per-referral payment comes from the **programme**, and only for referrals that a lab has confirmed.

*Optional future upside (non-core):* urban freemium (`৳99/month` for tele-consultation and an extended family archive). Screening and EPI reminders stay 100% free.

---

## 3. Unit Economics & Cost Breakdown (BDT `৳`, `\$1 ≈ ৳120`)

### A. Variable Cost per 3-in-1 Screening (COGS — `~78–82%` Gross Margin)

All three AI engines run on **CPU** (no expensive GPU servers required):

| Cost Component | Basis | Cost / 3-in-1 Scan |
| :--- | :--- | :---: |
| **Cloud AI Compute (CPU)** | Anemia (`~2s`) + PPG `1080p` (`~9s`) + Breathing `180p` (`~12s`) = `~23s` on 2-vCPU container (`\$0.00006/s`) | **`৳0.17`** |
| **Database, CDN & Bandwidth** | Supabase Pro (`\$25`) + Vercel Pro (`\$20`) + egress (`\$30`) = `৳9,000/mo` ÷ `20,000` scans | **`৳0.45`** |
| **Reminders** | 1-tap `wa.me` Bangla WhatsApp = **`৳0.00`** · Optional SMS fallback for Red alerts (`~15%` × `৳0.40`) | **`৳0.06`** |
| **Amortized CHW Onboarding & Support** | Field training + helpdesk spread over active monthly scans | **`৳1.82`** |
| **TOTAL COGS / 3-in-1 Screening** | | **`~৳2.50`** *(conservative cap: **`৳3.00`**)* |

- **Blended Revenue / Scan:** `~৳8.60` (health-worker subscription `৳300 ÷ 35 scans/mo`) + `~৳5.10` completed-referral fee (`3` completed referrals × `৳60 ÷ 35 scans`) = **`~৳13.70 / scan`**.
- **Referral assumption:** of `~35` scans per worker per month, about `25%` are yellow or red (`~9` referrals), and about one in three is completed at a lab (`3`). Every completed referral is confirmed by a voucher redemption.
- **Gross Margin:** **`~78%–82%`**.
- **Customer ROI:** Traditional screening (`HemoCue` cuvette `৳100` + glucose strip `৳30` + amortized `৳1,00,000` hardware) costs **`৳140–৳200/visit`** → **`>85%` direct savings** plus **~40%** fewer unnecessary clinic OGTT trips (`96.6%` NPV in women `<55y`).

### B. Startup Burn Rate & Break-Even

- **Phase 1 — Clinical Pilot (Months 1–6, 5-person lean Dhaka team):** `৳4.3 Lakh / month` (`৳25.8 Lakh` total — targeted via grants: BRAC Social Innovation Lab, ICT Division iDEA, Grand Challenges).
- **Phase 2 — Commercial Rollout (Months 7–18, 8-person team):** `৳7.0 Lakh / month` (`৳84 Lakh / year`).
- **Break-Even (Month ~14–16, at `~৳8.5 Lakh / month` revenue):**
  - `12` RMG factories (`2,500` avg workers × `৳200/yr`) = **`৳5.0 Lakh / mo`** *(0.3% of Bangladesh's 4,000 factories)*
  - `600` NGO health workers (`৳300/mo`) = **`৳1.8 Lakh / mo`** *(1.2% of BRAC's 50,000 health workers)*
  - `1,800` completed referrals / month (`600` workers × `3` × `৳60`) = **`৳1.08 Lakh / mo`**
  - `30` partner lab branches (`৳2,000/mo`) = **`৳0.6 Lakh / mo`**
  - **Total = `~৳8.5 Lakh / mo` → break-even**

### C. Conservative 3-Year Financial Projection

| Metric | Year 1 *(Pilot + Early B2B)* | Year 2 *(RMG + NGO Scale)* | Year 3 *(District Rollout)* |
| :--- | :---: | :---: | :---: |
| **RMG Factories (Workers)** | `6` (`15,000`) | `25` (`62,500`) | `75` (`1,87,500`) |
| **NGO Health Workers** | `250` | `1,500` | `5,000` |
| **Partner Lab Branches** | `10` | `40` | `100` |
| **Government Districts** | — | `2` *(donor-funded pilot)* | `8` |
| **Annual Screenings** | `~1.2 Lakh` | `~7.5 Lakh` | `~32 Lakh` |
| **RMG Subscription** | `৳18 Lakh` *(pro-rated)* | `৳1.25 Crore` | `৳3.75 Crore` |
| **NGO Subscription** | `৳9 Lakh` | `৳54 Lakh` | `৳1.80 Crore` |
| **Completed-Referral Fees** | `৳5.4 Lakh` | `৳32.4 Lakh` | `৳1.08 Crore` |
| **Lab Software Fees** | `৳2.4 Lakh` | `৳9.6 Lakh` | `৳24 Lakh` |
| **Government District Contracts** | — | `৳24 Lakh` | `৳96 Lakh` |
| **Total Revenue** | **`৳34.8 Lakh`** (`~\$29K`) | **`৳2.45 Crore`** (`~\$204K`) | **`৳7.83 Crore`** (`~\$652K`) |
| **Total Cost (COGS + OpEx)** | `৳58 Lakh` | `৳1.45 Crore` | `৳4.10 Crore` |
| **Net Profit (Margin)** | `-৳23 Lakh` *(covered by pilot grants, not counted as revenue)* | **`+৳1.00 Crore` (`41%`)** | **`+৳3.73 Crore` (`48%`)** |


---

## 4. Scalability Plan

1. **Technical Scalability (CPU-Only → On-Device Edge):**
   - Stateless Docker containers scale horizontally on Cloud Run (`1 → 500` replicas) with zero GPU scarcity.
   - All models total `<28 MB` (`lid_finder` `4.2 MB`, `ppg_diabetes_model` `0.11 MB`, `PaPaGei-S` `23 MB` → `~7 MB` INT8 ONNX, Breathing = pure OpenCV). Moving to **on-device Android ONNX** drives inference cost from `৳0.17 → ৳0.00` and enables 100% offline AI in char/haor/hill-tract regions.
   - **Mobile Video Spec:** Up to **`1080p @ 30 fps`** recommended for fast `<10s` mobile uploads and inference (safely under the 45s client timeout).
2. **Operational Scalability (Zero New Workforce):**
   - Plugs directly into existing `50,000` BRAC health workers, `4,000` RMG factory medical rooms and, after district pilots, `14,000` DGHS community clinics.
3. **Geographic Scalability (South Asia & LMIC Export):**
   - India, Pakistan, Nepal, and Kenya share the exact same triad (anemia + hemoglobinopathies + early GDM + under-5 pneumonia). Translating the i18n pack opens `50M+` annual pregnancies (`\$250M+` TAM).

---

## 5. Honest Loophole Audit & Mitigations (Judge Q&A Cheat Sheet)

| # | Tough Judge Question | Honest Reality & Exact Fix |
| :-: | :--- | :--- |
| **1** | *"Is AI truly offline without internet?"* | Today: Passport, ANC/EPI, Blood Donor Card, QR vouchers & IndexedDB queue work **100% offline**; AI video analysis runs on cloud (`~9s` at `1080p`). Roadmap: quantize `<28 MB` models to **on-device Android ONNX** (`~11 MB` INT8) for full offline inference. |
| **2** | *"What about medical liability / missed severe cases?"* | Strictly positioned as **Non-Invasive Pre-Screening & Decision-Support Triage** (mandatory disclaimer everywhere). Fail-safe **SQI Retake Gates** refuse noisy captures; `>15s` apnea overrides to Red; Anemia/HbE forces **`75g OGTT`**; `999` SOS is 1 tap away. Regulatory path: **BMRC ethics → 1,500-patient BRAC/ICMH pilot → DGDA clearance**. |
| **3** | *"DGHS takes 2+ years to buy — how do you survive Year 1?"* | DGHS is our scale-up path, not our first customer. **RMG factories (`৳200/worker/yr`) and NGO subscriptions** close in weeks and sustain Years 1–2. Grants fund clinical validation, and donors fund the first district pilots. The government then takes over with a per-district support contract; the software stays free and open source. |
| **4** | *"Isn't paying per referral a kickback?"* | **Labs never pay per patient**, and no doctor or health worker gets a commission. Labs pay a **flat monthly software fee**, so our income does not grow with the number of patients sent to labs. The `৳60` is paid by the **programme**, and only for a referral that a partner lab has confirmed by redeeming the voucher. Mothers choose freely among partner labs and get a `10%` discount. Voucher codes carry no name or phone number. |
| **4b** | *"Why would an NGO pay when free tools exist?"* | Free tools collect forms. MatriNova screens without needles or test kits, ranks which families to visit first, and **proves** completed referrals. That is work NGOs currently pay staff to do by hand. |
| **4c** | *"What if donor money stops?"* | Factory subscriptions and lab fees do not depend on donors, and government district contracts replace pilot funding over time. |
| **5** | *"Isn't `40.6%` Specificity at `91.5%` Recall too low for Diabetes PPG?"* | WHO/Bangladesh ANC recommends **universal `75g OGTT` for 100% of pregnant women** (`0%` specificity). Clearing **`40.6%` of healthy young mothers as Green (`96.6%` NPV)** cuts rural lab load by **~40%** while catching **`91.5%`** of diabetics (`84.2%` Spec in Red tier). Prospective awake Bangladesh data + family history pushes Spec toward `55–65%`. |
| **6** | *"Will models generalize to Bangladeshi mothers & children?"* | **Engine 3** is already zero-shot validated on **`323` real Bangladeshi children (`Projahnmo`: `97.0%` Sens, `MAE 2.48 BPM`, `100%` Sens at Community Clinics)**. **Engine 1** uses scleral white-balance normalization. **Engine 2** passed zero-shot awake hospital validation (`PPG-BP`: `93.8%` NPV) and separated real healthy vs. diabetic iPhone fingertip videos live (`gluc_aux_z: +0.25 vs +1.64`). |
| **7** | *"Privacy & shared CHW phones?"* | Raw photos/videos are **deleted immediately after inference**; vouchers and SMS referrals contain **no name or address**; CSV/DHIS2 exports use keyed pseudonyms (`P-<HMAC-SHA256>`). Each person has a separate local store on a shared phone. Four roles (mother, health worker, lab, admin) with **server-checked permissions**, HttpOnly cookie sessions and rate-limited login. Hosted data lives in PostgreSQL (Supabase) over SSL. |
| **8** | *"Will budget `৳10,000` Android phones crash?"* | Lightweight PWA (`<600 KB` gzipped shell), `180p` optical flow, timestamp-measured **`measured_fps()`**, **Upload fallback** when torch fails, Bangla audio readout, and **`<=1080p` (`30 fps`)** capture guideline for **`~9s`** turnaround. |

---

## 6. Winning 5-Minute Pitch & Live Demo Choreography

| Time | Segment | Key Proof Points to Show |
| :---: | :--- | :--- |
| **0:00 – 0:45** | **1. The Silent Triad** | Anemia (`~40–50%` + **HbE trait**), GDM (`~10–13%`, missed because `HbA1c` fails with anemia/HbE), under-5 pneumonia (#1 child killer); clinics lack `৳1,00,000+` hardware. |
| **0:45 – 1:30** | **2. 3-in-1 Clinical Moat** | **Anemia v3 (`AUC 0.906`) → Diabetes PPG `v3.2-maternal` (`0.759` AUROC / `91.5%` Rec / `96.6%` NPV + `HbE → 75g OGTT` override) → Zero-shot Baby Breathing (`97.0%` Sens, `MAE 2.48` on 323 Bangladeshi children)**. |
| **1:30 – 3:15** | **3. Live Demo** *(local backup + live cloud URL)* | 1. **Real `1080p` Scan** → show result + **HbE → `75g OGTT` banner**.<br>2. **Care Continuity (`/passport`)** → ANC milestones, **EPI vaccines + Bangla WhatsApp**, **Weeks 28–40 Blood Donor Card**.<br>3. **Lab Loop** → sign in as a partner lab → redeem **voucher `MN-OGTT-4821`** (no personal data; a second redemption is refused).<br>4. **Programme Buyer View** → sign in as admin → **Programme dashboard**: completed referrals, SDG numbers, AI vs lab accuracy, supply planning, cost calculator + **DHIS2 Export**. |
| **3:15 – 4:15** | **4. Business Model & Math** | Never charge mothers. **NGO `৳300/worker/mo` + `৳60` per lab-confirmed completed referral (paid by the programme) + RMG `৳200/worker/yr` + flat lab fee + government district contracts later**. **`<৳3/scan` COGS**, **`~80%` margin**, break-even at **12 RMG factories + 600 health workers**, Year 3 **`৳7.8 Cr` revenue**. *"We only earn more when a mother actually gets tested."* |
| **4:15 – 5:00** | **5. Roadmap & The Ask** | **BMRC → 1,500-mother BRAC/ICMH pilot → DGDA + on-device ONNX**. **Ask:** **BRAC HNPP pilot** (`50` CHWs, `2` Upazilas) + `৳25 Lakh` grant to validate locally and close our first 6 RMG factory contracts. |

---

*Note: All modeled cost savings, prices, discount rates (`10%`), referral rates and financial projections are estimates pending signed partner agreements and prospective clinical validation. MatriNova provides research-based screening estimates only — not clinical diagnoses.*
