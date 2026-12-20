import { Phone } from "lucide-react";
import type { Severity } from "../../types";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { En } from "../layout/UI";

const ADVICE: Record<Severity, { bn: string; en: string }> = {
  red: {
    bn: "আজই স্বাস্থ্যকর্মী বা হাসপাতালের সাথে যোগাযোগ করুন। অবস্থা খারাপ হলে ৯৯৯ নম্বরে কল করুন।",
    en: "Contact your health worker or a hospital today. Call 999 if you or your baby are getting worse.",
  },
  yellow: {
    bn: "স্বাস্থ্যকর্মীকে এই ফল জানান। নিশ্চিত হতে স্বাস্থ্যকেন্দ্রে পরীক্ষা দরকার।",
    en: "Tell your health worker about this result. A test at a clinic is needed to be sure.",
  },
  green: {
    bn: "এর মানে এই নয় যে আপনি বা শিশু সুস্থ। অসুস্থ লাগলে স্বাস্থ্যকর্মীর কাছে যান।",
    en: "This does not mean you or your baby are healthy. See a health worker if anything feels wrong.",
  },
};

/** What a mother should do next after a check she did herself, and who will see it. */
export function HomeAdvice({ severity, saved }: { severity: Severity; saved: boolean }) {
  const { careWorker, pending } = useOfflineStore();
  return (
    <div className={`care-banner ${severity === "green" ? "" : "warn"}`} role="status">
      <div>
        <p>
          <b>{ADVICE[severity].bn}</b>
          <En>{ADVICE[severity].en}</En>
        </p>
        {saved && (
          <p>
            {!careWorker ? (
              <>
                এখনও কোনো স্বাস্থ্যকর্মী নির্ধারিত নেই, তাই নিজেই স্বাস্থ্যকেন্দ্রে জানান।
                <En>No health worker is assigned to you yet, so please contact a clinic yourself.</En>
              </>
            ) : pending ? (
              <>
                ফলটি এই ফোনে রাখা আছে। ইন্টারনেট পেলে {careWorker.name}-এর কাছে যাবে।
                <En>Saved on this phone. It goes to {careWorker.name} when you are online.</En>
              </>
            ) : (
              <>
                ফলটি পাঠানো হয়েছে। {careWorker.name} এটি দেখতে পাবেন।
                <En>Sent. {careWorker.name} can see it.</En>
              </>
            )}
          </p>
        )}
        {severity === "red" && (
          <a className="button danger full" href="tel:999">
            <Phone size={17} /> ৯৯৯ · Emergency 999
          </a>
        )}
      </div>
    </div>
  );
}
