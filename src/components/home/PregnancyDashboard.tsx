import { Link } from "react-router-dom";
import { CalendarClock, Sparkles, ArrowRight, Baby } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import {
  computePregnancyMetrics,
  getPatientChildren,
} from "../../services/careCalculations";
import { En } from "../layout/UI";

const statusTitles = {
  pregnant: "স্মার্ট গর্ভকালীন কেয়ার",
  postpartum: "প্রসবোত্তর ও শিশুর যত্ন",
  non_pregnant: "মা ও শিশুর নিয়মিত যত্ন",
} as const;

export function PregnancyDashboard() {
  const { active, followUps, screenings } = useOfflineStore();
  if (!active) return null;

  const preg = computePregnancyMetrics(active);
  const children = getPatientChildren(active);
  const upcoming = followUps.filter(
    (f) => f.patientId === active.id && f.status === "upcoming",
  );
  const nextFollowUp = upcoming[0];
  const lastAnemia = screenings.find(
    (s) => s.patientId === active.id && s.module === "anemia",
  );

  return (
    <section
      className="care-dashboard-card"
      aria-label="স্মার্ট মাতৃ ও শিশু যত্ন"
    >
      <div className="care-dash-head">
        <div>
          <span className="care-dash-kicker">
            <Sparkles size={13} />
            {statusTitles[preg.status]}
          </span>
          {preg.isPregnant ? (
            <h2 className="numeric">
              সপ্তাহ {preg.weeks} · ত্রৈমাসিক {preg.trimester}
            </h2>
          ) : (
            <h2>
              {children.length}টি শিশু প্রোফাইল সংযুক্ত
            </h2>
          )}
          <En>
            {preg.isPregnant
              ? `Trimester ${preg.trimester} · ${preg.progressPct}% complete`
              : "Continuous maternal & child health tracking"}
          </En>
        </div>
        {preg.isPregnant && preg.daysUntilEdd !== null && (
          <div className="edd-pill">
            <strong className="numeric">{preg.daysUntilEdd}</strong>
            <span>দিন বাকি</span>
          </div>
        )}
      </div>

      {preg.isPregnant && (
        <div className="pregnancy-progress-wrap">
          <div
            className="pregnancy-progress-track"
            role="progressbar"
            aria-valuenow={preg.progressPct}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label="গর্ভকাল অগ্রগতি"
          >
            <div
              className="pregnancy-progress-fill"
              style={{ width: `${preg.progressPct}%` }}
            />
          </div>
          <div className="pregnancy-progress-meta">
            <span className="numeric">
              {preg.edd ? `সম্ভাব্য প্রসব (EDD): ${preg.edd}` : "LMP/EDD যুক্ত করুন"}
            </span>
            <span className="numeric">{preg.progressPct}%</span>
          </div>
        </div>
      )}

      <p className="care-tip-text">
        {preg.tip.bn}
        <En>{preg.tip.en}</En>
      </p>

      <div className="care-dash-footer">
        <div className="care-reminder-mini">
          {nextFollowUp ? (
            <>
              <CalendarClock size={15} />
              <span>
                পরবর্তী ফলো-আপ: <strong>{nextFollowUp.title}</strong> (
                <span className="numeric">
                  {nextFollowUp.scheduledAt.slice(0, 10)}
                </span>
                )
              </span>
            </>
          ) : lastAnemia ? (
            <>
              <Baby size={15} />
              <span>
                সর্বশেষ Hb অনুমান:{" "}
                <strong className="numeric">{lastAnemia.value}</strong>
              </span>
            </>
          ) : (
            <>
              <CalendarClock size={15} />
              <span>কোনো নির্ধারিত ফলো-আপ নেই</span>
            </>
          )}
        </div>
        <Link to="/passport" className="text-link">
          বিস্তারিত <ArrowRight size={15} />
        </Link>
      </div>
    </section>
  );
}
