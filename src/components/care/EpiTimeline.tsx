import { Syringe, MessageCircle, Baby } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import {
  childAge,
  epiStatus,
  isoDay,
  nextEpiDose,
  whatsAppLink,
} from "../../services/careSchedule";
import { getPatientChildren } from "../../services/careCalculations";
import { En } from "../layout/UI";

const stateText = {
  given: "দেওয়া হয়েছে",
  overdue: "সময় পেরিয়েছে",
  due: "এখন দিন",
  upcoming: "আসন্ন",
} as const;

/** Bangladesh EPI timeline for every child of the active mother. */
export function EpiTimeline() {
  const store = useOfflineStore();
  const mother = store.rawActive;
  if (!mother) return null;
  const children = getPatientChildren(mother).filter((c) => c.dob);
  if (!children.length) return null;

  return (
    <section className="care-card" aria-label="টিকার সময়সূচি">
      <div className="care-card-head">
        <Syringe size={20} />
        <div>
          <strong>EPI টিকার সময়সূচি</strong>
          <En>Bangladesh EPI schedule (0–15 months)</En>
        </div>
      </div>
      {children.map((child) => {
        const age = childAge(child.dob);
        const doses = epiStatus(child);
        const next = nextEpiDose(doses);
        const msg = next
          ? `আসসালামু আলাইকুম। ${child.name}-এর ${next.dose.bn} টিকা (${next.dose.vaccines}) ${next.dueDate} তারিখে নির্ধারিত। অনুগ্রহ করে নিকটস্থ EPI কেন্দ্রে নিয়ে আসুন। — MatriNova স্বাস্থ্যকর্মী`
          : "";
        return (
          <div key={child.id} className="epi-child">
            <div className="epi-child-head">
              <Baby size={16} />
              <strong>{child.name}</strong>
              {age && (
                <span className="numeric small-note">
                  {age.weeks} সপ্তাহ · {age.months} মাস
                  {child.sex ? ` · ${child.sex === "male" ? "ছেলে" : "মেয়ে"}` : ""}
                  {child.birthWeightKg ? ` · জন্ম ওজন ${child.birthWeightKg} kg` : ""}
                </span>
              )}
            </div>
            <ul className="epi-list">
              {doses.map((d) => (
                <li key={d.dose.id} className={`epi-dose ${d.state}`}>
                  <label>
                    <input
                      type="checkbox"
                      checked={d.state === "given"}
                      disabled={store.readOnly}
                      onChange={(e) =>
                        store.setVaccination(
                          mother.id,
                          child.id,
                          d.dose.id,
                          e.target.checked ? isoDay(new Date()) : null,
                        )
                      }
                    />
                    <span>
                      <b>{d.dose.bn}</b> · {d.dose.vaccines}
                      <En>
                        {d.dose.en} · due {d.dueDate}
                        {d.givenAt ? ` · given ${d.givenAt}` : ""}
                      </En>
                    </span>
                  </label>
                  <span className={`epi-state ${d.state}`}>{stateText[d.state]}</span>
                </li>
              ))}
            </ul>
            {next && !store.readOnly && (
              <>
                <a
                  className="button secondary full"
                  href={whatsAppLink(mother.contact, msg)}
                  target="_blank"
                  rel="noreferrer"
                >
                  <MessageCircle size={16} /> WhatsApp রিমাইন্ডার পাঠান ({next.dose.bn})
                </a>
                <p className="small-note">
                  WhatsApp পাঠাতে ইন্টারনেট লাগবে। Internet is required to send WhatsApp.
                </p>
              </>
            )}
          </div>
        );
      })}
    </section>
  );
}
