import type {
  FollowUp,
  LabReport,
  Patient,
  PregnancyRecord,
  QueueItem,
  Screening,
  SyncEntity,
  Voucher,
} from "../types";
import { addDays, subDays, subWeeks } from "date-fns";
import { epiStatus, isoDay } from "./careSchedule";

/**
 * v1: patients, screenings, syncQueue
 * v2: + labReports, followUps
 * v3: + pregnancies, vouchers; syncQueue items gain entity/status/attempts
 *     (re-keyed `${entity}:${id}`), active pregnancies get a PregnancyRecord.
 * No existing record is ever deleted by an upgrade.
 */
export const DB_NAME = "matrinova";
export const DB_VERSION = 3;

const STORES = [
  "patients",
  "screenings",
  "syncQueue",
  "labReports",
  "followUps",
  "pregnancies",
  "vouchers",
] as const;

/** IndexedDB store backing each sync entity. Vouchers are keyed by `id`. */
export const ENTITY_STORE: Record<SyncEntity, string> = {
  patient: "patients",
  screening: "screenings",
  labReport: "labReports",
  voucher: "vouchers",
  pregnancy: "pregnancies",
  followUp: "followUps",
};

let database: Promise<IDBDatabase> | undefined;
let name = DB_NAME;

/** Each signed-in person has a separate store on a shared phone. */
export function selectDatabase(owner: string) {
  const next = `${DB_NAME}-${owner}`;
  if (next === name) return;
  void closeDatabase();
  name = next;
}

/** Remove everything this person had on the device. */
export async function deleteOwnDatabase() {
  await closeDatabase();
  await new Promise<void>((resolve) => {
    const request = indexedDB.deleteDatabase(name);
    request.onsuccess = request.onerror = request.onblocked = () => resolve();
  });
}

export const queueId = (entity: SyncEntity, id: string) => `${entity}:${id}`;

export function queueEntry(
  entity: SyncEntity,
  recordId: string,
  createdAt: string,
  now = new Date().toISOString(),
): QueueItem {
  return {
    id: queueId(entity, recordId),
    entity,
    recordId,
    ...(entity === "screening" ? { screeningId: recordId } : {}),
    createdAt,
    queuedAt: now,
    status: "pending",
    attempts: 0,
  };
}

function migrate(request: IDBOpenDBRequest, oldVersion: number) {
  const db = request.result;
  const tx = request.transaction!;
  for (const name of STORES)
    if (!db.objectStoreNames.contains(name))
      db.createObjectStore(name, { keyPath: "id" });

  if (oldVersion > 0 && oldVersion < 3) {
    // Re-key legacy screening queue entries; keep every pending item pending.
    const queue = tx.objectStore("syncQueue");
    queue.getAll().onsuccess = (e) => {
      const items = (e.target as IDBRequest<Record<string, unknown>[]>).result;
      for (const old of items) {
        if (old.entity) continue;
        const sid = String(old.screeningId ?? old.id);
        queue.delete(old.id as string);
        queue.put({
          ...queueEntry("screening", sid, String(old.createdAt ?? new Date().toISOString())),
        });
      }
    };
    // Every pregnant mother gets an active pregnancy record; past deliveries are preserved.
    const patients = tx.objectStore("patients");
    const pregnancies = tx.objectStore("pregnancies");
    patients.getAll().onsuccess = (e) => {
      const list = (e.target as IDBRequest<Patient[]>).result;
      const now = new Date().toISOString();
      for (const p of list) {
        for (const d of p.deliveryHistory ?? [])
          pregnancies.put({
            id: `preg-${p.id}-${d.id}`,
            motherId: p.id,
            status: "delivered",
            lmp: d.previousLmp,
            edd: d.previousEdd,
            deliveredAt: d.deliveredAt,
            childIds: [],
            createdAt: now,
            updatedAt: now,
          } satisfies PregnancyRecord);
        const pregnant = p.maternalStatus
          ? p.maternalStatus === "pregnant"
          : p.weeks > 0;
        if (pregnant)
          pregnancies.put({
            id: `preg-${p.id}-active`,
            motherId: p.id,
            status: "active",
            lmp: p.lmp,
            edd: p.edd,
            childIds: [],
            createdAt: now,
            updatedAt: now,
          } satisfies PregnancyRecord);
      }
    };
  }
}

