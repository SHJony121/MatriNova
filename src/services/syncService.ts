import type { QueueItem, SyncEntity } from "../types";
import { ENTITY_STORE, all, getOne, mirrorServer, settleQueue, type Snapshot } from "./offlineStore";
import { API_BASE, ApiError, json, request } from "./http";

/**
 * Local store ↔ server. Changes are sent first, then the device takes the server's copy.
 * A queued change leaves the queue only after the server has answered for that exact change.
 */

const PAYLOAD_KEY: Record<SyncEntity, string> = {
  patient: "patients",
  screening: "screenings",
  labReport: "labRecords",
  voucher: "vouchers",
  pregnancy: "pregnancies",
  followUp: "followUps",
};

const LAST_SYNC_KEY = "matrinova-last-sync";
const MAX_BACKOFF_MS = 15 * 60 * 1000;

interface Transport {
  fetchImpl?: typeof fetch;
  baseUrl?: string;
}

export interface SyncSummary {
  attempted: number;
  synced: number;
  failed: number;
  /** Changed on another device in the meantime: that version was kept. */
  conflicts: number;
  /** Never acceptable, e.g. the family was moved to another health worker. */
  refused: number;
}

interface SyncReply {
  syncedIds?: string[];
  conflictIds?: string[];
  reasons?: Record<string, "forbidden" | "deleted" | "invalid">;
  versions?: Record<string, number>;
}

export interface ServerRecords extends Snapshot {
  careWorker: { name: string; facility: string | null } | null;
  withAccount: string[];
  serverTime: string;
}

export const backoffMs = (attempts: number) =>
  Math.min(5000 * 2 ** Math.max(0, attempts - 1), MAX_BACKOFF_MS);

export const getLastSync = () => globalThis.localStorage?.getItem(LAST_SYNC_KEY) || "";

/** Strip in-memory-only and heavy fields before upload. */
function forUpload(record: Record<string, unknown>) {
  const { debug_overlay: _d, waveform: _w, ...rest } = record;
  return rest;
}

const asFailed = (error: string, now: Date) => (item: QueueItem): QueueItem => {
  const attempts = item.attempts + 1;
  return {
    ...item,
    status: "failed",
    attempts,
    lastError: error,
    nextAttemptAt: new Date(now.getTime() + backoffMs(attempts)).toISOString(),
  };
};

export async function queueStats() {
  const queue = await all<QueueItem>("syncQueue");
  const failed = queue.filter((i) => i.status === "failed").length;
  return { pending: queue.length - failed, failed };
}

/** Send queued changes. */
export async function pushChanges({
  force = true,
  now = new Date(),
  fetchImpl = fetch,
  baseUrl = API_BASE,
}: { force?: boolean; now?: Date } & Transport = {}): Promise<SyncSummary> {
  const due = (await all<QueueItem>("syncQueue")).filter(
    (i) => force || !i.nextAttemptAt || i.nextAttemptAt <= now.toISOString(),
  );
  const none = { attempted: 0, synced: 0, failed: 0, conflicts: 0, refused: 0 };
  if (!due.length) return none;

  const payload: Record<string, unknown[]> = { deleted: [] };
  for (const key of Object.values(PAYLOAD_KEY)) payload[key] = [];
  const sent: QueueItem[] = [];
  for (const item of due) {
    if (item.deleted) payload.deleted.push(item.id);
    else {
      const record = await getOne<Record<string, unknown>>(ENTITY_STORE[item.entity], item.recordId);
      if (!record) continue;
      payload[PAYLOAD_KEY[item.entity]].push(forUpload(record));
    }
    sent.push(item);
  }
  if (!sent.length) return none;

  let reply: SyncReply;
  try {
    const res = await request("/api/sync", json("POST", payload), { fetchImpl, baseUrl, timeoutMs: 60000 });
    reply = await res.json();
  } catch (e) {
    // A lapsed session is not the record's fault: keep it simply waiting.
    if (!(e instanceof ApiError && e.status === 401))
      await settleQueue([], sent.map(asFailed((e as Error).message, now)), {});
    throw e;
  }

  const synced = new Set(reply.syncedIds);
  const refusedFor = (i: QueueItem) => ["forbidden", "deleted"].includes(reply.reasons?.[i.id] ?? "");
  const done = sent.filter((i) => synced.has(i.id));
  const refused = sent.filter((i) => !synced.has(i.id) && refusedFor(i));
  const failed = sent.filter((i) => !synced.has(i.id) && !refusedFor(i));
  await settleQueue([...done, ...refused], failed.map(asFailed("rejected by server", now)), reply.versions ?? {});
  return {
    attempted: sent.length,
    synced: done.length,
    failed: failed.length,
    conflicts: reply.conflictIds?.length ?? 0,
    refused: refused.length,
  };
}

/** Take the server's copy of everything this person may see. */
export async function pullRecords({ fetchImpl = fetch, baseUrl = API_BASE }: Transport = {}) {
  const res = await request("/api/records", {}, { fetchImpl, baseUrl });
  const records = (await res.json()) as ServerRecords;
  await mirrorServer(records);
  globalThis.localStorage?.setItem(LAST_SYNC_KEY, records.serverTime);
  return records;
}
