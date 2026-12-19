import { describe, it, expect } from "vitest";
import {
  ancMilestoneStates,
  applyDelivery,
  childAge,
  epiStatus,
  gestationFromLmp,
  hbeOgttSignal,
  needsDeliverySafetyCard,
  nextEpiDose,
  safeLabDiff,
  toWhatsAppNumber,
  whatsAppLink,
} from "./careSchedule";
import type { Patient, PregnancyRecord, Screening } from "../types";

const NOW = new Date(2026, 11, 19); // 19 Dec 2026, local time

describe("pregnancy dates (date-fns)", () => {
  it("computes week, trimester, EDD (LMP + 280 d) and countdown", () => {
    const g = gestationFromLmp("2026-05-02", NOW)!;
    expect(g.edd).toBe("2027-02-06");
    expect(g.weeks).toBe(33); // 231 days
    expect(g.days).toBe(0);
    expect(g.trimester).toBe(3);
    expect(g.daysToEdd).toBe(49);
    expect(g.progressPct).toBe(83);
  });
  it("respects a clinician-edited EDD and rejects bad input", () => {
    expect(gestationFromLmp("2026-05-02", NOW, "2027-02-10")!.daysToEdd).toBe(53);
    expect(gestationFromLmp("not-a-date", NOW)).toBeNull();
  });
  it("marks the 24–28 w OGTT window as due and mandatory", () => {
    const at25 = ancMilestoneStates(25);
    const ogtt = at25.find((m) => m.milestone.id === "ogtt")!;
    expect(ogtt.state).toBe("due");
    expect(ogtt.milestone.mandatory).toBe(true);
    expect(at25.find((m) => m.milestone.id === "anc1")!.state).toBe("done");
    expect(ancMilestoneStates(32).find((m) => m.milestone.id === "ogtt")!.state).toBe("done");
  });
});

describe("Bangladesh EPI schedule", () => {
  it("derives due dates from DOB and states for a 6-week-old", () => {
    const s = epiStatus({ dob: "2026-11-07", vaccinations: { birth: "2026-11-07" } }, NOW);
    const by = Object.fromEntries(s.map((d) => [d.dose.id, d]));
    expect(by.birth.state).toBe("given");
    expect(by.w6.dueDate).toBe("2026-12-19");
    expect(by.w6.state).toBe("due");
    expect(by.w10.dueDate).toBe("2027-01-16");
    expect(by.w14.dueDate).toBe("2027-02-13");
    expect(by.m9.dueDate).toBe("2027-08-07");
    expect(by.m9.state).toBe("upcoming");
    expect(nextEpiDose(s)!.dose.id).toBe("w6");
  });
  it("flags a dose overdue after 14 days", () => {
    const s = epiStatus({ dob: "2026-10-01" }, NOW);
    expect(s.find((d) => d.dose.id === "birth")!.state).toBe("overdue");
    expect(s.find((d) => d.dose.id === "w6")!.state).toBe("overdue");
  });
  it("computes child age in weeks and months", () => {
    expect(childAge("2026-11-07", NOW)).toMatchObject({ weeks: 6, months: 1 });
    expect(childAge("2024-06-09", NOW)).toMatchObject({ months: 30 });
  });
});

describe("WhatsApp reminders", () => {
  it("normalises Bangladesh numbers and encodes Bangla text", () => {
    expect(toWhatsAppNumber("01712-345678")).toBe("8801712345678");
    expect(toWhatsAppNumber("+8801712345678")).toBe("8801712345678");
    expect(toWhatsAppNumber("123")).toBe("");
    const link = whatsAppLink("01712345678", "টিকা");
    expect(link).toBe(`https://wa.me/8801712345678?text=${encodeURIComponent("টিকা")}`);
  });
});