export function openDatabase() {
  if (!database)
    database = new Promise<IDBDatabase>((resolve, reject) => {
      const request = indexedDB.open(name, DB_VERSION);
      request.onupgradeneeded = (e) => migrate(request, e.oldVersion);
      request.onsuccess = () => {
        // Let another tab delete or upgrade the store instead of blocking it.
        request.result.onversionchange = () => {
          request.result.close();
          database = undefined;
        };
        resolve(request.result);
      };
      request.onerror = () => {
        database = undefined;
        reject(request.error);
      };
      request.onblocked = () =>
        reject(new Error("Close other MatriNova tabs to update local storage."));
    });
  return database;
}

export async function closeDatabase() {
  const open = database;
  database = undefined;
  if (open) (await open.catch(() => undefined))?.close();
}

export async function all<T>(store: string): Promise<T[]> {
  const db = await openDatabase();
  return new Promise((resolve, reject) => {
    const req = db.transaction(store).objectStore(store).getAll();
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function getOne<T>(store: string, id: string): Promise<T | undefined> {
  const db = await openDatabase();
  return new Promise((resolve, reject) => {
    const req = db.transaction(store).objectStore(store).get(id);
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function write(records: { store: string; value: unknown }[]) {
  const db = await openDatabase();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction([...new Set(records.map((r) => r.store))], "readwrite");
    for (const record of records) tx.objectStore(record.store).put(record.value);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error);
  });
}

/** Write a record and (re)queue it for sync atomically. */
function writeQueued(entity: SyncEntity, value: { id: string; createdAt?: string; issuedAt?: string }) {
  const created = value.createdAt ?? value.issuedAt ?? new Date().toISOString();
  return write([
    { store: ENTITY_STORE[entity], value },
    { store: "syncQueue", value: queueEntry(entity, value.id, created) },
  ]);
}

const touch = <T extends object>(v: T) => ({ ...v, updatedAt: new Date().toISOString() });

export const putPatient = (patient: Patient) => writeQueued("patient", touch(patient));

export const saveScreening = ({ debug_overlay: _overlay, ...screening }: Screening) =>
  writeQueued("screening", screening);

export const putLabReport = (report: LabReport) => writeQueued("labReport", report);

export const putPregnancy = (p: PregnancyRecord) => writeQueued("pregnancy", touch(p));

export const putVoucher = (v: Voucher) => writeQueued("voucher", touch(v));

export const putFollowUp = (f: FollowUp) => writeQueued("followUp", touch(f));

/** Change something on this device only, such as which child is open. */
export const putLocal = (entity: SyncEntity, value: { id: string }) =>
  write([{ store: ENTITY_STORE[entity], value }]);

/** Remove a record here and tell the server about it on the next sync. */
async function deleteQueued(entity: SyncEntity, id: string) {
  await inTransaction([ENTITY_STORE[entity], "syncQueue"], (tx) => {
    tx.objectStore(ENTITY_STORE[entity]).delete(id);
    tx.objectStore("syncQueue").put({
      ...queueEntry(entity, id, new Date().toISOString()),
      deleted: true,
    } satisfies QueueItem);
  });
}
export const deleteLabReport = (id: string) => deleteQueued("labReport", id);
export const deleteFollowUp = (id: string) => deleteQueued("followUp", id);

async function inTransaction(stores: string[], work: (tx: IDBTransaction) => void) {
  const db = await openDatabase();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(stores, "readwrite");
    work(tx);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error);
  });
}

/**
 * Apply the server's answer. Finished items leave the queue unless they were edited again
 * while the request was in flight; those keep waiting, but build on the new version.
 */
export function settleQueue(
  finished: QueueItem[],
  retry: QueueItem[],
  versions: Record<string, number>,
) {
  return inTransaction([...STORES], (tx) => {
    const queue = tx.objectStore("syncQueue");
    const ifUnchanged = (item: QueueItem, then: () => void) => {
      queue.get(item.id).onsuccess = (e) => {
        const current = (e.target as IDBRequest<QueueItem | undefined>).result;
        if (current?.queuedAt === item.queuedAt) then();
      };
    };
    for (const item of finished) ifUnchanged(item, () => queue.delete(item.id));
    for (const item of retry) ifUnchanged(item, () => queue.put(item));
    for (const item of finished) {
      const rev = versions[item.id];
      if (rev === undefined) continue;
      const records = tx.objectStore(ENTITY_STORE[item.entity]);
      records.get(item.recordId).onsuccess = (e) => {
        const record = (e.target as IDBRequest).result;
        if (record) records.put({ ...record, rev });
      };
    }
  });
}

