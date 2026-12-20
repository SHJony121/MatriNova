import { useState } from "react";
import { ArrowLeftRight, Baby, Plus, Check, UserRound, HeartPulse } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import {
  computeChildAgeMonths,
  computeEddFromLmp,
  computePregnancyMetrics,
  getMaternalStatus,
  getPatientChildren,
} from "../../services/careCalculations";
import type { ChildProfile, MaternalStatus } from "../../types";
import { Modal, En, ErrorBox } from "../layout/UI";
import banner from "../../assets/mother-child.webp";
import { PregnancyDashboard } from "./PregnancyDashboard";

const maternalLabels: Record<MaternalStatus, string> = {
  pregnant: "গর্ভবতী মা",
  postpartum: "প্রসবোত্তর মা",
  non_pregnant: "মা (গর্ভবতী নন)",
};

export function PatientCard({ withBanner = false }: { withBanner?: boolean }) {
  const { active, readOnly } = useOfflineStore();
  const [open, setOpen] = useState(false);
  const preg = computePregnancyMetrics(active);
  const children = getPatientChildren(active);

  return (
    <>
      <article className="patient-card">
        {withBanner && <img className="profile-banner" src={banner} alt="মা ও শিশুর যত্ন" />}
        <div className="patient-body">
          <div className="patient-identity">
            <div className="patient-details">
              <h2>
                {active.mother} ({active.age.toLocaleString("bn-BD")})
              </h2>
              {active.baby && (
                <p className="baby-line">
                  <Baby size={14} />
                  <span>
                    {active.baby}
                    {active.baby !== "আসন্ন শিশু" && ` (${active.babyMonths.toLocaleString("bn-BD")} মাস)`}
                    {children.length > 1 && ` +${(children.length - 1).toLocaleString("bn-BD")}`}
                  </span>
                </p>
              )}
              {!preg.isPregnant && <p>{maternalLabels[preg.status]}</p>}
              {!withBanner && preg.isPregnant && <p>{preg.weeks.toLocaleString("bn-BD")} সপ্তাহ</p>}
            </div>
            {(!readOnly || children.length > 1) && (
              <button type="button" className="switch-patient" onClick={() => setOpen(true)}>
                <ArrowLeftRight size={16} />
                <span>বদলান<En>Switch</En></span>
              </button>
            )}
          </div>
          {withBanner && <PregnancyDashboard pregnancy={preg} />}
        </div>
      </article>
      {open && (
        <Modal title={readOnly ? "শিশু নির্বাচন" : "মা ও শিশু নির্বাচন"} onClose={() => setOpen(false)}>
          <PatientManager onSelect={() => setOpen(false)} />
        </Modal>
      )}
    </>
  );
}

