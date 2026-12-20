import { describe, expect, it } from "vitest";
import { familyMessage } from "./familyMessage";
import type { Patient, Screening } from "../types";

const patient = (over: Partial<Patient> = {}) =>
  ({ mother: "ফাতেমা", baby: "আয়েশা", weeks: 32, bloodGroup: "B+", ...over }) as Patient;
const result = (over: Partial<Screening> = {}) =>
  ({ module: "anemia", severity: "yellow", labs: ["CBC"], metrics: {}, demo: false, ...over }) as Screening;

describe("family message", () => {
  it("says nothing for green results", () => {
    expect(familyMessage(result({ severity: "green" }), patient())).toBeNull();
  });

  it("asks for a clinic visit within seven days on yellow, naming the test", () => {
    const text = familyMessage(result(), patient())!;
    expect(text).toContain("ফাতেমা");
    expect(text).toContain("সাত দিনের মধ্যে");
    expect(text).toContain("CBC");
    expect(text).toContain("চূড়ান্ত রোগ নির্ণয় নয়");
    expect(text).not.toContain("৯৯৯");
  });

  it("makes red urgent with 999 and transport", () => {
    const text = familyMessage(result({ severity: "red" }), patient())!;
    expect(text).toContain("আজই");
    expect(text).toContain("যানবাহনের");
    expect(text).toContain("৯৯৯");
  });

  it("asks for two blood donors of her group from week 28 until two are saved", () => {
    expect(familyMessage(result(), patient())).toContain("B+ গ্রুপের দুইজন রক্তদাতা");
    expect(familyMessage(result(), patient({ weeks: 20 }))).not.toContain("রক্তদাতা");
    const donors = [
      { name: "a", phone: "1" },
      { name: "b", phone: "2" },
    ];
    expect(familyMessage(result(), patient({ emergencyContacts: { donors } }))).not.toContain("রক্তদাতা");
  });

  it("speaks about the baby for breathing results", () => {
    const text = familyMessage(result({ module: "breathing", severity: "red", labs: [] }), patient())!;
    expect(text).toContain("আয়েশা-র");
    expect(text).toContain("আয়েশা-কে");
  });

  it("warns against only adding iron when the HbE flag is set", () => {
    const text = familyMessage(result({ metrics: { ida_thal_flag: true } }), patient())!;
    expect(text).toContain("আয়রন");
  });

  it("never names a dose and marks demo reports", () => {
    const text = familyMessage(result({ demo: true }), patient())!;
    expect(text.startsWith("এটি ডেমো রিপোর্ট")).toBe(true);
    expect(text).not.toMatch(/mg|মিলিগ্রাম|ট্যাবলেট খান/);
    expect(text).toContain("ডাক্তারের পরামর্শ ছাড়া কোনো ওষুধ দেবেন না");
  });
});

describe("family message edge cases", () => {
  it("covers a yellow breathing result without a lab test", () => {
    const text = familyMessage(result({ module: "breathing", severity: "yellow", labs: [] }), patient())!;
    expect(text).toContain("দ্রুত শ্বাস");
    expect(text).toContain("আয়েশা-কে স্বাস্থ্যকেন্দ্রে নিয়ে যান।");
    expect(text).not.toContain("রক্তদাতা");
  });

  it("covers red diabetes and never asks for donors outside anemia", () => {
    const text = familyMessage(result({ module: "diabetes", severity: "red", labs: ["75g OGTT"] }), patient())!;
    expect(text).toContain("গর্ভকালীন ডায়াবেটিসের");
    expect(text).toContain("৯৯৯");
    expect(text).not.toContain("রক্তদাতা");
  });

  it("falls back to মা / শিশু when names are missing and asks generically without a blood group", () => {
    const text = familyMessage(result(), patient({ mother: "", baby: "", bloodGroup: undefined }))!;
    expect(text).toContain("মা-এর");
    expect(text).toContain("একই গ্রুপের দুইজন রক্তদাতা");
  });

  it("uses the week the scan recorded over the profile week", () => {
    const scan = result({ metrics: { pregnancy_weeks: 30 } });
    expect(familyMessage(scan, patient({ weeks: 10 }))).toContain("রক্তদাতা");
  });
});

describe("family message with HbE on record", () => {
  it("tells the family to do 75g OGTT, not HbA1c, for a diabetes result", () => {
    const gdm = result({ module: "diabetes", severity: "yellow", labs: ["HbA1c / OGTT"] });
    const text = familyMessage(gdm, patient(), true)!;
    expect(text).toContain("75g OGTT পরীক্ষা করান");
    expect(text).toContain("HbA1c পরীক্ষা ভুল আসতে পারে");
    expect(familyMessage(gdm, patient(), false)).toContain("HbA1c / OGTT");
  });
});
