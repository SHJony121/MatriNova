import type { Patient, Screening, QueueItem } from "../types";
let database: Promise<IDBDatabase> | undefined;
export function openDatabase() {
  if (!database)
    database = new Promise<IDBDatabase>((resolve, reject) => {
      const request = indexedDB.open("matrinova", 1);
      request.onupgradeneeded = () => {
        for (const name of ["patients", "screenings", "syncQueue"])
          request.result.createObjectStore(name, { keyPath: "id" });
      };
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => {
        database = undefined;
        reject(request.error);
      };
      request.onblocked = () =>
        reject(
          new Error("Close other MatriNova tabs to update local storage."),
        );
    });
  return database;
}
export async function all<T>(store: string): Promise<T[]> {
  const db = await openDatabase();
  return new Promise((resolve, reject) => {
    const req = db.transaction(store).objectStore(store).getAll();
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}
async function write(records: { store: string; value: unknown }[]) {
  const db = await openDatabase();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(
      [...new Set(records.map((r) => r.store))],
      "readwrite",
    );
    for (const record of records)
      tx.objectStore(record.store).put(record.value);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error);
  });
}
export const putPatient = (patient: Patient) =>
  write([{ store: "patients", value: patient }]);
export const saveScreening = ({
  debug_overlay: _overlay,
  ...screening
}: Screening) =>
  write([
    { store: "screenings", value: screening },
    {
      store: "syncQueue",
      value: {
        id: screening.id,
        screeningId: screening.id,
        createdAt: screening.createdAt,
        status: "pending",
      } satisfies QueueItem,
    },
  ]);
export async function seedDatabase() {
  const db = await openDatabase();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(
      ["patients", "screenings", "syncQueue"],
      "readwrite",
    );
    const count = tx.objectStore("patients").count();
    count.onsuccess = () => {
      if (count.result) return;
      const now = Date.now();
      const patient: Patient = {
        id: "fatema-ayesha",
        mother: "মোছাঃ ফাতেমা বেগম",
        age: 28,
        weeks: 32,
        baby: "শিশু আয়েশা",
        babyMonths: 4,
        createdAt: new Date(now).toISOString(),
      };
      tx.objectStore("patients").put(patient);
      const samples: Screening[] = [
        {
          id: "sample-anemia",
          patientId: patient.id,
          module: "anemia",
          severity: "yellow",
          value: "9.8 g/dL",
          summary: "রক্তস্বল্পতার সম্ভাবনা",
          action:
            "নিকটস্থ স্বাস্থ্যকেন্দ্রে CBC পরীক্ষা ও গর্ভকালীন পরিচর্যার পরামর্শ নিন।",
          labs: ["CBC"],
          createdAt: new Date(now - 3600000).toISOString(),
          demo: true,
          metrics: { hb: 9.8 },
        },
        {
          id: "sample-diabetes",
          patientId: patient.id,
          module: "diabetes",
          severity: "green",
          value: "Low Risk",
          summary: "ডায়াবেটিসের ঝুঁকি কম",
          action: "নিয়মিত গর্ভকালীন পরীক্ষা চালিয়ে যান। এই ডেমো ফল রোগ নির্ণয় নয়।",
          labs: [],
          createdAt: new Date(now - 86400000).toISOString(),
          demo: true,
          metrics: { hr: 76, hrv: 42 },
        },
      ];
      for (const s of samples) {
        tx.objectStore("screenings").put(s);
        tx.objectStore("syncQueue").put({
          id: s.id,
          screeningId: s.id,
          createdAt: s.createdAt,
          status: "pending",
        });
      }
    };
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error);
  });
}
