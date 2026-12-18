import type { Severity } from "../types";
// MatriNova referral policy, separate from trimester-specific laboratory cutoffs.
export function urgentThreshold(weeks: number) {
  return weeks === 0 ? 8 : 7;
}
export function anemiaThreshold(weeks: number) {
  return weeks === 0 ? 12 : 11;
}
// A validated model may refer above the laboratory cutoff, never below it.
export function referralThreshold(weeks: number, modelCutoff?: unknown) {
  const cutoff = anemiaThreshold(weeks);
  return typeof modelCutoff === "number" && Number.isFinite(modelCutoff)
    ? Math.max(cutoff, modelCutoff)
    : cutoff;
}
export function anemiaSeverity(
  hb: number,
  weeks: number,
  modelCutoff?: unknown,
): Severity {
  return hb < urgentThreshold(weeks)
    ? "red"
    : hb < referralThreshold(weeks, modelCutoff)
      ? "yellow"
      : "green";
}
export function fastBreathingThreshold(months: number) {
  return months < 2 ? 60 : months < 12 ? 50 : 40;
}
