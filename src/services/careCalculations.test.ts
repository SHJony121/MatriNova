import { describe, it, expect } from "vitest";
import {
  compareAiVsLab,
  computeChildAgeMonths,
  computeEddFromLmp,
  computePregnancyMetrics,
  findNearestScreeningForLab,
} from "./careCalculations";
import type { LabReport, Patient, Screening } from "../types";

const basePatient: Patient = {
  id: "p1",
  mother: "Fatema",
  age: 26,
  weeks: 0,
  baby: "Ayesha",
  babyMonths: 0,
  createdAt: "2026-12-01T00:00:00Z",
};

describe("careCalculations", () => {
  it("computes EDD, current week, trimester, and progress from LMP", () => {
    const edd = computeEddFromLmp("2026-05-01");
    expect(edd).toBe("2027-02-05");
    const metrics = computePregnancyMetrics(
      { ...basePatient, maternalStatus: "pregnant", lmp: "2026-05-01" },
      new Date(Date.UTC(2026, 11, 18)),
    );
    expect(metrics.isPregnant).toBe(true);
    expect(metrics.weeks).toBe(33);
    expect(metrics.trimester).toBe(3);
    expect(metrics.progressPct).toBeGreaterThan(80);
    expect(metrics.daysUntilEdd).toBe(49);
  });

  it("computes child age in months from DOB", () => {
    const months = computeChildAgeMonths(
      { dob: "2026-08-10", months: 0 },
      new Date(Date.UTC(2026, 11, 18)),
    );
    expect(months).toBe(4);
  });

  it("compares AI vs Lab Hb numerically and never subtracts diabetes risk from glucose", () => {
    const anemiaAi: Screening = {
      id: "s1",
      patientId: "p1",
      module: "anemia",
      severity: "yellow",
      value: "10.2 g/dL",
      summary: "x",
      action: "x",
      labs: ["CBC"],
      createdAt: "2026-12-10T10:00:00Z",
      demo: false,
      metrics: { hb: 10.2 },
    };
    const anemiaLab: LabReport = {
      id: "l1",
      patientId: "p1",
      category: "anemia",
      testName: "CBC",
      testedAt: "2026-12-11",
      hb: 9.9,
      source: "ocr",
      verified: true,
      researchConsent: false,
      createdAt: "2026-12-11T10:00:00Z",
    };
    const hbCmp = compareAiVsLab(anemiaAi, anemiaLab);
    expect(hbCmp.comparable).toBe(true);
    expect(hbCmp.absDiff).toBe(0.3);
    expect(hbCmp.unit).toBe("g/dL");

    const dmAi: Screening = {
      ...anemiaAi,
      id: "s2",
      module: "diabetes",
      value: "Moderate Risk (24%)",
      metrics: { risk_pct: 24 },
    };
    const dmLab: LabReport = {
      ...anemiaLab,
      id: "l2",
      category: "diabetes",
      testName: "75g OGTT",
      hb: undefined,
      ogtt2h: 8.6,
    };
    const dmCmp = compareAiVsLab(dmAi, dmLab);
    expect(dmCmp.comparable).toBe(false);
    expect(dmCmp.absDiff).toBeUndefined();
  });
});

describe("lab result and scan of the same child", () => {
  it("ignores a closer scan of another child", () => {
    const scan = (id: string, childId: string, createdAt: string) =>
      ({ id, childId, createdAt, patientId: "m", module: "breathing", metrics: { rr: 50 } }) as unknown as Screening;
    const lab = { patientId: "m", childId: "a", category: "breathing", testedAt: "2026-12-19", createdAt: "2026-12-19" } as unknown as LabReport;
    const other = scan("s2", "b", "2026-12-19T06:00:00Z");
    expect(findNearestScreeningForLab(lab, [scan("s1", "a", "2026-12-10T06:00:00Z"), other])?.id).toBe("s1");
    expect(findNearestScreeningForLab(lab, [other])).toBeUndefined();
  });
});
