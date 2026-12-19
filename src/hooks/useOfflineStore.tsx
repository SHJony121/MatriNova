import {
  createContext,
  useContext,
  useState,
  useEffect,
  useCallback,
  useMemo,
  useRef,
  type ReactNode,
} from "react";
import {
  all,
  seedDatabase,
  putPatient,
  saveScreening,
  putLabReport,
  deleteLabReport,
  putFollowUp,
  deleteFollowUp,
  deleteScreening,
  deletePatientCascade,
  putPregnancy,
  putVoucher,
} from "../services/offlineStore";
import {
  SyncError,
  getLastSync,
  queueStats,
  refreshVouchers,
  syncNow,
} from "../services/syncService";
import { activePregnancy, applyDelivery } from "../services/careSchedule";
import {
  getPatientChildren,
  resolveActivePatient,
} from "../services/careCalculations";
import type {
  ChildProfile,
  FollowUp,
  LabReport,
  Patient,
  PregnancyRecord,
  Screening,
  Voucher,
} from "../types";

function useStoreState() {
  const [patients, setPatients] = useState<Patient[]>([]),
    [screenings, setScreenings] = useState<Screening[]>([]),
    [labReports, setLabReports] = useState<LabReport[]>([]),
    [followUps, setFollowUps] = useState<FollowUp[]>([]),
    [pregnancies, setPregnancies] = useState<PregnancyRecord[]>([]),
    [vouchers, setVouchers] = useState<Voucher[]>([]),
    [pending, setPending] = useState(0),
    [failed, setFailed] = useState(0),
    [syncing, setSyncing] = useState(false),
    [syncError, setSyncError] = useState(""),
    [lastSync, setLastSync] = useState(getLastSync),
    [error, setError] = useState(""),
    [ready, setReady] = useState(false);

  const [activeId, setActiveId] = useState(
    () => localStorage.getItem("matrinova-patient") || "fatema-ayesha",
  );
  const [bangla, setBangla] = useState(
    () => localStorage.getItem("matrinova-bangla") === "true",
  );
  const [demo, setDemo] = useState(() =>
    localStorage.getItem("matrinova-demo") !== null
      ? localStorage.getItem("matrinova-demo") === "true"
      : import.meta.env.VITE_DEMO_MODE !== "false",
  );
  const [online, setOnline] = useState(navigator.onLine);

  const refresh = useCallback(async () => {
    const [p, s, q, l, f, pr, v] = await Promise.all([
      all<Patient>("patients"),
      all<Screening>("screenings"),
      queueStats(),
      all<LabReport>("labReports"),
      all<FollowUp>("followUps"),
      all<PregnancyRecord>("pregnancies"),
      all<Voucher>("vouchers"),
    ]);
    setPregnancies(pr);
    setVouchers(v.sort((a, b) => b.issuedAt.localeCompare(a.issuedAt)));
    setFailed(q.failed);
    setPatients(p);
    setScreenings(s.sort((a, b) => b.createdAt.localeCompare(a.createdAt)));
    setLabReports(l.sort((a, b) => b.testedAt.localeCompare(a.testedAt)));
    setFollowUps(f.sort((a, b) => a.scheduledAt.localeCompare(b.scheduledAt)));
    setPending(q.pending + q.failed);
  }, []);

  const syncLock = useRef(false);
  const runSync = useCallback(
    async (force = true) => {
      if (syncLock.current) return;
      syncLock.current = true;
      setSyncing(true);
      try {
        await syncNow({ force });
        await refreshVouchers();
        setSyncError("");
        setLastSync(getLastSync());
      } catch (e) {
        setSyncError(
          e instanceof SyncError ? `${e.bn} · ${e.message}` : (e as Error).message,
        );
      } finally {
        syncLock.current = false;
        setSyncing(false);
        await refresh();
      }
    },
    [refresh],
  );

  useEffect(() => {
    seedDatabase()
      .then(refresh)
      .then(() => setReady(true))
      .catch(() =>
        setError(
          "ফোনে তথ্য সংরক্ষণ করা যাচ্ছে না। ব্রাউজারের স্টোরেজ অনুমতি পরীক্ষা করুন।",
        ),
      );
    const on = () => {
        setOnline(true);
        void runSync(false);
      },
      off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, [refresh, runSync]);

  // Retry failed items with exponential backoff while the app is open.
  useEffect(() => {
    if (!online || !failed) return;
    const t = window.setInterval(() => void runSync(false), 30000);
    return () => window.clearInterval(t);
  }, [online, failed, runSync]);

  const selectPatient = (id: string) => {
    setActiveId(id);
    localStorage.setItem("matrinova-patient", id);
  };

  const rawActive = useMemo(
    () => patients.find((p) => p.id === activeId) || patients[0],
    [patients, activeId],
  );

  const active = useMemo(
    () => (rawActive ? resolveActivePatient(rawActive) : rawActive),
    [rawActive],
  );

  const updatePatient = async (p: Patient) => {
    await putPatient(p);
    await refresh();
  };

  const addChildToPatient = async (
    patientId: string,
    child: Omit<ChildProfile, "id" | "createdAt">,
  ) => {
    const target = patients.find((p) => p.id === patientId);
    if (!target) return;
    const existing = getPatientChildren(target);
    const newChild: ChildProfile = {
      ...child,
      id: crypto.randomUUID(),
      createdAt: new Date().toISOString(),
    };
    await putPatient({
      ...target,
      baby: newChild.name,
      babyMonths: newChild.months,
      activeChildId: newChild.id,
      children: [...existing, newChild],
    });
    await refresh();
  };

  const selectChild = async (patientId: string, childId: string) => {
    const target = patients.find((p) => p.id === patientId);
    if (!target) return;
    const existing = getPatientChildren(target);
    const chosen = existing.find((c) => c.id === childId);
    if (!chosen) return;
    await putPatient({
      ...target,
      baby: chosen.name,
      babyMonths: chosen.months,
      activeChildId: chosen.id,
      children: existing,
    });
    await refresh();
  };

  const transitionToPostpartum = async (
    patientId: string,
    newborn?: {
      name: string;
      dob: string;
      sex?: ChildProfile["sex"];
      birthWeightKg?: number;
    },
    patch: Partial<Patient> = {},
  ) => {
    const target = patients.find((p) => p.id === patientId);
    if (!target) return;
    const { patient, pregnancy } = applyDelivery(
      { ...target, ...patch, children: getPatientChildren(target) },
      pregnancies,
      newborn ? { ...newborn, id: crypto.randomUUID() } : undefined,
    );
    await putPregnancy(pregnancy);
    await putPatient(patient);
    await refresh();
  };

  /** Update mother profile; starting a new pregnancy opens a new PregnancyRecord. */
  const updateMotherProfile = async (next: Patient) => {
    const nowIso = new Date().toISOString();
    const current = activePregnancy(pregnancies, next.id);
    if (next.maternalStatus !== "pregnant" && current) {
      // Pregnancy ended without a recorded delivery: close it, never delete it.
      await putPregnancy({ ...current, status: "ended" });
    }
    if (next.maternalStatus === "pregnant") {
      await putPregnancy(
        current
          ? { ...current, lmp: next.lmp, edd: next.edd }
          : {
              id: crypto.randomUUID(),
              motherId: next.id,
              status: "active",
              lmp: next.lmp,
              edd: next.edd,
              childIds: [],
              createdAt: nowIso,
              updatedAt: nowIso,
            },
      );
    }
    await putPatient(next);
    await refresh();
  };

  const setVaccination = async (
    patientId: string,
    childId: string,
    doseId: string,
    givenAt: string | null,
  ) => {
    const target = patients.find((p) => p.id === patientId);
    if (!target) return;
    const children = getPatientChildren(target).map((c) => {
      if (c.id !== childId) return c;
      const vaccinations = { ...(c.vaccinations ?? {}) };
      if (givenAt) vaccinations[doseId] = givenAt;
      else delete vaccinations[doseId];
      return { ...c, vaccinations };
    });
    await putPatient({ ...target, children });
    await refresh();
  };

  const saveVoucher = async (v: Voucher) => {
    await putVoucher(v);
    await refresh();
  };

  return {
    patients,
    screenings,
    labReports,
    followUps,
    pregnancies,
    vouchers,
    pending,
    failed,
    syncing,
    syncError,
    lastSync,
    syncNow: () => runSync(true),
    refresh,
    updateMotherProfile,
    setVaccination,
    saveVoucher,
    ready,
    error,
    online,
    bangla,
    demo,
    active,
    rawActive,
    selectPatient,
    setBangla: (v: boolean) => {
      setBangla(v);
      localStorage.setItem("matrinova-bangla", String(v));
    },
    setDemo: (v: boolean) => {
      setDemo(v);
      localStorage.setItem("matrinova-demo", String(v));
    },
    addPatient: async (p: Patient) => {
      await putPatient(p);
      await refresh();
      selectPatient(p.id);
    },
    updatePatient,
    addChildToPatient,
    selectChild,
    transitionToPostpartum,
    save: async (s: Screening) => {
      const activeChild = rawActive ? getPatientChildren(rawActive).find(
        (c) => c.id === rawActive.activeChildId,
      ) : undefined;
      await saveScreening(
        s.module === "breathing" && !s.childId && activeChild
          ? { ...s, childId: activeChild.id }
          : s,
      );
      await refresh();
    },
    removeScreening: async (id: string) => {
      await deleteScreening(id);
      await refresh();
    },
    saveLabReport: async (report: LabReport) => {
      await putLabReport(report);
      await refresh();
    },
    removeLabReport: async (id: string) => {
      await deleteLabReport(id);
      await refresh();
    },
    saveFollowUp: async (followUp: FollowUp) => {
      await putFollowUp(followUp);
      await refresh();
    },
    removeFollowUp: async (id: string) => {
      await deleteFollowUp(id);
      await refresh();
    },
    deleteFamilyData: async (patientId: string) => {
      await deletePatientCascade(patientId);
      const remaining = patients.filter((p) => p.id !== patientId);
      if (!remaining.length) {
        await seedDatabase();
      }
      await refresh();
      if (remaining.length && activeId === patientId) {
        selectPatient(remaining[0].id);
      } else if (!remaining.length) {
        selectPatient("fatema-ayesha");
      }
    },
  };
}

type Store = ReturnType<typeof useStoreState>;
const Context = createContext<Store | null>(null);
export function StoreProvider({ children }: { children: ReactNode }) {
  const value = useStoreState();
  return <Context.Provider value={value}>{children}</Context.Provider>;
}
export function useOfflineStore() {
  const store = useContext(Context);
  if (!store) throw new Error("Missing StoreProvider");
  return store;
}
