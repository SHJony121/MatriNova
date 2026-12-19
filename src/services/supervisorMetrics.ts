import type { Patient, ProgramType, Screening, Voucher } from "../types";
import type { Analytics } from "./platformApi";

const PROGRAMS: ProgramType[] = ["brac_chw", "rmg_factory", "dghs_clinic"];

/** Same aggregation as the server, over this phone's records (offline preview). */
export function localAnalytics(
  patients: Patient[],
  screenings: Screening[],
  vouchers: Voucher[],
  program?: ProgramType,
): Analytics {
  const ids = new Set(patients.filter((p) => !program || p.programType === program).map((p) => p.id));
  const ss = screenings.filter((s) => ids.has(s.patientId));
  const vs = vouchers.filter((v) => ids.has(v.patientId));
  const mothers = new Set(ss.filter((s) => s.module !== "breathing").map((s) => s.patientId));
  const kids = new Set(ss.filter((s) => s.module === "breathing").map((s) => s.childId ?? `${s.patientId}:child`));
  const count = (sev: string) => ss.filter((s) => s.severity === sev).length;
  const completed = vs.filter((v) => v.status === "completed").length;
  const byDay = new Map<string, { green: number; yellow: number; red: number }>();
  for (const s of ss) {
    const d = s.createdAt.slice(0, 10);
    const row = byDay.get(d) ?? { green: 0, yellow: 0, red: 0 };
    row[s.severity]++;
    byDay.set(d, row);
  }
  return {
    generatedAt: new Date().toISOString(),
    program: program ?? null,
    mothersRegistered: ids.size,
    mothersScreened: mothers.size,
    childrenScreened: kids.size,
    screeningsTotal: ss.length,
    alerts: { red: count("red"), yellow: count("yellow"), green: count("green") },
    referrals: {
      issued: vs.length,
      completed,
      pending: vs.filter((v) => v.status === "upcoming" || v.status === "rescheduled").length,
      missed: vs.filter((v) => v.status === "missed").length,
      completionRate: vs.length ? Math.round((completed / vs.length) * 1000) / 10 : 0,
    },
    screeningsOverTime: [...byDay.entries()]
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([date, c]) => ({ date, ...c, total: c.green + c.yellow + c.red })),
    programs: PROGRAMS.map((prog) => {
      const pids = new Set(patients.filter((p) => p.programType === prog).map((p) => p.id));
      const ps = screenings.filter((s) => pids.has(s.patientId));
      return {
        program: prog,
        mothers: pids.size,
        screenings: ps.length,
        alerts: ps.filter((s) => s.severity !== "green").length,
        facilities: [...new Set(patients.filter((p) => pids.has(p.id)).map((p) => p.facilityName ?? "—"))],
      };
    }),
    demoRecords: ss.filter((s) => s.demo).length,
  };
}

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
