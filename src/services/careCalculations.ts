import type {
  ChildProfile,
  LabReport,
  MaternalStatus,
  Patient,
  Screening,
} from "../types";

const DAY_MS = 24 * 60 * 60 * 1000;

function parseIsoDate(dateStr?: string): Date | null {
  if (!dateStr || !/^\d{4}-\d{2}-\d{2}$/.test(dateStr)) return null;
  const [y, m, d] = dateStr.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  if (
    dt.getUTCFullYear() !== y ||
    dt.getUTCMonth() !== m - 1 ||
    dt.getUTCDate() !== d
  )
    return null;
  return dt;
}

export function formatIsoDate(dt: Date): string {
  const y = dt.getUTCFullYear();
  const m = String(dt.getUTCMonth() + 1).padStart(2, "0");
  const d = String(dt.getUTCDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function toUtcDay(dt: Date): Date {
  return new Date(
    Date.UTC(dt.getFullYear(), dt.getMonth(), dt.getDate()),
  );
}

export function getMaternalStatus(patient: Patient): MaternalStatus {
  if (patient.maternalStatus) return patient.maternalStatus;
  return patient.weeks > 0 ? "pregnant" : "non_pregnant";
}

export function computeEddFromLmp(lmp: string): string {
  const start = parseIsoDate(lmp);
  if (!start) return "";
  return formatIsoDate(new Date(start.getTime() + 280 * DAY_MS));
}

export function weeklyCareTip(weeks: number): { bn: string; en: string } {
  if (weeks <= 12) {
    return {
      bn: "প্রথম ত্রৈমাসিক: নিয়মিত ফলিক অ্যাসিড খান, ভারী কাজ এড়িয়ে চলুন এবং প্রথম ANC ও অ্যানিমিয়া পরীক্ষা করান।",
      en: "1st Trimester: Take daily folic acid, rest well, and complete initial ANC & anemia screening.",
    };
  }
  if (weeks < 24) {
    return {
      bn: "দ্বিতীয় ত্রৈমাসিক: পুষ্টিকর খাবার ও আয়রন-ক্যালসিয়াম বজায় রাখুন (HbE ঝুঁকি না থাকলে) এবং টিটি টিকা নিশ্চিত করুন।",
      en: "2nd Trimester: Maintain balanced nutrition, calcium/iron (unless HbE flagged), and TT immunization.",
    };
  }
  if (weeks <= 28) {
    return {
      bn: "২৪–২৮ সপ্তাহ: গর্ভকালীন ডায়াবেটিস (GDM) নিশ্চিত করতে 75g OGTT পরীক্ষা করানো অত্যন্ত জরুরি।",
      en: "Weeks 24–28: Complete mandatory 75g OGTT screening for Gestational Diabetes (GDM).",
    };
  }
  return {
    bn: "তৃতীয় ত্রৈমাসিক: প্রসবের পরিকল্পনা, রক্তের গ্রুপ ও রক্তদাতা প্রস্তুত রাখুন এবং শিশুর নড়াচড়া খেয়াল করুন।",
    en: "3rd Trimester: Prepare safe delivery plan, blood group & donors, and monitor fetal movement daily.",
  };
}

export interface PregnancyMetrics {
  status: MaternalStatus;
  isPregnant: boolean;
  weeks: number;
  daysIntoWeek: number;
  trimester: 1 | 2 | 3 | 0;
  progressPct: number;
  lmp: string;
  edd: string;
  daysUntilEdd: number | null;
  tip: { bn: string; en: string };
}

export function computePregnancyMetrics(
  patient: Patient,
  now: Date = new Date(),
): PregnancyMetrics {
  const status = getMaternalStatus(patient);
  if (status !== "pregnant") {
    return {
      status,
      isPregnant: false,
      weeks: 0,
      daysIntoWeek: 0,
      trimester: 0,
      progressPct: 0,
      lmp: patient.lmp || "",
      edd: patient.edd || "",
      daysUntilEdd: null,
      tip:
        status === "postpartum"
          ? {
              bn: "প্রসবোত্তর যত্ন: মা ও নবজাতকের পুষ্টি, রক্তস্বল্পতা ও শ্বাস-প্রশ্বাসের নিয়মিত খেয়াল রাখুন।",
              en: "Postpartum care: Monitor maternal recovery, nutrition, and newborn breathing.",
            }
          : {
              bn: "নিয়মিত স্বাস্থ্য পরীক্ষা, অ্যানিমিয়া ও ডায়াবেটিস ঝুঁকি পর্যবেক্ষণ চালু রাখুন।",
              en: "Continue routine maternal and child wellness monitoring.",
            },
    };
  }

  const today = toUtcDay(now);
  const lmpDate = parseIsoDate(patient.lmp);
  let weeks = Math.max(0, Math.min(42, Math.round(patient.weeks || 0)));
  let daysIntoWeek = 0;
  let edd = patient.edd && parseIsoDate(patient.edd) ? patient.edd : "";

  if (lmpDate) {
    const diffDays = Math.max(
      0,
      Math.floor((today.getTime() - lmpDate.getTime()) / DAY_MS),
    );
    weeks = Math.max(0, Math.min(42, Math.floor(diffDays / 7)));
    daysIntoWeek = weeks >= 42 ? 0 : diffDays % 7;
    if (!edd) edd = computeEddFromLmp(patient.lmp!);
  } else if (edd) {
    const eddDate = parseIsoDate(edd)!;
    const approxLmp = new Date(eddDate.getTime() - 280 * DAY_MS);
    const diffDays = Math.max(
      0,
      Math.floor((today.getTime() - approxLmp.getTime()) / DAY_MS),
    );
    weeks = Math.max(0, Math.min(42, Math.floor(diffDays / 7)));
    daysIntoWeek = weeks >= 42 ? 0 : diffDays % 7;
  }

  let daysUntilEdd: number | null = null;
  const eddDate = parseIsoDate(edd);
  if (eddDate) {
    daysUntilEdd = Math.round(
      (eddDate.getTime() - today.getTime()) / DAY_MS,
    );
  } else if (weeks > 0) {
    daysUntilEdd = Math.max(0, (40 - weeks) * 7);
  }

  const trimester: 1 | 2 | 3 = weeks <= 12 ? 1 : weeks <= 27 ? 2 : 3;
  const progressPct = Math.max(
    0,
    Math.min(100, Math.round(((weeks * 7 + daysIntoWeek) / 280) * 100)),
  );

  return {
    status,
    isPregnant: true,
    weeks,
    daysIntoWeek,
    trimester,
    progressPct,
    lmp: patient.lmp || "",
    edd,
    daysUntilEdd,
    tip: weeklyCareTip(weeks),
  };
}

export function computeChildAgeMonths(
  child: Pick<ChildProfile, "dob" | "months">,
  now: Date = new Date(),
): number {
  const dob = parseIsoDate(child.dob);
  if (!dob) return Math.max(0, Math.min(59, Math.round(child.months || 0)));
  const today = toUtcDay(now);
  if (dob.getTime() > today.getTime()) return 0;
  let months =
    (today.getUTCFullYear() - dob.getUTCFullYear()) * 12 +
    (today.getUTCMonth() - dob.getUTCMonth());
  if (today.getUTCDate() < dob.getUTCDate()) months -= 1;
  return Math.max(0, Math.min(59, months));
}

export function getPatientChildren(patient: Patient): ChildProfile[] {
  if (patient.children && patient.children.length > 0) {
    return patient.children;
  }
  if (!patient.baby) return [];
  return [
    {
      id: `${patient.id}-primary-child`,
      name: patient.baby,
      months: patient.babyMonths,
      createdAt: patient.createdAt,
    },
  ];
}

export function getActiveChild(patient: Patient): ChildProfile | undefined {
  const children = getPatientChildren(patient);
  if (!children.length) return undefined;
  return (
    children.find((c) => c.id === patient.activeChildId) || children[0]
  );
}

export function resolveActivePatient(
  patient: Patient,
  now: Date = new Date(),
): Patient {
  const preg = computePregnancyMetrics(patient, now);
  const child = getActiveChild(patient);
  const childMonths = child
    ? computeChildAgeMonths(child, now)
    : patient.babyMonths;
  return {
    ...patient,
    maternalStatus: preg.status,
    weeks: preg.isPregnant ? preg.weeks : 0,
    edd: preg.edd || patient.edd,
    baby: child?.name || patient.baby,
    babyMonths: childMonths,
  };
}

export interface AiLabComparison {
  comparable: boolean;
  unit?: string;
  aiLabel: string;
  aiValue?: number;
  labLabel: string;
  labValue?: number;
  absDiff?: number;
  signedDiff?: number;
  noteBn: string;
  noteEn: string;
}

export function findNearestScreeningForLab(
  lab: LabReport,
  screenings: Screening[],
): Screening | undefined {
  if (lab.linkedScreeningId) {
    const exact = screenings.find((s) => s.id === lab.linkedScreeningId);
    if (exact) return exact;
  }
  if (lab.category === "general") return undefined;
  const candidates = screenings.filter(
    (s) =>
      s.patientId === lab.patientId &&
      s.module === lab.category &&
      // Never compare one child's lab result with a brother's or sister's scan.
      !(s.childId && lab.childId && s.childId !== lab.childId),
  );
  if (!candidates.length) return undefined;
  const targetMs = Date.parse(lab.testedAt || lab.createdAt);
  if (!Number.isFinite(targetMs)) return candidates[0];
  return [...candidates].sort(
    (a, b) =>
      Math.abs(Date.parse(a.createdAt) - targetMs) -
      Math.abs(Date.parse(b.createdAt) - targetMs),
  )[0];
}

export function compareAiVsLab(
  screening: Screening | undefined,
  lab: LabReport,
): AiLabComparison {
  if (
    lab.category === "anemia" &&
    typeof lab.hb === "number" &&
    screening &&
    typeof screening.metrics.hb === "number"
  ) {
    const aiVal = Number(screening.metrics.hb);
    const labVal = Number(lab.hb);
    const signedDiff = Number((aiVal - labVal).toFixed(2));
    const absDiff = Number(Math.abs(signedDiff).toFixed(2));
    return {
      comparable: true,
      unit: "g/dL",
      aiLabel: `${aiVal.toFixed(1)} g/dL`,
      aiValue: aiVal,
      labLabel: `${labVal.toFixed(1)} g/dL`,
      labValue: labVal,
      absDiff,
      signedDiff,
      noteBn:
        absDiff <= 1.0
          ? `AI অনুমান এবং ল্যাব ফলের পার্থক্য ${absDiff.toFixed(1)} g/dL (গ্রহণযোগ্য সীমা)`
          : `AI অনুমান ও ল্যাব ফলের পার্থক্য ${absDiff.toFixed(1)} g/dL — ল্যাব ফলই চূড়ান্ত ধরুন`,
      noteEn: `Absolute difference ${absDiff.toFixed(1)} g/dL (lab value is clinical reference).`,
    };
  }

  if (
    lab.category === "breathing" &&
    typeof lab.respiratoryRate === "number" &&
    screening &&
    typeof screening.metrics.rr === "number"
  ) {
    const aiVal = Number(screening.metrics.rr);
    const labVal = Number(lab.respiratoryRate);
    const signedDiff = Number((aiVal - labVal).toFixed(1));
    const absDiff = Number(Math.abs(signedDiff).toFixed(1));
    return {
      comparable: true,
      unit: "BPM",
      aiLabel: `${aiVal} BPM`,
      aiValue: aiVal,
      labLabel: `${labVal} BPM`,
      labValue: labVal,
      absDiff,
      signedDiff,
      noteBn: `AI এবং ক্লিনিক্যাল শ্বাস গণনার পার্থক্য ${absDiff.toFixed(1)} BPM`,
      noteEn: `Absolute difference ${absDiff.toFixed(1)} BPM.`,
    };
  }

  if (lab.category === "diabetes") {
    const labParts: string[] = [];
    if (typeof lab.hba1c === "number") labParts.push(`HbA1c ${lab.hba1c}%`);
    if (typeof lab.fastingGlucose === "number")
      labParts.push(`Fasting ${lab.fastingGlucose}`);
    if (typeof lab.ogtt2h === "number")
      labParts.push(`OGTT 2h ${lab.ogtt2h}`);
    return {
      comparable: false,
      aiLabel: screening ? screening.value : "—",
      labLabel: labParts.join(" · ") || lab.testName,
      noteBn:
        "ডায়াবেটিস ঝুঁকির স্কোর ও রক্তের গ্লুকোজ/HbA1c সরাসরি বিয়োগ করা হয় না; ল্যাব ফলই চূড়ান্ত।",
      noteEn:
        "Qualitative side-by-side comparison only: risk tiers are never subtracted from glucose/HbA1c.",
    };
  }

  return {
    comparable: false,
    aiLabel: screening ? screening.value : "সংযুক্ত AI ফল নেই",
    labLabel:
      typeof lab.hb === "number"
        ? `${lab.hb} g/dL`
        : typeof lab.respiratoryRate === "number"
          ? `${lab.respiratoryRate} BPM`
          : lab.testName,
    noteBn: "তুলনাযোগ্য একই এককের পূর্ববর্তী AI স্ক্রিনিং পাওয়া যায়নি।",
    noteEn: "No matching prior AI screening with the same numeric unit.",
  };
}
