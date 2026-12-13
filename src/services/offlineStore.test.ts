import "fake-indexeddb/auto";
import { describe, it, expect } from "vitest";
import { all, seedDatabase, saveScreening, putPatient } from "./offlineStore";
import type { Patient, Screening, QueueItem } from "../types";
describe("durable local records", () => {
  it("seeds once even when simultaneous tabs initialize", async () => {
    await Promise.all([seedDatabase(), seedDatabase()]);
    expect(await all("patients")).toHaveLength(1);
    expect(await all("screenings")).toHaveLength(2);
    expect(await all("syncQueue")).toHaveLength(2);
  });
  it("atomically persists reports and pending queue entries without duplicates", async () => {
    const original = (await all<Screening>("screenings"))[0];
    const copy = {
      ...original,
      id: "new-report",
      debug_overlay: "private-image",
    };
    await saveScreening(copy);
    await saveScreening(copy);
    expect(
      (await all<Screening>("screenings")).filter((r) => r.id === "new-report"),
    ).toHaveLength(1);
    expect(
      (await all<Screening>("screenings")).find((r) => r.id === copy.id),
    ).not.toHaveProperty("debug_overlay");
    expect(
      (await all<QueueItem>("syncQueue")).some(
        (q) => q.screeningId === "new-report",
      ),
    ).toBe(true);
  });
  it("stores added families separately", async () => {
    const patient = (await all<Patient>("patients"))[0];
    await putPatient({ ...patient, id: "second-pair", mother: "Test mother" });
    expect(await all("patients")).toHaveLength(2);
  });
});
