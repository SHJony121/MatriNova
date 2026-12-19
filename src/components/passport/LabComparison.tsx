import { useState } from "react";
import { Upload, CheckCircle2, Trash2, FlaskConical } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import {
  compareAiVsLab,
  findNearestScreeningForLab,
} from "../../services/careCalculations";
import { extractLabReportOcr } from "../../services/screeningApi";
import type { LabReport, Module } from "../../types";
import { En, ErrorBox } from "../layout/UI";

export function LabComparison() {
  const store = useOfflineStore();
  const patientScreenings = store.screenings.filter(
    (s) => s.patientId === store.active.id,
  );
  const patientLabs = store.labReports.filter(
    (l) => l.patientId === store.active.id,
  );

  const [category, setCategory] = useState<Module | "general">("anemia"),
    [testName, setTestName] = useState("CBC / Hemoglobin"),
    [testedAt, setTestedAt] = useState(() =>
      new Date().toISOString().slice(0, 10),
    ),
    [hb, setHb] = useState(""),
    [hba1c, setHba1c] = useState(""),
    [fastingGlucose, setFastingGlucose] = useState(""),
    [ogtt2h, setOgtt2h] = useState(""),
    [respiratoryRate, setRespiratoryRate] = useState(""),
    [linkedScreeningId, setLinkedScreeningId] = useState(""),
    [notes, setNotes] = useState(""),
    [source, setSource] = useState<"ocr" | "manual">("manual"),
    [ocrRaw, setOcrRaw] = useState(""),
    [ocrEngine, setOcrEngine] = useState(""),
    [researchConsent, setResearchConsent] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [statusMsg, setStatusMsg] = useState("");

  const handleUpload = async (file: File | undefined) => {
    if (!file) return;
    setError("");
    setStatusMsg("");
    setBusy(true);
    try {
      const res = await extractLabReportOcr(file, store.demo);
      setSource("ocr");
      setOcrRaw(res.raw_text_preview);
      setOcrEngine(res.engine);
      if (res.extracted.testName) setTestName(res.extracted.testName);
      if (res.extracted.testedAt) setTestedAt(res.extracted.testedAt);
      if (typeof res.extracted.hb === "number") {
        setCategory("anemia");
        setHb(String(res.extracted.hb));
      }
      if (typeof res.extracted.hba1c === "number") {
        setCategory("diabetes");
        setHba1c(String(res.extracted.hba1c));
      }
      if (typeof res.extracted.fastingGlucose === "number") {
        setCategory("diabetes");
        setFastingGlucose(String(res.extracted.fastingGlucose));
      }
      if (typeof res.extracted.ogtt2h === "number") {
        setCategory("diabetes");
        setOgtt2h(String(res.extracted.ogtt2h));
      }
      if (typeof res.extracted.respiratoryRate === "number") {
        setCategory("breathing");
        setRespiratoryRate(String(res.extracted.respiratoryRate));
      }
      setStatusMsg(
        Object.keys(res.extracted).length > 0
          ? "OCR থেকে মান পাওয়া গেছে — সংরক্ষণের আগে যাচাই ও সংশোধন করুন।"
          : "রিপোর্ট থেকে মান স্বয়ংক্রিয়ভাবে পড়া যায়নি — নিচে হাতে লিখে সংরক্ষণ করুন।",
      );
    } catch (e) {
      setSource("manual");
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setStatusMsg("");
    const parsedHb = hb ? Number(hb) : undefined;
    const parsedA1c = hba1c ? Number(hba1c) : undefined;
    const parsedFasting = fastingGlucose ? Number(fastingGlucose) : undefined;
    const parsedOgtt = ogtt2h ? Number(ogtt2h) : undefined;
    const parsedRr = respiratoryRate ? Number(respiratoryRate) : undefined;

    if (
      parsedHb === undefined &&
      parsedA1c === undefined &&
      parsedFasting === undefined &&
      parsedOgtt === undefined &&
      parsedRr === undefined
    ) {
      setError("অন্তত একটি ল্যাব ফলাফল লিখুন।");
      return;
    }

    const report: LabReport = {
      id: crypto.randomUUID(),
      patientId: store.active.id,
      childId:
        category === "breathing" ? store.active.activeChildId : undefined,
      category,
      testName: testName.trim() || "Laboratory Report",
      testedAt,
      hb: Number.isFinite(parsedHb) ? parsedHb : undefined,
      hba1c: Number.isFinite(parsedA1c) ? parsedA1c : undefined,
      fastingGlucose: Number.isFinite(parsedFasting)
        ? parsedFasting
        : undefined,
      ogtt2h: Number.isFinite(parsedOgtt) ? parsedOgtt : undefined,
      respiratoryRate: Number.isFinite(parsedRr) ? parsedRr : undefined,
      notes: notes.trim() || undefined,
      source,
      verified: true,
      linkedScreeningId: linkedScreeningId || undefined,
      researchConsent,
      createdAt: new Date().toISOString(),
    };
    await store.saveLabReport(report);
    setHb("");
    setHba1c("");
    setFastingGlucose("");
    setOgtt2h("");
    setRespiratoryRate("");
    setNotes("");
    setOcrRaw("");
    setStatusMsg("ল্যাব রিপোর্ট সংরক্ষিত হয়েছে এবং AI ফলের সাথে তুলনা যুক্ত হয়েছে।");
  };

  return (
    <div className="lab-section">
      <div className="section-heading">
        <div>
          <h2>AI বনাম ল্যাব রিপোর্ট তুলনা</h2>
          <En>Upload medical report (OCR) or enter verified lab values</En>
        </div>
      </div>

      <form className="form-stack clinical-form" onSubmit={handleSave}>
        <label className="button secondary full">
          <Upload size={17} />
          {busy
            ? "রিপোর্ট OCR পড়া হচ্ছে…"
            : "ল্যাব রিপোর্ট ছবি / PDF আপলোড (OCR)"}
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp,application/pdf"
            disabled={busy}
            onChange={(e) => {
              const f = e.target.files?.[0];
              e.target.value = "";
              void handleUpload(f);
            }}
          />
        </label>

        {ocrRaw && (
          <details className="info-box">
            <summary>OCR থেকে প্রাপ্ত পাঠ্য ({ocrEngine})</summary>
            <p className="small-note">{ocrRaw}</p>
          </details>
        )}

        <div className="form-grid">
          <label>
            পরীক্ষার ধরন
            <select
              value={category}
              onChange={(e) => {
                const next = e.target.value as Module | "general";
                setCategory(next);
                if (next === "anemia") setTestName("CBC / Hemoglobin");
                else if (next === "diabetes") setTestName("75g OGTT / HbA1c");
                else if (next === "breathing")
                  setTestName("Clinical Respiratory Exam");
              }}
            >
              <option value="anemia">অ্যানিমিয়া (Hb)</option>
              <option value="diabetes">ডায়াবেটিস (OGTT / HbA1c)</option>
              <option value="breathing">শিশুর শ্বাস (BPM)</option>
              <option value="general">অন্যান্য</option>
            </select>
          </label>
          <label>
            পরীক্ষার তারিখ
            <input
              type="date"
              required
              value={testedAt}
              onChange={(e) => setTestedAt(e.target.value)}
            />
          </label>
        </div>

        <label>
          ল্যাব পরীক্ষার নাম
          <input
            type="text"
            required
            maxLength={80}
            value={testName}
            onChange={(e) => setTestName(e.target.value)}
          />
        </label>

        {category === "anemia" && (
          <label>
            ল্যাব হিমোগ্লোবিন (Hb g/dL)
            <input
              type="number"
              step="0.1"
              min="2"
              max="25"
              placeholder="যেমন: 9.9"
              value={hb}
              onChange={(e) => setHb(e.target.value)}
            />
          </label>
        )}

        {category === "diabetes" && (
          <div className="form-grid">
            <label>
              75g OGTT 2h
              <input
                type="number"
                step="0.1"
                min="2"
                max="600"
                placeholder="mmol/L বা mg/dL"
                value={ogtt2h}
                onChange={(e) => setOgtt2h(e.target.value)}
              />
            </label>
            <label>
              HbA1c (%)
              <input
                type="number"
                step="0.1"
                min="3"
                max="20"
                placeholder="যেমন: 5.8"
                value={hba1c}
                onChange={(e) => setHba1c(e.target.value)}
              />
            </label>
            <label>
              Fasting Glucose
              <input
                type="number"
                step="0.1"
                min="2"
                max="600"
                value={fastingGlucose}
                onChange={(e) => setFastingGlucose(e.target.value)}
              />
            </label>
          </div>
        )}

        {category === "breathing" && (
          <label>
            চিকিৎসকের গণনাকৃত শ্বাস (BPM)
            <input
              type="number"
              min="10"
              max="120"
              placeholder="যেমন: 42"
              value={respiratoryRate}
              onChange={(e) => setRespiratoryRate(e.target.value)}
            />
          </label>
        )}

        {patientScreenings.length > 0 && (
          <label>
            তুলনার জন্য AI স্ক্রিনিং (ঐচ্ছিক)
            <select
              value={linkedScreeningId}
              onChange={(e) => setLinkedScreeningId(e.target.value)}
            >
              <option value="">স্বয়ংক্রিয়ভাবে নিকটতম স্ক্রিনিং</option>
              {patientScreenings.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.createdAt.slice(0, 10)} · {s.module} · {s.value}
                </option>
              ))}
            </select>
          </label>
        )}

        <label>
          নোট / মন্তব্য (ঐচ্ছিক)
          <input
            type="text"
            maxLength={160}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
          />
        </label>

        <label className="consent-check">
          <input
            type="checkbox"
            checked={researchConsent}
            onChange={(e) => setResearchConsent(e.target.checked)}
          />
          <span>
            গোপনীয়তা বজায় রেখে ভবিষ্যৎ মডেল মূল্যায়নের জন্য এই জোড়া তথ্য
            ব্যবহারে সম্মতি দিচ্ছি (ঐচ্ছিক)।
          </span>
        </label>

        <ErrorBox>{error}</ErrorBox>
        {statusMsg && (
          <div className="info-box" role="status">
            <CheckCircle2 size={15} /> {statusMsg}
          </div>
        )}

        <button type="submit" className="button full" disabled={busy}>
          <FlaskConical size={17} />
          যাচাই করে সংরক্ষণ করুন
        </button>
      </form>

      <div className="comparison-list">
        {patientLabs.map((lab) => {
          const matched = findNearestScreeningForLab(lab, patientScreenings);
          const cmp = compareAiVsLab(matched, lab);
          return (
            <article className="comparison-card" key={lab.id}>
              <div className="comparison-head">
                <div>
                  <strong>{lab.testName}</strong>
                  <span className="numeric">
                    {lab.testedAt} · {lab.source === "ocr" ? "OCR যাচাইকৃত" : "হাতে লেখা"}
                  </span>
                </div>
                <button
                  type="button"
                  className="icon-button"
                  aria-label="ল্যাব রিপোর্ট মুছুন"
                  onClick={() => store.removeLabReport(lab.id)}
                >
                  <Trash2 size={16} />
                </button>
              </div>
              <div className="comparison-metrics">
                <div>
                  <span>AI অনুমান</span>
                  <strong className="numeric">{cmp.aiLabel}</strong>
                </div>
                <div>
                  <span>ল্যাব নিশ্চিত</span>
                  <strong className="numeric">{cmp.labLabel}</strong>
                </div>
                <div>
                  <span>পার্থক্য</span>
                  <strong className="numeric">
                    {cmp.comparable && cmp.absDiff !== undefined
                      ? `${cmp.absDiff.toFixed(1)} ${cmp.unit}`
                      : "গুণগত"}
                  </strong>
                </div>
              </div>
              <p className="small-note">{cmp.noteBn}</p>
            </article>
          );
        })}
      </div>
    </div>
  );
}
