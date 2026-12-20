import {
  addDays,
  addMonths,
  addWeeks,
  differenceInCalendarDays,
  differenceInMonths,
  differenceInWeeks,
  format,
  isValid,
  parseISO,
  startOfDay,
} from "date-fns";
import type {
  ChildProfile,
  LabReport,
  Patient,
  PregnancyRecord,
  Screening,
} from "../types";

/* ------------------------------------------------------------------ dates */

export function parseDay(value?: string): Date | null {
  if (!value || !/^\d{4}-\d{2}-\d{2}/.test(value)) return null;
  const d = parseISO(value.slice(0, 10));
  return isValid(d) ? d : null;
}

export const isoDay = (d: Date) => format(d, "yyyy-MM-dd");

/* -------------------------------------------------------------- pregnancy */

export interface GestationInfo {
  weeks: number;
  days: number;
  trimester: 1 | 2 | 3;
  progressPct: number;
  edd: string;
  daysToEdd: number;
}

/** Naegele's rule (LMP + 280 days). The clinician may override the EDD. */
export function gestationFromLmp(
  lmp: string,
  now: Date = new Date(),
  eddOverride?: string,
): GestationInfo | null {
  const start = parseDay(lmp);
  if (!start) return null;
  const today = startOfDay(now);
  const totalDays = Math.max(0, differenceInCalendarDays(today, start));
  const weeks = Math.min(42, Math.floor(totalDays / 7));
  const days = weeks >= 42 ? 0 : totalDays % 7;
  const eddDate = parseDay(eddOverride) ?? addDays(start, 280);
  return {
    weeks,
    days,
    trimester: weeks <= 13 ? 1 : weeks <= 27 ? 2 : 3,
    progressPct: Math.min(100, Math.round((totalDays / 280) * 100)),
    edd: isoDay(eddDate),
    daysToEdd: differenceInCalendarDays(eddDate, today),
  };
}

export interface AncMilestone {
  id: string;
  fromWeek: number;
  toWeek: number;
  bn: string;
  en: string;
  mandatory?: boolean;
}

/** Bangladesh ANC contacts (DGHS 4+ visits, WHO 8-contact aligned). Editable config. */
export const BD_ANC_MILESTONES: AncMilestone[] = [
  { id: "anc1", fromWeek: 0, toWeek: 12, bn: "১ম ANC: রক্তের গ্রুপ, Hb, প্রস্রাব পরীক্ষা", en: "ANC-1: blood group, Hb, urine" },
  { id: "anc2", fromWeek: 13, toWeek: 20, bn: "২য় ANC: রক্তচাপ, ওজন, TT টিকা", en: "ANC-2: BP, weight, TT" },
  { id: "ogtt", fromWeek: 24, toWeek: 28, bn: "২৪–২৮ সপ্তাহ: 75g OGTT (বাধ্যতামূলক GDM পরীক্ষা)", en: "Weeks 24–28: mandatory 75g OGTT", mandatory: true },
  { id: "anc3", fromWeek: 29, toWeek: 32, bn: "৩য় ANC: Hb পুনরায় পরীক্ষা, প্রসব পরিকল্পনা", en: "ANC-3: repeat Hb, birth plan" },
  { id: "anc4", fromWeek: 36, toWeek: 38, bn: "৪র্থ ANC: শিশুর অবস্থান, হাসপাতাল প্রস্তুতি", en: "ANC-4: fetal position, facility plan" },
];

export type MilestoneState = "done" | "due" | "upcoming";

export function ancMilestoneStates(
  weeks: number,
  milestones: AncMilestone[] = BD_ANC_MILESTONES,
): { milestone: AncMilestone; state: MilestoneState }[] {
  return milestones.map((m) => ({
    milestone: m,
    state: weeks > m.toWeek ? "done" : weeks >= m.fromWeek ? "due" : "upcoming",
  }));
}

/* ------------------------------------------------------------------ child */

export function childAge(dob: string | undefined, now: Date = new Date()) {
  const birth = parseDay(dob);
  if (!birth) return null;
  const today = startOfDay(now);
  if (birth > today) return { weeks: 0, months: 0, days: 0 };
  return {
    weeks: differenceInWeeks(today, birth),
    months: differenceInMonths(today, birth),
    days: differenceInCalendarDays(today, birth),
  };
}

export interface EpiDose {
  id: string;
  /** Offset from DOB. */
  offset: { weeks?: number; months?: number };
  bn: string;
  en: string;
  vaccines: string;
}

