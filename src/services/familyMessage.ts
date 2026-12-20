import type { Patient, Screening } from "../types";
import { labsFor } from "./escalation";

/**
 * "পরিবারকে শোনান": a short spoken Bangla message for the husband and
 * mother-in-law, who usually decide on clinic visits and transport.
 *
 * Deterministic text only: it names the screening signal, says it is not a
 * diagnosis, gives the referral urgency and birth-preparedness steps. It never
 * names a medicine or a dose. Returns null for green results.
 *
 * `hbe`: the mother has an HbE / thalassemia flag on record, so a diabetes
 * result asks for 75g OGTT only (HbA1c is unreliable with HbE).
 */
export function familyMessage(
  result: Pick<Screening, "module" | "severity" | "labs" | "metrics" | "demo">,
  patient: Pick<Patient, "mother" | "baby" | "weeks" | "bloodGroup" | "emergencyContacts">,
  hbe = false,
): string | null {
  if (result.severity === "green") return null;
  const red = result.severity === "red";
  const mother = patient.mother?.trim() || "মা";
  const baby = patient.baby?.trim() || "শিশু";
  const weeks =
    typeof result.metrics.pregnancy_weeks === "number"
      ? result.metrics.pregnancy_weeks
      : patient.weeks;

  const parts: string[] = [];
  if (result.demo) parts.push("এটি ডেমো রিপোর্ট, চিকিৎসার জন্য নয়।");
  parts.push("পরিবারের সবাই একটু মন দিয়ে শুনুন।");

  if (result.module === "anemia")
    parts.push(
      red
        ? `ফোনের স্ক্রিনিংয়ে ${mother}-এর মারাত্মক রক্তস্বল্পতার সংকেত পাওয়া গেছে।`
        : `ফোনের স্ক্রিনিংয়ে ${mother}-এর রক্তস্বল্পতার সংকেত পাওয়া গেছে।`,
    );
  else if (result.module === "diabetes")
    parts.push(`ফোনের স্ক্রিনিংয়ে ${mother}-এর গর্ভকালীন ডায়াবেটিসের ঝুঁকির সংকেত পাওয়া গেছে।`);
  else
    parts.push(
      red
        ? `ফোনের স্ক্রিনিংয়ে ${baby}-র শ্বাসকষ্ট বা নিউমোনিয়ার বিপদ সংকেত পাওয়া গেছে।`
        : `ফোনের স্ক্রিনিংয়ে ${baby}-র দ্রুত শ্বাস নেওয়ার সংকেত পাওয়া গেছে।`,
    );
  parts.push("এটি চূড়ান্ত রোগ নির্ণয় নয়, তবে অবহেলা করা যাবে না।");

  const who = result.module === "breathing" ? baby : mother;
  const labs = labsFor(result, hbe);
  if (red)
    parts.push(
      `আজই, দেরি না করে, ${who}-কে নিকটস্থ উপজেলা স্বাস্থ্য কমপ্লেক্স বা হাসপাতালে নিয়ে যান। যানবাহনের ব্যবস্থা এখনই করুন।`,
    );
  else
    parts.push(
      `আগামী সাত দিনের মধ্যে ${who}-কে স্বাস্থ্যকেন্দ্রে নিয়ে যান${
        labs.length ? ` এবং ${labs.join(", ")} পরীক্ষা করান` : ""
      }।`,
    );
  if (result.module === "diabetes" && hbe)
    parts.push("রক্তে HbE সংকেত থাকায় HbA1c পরীক্ষা ভুল আসতে পারে, তাই পঁচাত্তর গ্রামের OGTT পরীক্ষাই করান।");

  if (result.module === "anemia" && result.metrics.ida_thal_flag === true)
    parts.push("শুধু আয়রন বড়ি বাড়িয়ে এই সমস্যা মিটবে না। রক্তের বিশেষ পরীক্ষা দরকার।");

  const donors = patient.emergencyContacts?.donors?.length ?? 0;
  if (result.module === "anemia" && weeks >= 28 && donors < 2)
    parts.push(
      `প্রসবের সময় রক্ত লাগতে পারে। এখনই ${
        patient.bloodGroup ? `${patient.bloodGroup} গ্রুপের ` : "একই গ্রুপের "
      }দুইজন রক্তদাতা ঠিক করে রাখুন।`,
    );

  parts.push("ডাক্তারের পরামর্শ ছাড়া কোনো ওষুধ দেবেন না।");
  if (red) parts.push("জরুরি প্রয়োজনে ৯৯৯ নম্বরে ফোন করুন।");
  parts.push("মা ও শিশুকে সুস্থ রাখতে পরিবারের সহযোগিতাই সবচেয়ে জরুরি।");
  return parts.join(" ");
}
