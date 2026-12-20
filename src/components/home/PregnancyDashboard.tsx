import { differenceInCalendarDays, parseISO } from "date-fns";
import { CalendarClock } from "lucide-react";
import { Link } from "react-router-dom";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import type { PregnancyMetrics } from "../../services/careCalculations";

export function PregnancyDashboard({ pregnancy }: { pregnancy: PregnancyMetrics }) {
  const { active, followUps } = useOfflineStore();
  const visit = followUps.find(
    (f) => f.patientId === active.id && (f.status === "upcoming" || f.status === "rescheduled"),
  );
  const date = visit && parseISO(visit.scheduledAt);
  const days = date ? differenceInCalendarDays(date, new Date()) : 0;
  const dayCount = Math.abs(days).toLocaleString("bn-BD");
  const { isPregnant, weeks, progressPct } = pregnancy;

  return (
    <>
      {isPregnant && (
        <div className="pregnancy-progress-wrap">
          <div className="pregnancy-progress-meta">
            <span>{weeks.toLocaleString("bn-BD")} সপ্তাহ</span>
            <span className="numeric">{progressPct}%</span>
          </div>
          <div
            className="pregnancy-progress-track"
            role="progressbar"
            aria-valuenow={progressPct}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label="গর্ভাবস্থার অগ্রগতি"
          >
            <div className="pregnancy-progress-fill" style={{ width: `${progressPct}%` }} />
          </div>
        </div>
      )}
      {visit && date && (
        <Link to="/passport?tab=followups" className="profile-visit" title={visit.title}>
          <CalendarClock size={16} />
          <span className="sr-only">ফলো-আপ {visit.title}</span>
          <time dateTime={visit.scheduledAt}>
            {date.toLocaleDateString("bn-BD", { day: "numeric", month: "short" })}
          </time>
          <span className={days < 0 ? "danger-text" : ""}>
            {days < 0 ? `${dayCount} দিন পেরিয়েছে` : days === 0 ? "আজ" : `${dayCount} দিন`}
          </span>
        </Link>
      )}
    </>
  );
}
