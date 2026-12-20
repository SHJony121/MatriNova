import { lazy, Suspense, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ChevronDown, TrendingUp, CalendarClock, FileText, History, HeartHandshake } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { PageTitle, En } from "../layout/UI";
import { PatientCard } from "../home/PatientCard";
import { Timeline } from "./Timeline";
import { Referral } from "./Referral";
const Trends = lazy(() => import("./Trends").then((m) => ({ default: m.Trends })));
import { LabEntry } from "./LabEntry";
import { FollowUpManager } from "./FollowUpManager";
import { DoctorSummary } from "./DoctorSummary";
import { HbeOgttBanner } from "../care/HbeOgttBanner";
import { MotherProfileCard } from "../care/MotherProfileCard";
import { PregnancyCard } from "../care/PregnancyCard";
import { DeliverySafetyCard } from "../care/DeliverySafetyCard";
import { EpiTimeline } from "../care/EpiTimeline";

const tabs = ["care", "history", "trends", "followups", "summary"] as const;
type Tab = (typeof tabs)[number];

export function Passport() {
  const { screenings, labReports, followUps, active } = useOfflineStore(),
    [params, setParams] = useSearchParams(),
    [filter, setFilter] = useState("all"),
    [referral, setReferral] = useState(false);

  const tab = tabs.find((t) => t === params.get("tab")) ?? "care";
  const setTab = (next: Tab) => setParams(next === "care" ? {} : { tab: next }, { replace: true });
  const records = screenings.filter((s) => s.patientId === active.id);
  const patientLabs = labReports.filter((l) => l.patientId === active.id);
  const upcomingCount = followUps.filter(
    (f) => f.patientId === active.id && (f.status === "upcoming" || f.status === "rescheduled"),
  ).length;

  return (
    <>
      <PageTitle title="স্বাস্থ্য পাসপোর্ট" english="Health passport" />
      <PatientCard />
      <div className="passport-summary">
        <strong>{records.length}টি সংরক্ষিত রিপোর্ট</strong>
        <En>
          {patientLabs.length} lab reports · {upcomingCount} upcoming visits
        </En>
      </div>

      <HbeOgttBanner />

      <div className="passport-tabs" role="tablist" aria-label="পাসপোর্ট বিভাগ">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "care"}
          className={`passport-tab ${tab === "care" ? "active" : ""}`}
          onClick={() => setTab("care")}
        >
          <HeartHandshake size={15} />
          <span>যত্ন</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "history"}
          className={`passport-tab ${tab === "history" ? "active" : ""}`}
          onClick={() => setTab("history")}
        >
          <History size={15} />
          <span>ইতিহাস</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "trends"}
          className={`passport-tab ${tab === "trends" ? "active" : ""}`}
          onClick={() => setTab("trends")}
        >
          <TrendingUp size={15} />
          <span>গ্রাফ ও ল্যাব</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "followups"}
          className={`passport-tab ${tab === "followups" ? "active" : ""}`}
          onClick={() => setTab("followups")}
        >
          <CalendarClock size={15} />
          <span>ফলো-আপ</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "summary"}
          className={`passport-tab ${tab === "summary" ? "active" : ""}`}
          onClick={() => setTab("summary")}
        >
          <FileText size={15} />
          <span>সারাংশ</span>
        </button>
      </div>

      {tab === "care" && (
        <div className="care-stack">
          <MotherProfileCard />
          <PregnancyCard key={active.id} />
          <DeliverySafetyCard />
          <EpiTimeline />
        </div>
      )}

      {tab === "history" && (
        <>
          <button
            className="button secondary full"
            aria-expanded={referral}
            onClick={() => setReferral(!referral)}
          >
            রেফারেল স্লিপ <ChevronDown size={17} />
          </button>
          {referral && <Referral />}
          <div className="section-heading passport-timeline-title">
            <h2>পরীক্ষার ইতিহাস</h2>
            <select aria-label="পরীক্ষার ধরন" value={filter} onChange={(e) => setFilter(e.target.value)}>
              <option value="all">সব পরীক্ষা</option>
              <option value="anemia">অ্যানিমিয়া</option>
              <option value="diabetes">ডায়াবেটিস</option>
              <option value="breathing">শ্বাস-প্রশ্বাস</option>
            </select>
          </div>
          <Timeline records={records.filter((s) => filter === "all" || s.module === filter)} />
        </>
      )}

      {tab === "trends" && (
        <>
          <Suspense fallback={<p className="loading">গ্রাফ লোড হচ্ছে…</p>}>
            <Trends
              screenings={records}
              labReports={patientLabs}
              weeks={active.weeks}
              babyMonths={active.babyMonths}
            />
          </Suspense>
          <LabEntry />
        </>
      )}

      {tab === "followups" && <FollowUpManager />}

      {tab === "summary" && <DoctorSummary />}
    </>
  );
}
