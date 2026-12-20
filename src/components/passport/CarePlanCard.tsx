import { ClipboardList, MessageCircleQuestion, Siren, Soup } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { buildCarePlan, carePlanSpeech } from "../../services/carePlan";
import type { Screening } from "../../types";
import { En, Listen } from "../layout/UI";

/** One plan from all of her latest scans: what to do, home care, what to ask, when to rush. */
export function CarePlanCard({ result }: { result: Screening }) {
  const { active, screenings, labReports, readOnly } = useOfflineStore();
  const plan = buildCarePlan({ patient: active, screenings, labReports, current: result });
  return (
    <section className={`care-card care-plan ${plan.urgency}`} data-testid="care-plan">
      <div className="care-card-head">
        <ClipboardList size={22} />
        <div>
          <strong>সমন্বিত যত্ন পরিকল্পনা</strong>
          <En>Combined care plan from all scans</En>
        </div>
      </div>
      <p className="care-plan-note">
        প্রেসক্রিপশন নয়। ওষুধ শুধু ডাক্তার দেবেন।{" "}
        {readOnly ? "স্বাস্থ্যকর্মী এটি দেখে ঠিক করবেন।" : "রোগীকে বলার আগে আপনি যাচাই করুন।"}
        <En>Not a prescription. {readOnly ? "Your health worker will check it." : "Check before advising."}</En>
      </p>
      <p className="care-plan-meaning">{plan.meaning}</p>
      {plan.steps.length > 0 && (
        <>
          <h4>যা করবেন <En>Next steps</En></h4>
          <ol className="care-plan-steps">
            {plan.steps.map((s) => (
              <li key={s.text}>
                <strong>{s.text}</strong>
                <span>কারণ: {s.why}</span>
              </li>
            ))}
          </ol>
        </>
      )}
      {plan.home.length > 0 && (
        <>
          <h4><Soup size={16} /> ঘরে যত্ন ও খাবার <En>Home care</En></h4>
          <ul>{plan.home.map((h) => <li key={h}>{h}</li>)}</ul>
        </>
      )}
      {plan.askDoctor.length > 0 && (
        <>
          <h4><MessageCircleQuestion size={16} /> ডাক্তারকে জিজ্ঞেস করুন <En>Ask the doctor</En></h4>
          <ul>{plan.askDoctor.map((q) => <li key={q}>{q}</li>)}</ul>
        </>
      )}
      <h4 className="care-plan-danger"><Siren size={16} /> এগুলো হলে এখনই হাসপাতাল বা ৯৯৯ <En>Go now if</En></h4>
      <ul>{plan.danger.map((d) => <li key={d}>{d}</li>)}</ul>
      {plan.basedOn.length > 0 && (
        <p className="small-note">যে ফল থেকে তৈরি: {plan.basedOn.join(" · ")}</p>
      )}
      <Listen full label="পরিকল্পনা শুনুন" text={carePlanSpeech(plan)} />
    </section>
  );
}
