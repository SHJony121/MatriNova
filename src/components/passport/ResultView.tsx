import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  CheckCircle2,
  AlertTriangle,
  BookHeart,
  Save,
  RotateCcw,
  CalendarPlus,
} from "lucide-react";
import { familyMessage } from "../../services/familyMessage";
import { hasHbeFlag } from "../../services/escalation";
import { Escalate } from "./Escalate";
import type { Screening } from "../../types";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { Listen, ErrorBox } from "../layout/UI";
import { HomeAdvice } from "./HomeAdvice";
import { CarePlanCard } from "./CarePlanCard";
import { HowAiDecided } from "./HowAiDecided";
import { DISCLAIMER_BN, DISCLAIMER_EN } from "./DoctorSummary";
import {
  anemiaThreshold,
  referralThreshold,
  urgentThreshold,
} from "../../services/clinical";

const HOME_CLEAR = "এই পরীক্ষায় সতর্কতার লক্ষণ পাওয়া যায়নি";

export function ResultView({
  result: scanned,
  onReset,
}: {
  result: Screening;
  onReset: () => void;
}) {
  const store = useOfflineStore(),
    [saved, setSaved] = useState(false),
    [followUpSaved, setFollowUpSaved] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const home = store.readOnly;
  // At home nobody is there to explain the limits, so a clear result never reads as "you are healthy".
  const result =
    home && scanned.severity === "green" ? { ...scanned, summary: HOME_CLEAR } : scanned;
  const keep = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      await store.save(result);
      setSaved(true);
    } catch {
      setError("সংরক্ষণ ব্যর্থ। আবার চেষ্টা করুন।");
    } finally {
      setBusy(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scanned.id]);
  // Her health worker must see a warning even if she closes the page without pressing anything.
  useEffect(() => {
    if (home) void keep();
  }, [home, keep]);
  const weeks =
    typeof result.metrics.pregnancy_weeks === "number"
      ? result.metrics.pregnancy_weeks
      : store.active.weeks;
  const referral = referralThreshold(weeks, result.metrics.referral_cutoff);
  // Between the laboratory cutoff and the model's referral cutoff.
  const borderline =
    result.severity === "yellow" &&
    typeof result.metrics.hb === "number" &&
    result.metrics.hb >= anemiaThreshold(weeks);
  const research = !result.demo && result.module === "anemia";
  const familyText = familyMessage(
    result,
    store.active,
    hasHbeFlag(store.screenings, store.labReports, store.active.id),
  );
  return (
    <div className="result-view">
      {result.demo && (
        <div className="demo-result-label">নমুনা রিপোর্ট · বাস্তব পরিমাপ নয়</div>
      )}
      {research && (
        <div className="info-box">
          <strong>শুধু গবেষণার জন্য · চিকিৎসার সিদ্ধান্তে ব্যবহার করবেন না</strong>
          <p>
            গর্ভবতীদের ক্ষেত্রে যাচাই হয়নি। স্বাভাবিক দেখালেও গুরুতর রক্তস্বল্পতা থাকতে
            পারে। CBC পরীক্ষায় নিশ্চিত করুন।
          </p>
        </div>
      )}
      {!result.demo && !research && (
        <div className="info-box">
          <strong>শুধু গবেষণার জন্য · চিকিৎসার সিদ্ধান্তে ব্যবহার করবেন না</strong>
          <p>
            {result.module === "diabetes"
              ? "গর্ভবতীদের ক্ষেত্রে যাচাই হয়নি। ঝুঁকি কম দেখালেও ডায়াবেটিস থাকতে পারে। রক্ত পরীক্ষায় নিশ্চিত করুন।"
              : "স্বাভাবিক দেখালেও নিউমোনিয়া থাকতে পারে। পূর্ণ এক মিনিট শ্বাস গণনা করে নিশ্চিত করুন।"}
          </p>
        </div>
      )}
      <p className="disclaimer-line" data-testid="ai-disclaimer">
        {DISCLAIMER_BN} <span>{DISCLAIMER_EN}</span>
      </p>
      <div className={`result-hero ${result.severity}`}>
        {result.severity === "green" ? (
          <CheckCircle2 size={36} />
        ) : (
          <AlertTriangle size={36} />
        )}
        <span>
          {result.severity === "red"
            ? "জরুরি মূল্যায়ন"
            : result.severity === "yellow"
              ? "স্বাস্থ্যকেন্দ্রে পরীক্ষা করুন"
              : research
                ? "রক্ত পরীক্ষায় নিশ্চিত করুন"
                : home
                  ? "স্বাস্থ্যকর্মীর কাছে নিয়মিত যান"
                  : "নিয়মিত যত্ন চালিয়ে যান"}
        </span>
        <strong className="numeric">{result.value}</strong>
        <h2>{result.summary}</h2>
      </div>
      {result.module === "anemia" && (
        <div className="severity-scale">
          <div>
            <span>&lt;{urgentThreshold(weeks)}.0</span>
            <span>&lt;{referral.toFixed(1)}</span>
            <span>≥{referral.toFixed(1)}</span>
          </div>
          <div className="scale-track">
            <i className={result.severity === "red" ? "active" : ""} />
            <i className={result.severity === "yellow" ? "active" : ""} />
            <i className={result.severity === "green" ? "active" : ""} />
          </div>
          <div>
            <span className={result.severity === "red" ? "active-label" : ""}>
              জরুরি
            </span>
            <span
              className={result.severity === "yellow" ? "active-label" : ""}
            >
              {borderline ? "পরীক্ষা দরকার" : "রক্তস্বল্পতা"}
            </span>
            <span className={result.severity === "green" ? "active-label" : ""}>
              {home ? "সীমার উপরে" : "স্বাভাবিক"}
            </span>
          </div>
        </div>
      )}
      {result.module === "anemia" && (
        <>
          {typeof result.metrics.hb_mae === "number" && (
            <div className="info-box">
              <strong className="numeric">
                Hb ± MAE · {result.metrics.hb_lower}–{result.metrics.hb_upper}{" "}
                g/dL
              </strong>
              <p>
                যাচাইয়ে গড় পরম ত্রুটি {result.metrics.hb_mae} g/dL। ব্যক্তির প্রকৃত Hb
                এই সীমার বাইরেও হতে পারে।
              </p>
            </div>
          )}
          {result.metrics.ida_thal_flag === true && (
            <p className="info-box">
              HbE / থ্যালাসেমিয়া স্ক্রিনিংয়ের সংকেত। চোখের ছবি থেকে রক্তস্বল্পতার কারণ
              জানা যায় না।
            </p>
          )}
          {result.metrics.possible_icterus === true && (
            <p className="info-box">
              চোখের সাদা অংশ হলদে দেখাচ্ছে। রঙ পরিবর্তন করা হয়নি। এটি জন্ডিসের
              নির্ণয় নয়।
            </p>
          )}
          {result.debug_overlay && (
            <details className="info-box">
              <summary>ছবির বিশ্লেষণ দেখুন</summary>
              <p>
                সবুজে সাদা অংশ, কমলায় নিচের পাতার ভেতর। নিচে রঙ সংশোধনের আগে ও
                পরে।
              </p>
              <img
                width="100%"
                src={result.debug_overlay}
                alt="চোখের চিহ্নিত অংশ ও রঙের তুলনা"
              />
            </details>
          )}
        </>
      )}
      {result.module === "breathing" && (
        <div className="clinical-metrics">
          {[
            ["শ্বাসের হার", `${result.metrics.rr} BPM`],
            ["বয়সভিত্তিক সীমা", `≥${result.metrics.threshold} BPM`],
            [
              "বুক দেবে যাওয়া",
              `${result.metrics.indrawing} · ${result.metrics.phase}°`,
            ],
            ["অ্যাপনিয়া (>১৫ সে.)", String(result.metrics.apnea)],
            ["শ্বাস নেওয়া : ছাড়া", String(result.metrics.ie)],
          ].map(([a, b]) => (
            <div key={a}>
              <span>{a}</span>
              <strong>{b}</strong>
            </div>
          ))}
        </div>
      )}
      {result.module === "diabetes" && (
        <div className="info-box">
          <strong>এটি রক্তে গ্লুকোজ বা HbA1c পরিমাপ নয়।</strong>
          <p>
            কমিউনিটি স্ক্রিনিংয়ের ঝুঁকির সংকেত মাত্র; রোগ নির্ণয় নয়। মাঝারি / উচ্চ
            ঝুঁকিতে HbA1c / OGTT পরীক্ষায় নিশ্চিত করুন।
          </p>
          <p className="numeric">
            Pulse summary: {result.metrics.pulse} · HR {result.metrics.hr} BPM ·
            RMSSD {result.metrics.hrv} ms
          </p>
        </div>
      )}
      <HowAiDecided result={result} />
      <div className="action-card">
        <h3>পরবর্তী করণীয়</h3>
        <p>{result.action}</p>
        {result.labs.length > 0 && (
          <div className="lab-tags">
            {result.labs.map((l) => (
              <span key={l}>{l}</span>
            ))}
          </div>
        )}
        <Listen
          full
          text={`${result.demo ? "এটি ডেমো রিপোর্ট, চিকিৎসার জন্য নয়। " : ""}${result.summary}। ${result.action}`}
        />
        {familyText && (
          <Listen
            full
            label="পরিবারকে শোনান"
            text={familyText}
          />
        )}
      </div>
      <CarePlanCard result={result} />
      <Escalate result={result} />
      {home && <HomeAdvice severity={result.severity} saved={saved} />}
      <ErrorBox>{error}</ErrorBox>
      {saved ? (
        <>
          <Link className="button full" to="/passport?tab=history">
            <BookHeart size={18} />
            পাসপোর্টে রিপোর্ট দেখুন
          </Link>
          {home ? null : !followUpSaved ? (
            <button
              type="button"
              className="button secondary full"
              onClick={async () => {
                const nextDate = new Date(Date.now() + 7 * 86400000)
                  .toISOString()
                  .slice(0, 10);
                await store.saveFollowUp({
                  id: crypto.randomUUID(),
                  patientId: store.active.id,
                  childId:
                    result.module === "breathing"
                      ? store.active.activeChildId
                      : undefined,
                  title:
                    result.labs.length > 0
                      ? `ল্যাব পরীক্ষা: ${result.labs.join(", ")}`
                      : `${result.module} ফলো-আপ চেকআপ`,
                  kind: result.labs.length > 0 ? "lab" : "doctor",
                  scheduledAt: `${nextDate}T10:00`,
                  status: "upcoming",
                  linkedScreeningId: result.id,
                  notes: result.action,
                  createdAt: new Date().toISOString(),
                });
                setFollowUpSaved(true);
              }}
            >
              <CalendarPlus size={17} />
              ৭ দিনের ফলো-আপ নির্ধারণ করুন
            </button>
          ) : (
            <div className="info-box" role="status">
              ৭ দিন পর ফলো-আপ রিমাইন্ডার পাসপোর্টে যুক্ত হয়েছে।
            </div>
          )}
        </>
      ) : (
        <button
          type="button"
          className="button full"
          disabled={busy}
          onClick={() => void keep()}
        >
          <Save size={18} />
          {busy ? "সংরক্ষণ হচ্ছে…" : "রিপোর্ট ফোনে সংরক্ষণ করুন"}
        </button>
      )}
      <button type="button" className="button subtle full" onClick={onReset}>
        <RotateCcw size={16} />
        নতুন পরীক্ষা
      </button>
      <p className="small-note">
        ফোনের স্ক্রিনিং ক্লিনিক্যাল পরীক্ষার বিকল্প নয়। অসুস্থতা থাকলে স্বাস্থ্যকর্মীর
        সাহায্য নিন।
      </p>
    </div>
  );
}