export function PatientManager({ onSelect }: { onSelect?: () => void }) {
  const store = useOfflineStore();
  const [adding, setAdding] = useState(false),
    [addingChild, setAddingChild] = useState(false),
    [delivering, setDelivering] = useState(false),
    [maternalStatus, setMaternalStatus] = useState<MaternalStatus>("pregnant"),
    [lmp, setLmp] = useState(""),
    [weeksVal, setWeeksVal] = useState("24"),
    [edd, setEdd] = useState(""),
    [childDob, setChildDob] = useState(""),
    [childMonths, setChildMonths] = useState("4"),
    [newChildName, setNewChildName] = useState(""),
    [newChildDob, setNewChildDob] = useState(""),
    [newChildMonths, setNewChildMonths] = useState("0"),
    [newbornName, setNewbornName] = useState(""),
    [newbornSex, setNewbornSex] = useState<"" | "male" | "female">(""),
    [newbornWeight, setNewbornWeight] = useState(""),
    [newbornDob, setNewbornDob] = useState(() => new Date().toISOString().slice(0, 10)),
    [error, setError] = useState(""),
    [saving, setSaving] = useState(false);

  const activeChildren = store.active ? getPatientChildren(store.active) : [];
  const activeStatus = store.active ? getMaternalStatus(store.active) : "non_pregnant";

  return (
    <>
      <div className="patient-list" hidden={store.readOnly}>
        {store.patients.map((p) => {
          const st = getMaternalStatus(p);
          const kids = getPatientChildren(p);
          return (
            <button
              type="button"
              key={p.id}
              className={`patient-option ${store.active?.id === p.id ? "selected" : ""}`}
              onClick={() => {
                store.selectPatient(p.id);
                onSelect?.();
              }}
            >
              <UserRound />
              <span>
                <strong>{p.mother}</strong>
                <small>
                  {maternalLabels[st]} · {p.baby || "শিশু নেই"}
                  {p.baby && p.baby !== "আসন্ন শিশু" ? ` • ${p.babyMonths.toLocaleString("bn-BD")} মাস` : ""}
                  {kids.length > 1 ? ` (${kids.length} সন্তান)` : ""}
                </small>
              </span>
              {store.active?.id === p.id && <Check size={18} />}
            </button>
          );
        })}
      </div>

      {activeChildren.length > 1 && !adding && (
        <div className="child-switcher-box">
          {!store.readOnly && <span className="eyebrow">শিশু নির্বাচন</span>}
          <div className="child-pill-row">
            {activeChildren.map((c) => (
              <button
                type="button"
                key={c.id}
                className={`child-pill ${store.active.activeChildId === c.id ? "active" : ""}`}
                onClick={async () => {
                  await store.selectChild(store.active.id, c.id);
                  onSelect?.();
                }}
              >
                <Baby size={14} />
                <span>
                  {c.name} ({computeChildAgeMonths(c)} মাস)
                </span>
              </button>
            ))}
          </div>
        </div>
      )}

      {!store.readOnly && !adding && !addingChild && !delivering && (
        <div className="patient-action-stack">
          <button type="button" className="button secondary full" onClick={() => setAdding(true)}>
            <Plus size={18} />
            নতুন মা ও শিশু যোগ করুন
          </button>
          {store.active && (
            <button
              type="button"
              className="button subtle full"
              onClick={() => {
                setError("");
                setAddingChild(true);
              }}
            >
              <Baby size={17} />
              সন্তান যোগ করুন
            </button>
          )}
          {activeStatus === "pregnant" && (
            <button
              type="button"
              className="button subtle full"
              onClick={() => {
                setError("");
                setDelivering(true);
              }}
            >
              <HeartPulse size={17} />
              প্রসবের তথ্য দিন
            </button>
          )}
        </div>
      )}

      {addingChild && (
        <form
          className="form-stack clinical-form"
          onSubmit={async (e) => {
            e.preventDefault();
            setError("");
            const name = newChildName.trim();
            const months = newChildDob
              ? computeChildAgeMonths({ dob: newChildDob, months: 0 })
              : Number(newChildMonths);
            if (!name) {
              setError("সন্তানের নাম লিখুন।");
              return;
            }
            if (Number.isNaN(months) || months < 0 || months > 59) {
              setError("শিশুর বয়স ০–৫৯ মাসের মধ্যে দিন।");
              return;
            }
            setSaving(true);
            try {
              await store.addChildToPatient(store.active.id, {
                name,
                dob: newChildDob || undefined,
                months,
              });
              setNewChildName("");
              setNewChildDob("");
              setNewChildMonths("0");
              setAddingChild(false);
              onSelect?.();
            } catch {
              setError("সন্তানের প্রোফাইল যোগ করা যায়নি।");
            } finally {
              setSaving(false);
            }
          }}
        >
          <label>
            নতুন সন্তানের নাম
            <input
              required
              maxLength={100}
              value={newChildName}
              onChange={(e) => setNewChildName(e.target.value)}
            />
          </label>
          <div className="form-grid">
            <label>
              জন্মতারিখ (ঐচ্ছিক)
              <input
                type="date"
                value={newChildDob}
                onChange={(e) => {
                  const v = e.target.value;
                  setNewChildDob(v);
                  if (v) {
                    setNewChildMonths(String(computeChildAgeMonths({ dob: v, months: 0 })));
                  }
                }}
              />
            </label>
            <label>
              বয়স (মাস)
              <input
                type="number"
                min="0"
                max="59"
                value={newChildMonths}
                onChange={(e) => setNewChildMonths(e.target.value)}
              />
            </label>
          </div>
          <ErrorBox>{error}</ErrorBox>
          <button type="submit" className="button full" disabled={saving}>
            {saving ? "সংরক্ষণ হচ্ছে…" : "সন্তান সংরক্ষণ করুন"}
          </button>
          <button type="button" className="button subtle full" onClick={() => setAddingChild(false)}>
            বাতিল করুন
          </button>
        </form>
      )}

      {delivering && (
        <form
          className="form-stack clinical-form"
          onSubmit={async (e) => {
            e.preventDefault();
            setSaving(true);
            try {
              await store.transitionToPostpartum(store.active.id, {
                name: newbornName.trim(),
                dob: newbornDob,
                sex: newbornSex || undefined,
                birthWeightKg: newbornWeight && Number(newbornWeight) > 0 ? Number(newbornWeight) : undefined,
              });
              setNewbornName("");
              setDelivering(false);
              onSelect?.();
            } catch {
              setError("প্রোফাইল আপডেট করা যায়নি।");
            } finally {
              setSaving(false);
            }
          }}
        >
          <p className="small-note">মায়ের অবস্থা প্রসবোত্তর হবে। আগের তথ্য সংরক্ষিত থাকবে।</p>
          <label>
            নবজাতকের নাম (ঐচ্ছিক)
            <input
              maxLength={100}
              placeholder="যেমন: শিশু রাফি"
              value={newbornName}
              onChange={(e) => setNewbornName(e.target.value)}
            />
          </label>
          <label>
            জন্মতারিখ
            <input type="date" value={newbornDob} onChange={(e) => setNewbornDob(e.target.value)} />
          </label>
          <div className="form-grid">
            <label>
              লিঙ্গ
              <select
                value={newbornSex}
                onChange={(e) => setNewbornSex(e.target.value as "" | "male" | "female")}
              >
                <option value="">—</option>
                <option value="male">ছেলে</option>
                <option value="female">মেয়ে</option>
              </select>
            </label>
            <label>
              জন্ম ওজন (kg)
              <input
                type="number"
                step="0.1"
                min="0.5"
                max="6"
                inputMode="decimal"
                value={newbornWeight}
                onChange={(e) => setNewbornWeight(e.target.value)}
              />
            </label>
          </div>
          <ErrorBox>{error}</ErrorBox>
          <button type="submit" className="button full" disabled={saving}>
            {saving ? "রূপান্তর হচ্ছে…" : "প্রসবের তথ্য সংরক্ষণ করুন"}
          </button>
          <button type="button" className="button subtle full" onClick={() => setDelivering(false)}>
            বাতিল করুন
          </button>
        </form>
      )}

      {adding && (
        <form
          className="form-stack clinical-form"
          onSubmit={async (e) => {
            e.preventDefault();
            setError("");
            const data = new FormData(e.currentTarget);
            const mother = String(data.get("mother") || "").trim();
            const baby = String(data.get("baby") || "").trim();
            const age = Number(data.get("age"));
            const weeks = maternalStatus === "pregnant" ? Number(data.get("weeks")) : 0;
            const babyMonths = Number(data.get("months"));
            const medicalHistory = String(data.get("history") || "").trim();
            const nextAppt = String(data.get("nextAppt") || "").trim();

            if (!mother) {
              setError("মায়ের নাম লিখুন।");
              return;
            }
            if (!baby && maternalStatus !== "pregnant") {
              setError("মা এবং শিশুর নাম লিখুন।");
              return;
            }
            if (
              Number.isNaN(age) ||
              age < 10 ||
              age > 65 ||
              Number.isNaN(weeks) ||
              weeks < 0 ||
              weeks > 42 ||
              Number.isNaN(babyMonths) ||
              babyMonths < 0 ||
              babyMonths > 59
            ) {
              setError("বয়স ও সপ্তাহ সঠিক সীমার মধ্যে দিন।");
              return;
            }

            setSaving(true);
            try {
              const nowIso = new Date().toISOString();
              const patientId = crypto.randomUUID();
              const resolvedBaby = baby || "আসন্ন শিশু";
              const initialChild: ChildProfile = {
                id: crypto.randomUUID(),
                name: resolvedBaby,
                dob: childDob || undefined,
                months: babyMonths,
                createdAt: nowIso,
              };
              await store.addPatient({
                id: patientId,
                mother,
                baby: resolvedBaby,
                age,
                weeks,
                babyMonths,
                maternalStatus,
                lmp: maternalStatus === "pregnant" && lmp ? lmp : undefined,
                edd:
                  maternalStatus === "pregnant" && (edd || lmp) ? edd || computeEddFromLmp(lmp) : undefined,
                medicalHistory: medicalHistory || undefined,
                activeChildId: initialChild.id,
                children: baby ? [initialChild] : [],
                createdAt: nowIso,
              });
              if (nextAppt) {
                await store.saveFollowUp({
                  id: crypto.randomUUID(),
                  patientId,
                  title: "ডাক্তার সাক্ষাৎ / ANC চেকআপ",
                  kind: maternalStatus === "pregnant" ? "anc" : "doctor",
                  scheduledAt: `${nextAppt}T10:00`,
                  status: "upcoming",
                  notes: medicalHistory || undefined,
                  createdAt: nowIso,
                });
              }
              setAdding(false);
              onSelect?.();
            } catch {
              setError("সংরক্ষণ করা যায়নি। আবার চেষ্টা করুন।");
            } finally {
              setSaving(false);
            }
          }}
        >
          <label>
            মায়ের অবস্থা
            <select
              value={maternalStatus}
              onChange={(e) => {
                const next = e.target.value as MaternalStatus;
                setMaternalStatus(next);
                if (next !== "pregnant") setWeeksVal("0");
                else if (weeksVal === "0") setWeeksVal("24");
              }}
            >
              <option value="pregnant">গর্ভবতী</option>
              <option value="postpartum">প্রসবোত্তর</option>
              <option value="non_pregnant">গর্ভবতী নন</option>
            </select>
          </label>
          <label>
            মায়ের নাম
            <input name="mother" required maxLength={100} pattern=".*\S.*" />
          </label>
          <div className="form-grid">
            <label>
              বয়স (বছর)
              <input name="age" type="number" min="10" max="65" defaultValue="28" required />
            </label>
            <label>
              গর্ভকাল (সপ্তাহ)
              <input
                name="weeks"
                type="number"
                min="0"
                max="42"
                value={weeksVal}
                disabled={maternalStatus !== "pregnant"}
                onChange={(e) => setWeeksVal(e.target.value)}
                required
              />
            </label>
          </div>
          {maternalStatus === "pregnant" && (
            <div className="form-grid">
              <label>
                শেষ মাসিক (LMP)
                <input
                  type="date"
                  value={lmp}
                  onChange={(e) => {
                    const v = e.target.value;
                    setLmp(v);
                    if (v) {
                      const nextEdd = computeEddFromLmp(v);
                      setEdd(nextEdd);
                      const computed = computePregnancyMetrics({
                        id: "tmp",
                        mother: "",
                        age: 28,
                        weeks: 0,
                        baby: "",
                        babyMonths: 0,
                        createdAt: "",
                        maternalStatus: "pregnant",
                        lmp: v,
                        edd: nextEdd,
                      });
                      setWeeksVal(String(computed.weeks));
                    }
                  }}
                />
              </label>
              <label>
                সম্ভাব্য প্রসব (EDD)
                <input type="date" value={edd} onChange={(e) => setEdd(e.target.value)} />
              </label>
            </div>
          )}
          <label>
            শিশুর নাম
            <input
              name="baby"
              required={maternalStatus !== "pregnant"}
              maxLength={100}
              placeholder={maternalStatus === "pregnant" ? "ঐচ্ছিক" : "শিশুর নাম"}
            />
          </label>
          <div className="form-grid">
            <label>
              শিশুর জন্মতারিখ (ঐচ্ছিক)
              <input
                type="date"
                value={childDob}
                onChange={(e) => {
                  const v = e.target.value;
                  setChildDob(v);
                  if (v) {
                    setChildMonths(String(computeChildAgeMonths({ dob: v, months: 0 })));
                  }
                }}
              />
            </label>
            <label>
              শিশুর বয়স (মাস)
              <input
                name="months"
                type="number"
                min="0"
                max="59"
                value={childMonths}
                onChange={(e) => setChildMonths(e.target.value)}
                required
              />
            </label>
          </div>
          <label>
            চিকিৎসার ইতিহাস (ঐচ্ছিক)
            <input name="history" maxLength={200} placeholder="যেমন: পূর্ববর্তী রক্তস্বল্পতা, উচ্চ রক্তচাপ" />
          </label>
          <label>
            পরবর্তী সাক্ষাৎ (ঐচ্ছিক)
            <input name="nextAppt" type="date" />
          </label>
          <ErrorBox>{error}</ErrorBox>
          <button type="submit" className="button full" disabled={saving}>
            {saving ? "সংরক্ষণ হচ্ছে…" : "ফোনে সংরক্ষণ করুন"}
          </button>
          <button
            type="button"
            className="button subtle full"
            onClick={() => {
              setAdding(false);
              setError("");
            }}
          >
            বাতিল করুন
          </button>
        </form>
      )}
    </>
  );
}
