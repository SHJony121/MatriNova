import "fake-indexeddb/auto";
import { describe, it, expect } from "vitest";
import {
  all,
  seedDatabase,
  saveScreening,
  putPatient,
  putLabReport,
  putFollowUp,
  deleteLabReport,
  deleteFollowUp,
  buildSeed,
} from "./offlineStore";
import type {
  FollowUp,
  LabReport,
  Patient,
  Screening,
  QueueItem,
} from "../types";
describe("durable local records", () => {
  it("seeds once even when simultaneous tabs initialize", async () => {
    await Promise.all([seedDatabase(), seedDatabase()]);
    const seed = buildSeed();
    expect(await all("patients")).toHaveLength(3);
    expect(await all("screenings")).toHaveLength(seed.screenings.length);
    expect(await all("pregnancies")).toHaveLength(seed.pregnancies.length);
    expect(await all("vouchers")).toHaveLength(1);
    // Every seeded record is queued once for sync.
    const queued =
      seed.patients.length +
      seed.screenings.length +
      seed.labReports.length +
      seed.pregnancies.length +
      seed.vouchers.length;
    expect(await all("syncQueue")).toHaveLength(queued);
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
    expect(await all("patients")).toHaveLength(4);
  });
  it("persists and deletes v2 labReports and followUps", async () => {
    const lab: LabReport = {
      id: "lab-1",
      patientId: "fatema-ayesha",
      category: "anemia",
      testName: "CBC",
      testedAt: "2026-12-18",
      hb: 9.9,
      source: "manual",
      verified: true,
      researchConsent: false,
      createdAt: "2026-12-18T10:00:00Z",
    };
    const fu: FollowUp = {
      id: "fu-1",
      patientId: "fatema-ayesha",
      title: "Repeat CBC",
      kind: "lab",
      scheduledAt: "2026-12-25T10:00",
      status: "upcoming",
      createdAt: "2026-12-18T10:00:00Z",
    };
    await putLabReport(lab);
    await putFollowUp(fu);
    expect((await all<LabReport>("labReports")).some((l) => l.id === "lab-1")).toBe(true);
    expect((await all<FollowUp>("followUps")).some((f) => f.id === "fu-1")).toBe(true);
    await deleteLabReport("lab-1");
    await deleteFollowUp("fu-1");
    expect((await all<LabReport>("labReports")).some((l) => l.id === "lab-1")).toBe(false);
    expect((await all<FollowUp>("followUps")).some((f) => f.id === "fu-1")).toBe(false);
  });
});
