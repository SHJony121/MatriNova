import { FlaskConical, Gauge, Microscope, Receipt, Target } from "lucide-react";
import type { Analytics, CalibrationSummary } from "../../services/platformApi";
import { bdt } from "../../services/supervisorMetrics";
import { En } from "../layout/UI";

/** SDG 3.8 with the targets it accelerates, from programme totals only. */
export function SdgStrip({ a }: { a: Analytics }) {
  const ogtt = a.supply.items.find((i) => i.id === "ogtt")?.need ?? 0;
  const items = [
    { target: "3.1", bn: "মাতৃমৃত্যু কমানো", en: "Maternal health", value: a.mothersScreened, unit: "মা স্ক্রিন" },
    { target: "3.2", bn: "শিশুমৃত্যু কমানো", en: "Newborn & under-5", value: a.childrenScreened, unit: "শিশু স্ক্রিন" },
    { target: "3.4", bn: "অসংক্রামক রোগ (GDM)", en: "NCDs: GDM risk", value: ogtt, unit: "OGTT রেফারেল (৩০ দিন)" },
    {
      target: "3.8",
      bn: "সর্বজনীন স্বাস্থ্যসেবা",
      en: "Universal health coverage",
      value: `${a.referrals.completed}/${a.referrals.issued}`,
      unit: "রেফারেল সম্পন্ন",
    },
  ];
  return (
    <section className="care-card" data-testid="sdg-strip">
      <strong>
        <Target size={16} /> জাতিসংঘ SDG প্রভাব <En>UN SDG impact (live)</En>
      </strong>
      <div className="kpi-grid wide">
        {items.map((i) => (
          <div key={i.target} className="kpi">
            <strong className="numeric">{i.value}</strong>
            <span>
              SDG {i.target} · {i.bn}
            </span>
            <En>{`${i.en}: ${i.unit}`}</En>
          </div>
        ))}
      </div>
      <p className="small-note">
        স্ক্রিনিং মায়ের জন্য ৳০; ভাউচারে ল্যাব খরচ ১০% কম। <En>Screening is free to the mother; vouchers cut lab fees by 10%.</En>
      </p>
    </section>
  );
}

function CalibrationRow({ name, unit, c }: { name: string; unit: string; c: CalibrationSummary }) {
  if (!c.n)
    return (
      <tr>
        <td>{name}</td>
        <td colSpan={4} className="small-note">এখনও ল্যাব-জোড়া নেই<En>No lab pairs yet</En></td>
      </tr>
    );
  const drift = c.recentMae !== null && c.mae !== null && c.recentMae > c.mae * 1.25;
  return (
    <tr>
      <td>{name}</td>
      <td className="numeric">{c.n}</td>
      <td className="numeric">
        {c.mae} {unit}
        {c.recentMae !== null && <small>৩০ দিন: {c.recentMae}</small>}
      </td>
      <td className="numeric">{c.bias! > 0 ? "+" : ""}{c.bias} {unit}</td>
      <td className={`numeric ${drift ? "warn" : ""}`}>
        {c.withinTolerancePct}% ≤ ±{c.tolerance}
        {drift && <small>⚠ ড্রিফট<En>Drift</En></small>}
      </td>
    </tr>
  );
}

/** Closed-loop |AI − Lab| audit from verified lab entries. */
export function CalibrationCard({ a }: { a: Analytics }) {
  return (
    <section className="care-card" data-testid="calibration">
      <strong>
        <Gauge size={16} /> AI বনাম ল্যাব যাচাই <En>Closed-loop calibration: |AI − Lab|</En>
      </strong>
      <div className="table-scroll">
        <table className="mini-table fit">
          <thead>
            <tr><th>Engine</th><th>Pairs</th><th>MAE</th><th>Bias</th><th>Within</th></tr>
          </thead>
          <tbody>
            <CalibrationRow name="Hb (anemia)" unit="g/dL" c={a.calibration.hb} />
            <CalibrationRow name="RR (breathing)" unit="BPM" c={a.calibration.rr} />
          </tbody>
        </table>
      </div>
      {a.calibration.hb.samplePairs + a.calibration.rr.samplePairs > 0 && (
        <p className="data-source offline">
          {a.calibration.hb.samplePairs + a.calibration.rr.samplePairs}টি নমুনা জোড়াসহ<En>Includes sample pairs</En>
        </p>
      )}
      <p className="small-note">
        একই পরিমাপ ও একক মিলিয়েই তুলনা। শেষ ৩০ দিনের MAE সার্বিক MAE-র চেয়ে ২৫% বেশি হলে ড্রিফট দেখায়।{" "}
        <En>Same quantity and unit only. Drift shows when the 30-day MAE is 25% above the overall MAE.</En>
      </p>
    </section>
  );
}

