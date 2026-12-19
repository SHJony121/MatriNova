import type { QueueItem, SyncEntity, Voucher } from "../types";
import {
  ENTITY_STORE,
  all,
  getOne,
  putVoucherFromServer,
  write,
} from "./offlineStore";
import { defaultScreeningService } from "./screeningApi";

/**
 * Real IndexedDB → FastAPI (SQLite) synchronisation.
 * A queue item is only marked `synced` after the server acknowledges its id,
 * and never if the record changed locally while the request was in flight.
 * Local records are never deleted by sync.
 */

const PAYLOAD_KEY: Record<SyncEntity, string> = {
  patient: "patients",
  screening: "screenings",
  labReport: "labRecords",
  voucher: "vouchers",
  pregnancy: "pregnancies",
};

const LAST_SYNC_KEY = "matrinova-last-sync";
const MAX_BACKOFF_MS = 15 * 60 * 1000;

export class SyncError extends Error {
  constructor(
    public bn: string,
    en: string,
  ) {
    super(en);
  }
}

export interface SyncSummary {
  attempted: number;
  synced: number;
  failed: number;
  serverTime?: string;
}

export const backoffMs = (attempts: number) =>
  Math.min(5000 * 2 ** Math.max(0, attempts - 1), MAX_BACKOFF_MS);

export function apiBase() {
  return defaultScreeningService.getEndpoints().baseUrl;
}

export const getLastSync = () => globalThis.localStorage?.getItem(LAST_SYNC_KEY) || "";

/** Strip in-memory-only and heavy fields before upload. */
function forUpload(record: Record<string, unknown>) {
  const { debug_overlay: _d, waveform: _w, ...rest } = record;
  const updatedAt = String(rest.updatedAt ?? rest.createdAt ?? rest.issuedAt ?? new Date().toISOString());
  return { ...rest, updatedAt };
}

async function markFailed(items: QueueItem[], error: string, now: Date) {
  if (!items.length) return;
  await write(
    items.map((it) => {
      const attempts = it.attempts + 1;
      return {
        store: "syncQueue",
        value: {
          ...it,
          status: "failed",
          attempts,
          lastError: error,
          nextAttemptAt: new Date(now.getTime() + backoffMs(attempts)).toISOString(),
        } satisfies QueueItem,
      };
    }),
  );
}

export async function queueStats() {
  const q = await all<QueueItem>("syncQueue");
  return {
    pending: q.filter((i) => i.status === "pending" || i.status === undefined).length,
    failed: q.filter((i) => i.status === "failed").length,
    synced: q.filter((i) => i.status === "synced").length,
    nextAttemptAt: q
      .filter((i) => i.status === "failed" && i.nextAttemptAt)
      .map((i) => i.nextAttemptAt!)
      .sort()[0],
  };
}

export async function syncNow({
  force = true,
  fetchImpl = fetch,
  now = new Date(),
  baseUrl = apiBase(),
}: {
  force?: boolean;
  fetchImpl?: typeof fetch;
  now?: Date;
  baseUrl?: string;
} = {}): Promise<SyncSummary> {
  const queue = await all<QueueItem>("syncQueue");
  const due = queue.filter(
    (i) =>
      i.status !== "synced" &&
      i.entity &&
      (force || !i.nextAttemptAt || i.nextAttemptAt <= now.toISOString()),
  );
  if (!due.length) return { attempted: 0, synced: 0, failed: 0 };

  const payload: Record<string, unknown[]> = {
    patients: [],
    screenings: [],
    labRecords: [],
    vouchers: [],
    pregnancies: [],
  };
  const sent: QueueItem[] = [];
  for (const item of due) {
    const record = await getOne<Record<string, unknown>>(ENTITY_STORE[item.entity], item.recordId);
    if (!record) continue; // Deleted locally; leave the queue item untouched.
    payload[PAYLOAD_KEY[item.entity]].push(forUpload(record));
    sent.push(item);
  }
  if (!sent.length) return { attempted: 0, synced: 0, failed: 0 };

  let body: {
    syncedIds?: string[];
    failedIds?: string[];
    serverTime?: string;
    vouchers?: Partial<Voucher>[];
  };
  try {
    const res = await fetchImpl(`${baseUrl}/api/sync`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    body = await res.json();
  } catch (e) {
    const msg = (e as Error).message || "network";
    await markFailed(sent, msg, now);
    throw new SyncError(
      "সার্ভারের সাথে সংযোগ হয়নি। তথ্য এই ফোনে নিরাপদে আছে, পরে আবার চেষ্টা হবে।",
      `Sync server unreachable (${msg}). Records are safe on this phone and will retry.`,
    );
  }

  const ok = new Set(body.syncedIds ?? []);
  const syncedAt = body.serverTime || now.toISOString();
  const fresh = new Map((await all<QueueItem>("syncQueue")).map((i) => [i.id, i]));
  const done: QueueItem[] = [];
  const failed: QueueItem[] = [];
  for (const item of sent) {
    const current = fresh.get(item.id);
    // Changed (re-queued) while in flight: keep pending for the next round.
    if (!current || current.queuedAt !== item.queuedAt) continue;
    if (ok.has(item.id)) done.push(current);
    else failed.push(current);
  }
  if (done.length)
    await write(
      done.map((it) => ({
        store: "syncQueue",
        value: { ...it, status: "synced", syncedAt, lastError: undefined, nextAttemptAt: undefined } satisfies QueueItem,
      })),
    );
  await markFailed(failed, "rejected by server", now);

  // Server is the source of truth for voucher status (e.g. redeemed at the lab).
  for (const sv of body.vouchers ?? []) {
    if (!sv.id || !sv.status) continue;
    const local = await getOne<Voucher>("vouchers", sv.id);
    if (local && (local.status !== sv.status || local.redeemedAt !== sv.redeemedAt))
      await putVoucherFromServer({
        ...local,
        status: sv.status,
        redeemedAt: sv.redeemedAt ?? local.redeemedAt,
        history: sv.history ?? local.history,
      });
  }
  globalThis.localStorage?.setItem(LAST_SYNC_KEY, syncedAt);
  return { attempted: sent.length, synced: done.length, failed: failed.length, serverTime: body.serverTime };
}

/** Pull lab-side status changes (e.g. redeemed at the partner lab) for open vouchers. */
export async function refreshVouchers({
  fetchImpl = fetch,
  baseUrl = apiBase(),
}: { fetchImpl?: typeof fetch; baseUrl?: string } = {}) {
  const open = (await all<Voucher>("vouchers")).filter((v) => v.status !== "completed");
  let changed = 0;
  for (const v of open) {
    try {
      const res = await fetchImpl(`${baseUrl}/api/vouchers/${encodeURIComponent(v.code)}`);
      if (!res.ok) continue;
      const sv = (await res.json()) as Partial<Voucher>;
      if (sv.status && (sv.status !== v.status || sv.redeemedAt !== v.redeemedAt)) {
        await putVoucherFromServer({ ...v, status: sv.status, redeemedAt: sv.redeemedAt ?? v.redeemedAt, history: sv.history ?? v.history });
        changed++;
      }
    } catch {
      return changed;
    }
  }
  return changed;
}
