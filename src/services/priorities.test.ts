import { describe, expect, it } from "vitest";
import { needsAttention } from "./priorities";
import type { FollowUp, LabReport, Patient, Screening, Severity } from "../types";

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
    expect(list.map((p) => p.score)).toEqual([60, 25, 10]);
    expect(list[0].badges).toEqual(["urgent"]);
  });

  it("adds cross-engine, HbE, donor and near-term points and caps at 100", () => {
    const mother = { id: "m", mother: "m", weeks: 37, maternalStatus: "pregnant" } as Patient;
    const flagged = { ...scan("m", "red", "2026-12-01"), metrics: { ida_thal_flag: true } } as Screening;
    const [p] = needsAttention(
      [mother],
      [flagged, scan("m", "yellow", "2026-12-02", "diabetes")],
      [visit("m", "2026-12-10")],
      "2026-12-20",
    );
    // 60 red + 10 second engine + 15 HbE + 15 donors + 10 overdue + 5 near term = 115 → 100
    expect(p.score).toBe(100);
    expect(p.badges).toEqual(["urgent", "hbe_ogtt", "no_donors", "overdue", "near_term"]);
  });

  it("drops the HbE and donor points once an OGTT result and two donors are saved", () => {
    const donors = [{ name: "a", phone: "1" }, { name: "b", phone: "2" }];
    const mother = { id: "m", mother: "m", weeks: 30, emergencyContacts: { donors } } as Patient;
    const flagged = { ...scan("m", "yellow", "2026-12-01"), metrics: { ida_thal_flag: true } } as Screening;
    const ogtt = { patientId: "m", ogtt2h: 7.1 } as LabReport;
    const [p] = needsAttention([mother], [flagged], [], "2026-12-20", [ogtt]);
    expect(p.score).toBe(25);
    expect(p.badges).toEqual([]);
  });

  it("lists a week-28 mother with no donors even without alerts", () => {
    const list = needsAttention([{ id: "d", mother: "d", weeks: 29 } as Patient], [], [], "2026-12-20");
    expect(list[0].badges).toEqual(["no_donors"]);
  });
});

describe("visit score edge cases", () => {
  it("never asks a postpartum mother for delivery donors", () => {
    const list = needsAttention(
      [{ id: "pp", mother: "pp", weeks: 30, maternalStatus: "postpartum" } as Patient],
      [scan("pp", "yellow", "2026-12-01", "breathing")],
      [],
      "2026-12-20",
    );
    expect(list[0].score).toBe(25);
    expect(list[0].badges).toEqual([]);
  });

  it("caps overdue follow-ups at 20 points and counts missed visits", () => {
    const visits = [visit("o", "2026-12-01"), visit("o", "2026-12-02"), visit("o", "2026-12-25", "missed")];
    const [p] = needsAttention([patient("o")], [], visits, "2026-12-20");
    expect(p.overdue).toHaveLength(3);
    expect(p.score).toBe(20);
  });

  it("ignores a green result even when it is the newest of a module", () => {
    const list = needsAttention(
      [patient("g")],
      [scan("g", "red", "2026-12-01"), scan("g", "green", "2026-12-05")],
      [],
      "2026-12-20",
    );
    expect(list).toEqual([]);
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
