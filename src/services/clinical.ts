import type { Severity } from "../types";
// MatriNova referral policy, separate from trimester-specific laboratory cutoffs.
export function urgentThreshold(weeks: number) {
  return weeks === 0 ? 8 : 7;
}
export function anemiaThreshold(weeks: number) {
  return weeks === 0 ? 12 : 11;
}
export function anemiaSeverity(hb: number, weeks: number): Severity {
  return hb < urgentThreshold(weeks)
    ? "red"
    : hb < anemiaThreshold(weeks)
      ? "yellow"
      : "green";
}
export function fastBreathingThreshold(months: number) {
  return months < 2 ? 60 : months < 12 ? 50 : 40;
}
