import { Printer, ShieldAlert } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import {
  compareAiVsLab,
  findNearestScreeningForLab,
  getPatientChildren,
} from "../../services/careCalculations";
import {
  childAge,
  epiStatus,
  gestationFromLmp,
  hbeOgttSignal,
  nextEpiDose,
} from "../../services/careSchedule";
import { PROGRAM_LABELS } from "../care/MotherProfileCard";
import { HPLC_LABELS } from "./LabEntry";
import { VOUCHER_STATUS_BN, voucherUrl } from "./VoucherCard";

export const DISCLAIMER_BN = "এটি গবেষণামূলক অনুমান — চূড়ান্ত রোগ নির্ণয় নয়।";
export const DISCLAIMER_EN = "Research-based estimation only — not a clinical diagnosis.";

const MODULE_LABEL = { anemia: "Anemia · রক্তস্বল্পতা", diabetes: "Diabetes risk · ডায়াবেটিস ঝুঁকি", breathing: "Infant breathing · শিশুর শ্বাস" };
const SEV = { green: "সবুজ · Green", yellow: "হলুদ · Yellow", red: "লাল · Red" };

/** One-page bilingual doctor summary; `window.print()` + @media print renders Bangla with the bundled font. */
export function DoctorSummary() {
  const store = useOfflineStore();
  const { active, rawActive } = store;
  const records = store.screenings.filter((s) => s.patientId === active.id);
  const labs = store.labReports.filter((l) => l.patientId === active.id);
  const vouchers = store.vouchers.filter((v) => v.patientId === active.id && v.status !== "completed");
  const followUps = store.followUps.filter((f) => f.patientId === active.id && f.status === "upcoming");
  const g = rawActive?.lmp && active.maternalStatus === "pregnant" ? gestationFromLmp(rawActive.lmp, new Date(), rawActive.edd) : null;
  const hbe = hbeOgttSignal(store.screenings, store.labReports, active.id);
  const children = rawActive ? getPatientChildren(rawActive) : [];
  const hbLabs = labs.filter((l) => typeof l.hb === "number");

  return (
    <div className="doctor-summary print-area">
      <div className="ds-actions no-print">
        <button type="button" className="button full" onClick={() => window.print()}>
          <Printer size={16} /> প্রিন্ট / PDF সংরক্ষণ · Print / Save as PDF
        </button>
      </div>

      <header className="ds-header">
        <div>
          <h2>MatriNova · ডাক্তার সামারি</h2>
          <p>Doctor summary · {new Date().toLocaleDateString("en-GB")}</p>
        </div>
        <div className="ds-disclaimer-chip">
          <ShieldAlert size={16} />
          <span>{DISCLAIMER_BN}<br />{DISCLAIMER_EN}</span>
        </div>
      </header>

      <section className="ds-section">
        <h3>রোগীর তথ্য · Patient</h3>
        <table className="mini-table">
          <tbody>
            <tr><th>মা · Mother</th><td>{active.mother} ({active.age} বছর / yrs)</td></tr>
            <tr>
              <th>অবস্থা · Status</th>
              <td>
                {active.maternalStatus === "pregnant"
                  ? `গর্ভবতী · Pregnant — ${g ? `${g.weeks}w ${g.days}d, T${g.trimester}, EDD ${g.edd}` : `${active.weeks} weeks`}`
                  : active.maternalStatus === "postpartum"
                    ? "প্রসবোত্তর · Postpartum"
                    : "গর্ভবতী নন · Not pregnant"}
              </td>
            </tr>
            <tr><th>রক্তের গ্রুপ · Blood group</th><td>{rawActive?.bloodGroup ?? "—"}</td></tr>
            {rawActive?.programType && (
              <tr><th>প্রোগ্রাম · Program</th><td>{PROGRAM_LABELS[rawActive.programType]}{rawActive.facilityName ? ` · ${rawActive.facilityName}` : ""}</td></tr>
            )}
            {active.medicalHistory && <tr><th>ইতিহাস · History</th><td>{active.medicalHistory}</td></tr>}
            {children.map((c) => {
              const age = childAge(c.dob);
              const next = nextEpiDose(epiStatus(c));
              return (
                <tr key={c.id}>
                  <th>শিশু · Child</th>
                  <td>
                    {c.name} — {age ? `${age.weeks} weeks / ${age.months} months` : `${c.months} months`}
                    {next ? ` · next EPI: ${next.dose.vaccines} (${next.dueDate})` : ""}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </section>

      {hbe.flagged && (
        <p className="ds-alert">
          ⚠ রক্তস্বল্পতা / HbE: HbA1c নির্ভরযোগ্য নয় — 75g OGTT করুন। Anemia/HbE flagged: HbA1c unreliable, use 75g OGTT.
        </p>
      )}

      <section className="ds-section">
        <h3>স্ক্রিনিং ইতিহাস · Screening history (AI estimates)</h3>
        <table className="mini-table">
          <thead><tr><th>Date</th><th>Module</th><th>Result</th><th>Tier</th></tr></thead>
          <tbody>
            {records.slice(0, 12).map((r) => (
              <tr key={r.id}>
                <td className="numeric">{r.createdAt.slice(0, 10)}</td>
                <td>{MODULE_LABEL[r.module]}</td>
                <td className="numeric">{r.value}{r.doneBy === "mother" ? " (home check)" : ""}{r.demo ? " (demo)" : ""}</td>
                <td>{SEV[r.severity]}</td>
              </tr>
            ))}
            {!records.length && <tr><td colSpan={4}>—</td></tr>}
          </tbody>
        </table>
      </section>

      <section className="ds-section">
        <h3>যাচাইকৃত ল্যাব · Verified lab results</h3>
        <table className="mini-table">
          <thead><tr><th>Date</th><th>Test</th><th>Values</th><th>Lab</th></tr></thead>
          <tbody>
            {labs.map((l) => (
              <tr key={l.id}>
                <td className="numeric">{l.testedAt}</td>
                <td>{l.testName}</td>
                <td className="numeric">
                  {[
                    l.hb !== undefined && `Hb ${l.hb} g/dL`,
                    l.fastingGlucose !== undefined && `Fasting ${l.fastingGlucose} mg/dL`,
                    l.ogtt2h !== undefined && `OGTT-2h ${l.ogtt2h} mg/dL`,
                    l.hba1c !== undefined && `HbA1c ${l.hba1c}%`,
                    l.respiratoryRate !== undefined && `RR ${l.respiratoryRate} BPM`,
                    l.hplcResult && `HPLC ${HPLC_LABELS[l.hplcResult]}`,
                    l.notes,
                  ].filter(Boolean).join(" · ")}
                </td>
                <td>{l.labName ?? "—"}</td>
              </tr>
            ))}
            {!labs.length && <tr><td colSpan={4}>—</td></tr>}
          </tbody>
        </table>
        {hbLabs.length > 0 && (
          <>
            <h4>AI বনাম ল্যাব Hb · AI vs Lab Hb (same unit g/dL only)</h4>
            <ul className="ds-list">
              {hbLabs.map((l) => {
                const cmp = compareAiVsLab(findNearestScreeningForLab(l, records), l);
                return (
                  <li key={l.id} className="numeric">
                    {cmp.comparable && cmp.absDiff !== undefined
                      ? `AI ${cmp.aiLabel} vs Lab ${cmp.labLabel} (${l.testedAt}) → |Δ| ${cmp.absDiff.toFixed(1)} g/dL`
                      : `Lab ${cmp.labLabel} (${l.testedAt}) — no comparable AI estimate`}
                  </li>
                );
              })}
            </ul>
          </>
        )}
      </section>

      {vouchers.length > 0 && (
        <section className="ds-section ds-voucher">
          <h3>সক্রিয় ল্যাব ভাউচার · Active lab voucher</h3>
          {vouchers.map((v) => (
            <div key={v.id} className="voucher-body">
              <QRCodeSVG value={voucherUrl(v.code)} size={96} marginSize={2} />
              <div className="voucher-info">
                <span className="voucher-code numeric">{v.code}</span>
                <span>{v.test} · {v.discountPct}% proposed partner discount</span>
                <span>{VOUCHER_STATUS_BN[v.status]} · expires {v.expiresAt.slice(0, 10)}</span>
              </div>
            </div>
          ))}
        </section>
      )}

      <section className="ds-section">
        <h3>আসন্ন ফলো-আপ · Pending follow-ups</h3>
        <ul className="ds-list">
          {followUps.map((f) => (
            <li key={f.id}>{f.title} — <span className="numeric">{f.scheduledAt.slice(0, 10)}</span></li>
          ))}
          {g && g.weeks <= 28 && <li>75g OGTT at 24–28 weeks (mandatory GDM screen)</li>}
          {!followUps.length && !(g && g.weeks <= 28) && <li>—</li>}
        </ul>
      </section>

      <footer className="ds-footer">
        <strong>{DISCLAIMER_BN}</strong>
        <span>{DISCLAIMER_EN} Lab values are the clinical reference. Generated offline by MatriNova.</span>
      </footer>
    </div>
  );
}
