import { describe, expect, it } from "vitest";
import type { Patient, Screening } from "../types";
import { buildCarePlan, carePlanSpeech } from "./carePlan";

const now = new Date("2026-12-21T06:00:00Z");
const mother = (weeks: number, extra: Partial<Patient> = {}): Patient => ({
  id: "p1", mother: "রহিমা", age: 25, weeks, baby: "", babyMonths: 0, createdAt: "2026-01-01", ...extra,
});
let n = 0;
const scan = (module: Screening["module"], severity: Screening["severity"], metrics: Screening["metrics"], value = "", daysAgo = 0): Screening => ({
  id: `s${n++}`, patientId: "p1", module, severity, value, summary: "", action: "", labs: [], demo: false, metrics,
  createdAt: new Date(now.getTime() - daysAgo * 86400000).toISOString(),
});
const plan = (patient: Patient, screenings: Screening[], current?: Screening) =>
  buildCarePlan({ patient, screenings, labReports: [], current, now });

describe("combined care plan", () => {
  it("anemia with HbE and diabetes risk: OGTT not HbA1c, both tests in one trip, donors late in pregnancy", () => {
    const p = plan(mother(30), [scan("diabetes", "yellow", { risk: "Moderate" }, "Moderate Risk", 3)], scan("anemia", "yellow", { hb: 9.4, ida_thal_flag: true }, "9.4 g/dL"));
    const steps = p.steps.map((s) => s.text).join(" ");
    expect(p.urgency).toBe("yellow");
    expect(steps).toContain("CBC");
    expect(steps).toContain("Hb-HPLC");
    expect(steps).toContain("OGTT");
    expect(steps).toContain("একই দিনে");
    expect(steps).toContain("রক্তদাতা");
    expect(p.steps.find((s) => s.text.includes("OGTT"))!.why).toContain("HbA1c ভুল");
    expect(p.basedOn).toHaveLength(2);
  });

  it("a red breathing result makes the whole plan urgent", () => {
    const p = plan(mother(0, { maternalStatus: "postpartum" }), [], scan("breathing", "red", { rr: 64 }, "64 BPM • Indrawing"));
    expect(p.urgency).toBe("red");
    expect(p.steps[0].text).toContain("এখনই");
    expect(p.danger.join(" ")).toContain("শিশু");
  });

  it("the current scan replaces an older one of the same kind and old results are marked", () => {
    const p = plan(mother(26), [scan("anemia", "red", { hb: 6.5 }, "6.5 g/dL", 40), scan("diabetes", "green", { risk: "Low" }, "Low Risk", 45)], scan("anemia", "green", { hb: 12.1 }, "12.1 g/dL"));
    expect(p.urgency).toBe("green");
    expect(p.basedOn.join(" ")).toContain("12.1");
    expect(p.basedOn.join(" ")).toContain("(পুরনো)");
    expect(p.steps.map((s) => s.text).join(" ")).toContain("OGTT");
  });

  it("never names a medicine or dose and always says it is not a prescription", () => {
    const p = plan(mother(34), [], scan("anemia", "red", { hb: 6.8 }, "6.8 g/dL"));
    const all = carePlanSpeech(p);
    expect(all).not.toMatch(/\d+\s?(mg|মিলিগ্রাম)|ট্যাবলেট|ইনসুলিন|অ্যান্টিবায়োটিক/);
    expect(all).toContain("প্রেসক্রিপশন নয়");
  });
});
