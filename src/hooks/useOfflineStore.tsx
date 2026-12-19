import {
  createContext,
  useContext,
  useState,
  useEffect,
  useCallback,
  useMemo,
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
} from "../services/offlineStore";
import {
  getPatientChildren,
  resolveActivePatient,
} from "../services/careCalculations";
import type {
  ChildProfile,
  FollowUp,
  LabReport,
  Patient,
  QueueItem,
  Screening,
} from "../types";

function useStoreState() {
  const [patients, setPatients] = useState<Patient[]>([]),
    [screenings, setScreenings] = useState<Screening[]>([]),
    [labReports, setLabReports] = useState<LabReport[]>([]),
    [followUps, setFollowUps] = useState<FollowUp[]>([]),
    [pending, setPending] = useState(0),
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
    const [p, s, q, l, f] = await Promise.all([
      all<Patient>("patients"),
      all<Screening>("screenings"),
      all<QueueItem>("syncQueue"),
      all<LabReport>("labReports"),
      all<FollowUp>("followUps"),
    ]);
    setPatients(p);
    setScreenings(s.sort((a, b) => b.createdAt.localeCompare(a.createdAt)));
    setLabReports(l.sort((a, b) => b.testedAt.localeCompare(a.testedAt)));
    setFollowUps(f.sort((a, b) => a.scheduledAt.localeCompare(b.scheduledAt)));
    setPending(q.length);
  }, []);

  useEffect(() => {
    seedDatabase()
      .then(refresh)
      .then(() => setReady(true))
      .catch(() =>
        setError(
          "ফোনে তথ্য সংরক্ষণ করা যাচ্ছে না। ব্রাউজারের স্টোরেজ অনুমতি পরীক্ষা করুন।",
        ),
      );
    const on = () => setOnline(true),
      off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, [refresh]);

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
    newborn?: { name: string; dob: string },
  ) => {
    const target = patients.find((p) => p.id === patientId);
    if (!target) return;
    const existingChildren = getPatientChildren(target);
    const nextChildren = [...existingChildren];
    let babyName = target.baby;
    let babyMonths = target.babyMonths;
    let activeChildId = target.activeChildId;

    if (newborn && newborn.name.trim()) {
      const child: ChildProfile = {
        id: crypto.randomUUID(),
        name: newborn.name.trim(),
        dob: newborn.dob || undefined,
        months: 0,
        createdAt: new Date().toISOString(),
      };
      nextChildren.push(child);
      babyName = child.name;
      babyMonths = 0;
      activeChildId = child.id;
    }

    const history = target.deliveryHistory || [];
    await putPatient({
      ...target,
      maternalStatus: "postpartum",
      weeks: 0,
      baby: babyName,
      babyMonths,
      activeChildId,
      children: nextChildren,
      deliveryHistory: [
        ...history,
        {
          id: crypto.randomUUID(),
          deliveredAt:
            newborn?.dob || new Date().toISOString().slice(0, 10),
          previousLmp: target.lmp,
          previousEdd: target.edd,
          babyName: newborn?.name.trim() || undefined,
        },
      ],
    });
    await refresh();
  };

  return {
    patients,
    screenings,
    labReports,
    followUps,
    pending,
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
