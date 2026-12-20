import "fake-indexeddb/auto";
import { beforeEach, describe, expect, it } from "vitest";
import {
  all,
  deleteFollowUp,
  deleteOwnDatabase,
  getOne,
  putFollowUp,
  putPatient,
  saveScreening,
  seedDatabase,
  selectDatabase,
} from "./offlineStore";
import { backoffMs, pullRecords, pushChanges } from "./syncService";
import type { FollowUp, Patient, QueueItem, Screening } from "../types";

type Batch = Record<string, { id: string }[]>;
const ENTITY: Record<string, string> = {
  patients: "patient", screenings: "screening", labRecords: "labReport",
  vouchers: "voucher", pregnancies: "pregnancy", followUps: "followUp",
};
const idsIn = (batch: Batch) =>
  Object.entries(batch).flatMap(([key, list]) =>
    list.map((r) => (key === "deleted" ? String(r) : `${ENTITY[key]}:${r.id}`)),
  );

/** A stand-in server that records the last batch and answers with `reply`. */
function server(reply: (ids: string[]) => unknown, status = 200) {
  const seen = { batch: {} as Batch };
  const fetchImpl = (async (_url: string, init?: RequestInit) => {
    if (init?.body) seen.batch = JSON.parse(String(init.body));
    return Response.json(reply(init?.body ? idsIn(seen.batch) : []), { status });
  }) as typeof fetch;
  return { fetchImpl, seen };
}
const acceptAll = (ids: string[]) => ({
  syncedIds: ids,
  versions: Object.fromEntries(ids.map((i) => [i, 1])),
});
const queue = () => all<QueueItem>("syncQueue");
const followUp: FollowUp = {
  id: "f1", patientId: "fatema-ayesha", title: "ANC", kind: "anc",
  scheduledAt: "2026-12-25T10:00", status: "upcoming", createdAt: "2026-12-20T10:00:00Z",
};

let run = 0;
beforeEach(async () => {
  selectDatabase(`person-${++run}`);
  await seedDatabase();
});

describe("sending changes", () => {
  it("keeps everything when the server is unreachable and backs off", async () => {
    const before = (await all("screenings")).length;
    const down = (async () => { throw new TypeError("Failed to fetch"); }) as typeof fetch;
    await expect(pushChanges({ fetchImpl: down })).rejects.toThrow(/unreachable/);
    expect((await queue()).every((i) => i.status === "failed" && i.attempts === 1 && i.nextAttemptAt)).toBe(true);
    expect(await all("screenings")).toHaveLength(before);
    expect([backoffMs(1), backoffMs(3), backoffMs(30)]).toEqual([5000, 20000, 900000]);
    expect((await pushChanges({ force: false, fetchImpl: down })).attempted).toBe(0);
  });

  it("does not blame records for a lapsed session", async () => {
    const { fetchImpl } = server(() => ({ detail: { code: "login", message: "sign in" } }), 401);
    await expect(pushChanges({ fetchImpl })).rejects.toMatchObject({ status: 401 });
    expect((await queue()).every((i) => i.status === "pending" && i.attempts === 0)).toBe(true);
  });

  it("clears only what the server acknowledged and strips heavy fields", async () => {
    const s = (await all<Screening>("screenings"))[0];
    await saveScreening({ ...s, id: "with-wave", waveform: "data:image/png;base64,AAAA" });
    const { fetchImpl, seen } = server((ids) => ({
      ...acceptAll(ids.filter((i) => i !== "screening:sample-diabetes")),
      reasons: { "screening:sample-diabetes": "invalid" },
    }));
    const result = await pushChanges({ fetchImpl });
    expect(result).toMatchObject({ failed: 1, synced: result.attempted - 1 });
    expect(seen.batch.screenings.find((r) => r.id === "with-wave")).not.toHaveProperty("waveform");
    expect((await queue()).map((i) => [i.id, i.status])).toEqual([["screening:sample-diabetes", "failed"]]);
    expect(await getOne("screenings", "with-wave")).toHaveProperty("waveform");
  });

  it("keeps an edit made while the upload was in flight, based on the new version", async () => {
    const p = (await all<Patient>("patients"))[0];
    const fetchImpl = (async (_url: string, init?: RequestInit) => {
      await new Promise((r) => setTimeout(r, 5));
      await putPatient({ ...p, facilityName: "Edited meanwhile" });
      return Response.json(acceptAll(idsIn(JSON.parse(String(init!.body)))));
    }) as typeof fetch;
    await pushChanges({ fetchImpl });
    expect((await queue()).map((i) => i.id)).toEqual([`patient:${p.id}`]);
    expect(await getOne("patients", p.id)).toMatchObject({ facilityName: "Edited meanwhile", rev: 1 });
  });

  it("drops changes the server will never accept", async () => {
    const { fetchImpl } = server((ids) => ({ syncedIds: [], reasons: Object.fromEntries(ids.map((i) => [i, "forbidden"])) }));
    expect(await pushChanges({ fetchImpl })).toMatchObject({ synced: 0, failed: 0, refused: 17 });
    expect(await queue()).toEqual([]);
  });

  it("sends follow-ups and their deletion", async () => {
    await pushChanges({ fetchImpl: server(acceptAll).fetchImpl });
    const { fetchImpl, seen } = server(acceptAll);
    await putFollowUp(followUp);
    await pushChanges({ fetchImpl });
    expect(seen.batch.followUps[0]).toMatchObject({ id: "f1", title: "ANC" });
    await deleteFollowUp("f1");
    await pushChanges({ fetchImpl });
    expect(seen.batch.deleted).toEqual(["followUp:f1"]);
    expect(seen.batch.followUps).toEqual([]);
    expect(await queue()).toEqual([]);
  });
});

describe("taking the server's copy", () => {
  const snapshot = (patients: unknown[], screenings: unknown[] = []) =>
    server(() => ({
      patients, screenings, labReports: [], pregnancies: [], followUps: [], vouchers: [],
      careWorker: null, withAccount: [], serverTime: "2026-12-20T10:00:00Z",
    })).fetchImpl;

  it("removes families that were moved away but never unsent changes", async () => {
    await pushChanges({ fetchImpl: server(acceptAll).fetchImpl });
    const [first, second] = await all<Patient>("patients");
    await putPatient({ ...second, mother: "Not sent yet" });
    await pullRecords({ fetchImpl: snapshot([{ ...first, mother: "From server", rev: 4 }, { ...second, mother: "Older" }]) });
    const saved = await all<Patient>("patients");
    expect(saved.map((p) => p.mother).sort()).toEqual(["From server", "Not sent yet"]);
    expect(await all("screenings")).toEqual([]);
  });

  it("keeps signal pictures that only this device has", async () => {
    const s = { ...(await all<Screening>("screenings"))[0], id: "w", waveform: "data:w" };
    await saveScreening(s);
    await pushChanges({ fetchImpl: server(acceptAll).fetchImpl });
    const { waveform: _w, ...sent } = s;
    await pullRecords({ fetchImpl: snapshot([], [{ ...sent, rev: 1 }]) });
    expect(await all("screenings")).toEqual([{ ...sent, rev: 1, waveform: "data:w" }]);
  });
});

describe("shared phones", () => {
  it("gives each person a separate store and removes it at sign-out", async () => {
    selectDatabase("someone-else");
    expect(await all("patients")).toEqual([]);
    selectDatabase(`person-${run}`);
    expect(await all("patients")).toHaveLength(3);
    await deleteOwnDatabase();
    expect(await all("patients")).toEqual([]);
  });
});