/** Bangladesh EPI schedule (configurable). */
export const BD_EPI_SCHEDULE: EpiDose[] = [
  { id: "birth", offset: { weeks: 0 }, bn: "জন্মের সময়", en: "At birth", vaccines: "BCG + OPV-0" },
  { id: "w6", offset: { weeks: 6 }, bn: "৬ সপ্তাহ", en: "6 weeks", vaccines: "Penta-1 + PCV-1 + OPV-1 + fIPV-1" },
  { id: "w10", offset: { weeks: 10 }, bn: "১০ সপ্তাহ", en: "10 weeks", vaccines: "Penta-2 + PCV-2 + OPV-2" },
  { id: "w14", offset: { weeks: 14 }, bn: "১৪ সপ্তাহ", en: "14 weeks", vaccines: "Penta-3 + PCV-3 + OPV-3 + fIPV-2" },
  { id: "m9", offset: { months: 9 }, bn: "৯ মাস", en: "9 months", vaccines: "MR-1" },
  { id: "m15", offset: { months: 15 }, bn: "১৫ মাস", en: "15 months", vaccines: "MR-2" },
];

export type DoseState = "given" | "overdue" | "due" | "upcoming";

export interface DoseStatus {
  dose: EpiDose;
  dueDate: string;
  state: DoseState;
  givenAt?: string;
}

/** A dose is "due" from its due date for 14 days, then "overdue". */
export function epiStatus(
  child: Pick<ChildProfile, "dob" | "vaccinations">,
  now: Date = new Date(),
  schedule: EpiDose[] = BD_EPI_SCHEDULE,
): DoseStatus[] {
  const birth = parseDay(child.dob);
  if (!birth) return [];
  const today = startOfDay(now);
  return schedule.map((dose) => {
    let due = birth;
    if (dose.offset.weeks) due = addWeeks(due, dose.offset.weeks);
    if (dose.offset.months) due = addMonths(due, dose.offset.months);
    const givenAt = child.vaccinations?.[dose.id];
    const lateBy = differenceInCalendarDays(today, due);
    const state: DoseState = givenAt
      ? "given"
      : lateBy > 14
        ? "overdue"
        : lateBy >= 0
          ? "due"
          : "upcoming";
    return { dose, dueDate: isoDay(due), state, givenAt };
  });
}

export function nextEpiDose(statuses: DoseStatus[]) {
  return statuses.find((s) => s.state !== "given");
}

/* --------------------------------------------------------------- whatsapp */

/** Bangladesh mobile → wa.me international digits (01XXXXXXXXX → 8801XXXXXXXXX). */
export function toWhatsAppNumber(phone?: string): string {
  const digits = (phone || "").replace(/\D/g, "");
  if (/^01\d{9}$/.test(digits)) return `88${digits}`;
  if (/^8801\d{9}$/.test(digits)) return digits;
  return "";
}

export function whatsAppLink(phone: string | undefined, message: string) {
  const num = toWhatsAppNumber(phone);
  return `https://wa.me/${num}?text=${encodeURIComponent(message)}`;
}

/* ------------------------------------------------------- clinical signals */

/**
 * Results that may change advice. A reassuring home check is shown but never hides an earlier
 * warning: only a health worker's test or a lab result can do that.
 */
export const decisive = (screenings: Screening[]) =>
  screenings.filter((s) => !(s.doneBy === "mother" && s.severity === "green"));

export function latestScreening(
  screenings: Screening[],
  patientId: string,
  module: Screening["module"],
) {
  return screenings
    .filter((s) => s.patientId === patientId && s.module === module)
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt))[0];
}

/**
 * HbA1c is unreliable with anemia or HbE/β-thal trait (common in Bangladesh),
 * so a flagged latest anemia screening or an abnormal HPLC routes to 75g OGTT.
 */
export function hbeOgttSignal(
  screenings: Screening[],
  labs: LabReport[],
  patientId: string,
) {
  const anemia = latestScreening(decisive(screenings), patientId, "anemia");
  const hplc = labs.find(
    (l) =>
      l.patientId === patientId &&
      l.hplcResult !== undefined &&
      l.hplcResult !== "normal",
  );
  const flagged =
    !!hplc ||
    (!!anemia &&
      (anemia.severity !== "green" || anemia.metrics.ida_thal_flag === true));
  return { flagged, demoOnly: flagged && !hplc && !!anemia?.demo, anemia, hplc };
}

/** Latest Hb in g/dL, preferring the most recent of AI estimate or lab value. */
export function latestHb(
  screenings: Screening[],
  labs: LabReport[],
  patientId: string,
): { value: number; source: "ai" | "lab"; at: string } | undefined {
  const points: { value: number; source: "ai" | "lab"; at: string }[] = [];
  for (const s of decisive(screenings))
    if (s.patientId === patientId && s.module === "anemia" && typeof s.metrics.hb === "number")
      points.push({ value: s.metrics.hb, source: "ai", at: s.createdAt });
  for (const l of labs)
    if (l.patientId === patientId && typeof l.hb === "number")
      points.push({ value: l.hb, source: "lab", at: l.testedAt });
  return points.sort((a, b) => b.at.localeCompare(a.at))[0];
}

