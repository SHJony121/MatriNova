import { describe, it, expect } from "vitest";
import { COST_LENSES, costModel } from "./supervisorMetrics";

describe("supervisor metrics", () => {
  it("models BDT savings from editable assumptions", () => {
    const r = costModel({ ...COST_LENSES[0].defaults, units: 10, screensPerUnitMonth: 100 });
    // hardware 10*45000/36 = 12500; consumables 1000*(110+30) = 140000; MatriNova 10 CHWs * ৳400 = 4000
    expect(r.conventional).toBe(152500);
    expect(r.matrinova).toBe(4000);
    expect(r.monthlySavings).toBe(148500);
    expect(r.annualSavings).toBe(148500 * 12);
  });
});