export type Snapshot = Record<(typeof MIRRORED)[number], { id: string }[]>;
const MIRRORED = ["patients", "screenings", "labReports", "pregnancies", "followUps", "vouchers"] as const;

/**
 * Make this device match the server: families moved to someone else disappear, new ones appear.
 * Changes still waiting to be sent are kept as they are.
 */
export function mirrorServer(snapshot: Snapshot) {
  return inTransaction([...STORES], (tx) => {
    tx.objectStore("syncQueue").getAll().onsuccess = (e) => {
      const waiting = new Set((e.target as IDBRequest<QueueItem[]>).result.map((q) => q.id));
      for (const [entity, storeName] of Object.entries(ENTITY_STORE) as [SyncEntity, keyof Snapshot][]) {
        const store = tx.objectStore(storeName);
        store.getAll().onsuccess = (found) => {
          const local = new Map(
            (found.target as IDBRequest<Record<string, unknown>[]>).result.map((r) => [String(r.id), r]),
          );
          for (const id of local.keys()) if (!waiting.has(queueId(entity, id))) store.delete(id);
          for (const record of snapshot[storeName] ?? []) {
            if (waiting.has(queueId(entity, record.id))) continue;
            // Signal pictures stay on the device that recorded them.
            const waveform = local.get(record.id)?.waveform;
            store.put(waveform ? { ...record, waveform } : record);
          }
        };
      }
    };
  });
}

/* ------------------------------------------------------------------ seed */

export interface SeedData {
  patients: Patient[];
  screenings: Screening[];
  labReports: LabReport[];
  pregnancies: PregnancyRecord[];
  vouchers: Voucher[];
}

