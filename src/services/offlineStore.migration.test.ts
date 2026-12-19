import "fake-indexeddb/auto";
import { describe, it, expect } from "vitest";
import { all, DB_VERSION, openDatabase } from "./offlineStore";
import type { PregnancyRecord, QueueItem, Screening } from "../types";

/** Build a real legacy (v2) database, then let the app open it at v3. */
function createLegacyV2() {
  return new Promise<void>((resolve, reject) => {
    const req = indexedDB.open("matrinova", 2);
    req.onupgradeneeded = () => {
      for (const name of ["patients", "screenings", "syncQueue", "labReports", "followUps"])
        req.result.createObjectStore(name, { keyPath: "id" });
    };
    req.onsuccess = () => {
      const db = req.result;
      const tx = db.transaction(["patients", "screenings", "syncQueue"], "readwrite");
      tx.objectStore("patients").put({
        id: "legacy-mother", mother: "Legacy", age: 30, weeks: 20, baby: "", babyMonths: 0,
        createdAt: "2026-01-01T00:00:00Z", lmp: "2026-08-01",
      });
      tx.objectStore("patients").put({
        id: "legacy-post", mother: "Post", age: 25, weeks: 0, baby: "Baby", babyMonths: 2,
        maternalStatus: "postpartum", createdAt: "2026-01-01T00:00:00Z",
        deliveryHistory: [{ id: "d1", deliveredAt: "2026-10-01", previousLmp: "2025-12-25" }],
      });
      tx.objectStore("screenings").put({
        id: "s-legacy", patientId: "legacy-mother", module: "anemia", severity: "yellow", value: "10 g/dL",
        summary: "", action: "", labs: [], createdAt: "2026-02-01T00:00:00Z", demo: false, metrics: { hb: 10 },
      });
      tx.objectStore("syncQueue").put({ id: "s-legacy", screeningId: "s-legacy", createdAt: "2026-02-01T00:00:00Z", status: "pending" });
      tx.oncomplete = () => { db.close(); resolve(); };
      tx.onerror = () => reject(tx.error);
    };
    req.onerror = () => reject(req.error);
  });
}

describe("IndexedDB v2 → v3 migration", () => {
  it("keeps every legacy record, re-keys the queue and creates pregnancy records", async () => {
    await createLegacyV2();
    const db = await openDatabase();
    expect(db.version).toBe(DB_VERSION);
    expect([...db.objectStoreNames]).toEqual(expect.arrayContaining(["pregnancies", "vouchers"]));

    expect(await all("patients")).toHaveLength(2);
    const screenings = await all<Screening>("screenings");
    expect(screenings.map((s) => s.id)).toEqual(["s-legacy"]);

    const queue = await all<QueueItem>("syncQueue");
    expect(queue).toHaveLength(1);
    expect(queue[0]).toMatchObject({
      id: "screening:s-legacy", entity: "screening", recordId: "s-legacy",
      screeningId: "s-legacy", status: "pending", attempts: 0,
    });

    const preg = await all<PregnancyRecord>("pregnancies");
    expect(preg.find((p) => p.motherId === "legacy-mother")).toMatchObject({ status: "active", lmp: "2026-08-01" });
    expect(preg.find((p) => p.motherId === "legacy-post")).toMatchObject({ status: "delivered", deliveredAt: "2026-10-01" });
  });
});
