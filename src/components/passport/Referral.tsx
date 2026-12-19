import { useState } from "react";
import { Phone, Printer, Share2, ShieldCheck, Globe2 } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import {
  compareAiVsLab,
  computePregnancyMetrics,
  findNearestScreeningForLab,
} from "../../services/careCalculations";
import { Listen, ErrorBox } from "../layout/UI";
import { VoucherCard } from "./VoucherCard";
import { DISCLAIMER_BN, DISCLAIMER_EN } from "./DoctorSummary";

export function Referral({ emergency = false }: { emergency?: boolean }) {
  const { active, screenings, labReports, followUps } = useOfflineStore();
  const [clinic, setClinic] = useState(
      () => localStorage.getItem("matrinova-clinic") || "",
    ),
    [lang, setLang] = useState<"bn" | "en">("bn"),
    [message, setMessage] = useState("");

  const records = screenings.filter((s) => s.patientId === active?.id);
  const patientLabs = labReports.filter((l) => l.patientId === active?.id);
  const pendingFollowUps = followUps.filter(
    (f) => f.patientId === active?.id && f.status === "upcoming",
  );
  const preg = active ? computePregnancyMetrics(active) : undefined;
  const latest = records.filter(
    (r, i) => records.findIndex((s) => s.module === r.module) === i,
  );
  const level = emergency
    ? "red"
    : latest.some((r) => r.severity === "red")
      ? "red"
      : latest.some((r) => r.severity === "yellow")
        ? "yellow"
        : "green";
  const labs = [...new Set(latest.flatMap((r) => r.labs))];

  const bnHeader = emergency ? "জরুরি স্বাস্থ্যসেবা" : "ডিজিটাল ডাক্তার সামারি ও রেফারেল";
  const enHeader = emergency ? "Emergency Referral" : "Digital Doctor Summary & Referral";

  const statusTextBn =
    preg?.status === "pregnant"
      ? `গর্ভবতী · সপ্তাহ ${preg.weeks} (ত্রৈমাসিক ${preg.trimester})${preg.edd ? ` · EDD: ${preg.edd}` : ""}`
      : preg?.status === "postpartum"
        ? "প্রসবোত্তর অবস্থা"
        : "গর্ভবতী নন";
  const statusTextEn =
    preg?.status === "pregnant"
      ? `Pregnant · Week ${preg.weeks} (Trimester ${preg.trimester})${preg.edd ? ` · EDD: ${preg.edd}` : ""}`
      : preg?.status === "postpartum"
        ? "Postpartum"
        : "Non-pregnant";

  const text =
    lang === "bn"
      ? `ম্যাট্রিনোভা ডাক্তার সামারি ও রেফারেল\nমা: ${active?.mother} (${active?.age} বছর) | ${statusTextBn}\nশিশু: ${active?.baby} · ${active?.babyMonths} মাস\n${latest.map((r) => `${r.demo ? "[নমুনা] " : ""}${r.summary}: ${r.value}। ${r.action}`).join("\n")}\nল্যাব পরীক্ষা: ${labs.join(", ") || "চিকিৎসকের মূল্যায়ন অনুযায়ী"}\nএটি গবেষণামূলক স্ক্রিনিং সারাংশ, চূড়ান্ত রোগ নির্ণয় নয়।`
      : `MatriNova Digital Doctor Summary\nMother: ${active?.mother} (${active?.age} yrs) | ${statusTextEn}\nChild: ${active?.baby} · ${active?.babyMonths} months\n${latest.map((r) => `${r.demo ? "[Sample] " : ""}${r.module.toUpperCase()}: ${r.value} (${r.severity})`).join("\n")}\nLab Reports (${patientLabs.length}): ${patientLabs.map((l) => `${l.testName} (${l.testedAt})`).join("; ") || "None"}\nPending Follow-ups: ${pendingFollowUps.map((f) => `${f.title} (${f.scheduledAt.slice(0, 10)})`).join("; ") || "None"}\nScreening summary only — not a standalone clinical diagnosis.`;

  return (
    <div className={`referral-slip ${level}`}>
      <div className="referral-heading">
        <ShieldCheck size={28} />
        <div>
          <span>DIGITAL DOCTOR SUMMARY &amp; REFERRAL</span>
          <h2>{lang === "bn" ? bnHeader : enHeader}</h2>
        </div>
        {!emergency && (
          <button
            type="button"
            className="language-button"
            onClick={() => setLang(lang === "bn" ? "en" : "bn")}
          >
            <Globe2 size={14} />
            {lang === "bn" ? "EN" : "বাংলা"}
          </button>
        )}
      </div>

      <div className="referral-patient">
        <strong>{active?.mother || "রোগী"}</strong>
        <p>{lang === "bn" ? statusTextBn : statusTextEn}</p>
        <p>
          {active?.baby} · {active?.babyMonths}{" "}
          {lang === "bn" ? "মাস" : "months"}
        </p>
        {active?.medicalHistory && (
          <p className="small-note">
            {lang === "bn" ? "ইতিহাস: " : "Medical History: "}
            {active.medicalHistory}
          </p>
        )}
        <span>{new Date().toLocaleDateString(lang === "bn" ? "bn-BD" : "en-GB")}</span>
      </div>

      {latest.length ? (
        <>
          {latest.map((r) => (
            <div className="referral-record" key={r.id}>
              <strong>
                {lang === "bn" ? r.summary : `${r.module.toUpperCase()} Screening`}{" "}
                <span className="numeric">{r.value}</span>
              </strong>
              {r.demo && (
                <small>
                  {lang === "bn"
                    ? "ডেমো নমুনা · চিকিৎসার জন্য নয়"
                    : "Demo sample · Not for clinical use"}
                </small>
              )}
              <p>{r.action}</p>
              {r.waveform && (
                <img
                  className="waveform-snapshot"
                  src={r.waveform}
                  alt="সংরক্ষিত তরঙ্গ"
                />
              )}
            </div>
          ))}
          <div className="lab-tags">
            {labs.map((l) => (
              <span key={l}>{l}</span>
            ))}
          </div>
        </>
      ) : (
        <p>
          {lang === "bn"
            ? "এখনও কোনো রিপোর্ট নেই। জরুরি সাহায্যের জন্য রিপোর্টের অপেক্ষা করবেন না।"
            : "No screenings recorded yet. Do not delay urgent care."}
        </p>
      )}

      {patientLabs.length > 0 && (
        <div className="summary-subblock">
          <strong>
            {lang === "bn"
              ? "নিশ্চিতকৃত ল্যাব ও AI তুলনা"
              : "Confirmed Lab Reports & AI Comparison"}
          </strong>
          {patientLabs.slice(0, 4).map((lab) => {
            const cmp = compareAiVsLab(
              findNearestScreeningForLab(lab, records),
              lab,
            );
            return (
              <div className="summary-row-item" key={lab.id}>
                <span>
                  {lab.testName} ({lab.testedAt})
                </span>
                <span className="numeric">
                  AI: {cmp.aiLabel} | Lab: {cmp.labLabel}
                  {cmp.comparable && cmp.absDiff !== undefined
                    ? ` (Δ ${cmp.absDiff.toFixed(1)} ${cmp.unit})`
                    : ""}
                </span>
              </div>
            );
          })}
        </div>
      )}

      {pendingFollowUps.length > 0 && (
        <div className="summary-subblock">
          <strong>
            {lang === "bn" ? "আসন্ন ফলো-আপ" : "Pending Follow-ups"}
          </strong>
          {pendingFollowUps.slice(0, 4).map((f) => (
            <div className="summary-row-item" key={f.id}>
              <span>{f.title}</span>
              <span className="numeric">{f.scheduledAt.slice(0, 10)}</span>
            </div>
          ))}
        </div>
      )}

      {!emergency && <VoucherCard />}

      <p className="disclaimer-line">
        {DISCLAIMER_BN} <span>{DISCLAIMER_EN}</span>
      </p>

      <Listen text={text} full />

      {emergency && (
        <>
          <p>গুরুতর শ্বাসকষ্ট, অচেতনতা বা জরুরি অবস্থায় সাহায্য নিন।</p>
          <a className="button danger full" href="tel:999">
            <Phone size={18} />
            ৯৯৯ · জরুরি সাহায্য
          </a>
          <label className="clinic-field">
            স্থানীয় স্বাস্থ্যকেন্দ্রের ফোন
            <input
              type="tel"
              placeholder="যেমন: 01XXXXXXXXX"
              value={clinic}
              onChange={(e) => {
                setClinic(e.target.value);
                localStorage.setItem("matrinova-clinic", e.target.value);
              }}
            />
          </label>
          {/^\+?[0-9 ()-]{6,20}$/.test(clinic) && (
            <a
              className="button secondary full"
              href={`tel:${clinic.replace(/[^+\d]/g, "")}`}
            >
              <Phone size={17} />
              স্বাস্থ্যকেন্দ্রে কল করুন
            </a>
          )}
        </>
      )}

      <div className="referral-actions">
        <button className="button secondary" onClick={() => window.print()}>
          <Printer size={16} />
          {lang === "bn" ? "প্রিন্ট / PDF" : "Print / PDF"}
        </button>
        <button
          className="button secondary"
          onClick={async () => {
            try {
              if (navigator.share)
                await navigator.share({ title: "MatriNova Doctor Summary", text });
              else if (navigator.clipboard) {
                await navigator.clipboard.writeText(text);
                setMessage("সারাংশ কপি হয়েছে।");
              } else {
                const blob = new Blob([text], {
                    type: "text/plain;charset=utf-8",
                  }),
                  url = URL.createObjectURL(blob),
                  a = document.createElement("a");
                a.href = url;
                a.download = "matrinova-summary.txt";
                a.click();
                URL.revokeObjectURL(url);
                setMessage("সারাংশ ডাউনলোড হয়েছে।");
              }
            } catch (e) {
              if ((e as Error).name !== "AbortError")
                setMessage("শেয়ার করা যায়নি। প্রিন্ট ব্যবহার করুন।");
            }
          }}
        >
          <Share2 size={16} />
          {lang === "bn" ? "শেয়ার" : "Share"}
        </button>
      </div>
      <ErrorBox>{message}</ErrorBox>
    </div>
  );
}
