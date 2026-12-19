import { useState } from "react";
import {
  FileHeart,
  ChevronDown,
  TrendingUp,
  CalendarClock,
  FileText,
  History,
} from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { PageTitle, En } from "../layout/UI";
import { PatientCard } from "../home/PatientCard";
import { Timeline } from "./Timeline";
import { Referral } from "./Referral";
import { TrendCharts } from "./TrendCharts";
import { LabComparison } from "./LabComparison";
import { FollowUpManager } from "./FollowUpManager";

type Tab = "history" | "trends" | "followups" | "summary";

export function Passport() {
  const { screenings, labReports, followUps, active } = useOfflineStore(),
    [tab, setTab] = useState<Tab>("history"),
    [filter, setFilter] = useState("all"),
    [referral, setReferral] = useState(false);

  const records = screenings.filter((s) => s.patientId === active.id);
  const patientLabs = labReports.filter((l) => l.patientId === active.id);
  const upcomingCount = followUps.filter(
    (f) => f.patientId === active.id && f.status === "upcoming",
  ).length;

  return (
    <>
      <PageTitle
        title="স্বাস্থ্য পাসপোর্ট"
        english="One family. One health story."
      />
      <PatientCard />
      <div className="passport-summary">
        <FileHeart size={30} />
        <div>
          <strong>{records.length}টি সংরক্ষিত রিপোর্ট</strong>
          <En>
            {patientLabs.length} lab reports · {upcomingCount} upcoming
            follow-ups
          </En>
        </div>
      </div>

      <div className="passport-tabs" role="tablist" aria-label="পাসপোর্ট বিভাগ">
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
          <span>ডাক্তার সামারি</span>
        </button>
      </div>

      {tab === "history" && (
        <>
          <button
            className="button secondary full"
            aria-expanded={referral}
            onClick={() => setReferral(!referral)}
          >
            ডিজিটাল রেফারেল স্লিপ <ChevronDown size={17} />
          </button>
          {referral && <Referral />}
          <div className="section-heading passport-timeline-title">
            <h2>পরীক্ষার ইতিহাস</h2>
            <select
              aria-label="পরীক্ষার ধরন"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            >
              <option value="all">সব পরীক্ষা</option>
              <option value="anemia">অ্যানিমিয়া</option>
              <option value="diabetes">ডায়াবেটিস</option>
              <option value="breathing">শ্বাস-প্রশ্বাস</option>
            </select>
          </div>
          <Timeline
            records={records.filter(
              (s) => filter === "all" || s.module === filter,
            )}
          />
        </>
      )}

      {tab === "trends" && (
        <>
          <TrendCharts
            screenings={records}
            labReports={patientLabs}
            babyMonths={active.babyMonths}
          />
          <LabComparison />
        </>
      )}

      {tab === "followups" && <FollowUpManager />}

      {tab === "summary" && <Referral />}
    </>
  );
}