export function ResearchCard({ a }: { a: Analytics }) {
  return (
    <section className="care-card" data-testid="research">
      <strong>
        <Microscope size={16} /> সম্মতিপ্রাপ্ত গবেষণা ডেটা <En>Consented research dataset</En>
      </strong>
      <div className="kpi-grid">
        <div className="kpi">
          <strong className="numeric">{a.research.consentedLabRecords}</strong>
          <span>সম্মতিসহ যাচাইকৃত ল্যাব রেকর্ড</span>
          <En>Verified lab records with consent</En>
        </div>
        <div className="kpi">
          <strong className="numeric">{a.research.pairedWithAi}</strong>
          <span>AI-র সাথে জোড়া</span>
          <En>Paired with an AI estimate</En>
        </div>
      </div>
      <p className="small-note">
        স্থানীয় পুনঃক্যালিব্রেশনের জন্য, নৈতিক অনুমোদনের পর ছদ্মনামে ব্যবহারযোগ্য।{" "}
        <En>For local recalibration, pseudonymous, after ethics approval.</En>
      </p>
    </section>
  );
}

/** ৳60 per lab-confirmed referral, paid by the programme. Labs pay only a flat monthly fee, never per patient. */
export function LabLedger({ a }: { a: Analytics }) {
  const l = a.labLedger;
  return (
    <section className="care-card" data-testid="lab-ledger">
      <strong>
        <Receipt size={16} /> সম্পন্ন রেফারেল হিসাব <En>Completed-referral ledger</En>
      </strong>
      <div className="cost-result">
        <div><span>ল্যাবে নিশ্চিত রেফারেল</span><b className="numeric">{l.redeemed}</b></div>
        <div><span>ফি / সম্পন্ন রেফারেল</span><b className="numeric">{bdt(l.feeBdt)}</b></div>
        <div className="highlight"><span>প্রোগ্রামের দেয় মোট</span><b className="numeric">{bdt(l.dueBdt)}</b></div>
      </div>
      {l.byMonth.length > 0 && (
        <div className="table-scroll">
          <table className="mini-table fit">
            <thead><tr><th>Month</th><th>Redeemed</th><th>Due</th></tr></thead>
            <tbody>
              {l.byMonth.map((m) => (
                <tr key={m.month}>
                  <td className="numeric">{m.month}</td>
                  <td className="numeric">{m.redeemed}</td>
                  <td className="numeric">{bdt(m.dueBdt)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="small-note">
        প্রোগ্রাম প্রতিটি ল্যাব-নিশ্চিত রেফারেলের জন্য ৳{l.feeBdt} দেয় (ল্যাব ভাউচার রিডিম করলে তবেই গণনা)। ল্যাব রোগীপ্রতি কিছু দেয় না, শুধু নির্দিষ্ট মাসিক সফটওয়্যার ফি। কোনো স্বাস্থ্যকর্মী বা ডাক্তার কমিশন পান না।{" "}
        <En>Paid by the programme per lab-confirmed redemption. Labs pay a flat monthly fee, never per patient. No commission to any health worker or doctor.</En>
      </p>
    </section>
  );
}

const SUPPLY: Record<Analytics["supply"]["items"][number]["id"], { bn: string; en: string }> = {
  cbc: { bn: "CBC পরীক্ষা", en: "CBC tests" },
  hplc: { bn: "Hb-HPLC ভাউচার (HbE সংকেত)", en: "Hb-HPLC vouchers (HbE flag)" },
  ogtt: { bn: "৭৫ গ্রাম OGTT প্যাক", en: "75g OGTT packs" },
  ifa: { bn: "IFA সরবরাহ (নিবন্ধিত গর্ভবতী)", en: "IFA supply (registered pregnant mothers)" },
  child_review: { bn: "শিশু শ্বাস রেফারেল: অ্যান্টিবায়োটিক মজুত পর্যালোচনা", en: "Child breathing referrals: review paediatric stock" },
};

/** Demand planning for clinician-confirmed care. It never orders or prescribes. */
export function SupplyForecast({ a }: { a: Analytics }) {
  return (
    <section className="care-card" data-testid="supply">
      <strong>
        <FlaskConical size={16} /> উপজেলা চাহিদা পরিকল্পনা <En>Upazila demand planning ({a.supply.windowDays} days, +20% buffer)</En>
      </strong>
      <div className="table-scroll">
        <table className="mini-table fit">
          <thead><tr><th>Item</th><th>Referred</th><th>Plan</th></tr></thead>
          <tbody>
            {a.supply.items.map((i) => (
              <tr key={i.id}>
                <td>{SUPPLY[i.id].bn}<small>{SUPPLY[i.id].en}</small></td>
                <td className="numeric">{i.need}</td>
                <td className="numeric">{i.plan}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {a.supply.sampleRecords > 0 && (
        <p className="data-source offline">{a.supply.sampleRecords}টি নমুনা রেকর্ডসহ<En>Includes {a.supply.sampleRecords} sample records</En></p>
      )}
      <p className="small-note">
        চিকিৎসক-নিশ্চিত সেবার জন্য মজুত পরিকল্পনা মাত্র; কিছু অর্ডার বা প্রেসক্রাইব করে না। HbE সংকেতে অতিরিক্ত আয়রন নয়, HPLC পরীক্ষা।{" "}
        <En>Stock planning for clinician-confirmed care only; nothing is ordered or prescribed. HbE flags shift demand to HPLC, not extra iron.</En>
      </p>
    </section>
  );
}