/** Three Bangladesh demo families. Phone numbers are fictional placeholders. */
export function buildSeed(nowDate: Date = new Date()): SeedData {
  const now = nowDate.toISOString();
  const ago = (days: number) => subDays(nowDate, days).toISOString();
  const lmpFor = (weeks: number) => isoDay(subWeeks(nowDate, weeks));
  const eddFor = (weeks: number) => isoDay(addDays(subWeeks(nowDate, weeks), 280));

  // 1) Fatema — 32 w, 3rd-trimester anemia + moderate diabetes risk.
  const fatemaLmp = lmpFor(32);
  const ayeshaDob = isoDay(subDays(nowDate, 920));
  // Ayesha's EPI doses were all given on their due dates.
  const allGiven = Object.fromEntries(
    epiStatus({ dob: ayeshaDob }, nowDate).map((d) => [d.dose.id, d.dueDate]),
  );
  const fatema: Patient = {
    id: "fatema-ayesha",
    mother: "মোছাঃ ফাতেমা বেগম",
    age: 28,
    weeks: 32,
    maternalStatus: "pregnant",
    lmp: fatemaLmp,
    edd: eddFor(32),
    baby: "শিশু আয়েশা",
    babyMonths: 30,
    activeChildId: "ayesha-1",
    children: [
      {
        id: "ayesha-1",
        name: "শিশু আয়েশা",
        dob: ayeshaDob,
        months: 30,
        sex: "female",
        birthWeightKg: 2.7,
        motherId: "fatema-ayesha",
        linkedPregnancyId: "preg-fatema-1",
        vaccinations: allGiven,
        createdAt: now,
      },
    ],
    bloodGroup: "B+",
    contact: "01700000001",
    emergencyContacts: {
      donors: [
        { name: "রহিম উদ্দিন (ভাই)", phone: "01700000011", bloodGroup: "B+" },
        { name: "সালমা আক্তার (প্রতিবেশী)", phone: "01700000012", bloodGroup: "O+" },
      ],
      hospitalName: "উপজেলা স্বাস্থ্য কমপ্লেক্স, সাভার (C-section)",
      hospitalPhone: "01700000013",
    },
    programType: "brac_chw",
    facilityName: "BRAC CHW · Savar",
    medicalHistory: "২য় গর্ভাবস্থা; আগের প্রসব স্বাভাবিক।",
    createdAt: now,
  };

  // 2) Rabeya — postpartum, 6-week-old Tanvir due for EPI 6-week doses.
  const tanvirDob = isoDay(subWeeks(nowDate, 6));
  const rabeya: Patient = {
    id: "rabeya-tanvir",
    mother: "রাবেয়া খাতুন",
    age: 24,
    weeks: 0,
    maternalStatus: "postpartum",
    baby: "শিশু তানভীর",
    babyMonths: 1,
    activeChildId: "tanvir-1",
    children: [
      {
        id: "tanvir-1",
        name: "শিশু তানভীর",
        dob: tanvirDob,
        months: 1,
        sex: "male",
        birthWeightKg: 2.9,
        motherId: "rabeya-tanvir",
        linkedPregnancyId: "preg-rabeya-1",
        vaccinations: { birth: tanvirDob },
        createdAt: now,
      },
    ],
    deliveryHistory: [
      {
        id: "preg-rabeya-1",
        deliveredAt: tanvirDob,
        previousLmp: isoDay(subDays(subWeeks(nowDate, 6), 276)),
        previousEdd: isoDay(addDays(subWeeks(nowDate, 6), 4)),
        babyName: "শিশু তানভীর",
      },
    ],
    bloodGroup: "O+",
    contact: "01700000002",
    programType: "dghs_clinic",
    facilityName: "কমিউনিটি ক্লিনিক · ধামরাই",
    createdAt: now,
  };

  // 3) Sumaiya — RMG worker, 25 w, due for 24–28 w OGTT, healthy baseline.
  const sumaiya: Patient = {
    id: "sumaiya-rmg",
    mother: "সুমাইয়া আক্তার",
    age: 22,
    weeks: 25,
    maternalStatus: "pregnant",
    lmp: lmpFor(25),
    edd: eddFor(25),
    baby: "",
    babyMonths: 0,
    children: [],
    bloodGroup: "A+",
    contact: "01700000003",
    programType: "rmg_factory",
    facilityName: "RMG Factory Health Corner · Gazipur",
    medicalHistory: "গার্মেন্টস কর্মী; প্রথম গর্ভাবস্থা।",
    createdAt: now,
  };

  const pregnancies: PregnancyRecord[] = [
    { id: "preg-fatema-1", motherId: fatema.id, status: "delivered", deliveredAt: ayeshaDob, childIds: ["ayesha-1"], createdAt: now, updatedAt: now },
    { id: "preg-fatema-2", motherId: fatema.id, status: "active", lmp: fatema.lmp, edd: fatema.edd, childIds: [], createdAt: now, updatedAt: now },
    { id: "preg-rabeya-1", motherId: rabeya.id, status: "delivered", lmp: rabeya.deliveryHistory![0].previousLmp, edd: rabeya.deliveryHistory![0].previousEdd, deliveredAt: tanvirDob, childIds: ["tanvir-1"], createdAt: now, updatedAt: now },
    { id: "preg-sumaiya-1", motherId: sumaiya.id, status: "active", lmp: sumaiya.lmp, edd: sumaiya.edd, childIds: [], createdAt: now, updatedAt: now },
  ];

  const base = { demo: true, labs: [] as string[] };
  const screenings: Screening[] = [
    { ...base, id: "sample-anemia-old", patientId: fatema.id, module: "anemia", severity: "yellow", value: "10.4 g/dL", summary: "রক্তস্বল্পতার সম্ভাবনা", action: "CBC পরীক্ষা করান।", labs: ["CBC"], createdAt: ago(35), metrics: { hb: 10.4 } },
    { ...base, id: "sample-anemia", patientId: fatema.id, module: "anemia", severity: "yellow", value: "9.8 g/dL", summary: "রক্তস্বল্পতার সম্ভাবনা", action: "নিকটস্থ স্বাস্থ্যকেন্দ্রে CBC ও Hb-HPLC পরীক্ষা এবং গর্ভকালীন পরিচর্যার পরামর্শ নিন।", labs: ["CBC", "Hb-HPLC"], createdAt: ago(0.05), metrics: { hb: 9.8, ida_thal_flag: true } },
    { ...base, id: "sample-diabetes", patientId: fatema.id, module: "diabetes", severity: "yellow", value: "Moderate Risk", summary: "ডায়াবেটিসের মাঝারি ঝুঁকির সংকেত", action: "পরবর্তী সাক্ষাতে 75g OGTT পরীক্ষা করান। রক্তস্বল্পতা বা HbE থাকলে HbA1c নির্ভরযোগ্য নয়।", labs: ["75g OGTT"], createdAt: ago(1), metrics: { risk: "Moderate", hr: 84, hrv: 31 } },
    { ...base, id: "sample-breathing-old", patientId: rabeya.id, childId: "tanvir-1", module: "breathing", severity: "green", value: "52 BPM", summary: "শ্বাসের হার স্বাভাবিক সীমায়", action: "নিয়মিত খেয়াল রাখুন।", createdAt: ago(14), metrics: { rr: 52 } },
    { ...base, id: "sample-breathing", patientId: rabeya.id, childId: "tanvir-1", module: "breathing", severity: "green", value: "48 BPM", summary: "শ্বাসের হার স্বাভাবিক সীমায়", action: "নিয়মিত খেয়াল রাখুন।", createdAt: ago(2), metrics: { rr: 48 } },
    { ...base, id: "sample-anemia-rabeya", patientId: rabeya.id, module: "anemia", severity: "green", value: "12.3 g/dL", summary: "রক্তস্বল্পতার লক্ষণ কম", action: "আয়রন সমৃদ্ধ খাবার চালিয়ে যান।", createdAt: ago(3), metrics: { hb: 12.3 } },
    { ...base, id: "sample-anemia-sumaiya", patientId: sumaiya.id, module: "anemia", severity: "green", value: "11.9 g/dL", summary: "রক্তস্বল্পতার লক্ষণ কম", action: "নিয়মিত ANC চালিয়ে যান।", createdAt: ago(4), metrics: { hb: 11.9 } },
    { ...base, id: "sample-diabetes-sumaiya", patientId: sumaiya.id, module: "diabetes", severity: "green", value: "Low Risk", summary: "পালস সংকেতে ডায়াবেটিসের ঝুঁকি কম দেখা গেছে", action: "২৪–২৮ সপ্তাহে 75g OGTT পরীক্ষা করান।", createdAt: ago(4), metrics: { risk: "Low", hr: 78, hrv: 44 } },
  ];

  const labReports: LabReport[] = [
    { id: "lab-fatema-cbc", patientId: fatema.id, category: "anemia", testName: "CBC / Hemoglobin", testedAt: isoDay(subDays(nowDate, 34)), hb: 10.1, labName: "Savar Diagnostic Centre", source: "manual", verified: true, linkedScreeningId: "sample-anemia-old", researchConsent: false, createdAt: ago(34) },
  ];

  const vouchers: Voucher[] = [
    {
      id: "voucher-fatema-ogtt",
      code: "MN-OGTT-4821",
      patientId: fatema.id,
      screeningId: "sample-diabetes",
      test: "75g OGTT (HbA1c unreliable: anemia/HbE)",
      discountPct: 10,
      status: "upcoming",
      issuedAt: ago(1),
      expiresAt: addDays(nowDate, 30).toISOString(),
      history: [{ status: "upcoming", at: ago(1), note: "issued" }],
      updatedAt: ago(1),
    },
  ];

  return { patients: [fatema, rabeya, sumaiya], screenings, labReports, pregnancies, vouchers };
}

export async function seedDatabase() {
  const db = await openDatabase();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(
      ["patients", "screenings", "syncQueue", "labReports", "pregnancies", "vouchers"],
      "readwrite",
    );
    const count = tx.objectStore("patients").count();
    count.onsuccess = () => {
      if (count.result) return;
      const seed = buildSeed();
      const q = tx.objectStore("syncQueue");
      for (const p of seed.patients) {
        tx.objectStore("patients").put(p);
        q.put(queueEntry("patient", p.id, p.createdAt));
      }
      for (const s of seed.screenings) {
        tx.objectStore("screenings").put(s);
        q.put(queueEntry("screening", s.id, s.createdAt));
      }
      for (const l of seed.labReports) {
        tx.objectStore("labReports").put(l);
        q.put(queueEntry("labReport", l.id, l.createdAt));
      }
      for (const p of seed.pregnancies) {
        tx.objectStore("pregnancies").put(p);
        q.put(queueEntry("pregnancy", p.id, p.createdAt));
      }
      for (const v of seed.vouchers) {
        tx.objectStore("vouchers").put(v);
        q.put(queueEntry("voucher", v.id, v.issuedAt));
      }
    };
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error);
  });
}
