import type { ProgramType } from "../types";

/* ---------------------------------------------------------- cost model */

export interface CostInputs {
  units: number; // CHWs / factory health workers / clinics
  screensPerUnitMonth: number;
  hemocueDeviceBdt: number;
  hemocueLifeMonths: number;
  cuvetteBdt: number;
  glucoseStripBdt: number;
  matrinovaPerScanBdt: number;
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
    defaults: { units: 500, screensPerUnitMonth: 60, hemocueDeviceBdt: 45000, hemocueLifeMonths: 36, cuvetteBdt: 110, glucoseStripBdt: 30, matrinovaPerScanBdt: 3 },
  },
  {
    id: "rmg_factory",
    label: "RMG Garment Factory ESG",
    unitLabel: "ফ্যাক্টরি হেলথ কর্নার",
    defaults: { units: 20, screensPerUnitMonth: 400, hemocueDeviceBdt: 45000, hemocueLifeMonths: 36, cuvetteBdt: 110, glucoseStripBdt: 30, matrinovaPerScanBdt: 3 },
  },
  {
    id: "dghs_clinic",
    label: "DGHS Community Clinic",
    unitLabel: "কমিউনিটি ক্লিনিক",
    defaults: { units: 150, screensPerUnitMonth: 120, hemocueDeviceBdt: 45000, hemocueLifeMonths: 36, cuvetteBdt: 110, glucoseStripBdt: 30, matrinovaPerScanBdt: 3 },
  },
];

/** Monthly cost of point-of-care Hb + glucose consumables vs MatriNova phone screening. */
export function costModel(i: CostInputs) {
  const screens = Math.max(0, i.units) * Math.max(0, i.screensPerUnitMonth);
  const hardware = (Math.max(0, i.units) * i.hemocueDeviceBdt) / Math.max(1, i.hemocueLifeMonths);
  const conventional = hardware + screens * (i.cuvetteBdt + i.glucoseStripBdt);
  // One anemia + one diabetes scan per screening visit.
  const matrinova = screens * 2 * i.matrinovaPerScanBdt;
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
