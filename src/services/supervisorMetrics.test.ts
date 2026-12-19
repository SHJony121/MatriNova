import { describe, it, expect } from "vitest";
import { buildSeed } from "./offlineStore";
import { COST_LENSES, costModel, localAnalytics } from "./supervisorMetrics";

describe("supervisor metrics", () => {
  it("aggregates the seeded families like the server does", () => {
    const seed = buildSeed(new Date(2026, 11, 19));
    const a = localAnalytics(seed.patients, seed.screenings, seed.vouchers);
    expect(a.mothersScreened).toBe(3);
    expect(a.childrenScreened).toBe(1);
    expect(a.alerts.yellow).toBe(3);
    expect(a.referrals).toMatchObject({ issued: 1, pending: 1, completed: 0, completionRate: 0 });
    const rmg = localAnalytics(seed.patients, seed.screenings, seed.vouchers, "rmg_factory");
    expect(rmg.screeningsTotal).toBe(2);
  });
  it("models BDT savings from editable assumptions", () => {
    const r = costModel({ ...COST_LENSES[0].defaults, units: 10, screensPerUnitMonth: 100 });
    // hardware 10*45000/36 = 12500; consumables 1000*(110+30) = 140000; MatriNova 1000*2*3 = 6000
    expect(r.conventional).toBe(152500);
    expect(r.matrinova).toBe(6000);
    expect(r.monthlySavings).toBe(146500);
    expect(r.annualSavings).toBe(146500 * 12);
  });
});
