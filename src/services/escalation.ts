import type { LabReport, Patient, Screening, Voucher } from "../types";
import { toWhatsAppNumber } from "./careSchedule";

/**
 * Urgent escalation from a Yellow/Red result to the Upazila Health Complex.
 *
 * Both messages are pseudonymous: no name, phone or address. The clinic
 * matches the short patient reference against the health worker's record.
 */

type Result = Pick<Screening, "module" | "severity" | "metrics" | "labs" | "demo">;
type Who = Pick<Patient, "id" | "weeks" | "bloodGroup" | "babyMonths">;

/** Stable short reference such as `P-8f2a`, derived from the record id (FNV-1a). */
export function patientRef(id: string): string {
  let h = 0x811c9dc5;
  for (let i = 0; i < id.length; i++) {
    h ^= id.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return `P-${(h >>> 0).toString(16).padStart(8, "0").slice(0, 4)}`;
}

/**
 * HbE / thalassemia on record: an abnormal Hb-HPLC, else any anemia screen with the HbE
 * triage flag. A normal HPLC result clears a questionnaire flag.
 */
export function hasHbeFlag(screenings: Screening[], labs: LabReport[], patientId: string): boolean {
  const hplc = labs.filter((l) => l.patientId === patientId && l.hplcResult !== undefined);
  if (hplc.some((l) => l.hplcResult !== "normal")) return true;
  if (hplc.length) return false;
  return screenings.some((s) => s.patientId === patientId && s.module === "anemia" && s.metrics?.ida_thal_flag === true);
}

/** With HbE, HbA1c is unreliable: a diabetes referral asks for 75g OGTT only. */
export function labsFor(result: Pick<Screening, "module" | "labs">, hbe: boolean): string[] {
  return result.module === "diabetes" && hbe ? ["75g OGTT"] : result.labs;
}

/**
 * The open voucher that belongs on this referral: one issued for this result, else one for a
 * test this result asks for. A baby's breathing referral never carries the mother's voucher.
 */
export function voucherFor(
  result: Pick<Screening, "id" | "module" | "metrics">,
  vouchers: Voucher[],
  patientId: string,
): string | undefined {
  const open = vouchers.filter((v) => v.patientId === patientId && v.status !== "completed");
  const forTest = (test: RegExp) => open.find((v) => test.test(v.test));
  const match =
    open.find((v) => v.screeningId === result.id) ??
    (result.module === "anemia"
      ? (forTest(/CBC|HPLC/i) ?? (result.metrics.ida_thal_flag === true ? forTest(/OGTT/i) : undefined))
      : result.module === "diabetes"
        ? forTest(/OGTT|HbA1c/i)
        : undefined);
  return match?.code;
}

const num = (v: unknown) => (typeof v === "number" && Number.isFinite(v) ? v : undefined);

/** Zero-data GSM code, e.g. `MN:RED ID:P-8f2a Hb9.1 HbE:Y 32w B+ VCH:MN-OGTT-4821`. */
export function smsCode(result: Result, patient: Who, voucherCode?: string, hbe = false): string {
  const parts = [`MN:${result.severity.toUpperCase()}`, `ID:${patientRef(patient.id)}`];
  if (result.demo) parts.push("DEMO");
  if (result.module === "anemia") {
    const hb = num(result.metrics.hb);
    if (hb !== undefined) parts.push(`Hb${hb.toFixed(1)}`);
    if (result.metrics.ida_thal_flag === true) parts.push("HbE:Y");
  } else if (result.module === "diabetes") {
    parts.push("GDM-RISK");
    if (hbe) parts.push("HbE:Y OGTT");
  } else {
    const rr = num(result.metrics.rr);
    parts.push(`RR${rr !== undefined ? Math.round(rr) : "?"}`);
    if (String(result.metrics.indrawing ?? "").match(/^(detected|true|yes|হ্যাঁ|present)/i)) parts.push("IND:Y");
    if (patient.babyMonths !== undefined) parts.push(`${patient.babyMonths}m`);
  }
  if (result.module !== "breathing" && patient.weeks > 0) parts.push(`${patient.weeks}w`);
  if (result.module !== "breathing" && patient.bloodGroup) parts.push(patient.bloodGroup);
  if (voucherCode) parts.push(`VCH:${voucherCode}`);
  return parts.join(" ").slice(0, 160);
}

/** Android and current iOS accept `?body=`; older iOS needs `&body=`. */
export function smsLink(phone: string | undefined, body: string, userAgent = navigator.userAgent) {
  const to = (phone || "").replace(/[^+\d]/g, "");
  const sep = /iPad|iPhone|iPod/.test(userAgent) ? "&" : "?";
  return `sms:${to}${sep}body=${encodeURIComponent(body)}`;
}

const MODULE_EN = { anemia: "Anemia (eye photo)", diabetes: "GDM risk (fingertip PPG)", breathing: "Child breathing (video)" };
const MODULE_BN = { anemia: "রক্তস্বল্পতা", diabetes: "গর্ভকালীন ডায়াবেটিস ঝুঁকি", breathing: "শিশুর শ্বাস" };

/** Structured Bangla + English triage slip for WhatsApp. */
export function whatsappSlip(
  result: Result & Pick<Screening, "value">,
  patient: Who,
  voucherCode?: string,
  hbe = false,
): string {
  const red = result.severity === "red";
  const lines = [
    red ? "🔴 জরুরি রেফারেল · URGENT referral" : "🟡 রেফারেল · Referral (within 7 days)",
    `রোগী · Patient: ${patientRef(patient.id)}`,
    `${MODULE_BN[result.module]} · ${MODULE_EN[result.module]}: ${result.value}`,
  ];
  if (result.module !== "breathing" && patient.weeks > 0) lines.push(`গর্ভকাল · Gestation: ${patient.weeks} weeks`);
  if (result.module === "breathing" && patient.babyMonths !== undefined) lines.push(`বয়স · Age: ${patient.babyMonths} months`);
  if (patient.bloodGroup && result.module !== "breathing") lines.push(`রক্তের গ্রুপ · Blood group: ${patient.bloodGroup}`);
  if (result.module === "anemia" && result.metrics.ida_thal_flag === true)
    lines.push("HbE/থ্যালাসেমিয়া সংকেত · HbE flag: CBC + Hb-HPLC; HbA1c unreliable → 75g OGTT");
  if (result.module === "diabetes" && hbe)
    lines.push("HbE সংকেত রেকর্ডে আছে · HbE flag on record: HbA1c unreliable → 75g OGTT only");
  const labs = labsFor(result, hbe);
  if (labs.length) lines.push(`প্রস্তাবিত পরীক্ষা · Suggested tests: ${labs.join(", ")}`);
  if (voucherCode) lines.push(`ল্যাব ভাউচার · Lab voucher: ${voucherCode}`);
  if (result.demo) lines.push("নমুনা রিপোর্ট · DEMO record, not a real reading");
  lines.push("ফোন স্ক্রিনিং, রোগ নির্ণয় নয় · Phone screening, not a diagnosis. — MatriNova");
  return lines.join("\n");
}

export function whatsappLink(phone: string | undefined, text: string) {
  return `https://wa.me/${toWhatsAppNumber(phone)}?text=${encodeURIComponent(text)}`;
}
