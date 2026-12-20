# MatriNova: Business Case and Unit Economics

Team Sleepy Pandas · University of Dhaka · BRAC Aethermind Hackathon 2026

| | |
| :--- | :--- |
| Web application | https://matri-nova-iota.vercel.app/ |
| AI and platform API | https://matrinova-production.up.railway.app/ |
| Database | PostgreSQL (Supabase, Singapore region) |
| Source code | https://github.com/blueblood897/MatriNova |

All prices, rates and projections in this document are estimates. They have not yet been confirmed by signed partner agreements or prospective clinical studies.

---

## 1. Summary

MatriNova is free for mothers. Subscription models aimed at individual users have consistently failed in rural Bangladesh, so the service is paid for by organisations that already fund maternal and child health: NGOs, garment factories, diagnostic laboratories and, in time, the government.

The model rests on two principles:

1. **Every payer receives a measurable result.** The application already produces the measurements each payer needs: screening counts, completed referrals, SDG indicators and AI accuracy against laboratory results.
2. **Revenue grows only when mothers receive care.** MatriNova earns more when more referred mothers are actually tested, not when more patients are sent to laboratories.

---

## 2. Revenue Model

### 2.1 Revenue streams

| # | Customer | Price (BDT) | Billing | Value to the customer | Supporting feature |
| :-: | :--- | :--- | :--- | :--- | :--- |
| 1 | NGOs and maternal-health programmes (for example BRAC HNPP, Surjer Hashi, Friendship, Save the Children, UNFPA-funded programmes) | ৳250–400 per active health worker per month (base case ৳300) | Monthly or annual subscription | Donors fund outcomes: mothers screened, referred and tested. These are currently reported on paper and are difficult to verify. The application also reduces the need for field equipment (HemoCue, glucometer, pulse oximeter) and disposable strips. | Programme dashboard, SDG 3.1, 3.2, 3.4 and 3.8 indicators, DHIS2-ready export |
| 2 | Completed-referral fee, paid by the programme | ৳60 per completed referral | Monthly, results-based | Donors already use results-based financing. The programme pays only when a referred mother reaches a laboratory and is tested. | A referral counts only when a signed-in partner laboratory redeems its one-time voucher. A second redemption is refused. |
| 3 | Partner diagnostic laboratories (Upazila and private laboratories) | Approximately ৳2,000 per branch per month | Flat software fee | A steady flow of pre-screened mothers who arrive knowing which test is required (CBC, Hb-HPLC or 75 g OGTT). The 10% discount offered to mothers is offset by the additional volume. | Laboratory portal for voucher verification and redemption |
| 4 | Garment (RMG) factories and buyer wellness funds (more than 4,000 factories, with a predominantly female workforce) | ৳200 per female worker per year (a 2,500-worker factory pays ৳5 lakh per year) | Annual subscription | Anemia contributes to fatigue, absence and pregnancy complications. International buyers increasingly ask suppliers to report on worker-health programmes. | Programme-level dashboard and anonymised exports |
| 5 | Government (DGHS), as the scale-up route rather than the first customer (more than 14,000 community clinics) | Donor-funded district pilots, followed by approximately ৳12 lakh per district per year | Annual per-district contract for hosting, training and support | Bangladesh already reports health data through DHIS2. MatriNova is open source (MIT licence), may be registered as a Digital Public Good, and can be adopted without licence fees. | DHIS2-ready export, Upazila supply planning |

### 2.2 Laboratory fees and conflicts of interest

Laboratories pay a flat monthly fee and never a fee per patient. A per-patient payment from a laboratory would amount to a referral commission and would create an incentive to over-refer. Under this model:

- MatriNova's income from laboratories does not depend on the number of patients referred.
- The per-referral payment comes from the programme, and only for referrals confirmed by the laboratory.
- No doctor or health worker receives a commission.
- Mothers may choose any partner laboratory, and voucher codes contain no name or telephone number.

### 2.3 Future option

An urban premium tier (approximately ৳99 per month for tele-consultation and an extended family record) may be considered later. Screening and vaccination reminders will remain free in every tier.

---

## 3. Unit Economics

Exchange rate used: US$1 = ৳120.

### 3.1 Variable cost per screening

All three AI engines run on standard CPUs; no GPU servers are required.

