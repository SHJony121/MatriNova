import type { FollowUp, LabReport, Patient, Screening } from "../types";
import { decisive, isoDay } from "./careSchedule";
import { resolveActivePatient } from "./careCalculations";

const RANK = { red: 2, yellow: 1, green: 0 } as const;

export type PriorityBadge = "urgent" | "hbe_ogtt" | "no_donors" | "overdue" | "near_term";

export const BADGE_BN: Record<PriorityBadge, string> = {
  urgent: "জরুরি ভিজিট",
  hbe_ogtt: "HbE + OGTT বাকি",
  no_donors: "রক্তদাতা নেই",
  overdue: "ফলো-আপ বাকি",
  near_term: "প্রসবের সময় কাছে",
};

export interface Priority {
  patient: Patient;
  alerts: Screening[];
  overdue: FollowUp[];
  /** Home-visit priority, 0–100, combining all three engines and care gaps. */
  score: number;
  badges: PriorityBadge[];
}

/**
 * Cross-engine home-visit score. Transparent, additive points (not a model):
 * worst latest result (red 60, so any red is urgent; yellow 25), +10 for each further engine that is
 * not green (max +20), HbE flag in pregnancy without an OGTT result +15,
 * week 28+ with fewer than two saved blood donors +15, overdue follow-ups +10
 * each (max +20), week 36+ +5. Capped at 100.
 */
export function visitScore(
  patient: Patient,
  alerts: Screening[],
  overdue: FollowUp[],
  labs: LabReport[],
): { score: number; badges: PriorityBadge[] } {
  const badges: PriorityBadge[] = [];
  let score = 0;
  const worst = Math.max(0, ...alerts.map((s) => RANK[s.severity]));
  score += worst === 2 ? 60 : worst === 1 ? 25 : 0;
  const modules = new Set(alerts.map((s) => s.module));
  score += Math.min(20, Math.max(0, modules.size - 1) * 10);

  const pregnant = patient.weeks > 0 && patient.maternalStatus !== "postpartum";
  const own = labs.filter((l) => l.patientId === patient.id);
  const anemia = alerts.find((s) => s.module === "anemia");
  const hbe =
    anemia?.metrics?.ida_thal_flag === true ||
    own.some((l) => l.hplcResult !== undefined && l.hplcResult !== "normal");
  if (pregnant && hbe && !own.some((l) => typeof l.ogtt2h === "number")) {
    score += 15;
    badges.push("hbe_ogtt");
  }
  if (pregnant && patient.weeks >= 28 && (patient.emergencyContacts?.donors?.length ?? 0) < 2) {
    score += 15;
    badges.push("no_donors");
  }
  if (overdue.length) {
    score += Math.min(20, overdue.length * 10);
    badges.push("overdue");
  }
  if (pregnant && patient.weeks >= 36) {
    score += 5;
    badges.push("near_term");
  }
  score = Math.min(100, score);
  if (score >= 60) badges.unshift("urgent");
  return { score, badges };
}

/** Families that need a visit, highest score first. */
export function needsAttention(
  patients: Patient[],
  screenings: Screening[],
  followUps: FollowUp[],
  today = isoDay(new Date()),
  labs: LabReport[] = [],
): Priority[] {
  // A mother's own green home check never hides an earlier result from the health worker.
  const newestFirst = decisive(screenings).sort((a, b) => b.createdAt.localeCompare(a.createdAt));
  return patients
    .map((raw) => {
      const patient = raw.lmp || raw.edd ? resolveActivePatient(raw) : raw;
      const latest = new Map<string, Screening>();
      for (const s of newestFirst)
        if (s.patientId === patient.id) {
          const key = `${s.module}:${s.childId ?? ""}`;
          if (!latest.has(key)) latest.set(key, s);
        }
      const alerts = [...latest.values()]
        .filter((s) => s.severity !== "green")
        .sort((a, b) => RANK[b.severity] - RANK[a.severity]);
      const overdue = followUps.filter(
        (f) =>
          f.patientId === patient.id &&
          (f.status === "missed" || (f.status !== "completed" && f.scheduledAt.slice(0, 10) < today)),
      );
      return { patient, alerts, overdue, ...visitScore(patient, alerts, overdue, labs) };
    })
    .filter((p) => p.score > 0)
    .sort((a, b) => b.score - a.score);
}
