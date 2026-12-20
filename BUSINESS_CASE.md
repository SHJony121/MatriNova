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
> B2C subscriptions fail in rural Bangladesh. MatriNova is **Free for Mothers** and monetizes as a **B2B / B2NGO / B2G Institutional SaaS + Diagnostic Referral Platform** — paid by organizations that already spend crores on maternal-child health and save **80%+** in hardware & lab costs using MatriNova.

---

## 2. Revenue Model — Institutional Subscription + Transaction Hybrid (4 Streams)

We pair **fast private B2B cashflow** with **high-volume NGO and government scale**:

| # | Customer Segment | Pricing (BDT `৳`) | Billing Model | Why They Pay |
| :-: | :--- | :--- | :--- | :--- |
| **1** | **Fast Cashflow — RMG Garment Factories & Buyer ESG Funds** *(4,000+ factories, `2.5M+` female workers)* | **`৳200 / female worker / year`** *(~`৳17/mo` · 2,500-worker factory = **`৳5 Lakh/yr`**)* | Annual B2B SaaS Subscription | Global buyers (H&M, Inditex, M&S) require maternal/anemia wellness + ESG reporting (HERhealth). MatriNova provides zero-hardware monthly screening + instant `/supervisor` ESG compliance dashboards. |
| **2** | **Primary Wedge — NGOs & Health Networks** *(BRAC HNPP `50k` CHWs, Surjer Hashi `300+` clinics, Friendship, Save the Children, UNFPA)* | **`৳400 / active CHW / month`** *(or **`৳6,000 / clinic / month`**)* | Monthly / Annual NGO SaaS Subscription | Replaces **`৳80,000–৳1,00,000`** in field hardware (`HemoCue` + glucometer + pulse ox) + **`৳100–৳140/visit`** in disposable cuvettes/strips. Runs on the Android phone CHWs already carry. |
| **3** | **Transaction Layer — Partner Diagnostic Labs & Telehealth** *(Popular, Ibn Sina, Praava, Labaid, Upazila labs, Arogga/DocTime)* | **`৳60 / redeemed QR voucher`** *(mother receives a **`10%` partner discount** via opaque code e.g. `MN-OGTT-4821`)* | Performance Fee *(zero risk to labs)* | Labs typically spend `৳150–৳300` CAC for a `৳600–৳1,200` test (`CBC/HPLC` or `75g OGTT`). Paying `৳60` strictly after a verified QR redemption delivers strong ROAS with zero kickback. |
| **4** | **National Scale (Year 2–3) — DGHS Community Clinics** *(`14,000+` government clinics nationwide)* | **`৳2,500 / clinic / month`** (`৳30,000 / clinic / yr`) | Annual B2G Contract | Plugs into existing CHCP tablets/phones with **1-click DHIS2-ready CSV export** (already built into `/supervisor`). |

*Optional future upside (non-core):* Urban freemium B2C (`৳99/month` for tele-OB/GYN consultation & expanded family archive; screening and EPI reminders remain 100% free).

---

## 3. Unit Economics & Cost Breakdown (BDT `৳`, `\$1 ≈ ৳120`)

### A. Variable Cost per 3-in-1 Screening (COGS — `~82–85%` Gross Margin)

All three AI engines run on **CPU** (no expensive GPU servers required):

| Cost Component | Basis | Cost / 3-in-1 Scan |
| :--- | :--- | :---: |
| **Cloud AI Compute (CPU)** | Anemia (`~2s`) + PPG `1080p` (`~9s`) + Breathing `180p` (`~12s`) = `~23s` on 2-vCPU container (`\$0.00006/s`) | **`৳0.17`** |
| **Database, CDN & Bandwidth** | Supabase Pro (`\$25`) + Vercel Pro (`\$20`) + egress (`\$30`) = `৳9,000/mo` ÷ `20,000` scans | **`৳0.45`** |
| **Reminders** | 1-tap `wa.me` Bangla WhatsApp = **`৳0.00`** · Optional SMS fallback for Red alerts (`~15%` × `৳0.40`) | **`৳0.06`** |
| **Amortized CHW Onboarding & Support** | Field training + helpdesk spread over active monthly scans | **`৳1.82`** |
| **TOTAL COGS / 3-in-1 Screening** | | **`~৳2.50`** *(conservative cap: **`৳3.00`**)* |

- **Blended Revenue / Scan:** `~৳11.40` (CHW SaaS `৳400 ÷ 35 scans/mo`) + `~৳5–৳9` amortized QR lab referral upside = **`৳16–৳20 / scan`**.
- **Gross Margin:** **`~82%–85%`**.
- **Customer ROI:** Traditional screening (`HemoCue` cuvette `৳100` + glucose strip `৳30` + amortized `৳1,00,000` hardware) costs **`৳140–৳200/visit`** → **`>85%` direct savings** plus **~40%** fewer unnecessary clinic OGTT trips (`96.6%` NPV in women `<55y`).

### B. Startup Burn Rate & Break-Even

