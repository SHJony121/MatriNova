import { AlertTriangle, CalendarClock, ChevronRight } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useLanguage } from "../../hooks/useLanguage";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { BADGE_BN, type Priority } from "../../services/priorities";
import { En } from "../layout/UI";

/** The worker's families that need a visit, most urgent first. */
export function PriorityList({ list }: { list: Priority[] }) {
  const store = useOfflineStore();
  const { bangla } = useLanguage();
  const navigate = useNavigate();
  return (
    <section className="home-section">
      <div className="section-heading">
        <div>
          <h2>আজকের ভিজিট</h2>
          <En>Priority visits</En>
        </div>
        <span className="section-tag">{list.length.toLocaleString("bn-BD")} পরিবার</span>
      </div>
      <div className="priority-list">
        {list.map(({ patient, alerts, overdue, score, badges }) => (
          <button
            key={patient.id}
            type="button"
            className={`priority-item ${alerts[0]?.severity ?? "due"}`}
            onClick={() => {
              store.selectPatient(patient.id);
              navigate("/passport");
            }}
          >
            <b
              className={`visit-score numeric ${score >= 60 ? "high" : score >= 30 ? "mid" : "low"}`}
              title="Visit priority 0–100"
            >
              {score}
            </b>
            <span>
              <strong>{patient.mother}</strong>
              {badges.length > 0 && (
                <span className="priority-badges">
                  {badges.map((b) => (
                    <em key={b} className={`badge ${b}`}>
                      {BADGE_BN[b]}
                    </em>
                  ))}
                </span>
              )}
              {alerts.map((s) => (
                <small key={s.id}>
                  <AlertTriangle size={12} /> {s.summary}
                  {(!bangla || s.module !== "diabetes") && (
                    <> · <span className="numeric">{s.value}</span></>
                  )}
                  {s.doneBy === "mother" && " · মা ঘরে করেছেন"}
                  {s.demo && " · নমুনা"}
                </small>
              ))}
              {overdue.map((f) => (
                <small key={f.id}>
                  <CalendarClock size={12} /> {f.title} ·{" "}
                  <span className="numeric">{f.scheduledAt.slice(0, 10)}</span> পেরিয়েছে
                </small>
              ))}
            </span>
            <ChevronRight size={18} />
          </button>
        ))}
      </div>
    </section>
  );
}