describe("Pregnant → Postpartum", () => {
  const mother: Patient = {
    id: "m1", mother: "Rabeya", age: 24, weeks: 39, baby: "Older", babyMonths: 30,
    createdAt: "2026-01-01T00:00:00Z", maternalStatus: "pregnant", lmp: "2026-03-20", edd: "2026-12-25",
    children: [{ id: "c0", name: "Older", months: 30, createdAt: "2026-01-01T00:00:00Z" }],
  };
  const history: PregnancyRecord[] = [
    { id: "old", motherId: "m1", status: "delivered", deliveredAt: "2024-06-09", childIds: ["c0"], createdAt: "x", updatedAt: "x" },
    { id: "cur", motherId: "m1", status: "active", lmp: "2026-03-20", edd: "2026-12-25", childIds: [], createdAt: "x", updatedAt: "x" },
  ];
  it("closes (not deletes) the pregnancy and links the newborn to it", () => {
    const { patient, pregnancy } = applyDelivery(
      mother, history,
      { id: "c1", name: "Tanvir", dob: "2026-12-18", sex: "male", birthWeightKg: 2.9 }, NOW,
    );
    expect(pregnancy).toMatchObject({ id: "cur", status: "delivered", deliveredAt: "2026-12-18", lmp: "2026-03-20", childIds: ["c1"] });
    expect(patient.maternalStatus).toBe("postpartum");
    expect(patient.weeks).toBe(0);
    expect(patient.children!.map((c) => c.id)).toEqual(["c0", "c1"]);
    expect(patient.children![1]).toMatchObject({ motherId: "m1", linkedPregnancyId: "cur", sex: "male", birthWeightKg: 2.9 });
    expect(patient.deliveryHistory![0]).toMatchObject({ previousLmp: "2026-03-20", previousEdd: "2026-12-25" });
    // Legacy required fields stay in sync for existing screening screens.
    expect(patient.baby).toBe("Tanvir");
    expect(patient.babyMonths).toBe(0);
    expect(patient.activeChildId).toBe("c1");
    expect(history[0].status).toBe("delivered");
  });
  it("creates a pregnancy record when none existed (legacy profile)", () => {
    const { pregnancy } = applyDelivery(mother, [], undefined, NOW);
    expect(pregnancy).toMatchObject({ motherId: "m1", status: "delivered", lmp: "2026-03-20", childIds: [] });
  });
});

describe("safe AI vs lab comparison", () => {
  it("diffs only the same quantity in the same unit", () => {
    expect(safeLabDiff({ metric: "hb", unit: "g/dL", value: 9.8 }, { metric: "hb", unit: "g/dL", value: 9.1 })).toBe(0.7);
    expect(safeLabDiff({ metric: "rr", unit: "BPM", value: 48 }, { metric: "respiratoryRate", unit: "BPM", value: 52 })).toBe(4);
  });
  it("never subtracts a diabetes risk % from glucose mg/dL", () => {
    expect(safeLabDiff({ metric: "gdm_risk", unit: "%", value: 62 }, { metric: "ogtt2h", unit: "mg/dL", value: 160 })).toBeNull();
    expect(safeLabDiff({ metric: "hb", unit: "g/dL", value: 9.8 }, { metric: "ogtt2h", unit: "mg/dL", value: 160 })).toBeNull();
    expect(safeLabDiff({ metric: "hb", unit: "g/L", value: 98 }, { metric: "hb", unit: "g/dL", value: 9.8 })).toBeNull();
  });
});

describe("clinical safety signals", () => {
  const s = (over: Partial<Screening>): Screening => ({
    id: "a", patientId: "p", module: "anemia", severity: "green", value: "", summary: "", action: "",
    labs: [], createdAt: "2026-12-01T00:00:00Z", demo: false, metrics: {}, ...over,
  });
  it("routes to OGTT when the latest anemia screen or HPLC is abnormal", () => {
    expect(hbeOgttSignal([s({ severity: "yellow" })], [], "p").flagged).toBe(true);
    expect(hbeOgttSignal([s({ metrics: { ida_thal_flag: true } })], [], "p").flagged).toBe(true);
    expect(hbeOgttSignal([s({})], [], "p").flagged).toBe(false);
    expect(
      hbeOgttSignal([s({})], [{ id: "l", patientId: "p", category: "anemia", testName: "HPLC", testedAt: "2026-12-02",
        hplcResult: "hbe_trait", source: "manual", verified: true, researchConsent: false, createdAt: "" }], "p").flagged,
    ).toBe(true);
  });
  it("shows the delivery safety card only in weeks 28–40 with Hb < 11", () => {
    expect(needsDeliverySafetyCard(32, 9.8)).toBe(true);
    expect(needsDeliverySafetyCard(25, 9.8)).toBe(false);
    expect(needsDeliverySafetyCard(32, 11.2)).toBe(false);
    expect(needsDeliverySafetyCard(32, undefined)).toBe(false);
  });
});