- **Phase 1 — Clinical Pilot (Months 1–6, 5-person lean Dhaka team):** `৳4.3 Lakh / month` (`৳25.8 Lakh` total — targeted via grants: BRAC Social Innovation Lab, ICT Division iDEA, Grand Challenges).
- **Phase 2 — Commercial Rollout (Months 7–18, 8-person team):** `৳7.0 Lakh / month` (`৳84 Lakh / year`).
- **Break-Even (Month ~14–16 at `82%` Gross Margin → `৳8.5 Lakh/mo` / `৳1.02 Cr ARR`):**
  - `12` RMG factories (`2,500` avg workers × `৳200/yr`) = **`৳5.0 Lakh / mo`** *(0.3% of Bangladesh's 4,000 factories)*
  - `600` NGO CHWs (`৳400/mo`) = **`৳2.4 Lakh / mo`** *(1.2% of BRAC's 50,000 CHWs)*
  - `2,000` redeemed QR Lab Vouchers/month (`৳60`) = **`৳1.2 Lakh / mo`**
  - **Total = `৳8.6 Lakh / mo` → Profitable**

### C. Conservative 3-Year Financial Projection

| Metric | Year 1 *(Pilot + Early B2B)* | Year 2 *(RMG + NGO Scale)* | Year 3 *(DGHS + Regional)* |
| :--- | :---: | :---: | :---: |
| **RMG Factories (Workers)** | `6` (`15,000`) | `25` (`62,500`) | `75` (`1,87,500`) |
| **NGO CHWs + DGHS Clinics** | `250` CHWs | `1,500` CHWs | `5,000` CHWs + `500` Clinics |
| **Annual Screenings** | `~1.2 Lakh` | `~7.5 Lakh` | `~32 Lakh` |
| **RMG SaaS Revenue** | `৳18 Lakh` *(pro-rated)* | `৳1.25 Crore` | `৳3.75 Crore` |
| **NGO + DGHS SaaS Revenue** | `৳26 Lakh` *(incl. grant)* | `৳72 Lakh` | `৳3.90 Crore` |
| **QR Lab Referral Revenue** | `৳4 Lakh` | `৳48 Lakh` | `৳1.25 Crore` |
| **Total Revenue** | **`৳48 Lakh`** (`~\$40K`) | **`৳2.45 Crore`** (`~\$204K`) | **`৳8.90 Crore`** (`~\$742K`) |
| **Total Cost (COGS + OpEx)** | `৳58 Lakh` | `৳1.45 Crore` | `৳4.10 Crore` |
| **Net Profit (Margin)** | `-৳10 Lakh` *(grant-covered)* | **`+৳1.00 Crore` (`41%`)** | **`+৳4.80 Crore` (`54%`)** |

---

## 4. Scalability Plan

1. **Technical Scalability (CPU-Only → On-Device Edge):**
   - Stateless Docker containers scale horizontally on Cloud Run (`1 → 500` replicas) with zero GPU scarcity.
   - All models total `<28 MB` (`lid_finder` `4.2 MB`, `ppg_diabetes_model` `0.11 MB`, `PaPaGei-S` `23 MB` → `~7 MB` INT8 ONNX, Breathing = pure OpenCV). Moving to **on-device Android ONNX** drives inference cost from `৳0.17 → ৳0.00` and enables 100% offline AI in char/haor/hill-tract regions.
   - **Mobile Video Spec:** Up to **`1080p @ 30 fps`** recommended for fast `<10s` mobile uploads and inference (safely under the 45s client timeout).
2. **Operational Scalability (Zero New Workforce):**
   - Plugs directly into existing `50,000` BRAC CHWs, `14,000` DGHS CHCPs, and `4,000` RMG factory medical rooms.
3. **Geographic Scalability (South Asia & LMIC Export):**
   - India, Pakistan, Nepal, and Kenya share the exact same triad (anemia + hemoglobinopathies + early GDM + under-5 pneumonia). Translating the i18n pack opens `50M+` annual pregnancies (`\$250M+` TAM).

---

## 5. Honest Loophole Audit & Mitigations (Judge Q&A Cheat Sheet)

| # | Tough Judge Question | Honest Reality & Exact Fix |
| :-: | :--- | :--- |
| **1** | *"Is AI truly offline without internet?"* | Today: Passport, ANC/EPI, Blood Donor Card, QR vouchers & IndexedDB queue work **100% offline**; AI video analysis runs on cloud (`~9s` at `1080p`). Roadmap: quantize `<28 MB` models to **on-device Android ONNX** (`~11 MB` INT8) for full offline inference. |
| **2** | *"What about medical liability / missed severe cases?"* | Strictly positioned as **Non-Invasive Pre-Screening & Decision-Support Triage** (mandatory disclaimer everywhere). Fail-safe **SQI Retake Gates** refuse noisy captures; `>15s` apnea overrides to Red; Anemia/HbE forces **`75g OGTT`**; `999` SOS is 1 tap away. Regulatory path: **BMRC ethics → 1,500-patient BRAC/ICMH pilot → DGDA clearance**. |
| **3** | *"DGHS takes 2+ years to buy — how do you survive Year 1?"* | **RMG Factories (`৳200/worker/yr`) + Diagnostic Lab QR fees (`৳60/redemption`)** close in 4–8 weeks and sustain Year 1–2 while grants fund the clinical validation unlocking DGHS in Year 2–3. |
| **4** | *"Isn't `৳60/voucher` an unethical doctor kickback?"* | **Zero commission to any doctor or CHW.** Mothers pick freely from multiple accredited partner labs, get a **`10%` discount**, and labs pay a flat **`৳60` SaaS booking/redemption fee** (same legal model as Praava/Arogga/Practo) via zero-PII opaque QR codes. |
| **5** | *"Isn't `40.6%` Specificity at `91.5%` Recall too low for Diabetes PPG?"* | WHO/Bangladesh ANC recommends **universal `75g OGTT` for 100% of pregnant women** (`0%` specificity). Clearing **`40.6%` of healthy young mothers as Green (`96.6%` NPV)** cuts rural lab load by **~40%** while catching **`91.5%`** of diabetics (`84.2%` Spec in Red tier). Prospective awake Bangladesh data + family history pushes Spec toward `55–65%`. |
| **6** | *"Will models generalize to Bangladeshi mothers & children?"* | **Engine 3** is already zero-shot validated on **`323` real Bangladeshi children (`Projahnmo`: `97.0%` Sens, `MAE 2.48 BPM`, `100%` Sens at Community Clinics)**. **Engine 1** uses scleral white-balance normalization. **Engine 2** passed zero-shot awake hospital validation (`PPG-BP`: `93.8%` NPV) and separated real healthy vs. diabetic iPhone fingertip videos live (`gluc_aux_z: +0.25 vs +1.64`). |
| **7** | *"Privacy & shared CHW phones?"* | Raw photos/videos are **deleted immediately after inference**; QR codes contain **zero PII**; CSV/DHIS2 exports use hashed IDs (`P-<sha256>`); **Supabase RLS** protects cloud tables. Next step: replace demo PIN `1234` with Supabase Auth JWT + RBAC + encrypted local store. |
| **8** | *"Will budget `৳10,000` Android phones crash?"* | Lightweight PWA (`<600 KB` gzipped shell), `180p` optical flow, timestamp-measured **`measured_fps()`**, **Upload fallback** when torch fails, Bangla audio readout, and **`<=1080p` (`30 fps`)** capture guideline for **`~9s`** turnaround. |

---

## 6. Winning 5-Minute Pitch & Live Demo Choreography

| Time | Segment | Key Proof Points to Show |
| :---: | :--- | :--- |
| **0:00 – 0:45** | **1. The Silent Triad** | Anemia (`~40–50%` + **HbE trait**), GDM (`~10–13%`, missed because `HbA1c` fails with anemia/HbE), under-5 pneumonia (#1 child killer); clinics lack `৳1,00,000+` hardware. |
| **0:45 – 1:30** | **2. 3-in-1 Clinical Moat** | **Anemia v3 (`AUC 0.906`) → Diabetes PPG `v3.2-maternal` (`0.759` AUROC / `91.5%` Rec / `96.6%` NPV + `HbE → 75g OGTT` override) → Zero-shot Baby Breathing (`97.0%` Sens, `MAE 2.48` on 323 Bangladeshi children)**. |
| **1:30 – 3:15** | **3. Live Demo** *(local backup + live cloud URL)* | 1. **Real `1080p` Scan** → show result + **HbE → `75g OGTT` banner**.<br>2. **Care Continuity (`/passport`)** → ANC milestones, **EPI vaccines + Bangla WhatsApp**, **Weeks 28–40 Blood Donor Card**.<br>3. **B2B Lab Loop** → open **QR Voucher `MN-OGTT-4821`** → **Mark Redeemed** (zero PII + duplicate `409` block!).<br>4. **B2NGO/RMG/DGHS Buyer View** → click **`Sync Now` (`pending → 0`)** → open **`/supervisor` (PIN `1234`)** → toggle **BRAC / RMG / DGHS** in **BDT Cost-Savings Calculator** + **DHIS2 Export**! |
| **3:15 – 4:15** | **4. Business Model & Math** | Never charge mothers. **4 streams** (`RMG ৳200/yr + NGO ৳400/mo + Lab ৳60/QR + DGHS ৳2,500/mo`), **`<৳3/scan` COGS**, **`82%+` margin**, break-even at **12 RMG factories + 600 CHWs**, Year 3 **`৳8.9 Cr` revenue**. |
| **4:15 – 5:00** | **5. Roadmap & The Ask** | **BMRC → 1,500-mother BRAC/ICMH pilot → DGDA + on-device ONNX**. **Ask:** **BRAC HNPP pilot** (`50` CHWs, `2` Upazilas) + `৳25 Lakh` grant to validate locally and close our first 6 RMG factory contracts. |

---

*Note: All modeled cost savings, discount rates (`10%`), and financial projections are clearly labeled as estimates pending signed partner agreements and prospective clinical validation. MatriNova provides research-based screening estimates only — not clinical diagnoses.*