| Cost component | Basis | Cost per three-part screening |
| :--- | :--- | :---: |
| AI computation | Anemia (about 2 s) + pulse video (about 9 s) + breathing video (about 12 s) on a 2-vCPU container | ৳0.17 |
| Database, hosting and bandwidth | About ৳9,000 per month, spread over 20,000 screenings | ৳0.45 |
| Messaging | WhatsApp links are free; SMS is used for about 15% of urgent cases at ৳0.40 each | ৳0.06 |
| Health-worker training and support | Training and helpdesk costs spread over monthly screenings | ৳1.82 |
| **Total** | | **About ৳2.50 (upper estimate ৳3.00)** |

### 3.2 Revenue per screening and gross margin

- **Subscription:** ৳300 per health worker per month ÷ 35 screenings = about ৳8.60 per screening.
- **Completed-referral fees:** 3 completed referrals × ৳60 ÷ 35 screenings = about ৳5.10 per screening.
- **Total revenue:** about ৳13.70 per screening.
- **Gross margin:** approximately 78–82%.

**Referral assumption.** Of about 35 screenings per health worker per month, approximately 25% are amber or red, giving about 9 referrals. Around one in three is expected to be completed at a laboratory, giving 3 completed referrals. Every completed referral is confirmed by a voucher redemption.

### 3.3 Savings for customers

Conventional screening with a HemoCue cuvette (about ৳100), a glucose strip (about ৳30) and amortised equipment costs (about ৳1,00,000) comes to approximately ৳140–200 per visit. MatriNova reduces this direct cost by more than 85%.

The diabetes engine also identifies low-risk mothers (96.6% negative predictive value in women under 55). This is expected to avoid about 40% of unnecessary OGTT visits.

---

## 4. Operating Costs and Break-Even

### 4.1 Operating costs

| Phase | Period | Team | Monthly cost | Funding |
| :--- | :--- | :---: | :---: | :--- |
| Clinical pilot | Months 1–6 | 5 | ৳4.3 lakh (৳25.8 lakh in total) | Grants (for example BRAC Social Innovation Lab, ICT Division iDEA, Grand Challenges) |
| Commercial rollout | Months 7–18 | 8 | ৳7.0 lakh (৳84 lakh per year) | Customer revenue |

### 4.2 Break-even

Break-even is expected around months 14–16, at about ৳8.5 lakh of monthly revenue:

| Source | Volume | Monthly revenue |
| :--- | :--- | :---: |
| Garment factories | 12 factories × 2,500 workers × ৳200 per year (0.3% of the country's factories) | ৳5.0 lakh |
| NGO subscriptions | 600 health workers × ৳300 (1.2% of BRAC's 50,000 health workers) | ৳1.8 lakh |
| Completed referrals | 600 health workers × 3 × ৳60 | ৳1.08 lakh |
| Laboratory fees | 30 branches × ৳2,000 | ৳0.6 lakh |
| **Total** | | **About ৳8.5 lakh** |

---

## 5. Three-Year Projection

| | Year 1: pilot and early customers | Year 2: factory and NGO growth | Year 3: district rollout |
| :--- | :---: | :---: | :---: |
| Garment factories (workers) | 6 (15,000) | 25 (62,500) | 75 (1,87,500) |
| NGO health workers | 250 | 1,500 | 5,000 |
| Partner laboratory branches | 10 | 40 | 100 |
| Government districts | — | 2 (donor-funded pilot) | 8 |
| Screenings per year | about 1.2 lakh | about 7.5 lakh | about 32 lakh |
| Factory subscriptions | ৳18 lakh (part year) | ৳1.25 crore | ৳3.75 crore |
| NGO subscriptions | ৳9 lakh | ৳54 lakh | ৳1.80 crore |
| Completed-referral fees | ৳5.4 lakh | ৳32.4 lakh | ৳1.08 crore |
| Laboratory fees | ৳2.4 lakh | ৳9.6 lakh | ৳24 lakh |
| Government district contracts | — | ৳24 lakh | ৳96 lakh |
| **Total revenue** | **৳34.8 lakh (about US$29,000)** | **৳2.45 crore (about US$204,000)** | **৳7.83 crore (about US$652,000)** |
| Total cost | ৳58 lakh | ৳1.45 crore | ৳4.10 crore |
| **Net result (margin)** | **−৳23 lakh, covered by pilot grants (not counted as revenue)** | **+৳1.00 crore (41%)** | **+৳3.73 crore (48%)** |

---

## 6. Scalability

**Technical**
- The services run in stateless containers and scale horizontally without GPU hardware.
- All models together are smaller than 28 MB. Moving inference onto the phone (quantised ONNX) would reduce the AI computation cost to near zero and allow screening without a connection in char, haor and hill-tract areas.

**Operational**
- No new workforce is required. MatriNova works through existing structures: about 50,000 BRAC health workers, about 4,000 factory medical rooms and, after district pilots, more than 14,000 DGHS community clinics.

**Geographic**
- India, Pakistan, Nepal and Kenya face the same combination of anemia, haemoglobin disorders, gestational diabetes and childhood pneumonia.
- Translating the language pack would open a market of more than 50 million pregnancies a year (an estimated total addressable market above US$250 million).

---

## 7. Risks and Mitigations

| # | Risk | Mitigation |
| :-: | :--- | :--- |
| 1 | **Limited connectivity.** AI analysis currently requires a server connection. | The passport, ANC and vaccination schedules, blood-donor card, vouchers and data entry all work offline and sync later. The roadmap moves the models onto the phone for fully offline screening. |
| 2 | **Clinical liability and missed severe cases.** | MatriNova is a screening and triage tool, not a diagnostic device, and every result says so. Low-quality recordings are rejected. A breathing pause longer than 15 seconds is always marked urgent. An HbE flag always routes diabetes confirmation to a 75 g OGTT. An emergency (999) button is always available. Regulatory pathway: BMRC ethical approval, a 1,500-mother pilot, then DGDA clearance. |
| 3 | **Slow government procurement.** | Government is the scale-up route, not the first customer. Factory and NGO subscriptions sustain Years 1 and 2. Grants fund clinical validation and donors fund the first district pilots, after which a per-district support contract follows. The software remains free and open source. |
| 4 | **Perceived conflict of interest in referral payments.** | Laboratories pay a flat fee and never pay per patient. The per-referral fee is paid by the programme, only for laboratory-confirmed referrals. No doctor or health worker receives a commission, and mothers choose their laboratory freely. |
| 5 | **NGOs may prefer free data-collection tools.** | Free tools collect forms. MatriNova adds screening without needles or test kits, ranks families by urgency and verifies completed referrals, work that NGOs currently pay staff to do manually. |
| 6 | **Dependence on donor funding.** | Factory subscriptions and laboratory fees are independent of donors, and government district contracts replace pilot funding over time. |
| 7 | **Specificity of the diabetes engine** (40.6% specificity at 91.5% sensitivity). | National antenatal guidance already calls for a 75 g OGTT for every pregnant woman. Correctly clearing about 40% of low-risk mothers (96.6% negative predictive value) reduces laboratory workload by about 40% while still identifying 91.5% of women with diabetes. Prospective Bangladeshi data and family-history inputs are expected to raise specificity to 55–65%. |
| 8 | **Generalisation to Bangladeshi mothers and children.** | The breathing engine was tested on videos of 323 Bangladeshi children (Projahnmo study: 91.4% sensitivity, 90.5% specificity; 97.0% sensitivity on the 296 clearest videos). The anemia engine uses white-balance correction from the white of the eye. The diabetes engine is experimental: on an independent hospital dataset (PPG-BP, 115 women) its AUROC was 0.589, so it needs local training data before clinical use. |
| 9 | **Privacy on shared phones.** | Photos and videos are deleted after analysis. Vouchers and SMS referrals contain no name or address. Exports use keyed pseudonyms. Each user has a separate local store on a shared phone. Four roles with server-checked permissions, secure cookie sessions and rate-limited login. Hosted data is stored in PostgreSQL over SSL. |
| 10 | **Performance on low-cost Android phones (about ৳10,000).** | Lightweight web app (under 600 KB compressed), low-resolution motion analysis, measured frame rates, an upload option when the flash is unavailable, and spoken Bangla results. |

---

## 8. Roadmap and Funding Requirement

| Stage | Milestone |
| :--- | :--- |
| 1 | BMRC ethical approval |
| 2 | 1,500-mother pilot with an NGO partner (target: 50 health workers in 2 upazilas) |
| 3 | First six garment-factory contracts |
| 4 | DGDA clearance and on-device AI models |
| 5 | Donor-funded government district pilots |

**Funding requirement:** a grant of approximately ৳25 lakh to complete local clinical validation and the initial pilot.

---

*MatriNova provides research-based screening estimates only. It does not provide clinical diagnoses.*
