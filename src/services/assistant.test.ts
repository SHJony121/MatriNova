import { describe, expect, it } from "vitest";
import type { Patient, Screening } from "../types";
import { answer, QUICK_ASKS } from "./assistant";

const patient: Patient = { id: "p1", mother: "ফাতেমা", age: 24, weeks: 30, baby: "", babyMonths: 0, createdAt: "2026-01-01" };
const scan = (module: Screening["module"], severity: Screening["severity"], metrics: Screening["metrics"], value: string): Screening => ({
  id: `${module}-1`, patientId: "p1", module, severity, value, summary: "", action: "", labs: [], createdAt: new Date().toISOString(), demo: false, metrics,
});

describe("question assistant", () => {
  it("sends danger words straight to emergency advice", () => {
    for (const q of ["রক্ত যাচ্ছে কী করব", "বাচ্চা নড়াচড়া করছে না", "খিঁচুনি হচ্ছে", "চোখে ঝাপসা দেখছি"]) {
      expect(answer(q).kind).toBe("emergency");
      expect(answer(q).text).toContain("নয়-নয়-নয়");
    }
  });

  it("finds the reviewed answer for a differently worded question", () => {
    const a = answer("বাচ্চার গায়ে জন্ডিস হলুদ ভাব");
    expect(a.kind).toBe("answer");
    expect(a.matched).toContain("হলুদ");
    expect(answer("ডায়রিয়া হলে কী দেব").matched).toContain("পাতলা পায়খানা");
    expect(answer("কম টাকায় রক্ত বাড়াতে কী খাব").matched).toContain("রক্ত বাড়বে");
  });

  it("says it does not know instead of guessing", () => {
    const a = answer("মোবাইলের চার্জার কোথায় পাব");
    expect(a.kind).toBe("unknown");
    expect(a.text).toContain("স্বাস্থ্যকর্মী");
  });

  it("explains her own results from all scans", () => {
    const screenings = [
      scan("anemia", "yellow", { hb: 9.6, ida_thal_flag: true }, "9.6 g/dL"),
      scan("diabetes", "yellow", { risk: "Moderate" }, "Moderate Risk"),
    ];
    const a = answer("আমার রিপোর্ট বুঝিয়ে বলুন", { patient, screenings, labReports: [] });
    expect(a.kind).toBe("personal");
    expect(a.text).toContain("OGTT");
    expect(a.text).toContain("Hb-HPLC");
    expect(a.text).not.toContain("ফাতেমা");
  });

  it("every quick button gets a real answer", () => {
    const ctx = { patient, screenings: [], labReports: [] };
    for (const b of QUICK_ASKS) expect(["answer", "personal"]).toContain(answer(b.q, ctx).kind);
  });
});
