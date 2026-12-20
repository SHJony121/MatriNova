import { useState } from "react";
import { FlaskConical, Trash2, CheckCircle2 } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import {
  compareAiVsLab,
  findNearestScreeningForLab,
  getActiveChild,
} from "../../services/careCalculations";
import type { HplcResult, LabReport, Module } from "../../types";
import { En, ErrorBox } from "../layout/UI";

export const HPLC_LABELS: Record<HplcResult, string> = {
  normal: "স্বাভাবিক · Normal (HbAA)",
  hbe_trait: "HbE ট্রেইট · HbE trait",
  hbe_disease: "HbE রোগ · HbE disease",
  beta_thal_trait: "β-থ্যালাসেমিয়া ট্রেইট · β-thal trait",
  other: "অন্যান্য · Other",
};

const num = (v: string) => (v.trim() === "" ? undefined : Number(v));

/** Manual, clinician-verified lab entry (no OCR). Stored in IndexedDB and synced. */
export function LabEntry() {
  const store = useOfflineStore();
  const records = store.screenings.filter((s) => s.patientId === store.active.id);
  const labs = store.labReports.filter((l) => l.patientId === store.active.id);
  const [form, setForm] = useState({
    testedAt: new Date().toISOString().slice(0, 10),
    labName: "",
    hb: "",
    fasting: "",
    ogtt1h: "",
    ogtt2h: "",
    hplc: "" as HplcResult | "",
    rr: "",
  });
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) =>
    setForm({ ...form, [k]: e.target.value });

  return (
    <section className="lab-section">
      <div className="section-heading">
        <h2>
          <FlaskConical size={18} /> যাচাইকৃত ল্যাব ফল
        </h2>
        <En>Verified clinic lab values</En>
      </div>
      {!store.readOnly && <form
        className="form-stack clinical-form"
        onSubmit={async (e) => {
          e.preventDefault();
          setError("");
          setOk("");
          const hb = num(form.hb), fasting = num(form.fasting), o2 = num(form.ogtt2h), o1 = num(form.ogtt1h), rr = num(form.rr);
          const bad = (v: number | undefined, lo: number, hi: number) => v !== undefined && !(v >= lo && v <= hi);
          if ([hb, fasting, o1, o2, rr].every((v) => v === undefined) && !form.hplc)
            return setError("অন্তত একটি ল্যাব মান দিন। Enter at least one value.");
          if (bad(hb, 3, 20)) return setError("Hb 3–20 g/dL এর মধ্যে দিন।");
          if (bad(fasting, 40, 400) || bad(o1, 40, 500) || bad(o2, 40, 500))
            return setError("গ্লুকোজ 40–500 mg/dL এর মধ্যে দিন।");
          if (bad(rr, 10, 120)) return setError("শ্বাসের হার 10–120 BPM এর মধ্যে দিন।");
          const category: Module | "general" =
            hb !== undefined || form.hplc ? "anemia" : rr !== undefined ? "breathing" : fasting !== undefined || o2 !== undefined || o1 !== undefined ? "diabetes" : "general";
          const parts = [
            hb !== undefined && "Hb",
            (fasting !== undefined || o2 !== undefined) && "75g OGTT",
            form.hplc && "Hb-HPLC",
            rr !== undefined && "RR count",
          ].filter(Boolean);
          const report: LabReport = {
            id: crypto.randomUUID(),
            patientId: store.active.id,
            childId: rr !== undefined ? getActiveChild(store.active)?.id : undefined,
            category,
            testName: parts.join(" + ") || "Lab",
            testedAt: form.testedAt,
            labName: form.labName.trim() || undefined,
            hb,
            fastingGlucose: fasting,
            ogtt2h: o2,
            respiratoryRate: rr,
            hplcResult: form.hplc || undefined,
            notes: o1 !== undefined ? `OGTT 1h ${o1} mg/dL` : undefined,
            source: "manual",
            verified: true,
            researchConsent: false,
            createdAt: new Date().toISOString(),
          };
          await store.saveLabReport(report);
          setOk("ল্যাব ফল সংরক্ষিত ও সিঙ্কের জন্য অপেক্ষমাণ। Saved; queued for sync.");
          setForm({ ...form, hb: "", fasting: "", ogtt1h: "", ogtt2h: "", hplc: "", rr: "" });
        }}
      >
        <div className="form-grid">
          <label>
            পরীক্ষার তারিখ
            <input type="date" required value={form.testedAt} onChange={set("testedAt")} />
          </label>
          <label>
            ল্যাবের নাম
            <input maxLength={120} value={form.labName} onChange={set("labName")} placeholder="যেমন: উপজেলা ল্যাব" />
          </label>
        </div>
        <div className="form-grid">
          <label>
            Lab Hb (g/dL)
            <input type="number" step="0.1" inputMode="decimal" value={form.hb} onChange={set("hb")} />
          </label>
          <label>
            Hb-HPLC / HbE
            <select value={form.hplc} onChange={set("hplc")}>
              <option value="">—</option>
              {Object.entries(HPLC_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
        </div>
        <div className="form-grid">
          <label>
            Fasting (mg/dL)
            <input type="number" inputMode="numeric" value={form.fasting} onChange={set("fasting")} />
          </label>
          <label>
            OGTT 1h (mg/dL)
            <input type="number" inputMode="numeric" value={form.ogtt1h} onChange={set("ogtt1h")} />
          </label>
          <label>
            OGTT 2h (mg/dL)
            <input type="number" inputMode="numeric" value={form.ogtt2h} onChange={set("ogtt2h")} />
          </label>
        </div>
        <label>
          ক্লিনিক্যাল শ্বাস গণনা (BPM, শিশু)
          <input type="number" inputMode="numeric" value={form.rr} onChange={set("rr")} />
        </label>
        <ErrorBox>{error}</ErrorBox>
        {ok && <p className="small-note" role="status">{ok}</p>}
        <button type="submit" className="button full">
          <CheckCircle2 size={16} /> যাচাইকৃত ফল সংরক্ষণ
        </button>
      </form>}

      <div className="comparison-list">
        {labs.map((lab) => {
          const cmp = compareAiVsLab(findNearestScreeningForLab(lab, records), lab);
          return (
            <div className="comparison-card" key={lab.id}>
              <div className="comparison-head">
                <strong>{lab.testName}</strong>
                <span className="numeric small-note">
                  {lab.testedAt}
                  {lab.labName ? ` · ${lab.labName}` : ""}
                </span>
                {!store.readOnly && <button
                  type="button"
                  className="icon-button"
                  aria-label="মুছুন"
                  onClick={() => store.removeLabReport(lab.id)}
                >
                  <Trash2 size={15} />
                </button>}
              </div>
              <div className="lab-values numeric">
                {lab.hb !== undefined && <span>Hb {lab.hb} g/dL</span>}
                {lab.fastingGlucose !== undefined && <span>Fasting {lab.fastingGlucose} mg/dL</span>}
                {lab.notes && <span>{lab.notes}</span>}
                {lab.ogtt2h !== undefined && <span>OGTT 2h {lab.ogtt2h} mg/dL</span>}
                {lab.hba1c !== undefined && <span>HbA1c {lab.hba1c}%</span>}
                {lab.respiratoryRate !== undefined && <span>RR {lab.respiratoryRate} BPM</span>}
                {lab.hplcResult && <span>HPLC: {HPLC_LABELS[lab.hplcResult]}</span>}
              </div>
              {cmp.comparable && cmp.absDiff !== undefined ? (
                <p className="comparison-diff">
                  AI {cmp.aiLabel} vs Lab {cmp.labLabel} → |Δ| = <b className="numeric">{cmp.absDiff.toFixed(1)} {cmp.unit}</b>
                  <En>{cmp.noteEn}</En>
                </p>
              ) : (
                <p className="small-note">
                  {cmp.noteBn}
                  <En>{cmp.noteEn}</En>
                </p>
              )}
            </div>
          );
        })}
      </div>
      <p className="small-note">
        তুলনা শুধুমাত্র একই একক ও একই রাশির মধ্যে (AI Hb g/dL ↔ Lab Hb g/dL; AI RR ↔ গণনা করা RR)। ডায়াবেটিস ঝুঁকি (%) কখনো গ্লুকোজ (mg/dL) থেকে বিয়োগ করা হয় না।
        <En>Comparisons only between the same quantity and unit. A diabetes risk tier is never subtracted from glucose (mg/dL). AI date and lab date may differ; the lab value is the clinical reference.</En>
      </p>
    </section>
  );
}
