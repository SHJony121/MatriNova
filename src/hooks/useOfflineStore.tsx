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
  putPatient,
  saveScreening,
  putLabReport,
  deleteLabReport,
  putFollowUp,
  deleteFollowUp,
  putPregnancy,
  putVoucher,
} from "../services/offlineStore";
import { getLastSync, pullRecords, pushChanges, queueStats } from "../services/syncService";
import { ApiError } from "../services/http";
import { useLanguage } from "./useLanguage";
import { useUser } from "./useSession";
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

const REFRESH_MS = 60000;

function useStoreState() {
  const user = useUser();
  /** A mother may add home checks. Everything else in her record is changed by her health worker. */
  const readOnly = user.role !== "health_worker";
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
    [notice, setNotice] = useState(""),
    [maintenance, setMaintenance] = useState(""),
    [careWorker, setCareWorker] = useState<{ name: string; facility: string | null } | null>(null),
    [withAccount, setWithAccount] = useState<string[]>([]),
    /** A mother's choice of child, kept off the record she cannot edit. */
    [childChoice, setChildChoice] = useState(""),
    [ready, setReady] = useState(false);

  const [activeId, setActiveId] = useState(
    () => localStorage.getItem("matrinova-patient") || "",
  );
  const { bangla, setBangla } = useLanguage();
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

  const running = useRef<Promise<boolean> | null>(null);
  /** Send what is waiting, then take the server's copy. Resolves to whether both worked. */
  const runSync = useCallback(
    (force = true) => {
      if (running.current) return running.current;
      const work = async () => {
        setSyncing(true);
        try {
          const sent = await pushChanges({ force });
          if (sent.refused)
            setNotice(
              readOnly
                ? "পরীক্ষার ফলটি রাখা যায়নি। স্বাস্থ্যকর্মীকে জানান। A result was not kept. Please tell your health worker."
                : "কিছু পরিবর্তন রাখা যায়নি, কারণ পরিবারটি আর আপনার তালিকায় নেই। Some changes were not kept because the family is no longer on your list.",
            );
          else if (sent.conflicts)
            setNotice(
              "অন্য ডিভাইসে আগে বদলানো হয়েছিল, তাই নতুন তথ্যটি রাখা হয়েছে। Another device changed this record first, so that version was kept.",
            );
          const records = await pullRecords();
          setCareWorker(records.careWorker);
          setWithAccount(records.withAccount);
          setSyncError("");
          setMaintenance("");
          setLastSync(getLastSync());
          return true;
        } catch (e) {
          if (e instanceof ApiError && e.code === "maintenance") setMaintenance(e.message);
          else setSyncError((e as Error).message);
          return false;
        } finally {
          setSyncing(false);
          await refresh().catch(() => undefined);
        }
      };
      running.current = work().finally(() => {
        running.current = null;
      });
      return running.current;
    },
    [refresh, readOnly],
  );

  useEffect(() => {
    let open = true;
    (async () => {
      try {
        const saved = await all<Patient>("patients");
        await refresh();
        // Show what this device already has at once; a new device waits for the server.
        if (saved.length) setReady(true);
      } catch {
        setError(
          "ফোনে তথ্য সংরক্ষণ করা যাচ্ছে না। ব্রাউজারের স্টোরেজ অনুমতি পরীক্ষা করুন। This browser does not allow local storage.",
        );
        return;
      }
      await runSync(false);
      if (open) setReady(true);
    })();
    const on = () => {
        setOnline(true);
        void runSync(false);
      },
      off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    // Picks up redeemed vouchers, moved families and failed uploads while the app is open.
    const timer = window.setInterval(() => {
      if (navigator.onLine && document.visibilityState === "visible") void runSync(false);
    }, REFRESH_MS);
    return () => {
      open = false;
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
      window.clearInterval(timer);
    };
  }, [refresh, runSync]);

  /** Save here first, then send straight away when there is a connection. */
  const changed = async () => {
    await refresh();
    if (navigator.onLine) void (running.current ?? Promise.resolve()).then(() => runSync(false));
  };

  const selectPatient = (id: string) => {
    setActiveId(id);
    localStorage.setItem("matrinova-patient", id);
  };

  const rawActive = useMemo(() => {
    const found = patients.find((p) => p.id === activeId) || patients[0];
    return found && childChoice ? { ...found, activeChildId: childChoice } : found;
  }, [patients, activeId, childChoice]);

  const active = useMemo(
    () => (rawActive ? resolveActivePatient(rawActive) : rawActive),
    [rawActive],
  );

  const updatePatient = async (p: Patient) => {
    await putPatient(p);
    await changed();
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
    await changed();
  };

  const selectChild = async (patientId: string, childId: string) => {
    const target = patients.find((p) => p.id === patientId);
    if (!target) return;
    const existing = getPatientChildren(target);
    const chosen = existing.find((c) => c.id === childId);
    if (!chosen) return;
    if (readOnly) return setChildChoice(chosen.id);
    await putPatient({
      ...target,
      baby: chosen.name,
      babyMonths: chosen.months,
      activeChildId: chosen.id,
      children: existing,
    });
    await changed();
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
    await changed();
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
    await changed();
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
    await changed();
  };

  const saveVoucher = async (v: Voucher) => {
    await putVoucher(v);
    await changed();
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
    readOnly,
    notice,
    dismissNotice: () => setNotice(""),
    maintenance,
    careWorker,
    withAccount,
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
    setBangla,
    setDemo: (v: boolean) => {
      setDemo(v);
      localStorage.setItem("matrinova-demo", String(v));
    },
    addPatient: async (p: Patient) => {
      await putPatient(p);
      await changed();
      selectPatient(p.id);
    },
    updatePatient,
    addChildToPatient,
    selectChild,
    transitionToPostpartum,
    save: async (s: Screening) => {
      await saveScreening({ ...s, doneBy: readOnly ? "mother" : "health_worker" });
      await changed();
    },
    saveLabReport: async (report: LabReport) => {
      await putLabReport(report);
      await changed();
    },
    removeLabReport: async (id: string) => {
      await deleteLabReport(id);
      await changed();
    },
    saveFollowUp: async (followUp: FollowUp) => {
      await putFollowUp(followUp);
      await changed();
    },
    removeFollowUp: async (id: string) => {
      await deleteFollowUp(id);
      await changed();
    },
  };
}

type Store = ReturnType<typeof useStoreState>;
const Context = createContext<Store | null>(null);
export function StoreProvider({ children }: { children: ReactNode }) {
  const value = useStoreState();
  return <Context.Provider value={value}>{children}</Context.Provider>;
}
/** Records of the signed-in health worker or mother. Admin and lab screens do not have a store. */
export function useOfflineStore() {
  const store = useContext(Context);
  if (!store) throw new Error("Missing StoreProvider");
  return store;
}
