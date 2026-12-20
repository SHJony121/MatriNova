/**
 * Combined care plan: reads the latest result of every scan for one mother
 * (and her child), with pregnancy week and HbE / lab flags, and turns them
 * into one plain-Bangla plan. Rules follow the same DGHS / WHO referral
 * guidance as the rest of the app. It never names a medicine or a dose:
 * the health worker or doctor decides treatment.
 */
import type { LabReport, Patient, Screening, Severity } from "../types";
import { hasHbeFlag } from "./escalation";

export interface PlanStep {
  text: string;
  /** Why this step is here, in words a mother understands. */
  why: string;
}

export interface CarePlan {
  urgency: Severity;
  meaning: string;
  steps: PlanStep[];
  home: string[];
  askDoctor: string[];
  danger: string[];
  /** The results this plan was built from, e.g. "চোখের ছবি · 9.8 g/dL". */
  basedOn: string[];
}

const RANK: Record<Severity, number> = { green: 0, yellow: 1, red: 2 };
const NAME: Record<Screening["module"], string> = {
  anemia: "চোখের ছবি (রক্তস্বল্পতা)",
  diabetes: "আঙুলের পালস (ডায়াবেটিস ঝুঁকি)",
  breathing: "শিশুর শ্বাস",
};
const OLD_DAYS = 30;

function latestByModule(list: Screening[]) {
  const out: Partial<Record<Screening["module"], Screening>> = {};
  for (const s of list) {
    const have = out[s.module];
    if (!have || s.createdAt > have.createdAt) out[s.module] = s;
  }
  return out;
}

function ageDays(s: Screening, now: Date) {
  return (now.getTime() - new Date(s.createdAt).getTime()) / 86400000;
}

