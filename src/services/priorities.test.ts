import { describe, expect, it } from "vitest";
import { needsAttention } from "./priorities";
import type { FollowUp, Patient, Screening, Severity } from "../types";

const patient = (id: string) => ({ id, mother: id }) as Patient;
const scan = (patientId: string, severity: Severity, day: string, module = "anemia") =>
  ({ id: patientId + day + module, patientId, severity, module, createdAt: day }) as Screening;
const visit = (patientId: string, day: string, status = "upcoming") =>
  ({ id: patientId + day, patientId, status, scheduledAt: `${day}T10:00` }) as FollowUp;

describe("who needs a visit first", () => {
  it("uses only the latest result of each test and puts red first", () => {
    const list = needsAttention(
      ["calm", "yellow", "red", "late", "recovered"].map(patient),
      [
        scan("calm", "green", "2026-12-01"),
        scan("yellow", "yellow", "2026-12-01"),
        scan("red", "red", "2026-12-01"),
        scan("recovered", "red", "2026-11-01"),
        scan("recovered", "green", "2026-12-01"),
      ],
      [visit("late", "2026-12-10"), visit("calm", "2026-12-30"), visit("calm", "2026-12-01", "completed")],
      "2026-12-20",
    );
    expect(list.map((p) => p.patient.id)).toEqual(["red", "yellow", "late"]);
  });

  it("puts a risky home check on the list, and lets only a worker's result take a family off it", () => {
    const home = (s: Screening): Screening => ({ ...s, id: `${s.id}-home`, doneBy: "mother" });
    const names = (screenings: Screening[]) =>
      needsAttention([patient("a")], screenings, [], "2026-12-20").map((p) => p.patient.id);
    const risky = scan("a", "red", "2026-12-01");
    expect(names([home(risky)])).toEqual(["a"]);
    expect(names([risky, home(scan("a", "green", "2026-12-02"))])).toEqual(["a"]);
    expect(names([home(risky), scan("a", "green", "2026-12-02")])).toEqual([]);
  });
});
