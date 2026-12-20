import type { ProgramType } from "../types";

/* ---------------------------------------------------------- cost model */

export interface CostInputs {
  units: number; // CHWs / factory health workers / clinics
  screensPerUnitMonth: number;
  hemocueDeviceBdt: number;
  hemocueLifeMonths: number;
  cuvetteBdt: number;
  glucoseStripBdt: number;
  /** What the buyer pays MatriNova per unit per month (BUSINESS_CASE.md pricing). */
  matrinovaPerUnitMonthBdt: number;
}

export interface CostLens {
  id: ProgramType;
  label: string;
  unitLabel: string;
  defaults: CostInputs;
}

/** Modeled assumptions only — every value is editable in the UI. */
export const COST_LENSES: CostLens[] = [
  {
    id: "brac_chw",
    label: "BRAC NGO CHW",
    unitLabel: "সক্রিয় CHW",
    // ৳300 per active CHW per month (business case base case, range ৳250–400), about 35 screens each.
    defaults: { units: 500, screensPerUnitMonth: 35, hemocueDeviceBdt: 45000, hemocueLifeMonths: 36, cuvetteBdt: 110, glucoseStripBdt: 30, matrinovaPerUnitMonthBdt: 300 },
  },
  {
    id: "rmg_factory",
    label: "RMG Garment Factory ESG",
    unitLabel: "ফ্যাক্টরি হেলথ কর্নার",
    // ৳200 per female worker per year; a 2,500-worker factory pays ৳41,667 a month.
    defaults: { units: 20, screensPerUnitMonth: 400, hemocueDeviceBdt: 45000, hemocueLifeMonths: 36, cuvetteBdt: 110, glucoseStripBdt: 30, matrinovaPerUnitMonthBdt: 41667 },
  },
  {
    id: "dghs_clinic",
    label: "DGHS District Contract",
    unitLabel: "জেলা",
    // About ৳12 lakh per district per year (৳1,00,000 a month) for hosting, training and support;
    // a district of about 150 community clinics at 120 screens each.
    defaults: { units: 2, screensPerUnitMonth: 18000, hemocueDeviceBdt: 45000, hemocueLifeMonths: 36, cuvetteBdt: 110, glucoseStripBdt: 30, matrinovaPerUnitMonthBdt: 100000 },
  },
];

/** Monthly cost of point-of-care Hb + glucose consumables vs MatriNova phone screening. */
export function costModel(i: CostInputs) {
  const screens = Math.max(0, i.units) * Math.max(0, i.screensPerUnitMonth);
  const hardware = (Math.max(0, i.units) * i.hemocueDeviceBdt) / Math.max(1, i.hemocueLifeMonths);
  const conventional = hardware + screens * (i.cuvetteBdt + i.glucoseStripBdt);
  // The buyer's subscription; scans are unlimited within it.
  const matrinova = Math.max(0, i.units) * i.matrinovaPerUnitMonthBdt;
  const monthlySavings = conventional - matrinova;
  return {
    screens,
    conventional: Math.round(conventional),
    matrinova: Math.round(matrinova),
    monthlySavings: Math.round(monthlySavings),
    annualSavings: Math.round(monthlySavings * 12),
    savingsPct: conventional > 0 ? Math.round((monthlySavings / conventional) * 100) : 0,
  };
}

export const bdt = (n: number) => `৳${Math.round(n).toLocaleString("en-IN")}`;
