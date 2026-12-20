import type { FollowUp, Patient, Screening } from "../types";
import { decisive, isoDay } from "./careSchedule";

const RANK = { red: 2, yellow: 1, green: 0 } as const;

export interface Priority {
  patient: Patient;
  alerts: Screening[];
  overdue: FollowUp[];
}

/** Families whose latest result in any test is yellow or red, or whose follow-up date has passed. */
export function needsAttention(
  patients: Patient[],
  screenings: Screening[],
  followUps: FollowUp[],
  today = isoDay(new Date()),
): Priority[] {
  const newestFirst = decisive(screenings).sort((a, b) => b.createdAt.localeCompare(a.createdAt));
  const score = (p: Priority) => Math.max(0, ...p.alerts.map((s) => RANK[s.severity])) * 10 + p.overdue.length;
  return patients
    .map((patient) => {
      const latest = new Map<string, Screening>();
      for (const s of newestFirst)
        if (s.patientId === patient.id) {
          const key = `${s.module}:${s.childId ?? ""}`;
          if (!latest.has(key)) latest.set(key, s);
        }
      return {
        patient,
        alerts: [...latest.values()]
          .filter((s) => s.severity !== "green")
          .sort((a, b) => RANK[b.severity] - RANK[a.severity]),
        overdue: followUps.filter(
          (f) =>
            f.patientId === patient.id &&
            (f.status === "missed" || (f.status !== "completed" && f.scheduledAt.slice(0, 10) < today)),
        ),
      };
    })
    .filter((p) => p.alerts.length || p.overdue.length)
    .sort((a, b) => score(b) - score(a));
}
