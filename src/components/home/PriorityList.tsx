import { AlertTriangle, CalendarClock, ChevronRight } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { BADGE_BN, needsAttention } from "../../services/priorities";
import { En } from "../layout/UI";

/** The worker's families that need a visit, most urgent first. */
export function PriorityList() {
  const store = useOfflineStore();
  const navigate = useNavigate();
  const list = needsAttention(store.patients, store.screenings, store.followUps, undefined, store.labReports);
  return (
    <section className="grid-band grid-crosshairs">
      <div className="section-heading">
        <div>
          <h2>আজ যাদের দেখতে হবে</h2>
          <En>WHO NEEDS YOU FIRST</En>
        </div>
        <span className="section-tag">
          <b className="numeric">{list.length}</b> / <span className="numeric">{store.patients.length}</span> পরিবার
        </span>
      </div>
      {list.length === 0 ? (
        <p className="small-note">
          এই মুহূর্তে জরুরি কেউ নেই। <En>No family needs urgent attention right now.</En>
        </p>
      ) : (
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
              <b className={`visit-score numeric ${score >= 60 ? "high" : score >= 30 ? "mid" : "low"}`} title="Visit priority 0–100">
                {score}
              </b>
              <span>
                <strong>{patient.mother}</strong>
                {badges.length > 0 && (
                  <span className="priority-badges">
                    {badges.map((b) => (
                      <em key={b} className={`badge ${b}`}>{BADGE_BN[b]}</em>
                    ))}
                  </span>
                )}
                {alerts.map((s) => (
                  <small key={s.id}>
                    <AlertTriangle size={12} /> {s.summary} · <span className="numeric">{s.value}</span>
                    {s.doneBy === "mother" && " · মা ঘরে করেছেন"}
                    {s.demo && " · নমুনা"}
                  </small>
                ))}
                {overdue.map((f) => (
                  <small key={f.id}>
                    <CalendarClock size={12} /> {f.title} · <span className="numeric">{f.scheduledAt.slice(0, 10)}</span> পেরিয়েছে
                  </small>
                ))}
              </span>
              <ChevronRight size={18} />
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