/** Delivery safety card: 3rd trimester (28–40 w) with Hb < 11 g/dL. */
export function needsDeliverySafetyCard(weeks: number, hb?: number) {
  return weeks >= 28 && weeks <= 40 && typeof hb === "number" && hb < 11;
}

/* ------------------------------------------------------------- pregnancy */

export function activePregnancy(
  pregnancies: PregnancyRecord[],
  motherId: string,
) {
  return pregnancies.find((p) => p.motherId === motherId && p.status === "active");
}

/**
 * Pregnant → Postpartum. The pregnancy record is closed (never deleted) and the
 * newborn child profile links back to it. Pure for testability.
 */
export function applyDelivery(
  patient: Patient,
  pregnancies: PregnancyRecord[],
  newborn: { id: string; name: string; dob: string; sex?: ChildProfile["sex"]; birthWeightKg?: number } | undefined,
  now: Date = new Date(),
): { patient: Patient; pregnancy: PregnancyRecord } {
  const nowIso = now.toISOString();
  const deliveredAt = newborn?.dob || isoDay(now);
  const existing = activePregnancy(pregnancies, patient.id);
  const pregnancy: PregnancyRecord = {
    ...(existing ?? {
      id: `preg-${patient.id}-${deliveredAt}`,
      motherId: patient.id,
      lmp: patient.lmp,
      edd: patient.edd,
      childIds: [],
      createdAt: nowIso,
    }),
    status: "delivered",
    deliveredAt,
    childIds: [...(existing?.childIds ?? [])],
    updatedAt: nowIso,
  } as PregnancyRecord;

  const children = [...(patient.children ?? [])];
  let next: Patient = {
    ...patient,
    maternalStatus: "postpartum",
    weeks: 0,
    updatedAt: nowIso,
    deliveryHistory: [
      ...(patient.deliveryHistory ?? []),
      {
        id: pregnancy.id,
        deliveredAt,
        previousLmp: patient.lmp,
        previousEdd: patient.edd,
        babyName: newborn?.name.trim() || undefined,
      },
    ],
  };
  if (newborn && newborn.name.trim()) {
    const child: ChildProfile = {
      id: newborn.id,
      name: newborn.name.trim(),
      dob: newborn.dob || deliveredAt,
      months: 0,
      createdAt: nowIso,
      motherId: patient.id,
      sex: newborn.sex,
      birthWeightKg: newborn.birthWeightKg,
      linkedPregnancyId: pregnancy.id,
      vaccinations: {},
    };
    children.push(child);
    pregnancy.childIds.push(child.id);
    next = { ...next, children, baby: child.name, babyMonths: 0, activeChildId: child.id };
  }
  return { patient: next, pregnancy };
}

/* --------------------------------------------------------------- vouchers */

export function recommendedTest(
  screening: Pick<Screening, "module" | "severity">,
  hbeFlag: boolean,
): { test: string; slug: string } {
  if (screening.module === "diabetes")
    return { test: hbeFlag ? "75g OGTT (HbA1c unreliable: anemia/HbE)" : "75g OGTT", slug: "OGTT" };
  if (screening.module === "anemia") return { test: "CBC + Hb-HPLC", slug: "CBC" };
  return { test: "Paediatric clinical assessment (IMCI)", slug: "PED" };
}

export function newVoucherCode(slug: string, rand: () => number = Math.random) {
  return `MN-${slug}-${String(100000 + Math.floor(rand() * 900000))}`;
}

/* -------------------------------------------------------- lab comparison */

/** Only these AI ↔ lab pairs are numerically comparable (same quantity, same unit). */
const COMPARABLE: Record<string, { lab: string; unit: string }> = {
  hb: { lab: "hb", unit: "g/dL" },
  rr: { lab: "respiratoryRate", unit: "BPM" },
};

/**
 * |AI − Lab| only for genuinely comparable metrics with matching units.
 * Returns null otherwise (e.g. a GDM risk % is never subtracted from mg/dL).
 */
export function safeLabDiff(
  ai: { metric: string; unit: string; value: number },
  lab: { metric: string; unit: string; value: number },
): number | null {
  const rule = COMPARABLE[ai.metric];
  if (!rule || rule.lab !== lab.metric) return null;
  if (ai.unit !== rule.unit || lab.unit !== rule.unit) return null;
  if (!Number.isFinite(ai.value) || !Number.isFinite(lab.value)) return null;
  return Math.round(Math.abs(ai.value - lab.value) * 100) / 100;
}
