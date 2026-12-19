import "fake-indexeddb/auto";
import { describe, it, expect, beforeAll } from "vitest";
import { all, putPatient, saveScreening, seedDatabase, getOne } from "./offlineStore";
import { backoffMs, syncNow } from "./syncService";
import type { Patient, QueueItem, Screening } from "../types";

const respond = (body: unknown) =>
  new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
const ok = (body: unknown) => (async () => respond(body)) as typeof fetch;

describe("offline → server sync", () => {
  beforeAll(async () => {
    await seedDatabase();
  });

  it("keeps everything when the server is unreachable and backs off", async () => {
    const before = (await all<Screening>("screenings")).length;
    const down = (async () => { throw new TypeError("Failed to fetch"); }) as typeof fetch;
    await expect(syncNow({ fetchImpl: down, baseUrl: "" })).rejects.toThrow(/unreachable/);
    const q = await all<QueueItem>("syncQueue");
    expect(q.every((i) => i.status === "failed" && i.attempts === 1 && i.nextAttemptAt)).toBe(true);
    expect((await all<Screening>("screenings")).length).toBe(before);
    expect(backoffMs(1)).toBe(5000);
    expect(backoffMs(3)).toBe(20000);
    expect(backoffMs(30)).toBe(15 * 60 * 1000);
    // Not yet due: a non-forced (automatic) run waits for the backoff window.
    const res = await syncNow({ force: false, fetchImpl: down, baseUrl: "" });
    expect(res.attempted).toBe(0);
  });

  it("marks only server-acknowledged ids as synced and strips heavy fields", async () => {
    let sent: Record<string, Record<string, unknown>[]> = {};
    const fetchImpl = (async (_url: string, init?: RequestInit) => {
      sent = JSON.parse(String(init!.body));
      const ids = Object.entries(sent).flatMap(([k, list]) =>
        list.map((r) => `${{ patients: "patient", screenings: "screening", labRecords: "labReport", vouchers: "voucher", pregnancies: "pregnancy" }[k]}:${r.id}`),
      );
      return respond({ syncedIds: ids.filter((i) => i !== "screening:sample-diabetes"), failedIds: ["screening:sample-diabetes"], serverTime: "2026-12-19T10:00:00Z" });
    }) as typeof fetch;

    const s = (await all<Screening>("screenings"))[0];
    await saveScreening({ ...s, id: "with-wave", waveform: "data:image/png;base64,AAAA" });
    const res = await syncNow({ fetchImpl, baseUrl: "" });
    expect(res.failed).toBe(1);
    expect(res.synced).toBe(res.attempted - 1);
    expect(sent.screenings.find((r) => r.id === "with-wave")).not.toHaveProperty("waveform");
    const q = await all<QueueItem>("syncQueue");
    expect(q.find((i) => i.id === "screening:sample-diabetes")!.status).toBe("failed");
    expect(q.filter((i) => i.status === "synced").length).toBe(res.synced);
    // Synced records remain on the phone.
    expect(await getOne("screenings", "with-wave")).toBeTruthy();
  });

  it("re-queues a record edited after sync and does not ack it twice by mistake", async () => {
    const p = (await all<Patient>("patients"))[0];
    await putPatient({ ...p, facilityName: "Edited" });
    const item = (await all<QueueItem>("syncQueue")).find((i) => i.id === `patient:${p.id}`)!;
    expect(item.status).toBe("pending");
    const res = await syncNow({ fetchImpl: ok({ syncedIds: [], failedIds: [] }), baseUrl: "" });
    expect(res.synced).toBe(0);
    const after = (await all<QueueItem>("syncQueue")).find((i) => i.id === `patient:${p.id}`)!;
    expect(after.status).toBe("failed");
  });
});
