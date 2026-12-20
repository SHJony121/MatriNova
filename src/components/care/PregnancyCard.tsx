import { useState } from "react";
import { CalendarHeart, Pencil, FlaskConical } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import {
  ancMilestoneStates,
  gestationFromLmp,
  hbeOgttSignal,
  isoDay,
} from "../../services/careSchedule";
import { addDays } from "date-fns";
import { weeklyCareTip } from "../../services/careCalculations";
import { En } from "../layout/UI";

const stateLabel = { done: "সম্পন্ন সময়", due: "এখন করণীয়", upcoming: "আসন্ন" } as const;

export function PregnancyCard() {
  const store = useOfflineStore();
  const { active, rawActive } = store;
  const [editing, setEditing] = useState(false);
  const [lmp, setLmp] = useState(rawActive?.lmp ?? "");
  const [edd, setEdd] = useState(rawActive?.edd ?? "");

  if (!active || active.maternalStatus !== "pregnant") return null;
  const g = rawActive?.lmp ? gestationFromLmp(rawActive.lmp, new Date(), rawActive.edd) : null;
  const weeks = g?.weeks ?? active.weeks;
  const milestones = ancMilestoneStates(weeks);
  const tip = weeklyCareTip(weeks);
  const hbe = hbeOgttSignal(store.screenings, store.labReports, active.id);

  return (
    <section className="care-card" aria-label="গর্ভকালীন কার্ড">
      <div className="care-card-head">
        <CalendarHeart size={20} />
        <div>
          <strong className="numeric">
            {g ? `${g.weeks} সপ্তাহ ${g.days} দিন` : `${weeks} সপ্তাহ`} · ত্রৈমাসিক{" "}
            {g?.trimester ?? (weeks <= 13 ? 1 : weeks <= 27 ? 2 : 3)}
          </strong>
          <En>Gestational age and trimester</En>
        </div>
        {!store.readOnly && <button
          type="button"
          className="icon-button"
          aria-label="LMP/EDD সম্পাদনা"
          onClick={() => {
            setLmp(rawActive?.lmp ?? "");
            setEdd(rawActive?.edd ?? "");
            setEditing(!editing);
          }}
        >
          <Pencil size={16} />
        </button>}
      </div>

      {g && (
        <>
          <div className="pregnancy-progress-track" role="progressbar" aria-valuenow={g.progressPct} aria-valuemin={0} aria-valuemax={100}>
            <div className="pregnancy-progress-fill" style={{ width: `${g.progressPct}%` }} />
          </div>
          <div className="pregnancy-progress-meta">
            <span className="numeric">EDD: {g.edd}</span>
            <span className="numeric">
              {g.daysToEdd >= 0 ? `${g.daysToEdd} দিন বাকি` : `${-g.daysToEdd} দিন পেরিয়েছে`}
            </span>
          </div>
        </>
      )}

      <details className="weekly-tip">
        <summary>এই সপ্তাহের যত্ন<En>Weekly care</En></summary>
        <p>{tip.bn}<En>{tip.en}</En></p>
      </details>

      {editing && rawActive && (
        <form
          className="form-grid care-inline-form"
          onSubmit={async (e) => {
            e.preventDefault();
            await store.updateMotherProfile({ ...rawActive, lmp: lmp || undefined, edd: edd || undefined });
            setEditing(false);
          }}
        >
          <label>
            LMP (শেষ মাসিক)
            <input
              type="date"
              value={lmp}
              onChange={(e) => {
                setLmp(e.target.value);
                if (e.target.value) setEdd(isoDay(addDays(new Date(e.target.value), 280)));
              }}
            />
          </label>
          <label>
            EDD (চিকিৎসক সংশোধন করতে পারেন)
            <input type="date" value={edd} onChange={(e) => setEdd(e.target.value)} />
          </label>
          <button type="submit" className="button secondary">সংরক্ষণ</button>
        </form>
      )}

      <ul className="milestone-list">
        {milestones.map(({ milestone: m, state }) => (
          <li key={m.id} className={`milestone ${state} ${m.mandatory ? "mandatory" : ""}`}>
            <span className="numeric milestone-weeks">
              {m.fromWeek}–{m.toWeek}w
            </span>
            <span>
              {m.bn}
              <En>{m.en}</En>
            </span>
            <span className="milestone-state">{stateLabel[state]}</span>
          </li>
        ))}
      </ul>

      {hbe.flagged && (
        <div className="care-banner warn">
          <FlaskConical size={18} />
          <p>
            চিকিৎসকের পর্যালোচনার জন্য <b>CBC + Hb-HPLC</b> (HbE / থ্যালাসেমিয়া) পরীক্ষা করুন।
            <En>Clinician review: CBC + HPLC prompted because anemia/HbE is flagged.</En>
          </p>
        </div>
      )}
    </section>
  );
}
