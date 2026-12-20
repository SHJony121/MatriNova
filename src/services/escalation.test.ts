import { describe, expect, it } from "vitest";
import { hasHbeFlag, labsFor, patientRef, smsCode, smsLink, voucherFor, whatsappLink, whatsappSlip } from "./escalation";
import type { LabReport, Screening, Voucher } from "../types";

const mother = { id: "c0ffee00-1111-2222-3333-444455556666", weeks: 32, bloodGroup: "B+", babyMonths: 3 };
const anemia = {
  module: "anemia",
  severity: "red",
  value: "9.1 g/dL",
  labs: ["CBC", "Hb-HPLC"],
  metrics: { hb: 9.1, ida_thal_flag: true },
  demo: false,
} as unknown as Screening;

describe("escalation", () => {
  it("gives a stable short reference that does not contain the id", () => {
    expect(patientRef(mother.id)).toMatch(/^P-[0-9a-f]{4}$/);
    expect(patientRef(mother.id)).toBe(patientRef(mother.id));
    expect(patientRef("other")).not.toBe(patientRef(mother.id));
  });

  it("builds the pseudonymous SMS code within one GSM message", () => {
    const code = smsCode(anemia, mother, "MN-OGTT-4821");
    expect(code).toBe(`MN:RED ID:${patientRef(mother.id)} Hb9.1 HbE:Y 32w B+ VCH:MN-OGTT-4821`);
    expect(code.length).toBeLessThanOrEqual(160);
  });

  it("codes breathing results by rate, indrawing and age", () => {
    const code = smsCode(
      { module: "breathing", severity: "red", metrics: { rr: 61.6, indrawing: "true" }, labs: [], demo: true },
      mother,
    );
    expect(code).toBe(`MN:RED ID:${patientRef(mother.id)} DEMO RR62 IND:Y 3m`);
  });

  it("uses the iOS separator only on iOS", () => {
    expect(smsLink("01711-000000", "a b", "Android")).toBe("sms:01711000000?body=a%20b");
    expect(smsLink("01711000000", "x", "iPhone")).toBe("sms:01711000000&body=x");
  });

  it("writes a bilingual WhatsApp slip without names", () => {
    const slip = whatsappSlip(anemia, mother, "MN-OGTT-4821");
    expect(slip).toContain("URGENT");
    expect(slip).toContain("32 weeks");
    expect(slip).toContain("75g OGTT");
    expect(slip).toContain("not a diagnosis");
    expect(whatsappLink("01711000000", slip)).toMatch(/^https:\/\/wa\.me\/8801711000000\?text=/);
    expect(whatsappLink(undefined, "x")).toBe("https://wa.me/?text=x");
  });
});

describe("voucher on a referral", () => {
  const voucher = (code: string, test: string, extra = {}) =>
    ({ code, test, patientId: "m", status: "upcoming", ...extra }) as unknown as Voucher;
  const result = (module: string, metrics = {}) => ({ id: "now", module, metrics }) as unknown as Screening;
  const ogtt = voucher("MN-OGTT-1", "75g OGTT (HbA1c unreliable: anemia/HbE)");
  const cbc = voucher("MN-CBC-1", "CBC + Hb-HPLC");

  it("never puts the mother's test on a baby's breathing referral", () => {
    expect(voucherFor(result("breathing"), [ogtt, cbc], "m")).toBeUndefined();
    const own = voucher("MN-LAB-1", "Other", { screeningId: "now" });
    expect(voucherFor(result("breathing"), [ogtt, own], "m")).toBe("MN-LAB-1");
  });

  it("picks the voucher for the test the result asks for", () => {
    expect(voucherFor(result("anemia"), [ogtt, cbc], "m")).toBe("MN-CBC-1");
    expect(voucherFor(result("diabetes"), [cbc, ogtt], "m")).toBe("MN-OGTT-1");
    expect(voucherFor(result("anemia"), [ogtt], "m")).toBeUndefined();
    expect(voucherFor(result("anemia", { ida_thal_flag: true }), [ogtt], "m")).toBe("MN-OGTT-1");
  });

  it("skips used vouchers and other families", () => {
    expect(voucherFor(result("diabetes"), [voucher("X", "75g OGTT", { status: "completed" })], "m")).toBeUndefined();
    expect(voucherFor(result("diabetes"), [ogtt], "other")).toBeUndefined();
  });
});

describe("escalation edge cases", () => {
  const base = { labs: [], demo: false, value: "x" };
  it("codes diabetes risk and leaves out empty week and blood group", () => {
    const code = smsCode({ ...base, module: "diabetes", severity: "yellow", metrics: {} } as unknown as Screening, {
      id: "x",
      weeks: 0,
      babyMonths: 0,
    });
    expect(code).toBe(`MN:YELLOW ID:${patientRef("x")} GDM-RISK`);
  });

  it("marks an unknown breathing rate and never exceeds 160 characters", () => {
    const code = smsCode(
      { ...base, module: "breathing", severity: "red", metrics: {} } as unknown as Screening,
      mother,
      "MN-" + "X".repeat(200),
    );
    expect(code).toContain("RR?");
    expect(code.length).toBe(160);
  });

  it("keeps the WhatsApp slip free of names even when the patient has one", () => {
    const slip = whatsappSlip(anemia, { ...mother, mother: "Test Shirin" } as typeof mother);
    expect(slip).not.toContain("Shirin");
    expect(smsLink(undefined, "x", "Android")).toBe("sms:?body=x");
  });
});

describe("HbE override for diabetes referrals", () => {
  const flagged = { patientId: "m", module: "anemia", metrics: { ida_thal_flag: true } } as unknown as Screening;
  it("finds the flag from a screen, lets a normal HPLC clear it and an abnormal one set it", () => {
    expect(hasHbeFlag([flagged], [], "m")).toBe(true);
    expect(hasHbeFlag([flagged], [], "other")).toBe(false);
    expect(hasHbeFlag([flagged], [{ patientId: "m", hplcResult: "normal" } as LabReport], "m")).toBe(false);
    expect(hasHbeFlag([], [{ patientId: "m", hplcResult: "hbe_trait" } as LabReport], "m")).toBe(true);
  });

  it("asks for 75g OGTT only on a diabetes referral when HbE is on record", () => {
    const gdm = { module: "diabetes", severity: "yellow", value: "Moderate", labs: ["HbA1c / OGTT"], metrics: {}, demo: false } as unknown as Screening;
    expect(labsFor(gdm, true)).toEqual(["75g OGTT"]);
    expect(labsFor(gdm, false)).toEqual(["HbA1c / OGTT"]);
    expect(smsCode(gdm, mother, undefined, true)).toContain("GDM-RISK HbE:Y OGTT");
    const slip = whatsappSlip(gdm, mother, undefined, true);
    expect(slip).toContain("Suggested tests: 75g OGTT");
    expect(slip).not.toContain("HbA1c / OGTT");
  });
});

describe("indrawing labels from the breathing engine", () => {
  const breath = (indrawing: string) =>
    ({ module: "breathing", severity: "red", metrics: { rr: 54, indrawing }, labs: [], demo: false }) as unknown as Screening;
  it("codes the engine's Detected label and leaves None out", () => {
    expect(smsCode(breath("Detected"), mother)).toContain("RR54 IND:Y");
    expect(smsCode(breath("None"), mother)).not.toContain("IND");
  });
});