/** The plan for this mother, with `current` (a result not saved yet) taking the place of the older one. */
export function buildCarePlan({
  patient,
  screenings,
  labReports,
  current,
  now = new Date(),
}: {
  patient: Patient;
  screenings: Screening[];
  labReports: LabReport[];
  current?: Screening;
  now?: Date;
}): CarePlan {
  const mine = screenings.filter((s) => s.patientId === patient.id && s.id !== current?.id);
  const latest = latestByModule(current ? [...mine, current] : mine);
  if (current) latest[current.module] = current;
  const recent = Object.values(latest).filter((s): s is Screening => !!s && (s === current || ageDays(s, now) <= OLD_DAYS * 3));

  const pregnant = patient.weeks > 0 && patient.maternalStatus !== "postpartum";
  const weeks = pregnant ? patient.weeks : 0;
  const hbe = hasHbeFlag(screenings, labReports, patient.id) || latest.anemia?.metrics.ida_thal_flag === true;
  const anemia = recent.find((s) => s.module === "anemia");
  const diabetes = recent.find((s) => s.module === "diabetes");
  const breathing = recent.find((s) => s.module === "breathing");
  const hb = typeof anemia?.metrics.hb === "number" ? anemia.metrics.hb : undefined;
  const risk = String(diabetes?.metrics.risk ?? "");
  const diabetesFlag = !!diabetes && diabetes.severity !== "green";

  const steps: PlanStep[] = [];
  const home: string[] = [];
  const askDoctor: string[] = [];
  const meaning: string[] = [];

  if (anemia) {
    if (anemia.severity === "red") {
      steps.push({ text: "আজই উপজেলা স্বাস্থ্য কমপ্লেক্স বা হাসপাতালে যান।", why: `ছবিতে রক্ত অনেক কম দেখাচ্ছে (প্রায় ${hb ?? "?"} g/dL)।` });
      meaning.push("ছবিতে রক্তস্বল্পতা গুরুতর মনে হচ্ছে।");
    } else if (anemia.severity === "yellow") {
      steps.push({ text: "৭ দিনের মধ্যে CBC রক্ত পরীক্ষা করান।", why: `ছবিতে রক্তস্বল্পতার সম্ভাবনা (প্রায় ${hb ?? "?"} g/dL)। ছবি শুধু আন্দাজ, রক্ত পরীক্ষায় নিশ্চিত হবে।` });
      meaning.push("রক্ত কিছুটা কম থাকতে পারে।");
    } else {
      meaning.push("ছবিতে রক্তস্বল্পতার লক্ষণ কম।");
    }
    if (anemia.severity !== "green") {
      home.push("কচু শাক, লাল শাক, ডাল, ডিম, কলিজা, ছোট মাছ খান। সাথে লেবু বা পেয়ারা খান।");
      home.push("ভাতের ঠিক আগে-পরে চা খাবেন না।");
      askDoctor.push("আমার রক্তস্বল্পতা কি আয়রনের অভাবে, নাকি অন্য কারণে?");
    }
  }
  if (hbe && (anemia?.severity !== "green" || diabetesFlag)) {
    steps.push({ text: "Hb-HPLC (HbE / থ্যালাসেমিয়া) পরীক্ষা করান।", why: "HbE থাকলে শুধু আয়রন বড়িতে রক্ত বাড়ে না।" });
    askDoctor.push("আমার HbE সংকেত আছে। আয়রন বাড়ানোর আগে কি Hb-HPLC পরীক্ষা দরকার?");
  }

  if (diabetes) {
    if (diabetesFlag) {
      const when = pregnant && weeks < 24 ? "২৪ থেকে ২৮ সপ্তাহের মধ্যে" : "পরের সাক্ষাতেই";
      steps.push({
        text: `${when} খালি পেটে ৭৫ গ্রাম OGTT পরীক্ষা করান।`,
        why: hbe || (anemia && anemia.severity !== "green")
          ? `পালসে ডায়াবেটিসের ${risk === "High" ? "উচ্চ" : "মাঝারি"} ঝুঁকি। রক্তস্বল্পতা বা HbE থাকলে HbA1c ভুল আসতে পারে, তাই OGTT।`
          : `পালসে ডায়াবেটিসের ${risk === "High" ? "উচ্চ" : "মাঝারি"} ঝুঁকি। এটি শুধু সংকেত, রক্ত পরীক্ষায় নিশ্চিত হবে।`,
      });
      home.push("মিষ্টি আর চিনি দেওয়া চা কম খান। ভাত একবারে বেশি না খেয়ে অল্প অল্প করে খান।");
      home.push("খাওয়ার পর দশ-পনেরো মিনিট হাঁটুন।");
      askDoctor.push("আমার OGTT পরীক্ষা কবে করব?");
      meaning.push("ডায়াবেটিসের ঝুঁকির সংকেত আছে।");
    } else {
      meaning.push("পালসে ডায়াবেটিসের ঝুঁকি কম দেখা গেছে।");
      if (pregnant && weeks >= 20 && weeks <= 28) {
        steps.push({ text: "২৪ থেকে ২৮ সপ্তাহে ৭৫ গ্রাম OGTT পরীক্ষা করান।", why: "ফোনের ঝুঁকি কম হলেও সব গর্ভবতী মায়ের এই পরীক্ষা দরকার।" });
      }
    }
  }
  // One trip for both tests saves a mother a day's travel.
  if (anemia && anemia.severity !== "green" && diabetesFlag) {
    steps.push({ text: "CBC আর OGTT একই দিনে সকালে খালি পেটে করান।", why: "একবার যাওয়াতেই দুটো পরীক্ষা হয়, যাতায়াতের খরচ বাঁচে।" });
  }

  if (breathing) {
    if (breathing.severity === "red") {
      steps.push({ text: "শিশুকে এখনই স্বাস্থ্যকেন্দ্রে নিয়ে যান।", why: `শ্বাস দ্রুত বা বুক দেবে যাচ্ছে (${breathing.value})।` });
      meaning.push("শিশুর শ্বাসে বিপদের লক্ষণ দেখা গেছে।");
    } else if (breathing.severity === "yellow") {
      steps.push({ text: "আজই শিশুকে স্বাস্থ্যকর্মী বা স্বাস্থ্যকেন্দ্রে দেখান।", why: `শ্বাস বয়সের তুলনায় দ্রুত (${breathing.value})।` });
      meaning.push("শিশুর শ্বাস কিছুটা দ্রুত।");
    } else {
      meaning.push("শিশুর শ্বাস স্বাভাবিক সীমায়।");
    }
    home.push("শিশুকে গরম রাখুন আর বারবার বুকের দুধ দিন।");
    askDoctor.push("শিশুর শ্বাস আবার কখন পরীক্ষা করাব?");
  }

  if (pregnant && weeks >= 28 && ((hb !== undefined && anemia?.severity !== "green") || hbe)) {
    steps.push({ text: "হাসপাতালে প্রসবের পরিকল্পনা করুন, আর একই গ্রুপের দুইজন রক্তদাতা ঠিক রাখুন।", why: "রক্তস্বল্পতা থাকলে প্রসবের সময় রক্ত লাগার সম্ভাবনা বেশি।" });
  }
  if (pregnant) {
    steps.push({ text: "নিয়মিত গর্ভকালীন চেকআপে যান, রক্তচাপ মাপান।", why: "উচ্চ রক্তচাপ ফোনের স্ক্যানে ধরা পড়ে না।" });
  }

  const danger = pregnant
    ? ["রক্তস্রাব", "প্রচণ্ড মাথাব্যথা বা চোখে ঝাপসা দেখা", "খিঁচুনি", "ভীষণ জ্বর", "বাচ্চার নড়াচড়া কমে যাওয়া"]
    : ["প্রসবের পর বেশি রক্তস্রাব", "জ্বর", "খিঁচুনি", "শিশু দুধ খেতে না পারা", "শিশুর শ্বাসকষ্ট বা বুক দেবে যাওয়া"];

  const urgency = recent.reduce<Severity>((u, s) => (RANK[s.severity] > RANK[u] ? s.severity : u), "green");
  return {
    urgency,
    meaning: meaning.join(" ") || "এখনো কোনো পরীক্ষার ফল নেই।",
    steps,
    home: [...new Set(home)],
    askDoctor: [...new Set(askDoctor)],
    danger,
    basedOn: recent.map((s) => `${NAME[s.module]} · ${s.value}${s !== current && ageDays(s, now) > OLD_DAYS ? " (পুরনো)" : ""}`),
  };
}

/** The whole plan as one text for the speaker button. */
export function carePlanSpeech(plan: CarePlan): string {
  const parts = [plan.meaning];
  if (plan.steps.length) parts.push("যা করবেন: " + plan.steps.map((s) => s.text).join(" "));
  if (plan.home.length) parts.push("ঘরে যত্ন: " + plan.home.join(" "));
  parts.push("এগুলোর যেকোনো একটি হলে দেরি না করে হাসপাতালে যান বা নয়-নয়-নয় নম্বরে ফোন করুন: " + plan.danger.join(", ") + "।");
  parts.push("এটি প্রেসক্রিপশন নয়। ওষুধ শুধু ডাক্তার দেবেন।");
  return parts.join(" ");
}
