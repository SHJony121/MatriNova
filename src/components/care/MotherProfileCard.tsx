import { useState } from "react";
import { UserRoundCog, History } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import type { MaternalStatus, ProgramType } from "../../types";
import { En } from "../layout/UI";
import { MotherLogin } from "./MotherLogin";

export const PROGRAM_LABELS: Record<ProgramType, string> = {
  brac_chw: "BRAC NGO CHW",
  rmg_factory: "RMG Garment Factory",
  dghs_clinic: "DGHS Community Clinic",
};

const STATUS_LABELS: Record<MaternalStatus, string> = {
  pregnant: "গর্ভবতী",
  postpartum: "প্রসবোত্তর",
  non_pregnant: "গর্ভবতী নন",
};

/** Mother profile (status, blood group, contact, program) + preserved pregnancy history. */
export function MotherProfileCard() {
  const store = useOfflineStore();
  const mother = store.rawActive;
  const [editing, setEditing] = useState(false);
  if (!mother) return null;
  const history = store.pregnancies
    .filter((p) => p.motherId === mother.id)
    .sort((a, b) => (b.deliveredAt ?? b.createdAt).localeCompare(a.deliveredAt ?? a.createdAt));
  const status = store.active.maternalStatus ?? "non_pregnant";

  return (
    <section className="care-card" aria-label="মায়ের প্রোফাইল">
      <div className="care-card-head">
        <UserRoundCog size={20} />
        <div>
          <strong>
            {STATUS_LABELS[status]} · রক্ত {mother.bloodGroup ?? "—"}
          </strong>
          <En>
            {mother.programType ? PROGRAM_LABELS[mother.programType] : "No program"}
            {mother.facilityName ? ` · ${mother.facilityName}` : ""}
          </En>
        </div>
        {!store.readOnly && (
          <button type="button" className="button subtle" onClick={() => setEditing(!editing)}>
            {editing ? "বন্ধ" : "সম্পাদনা"}
          </button>
        )}
      </div>

      {editing && (
        <form
          className="form-stack care-inline-form"
          onSubmit={async (e) => {
            e.preventDefault();
            const d = new FormData(e.currentTarget);
            const s = (k: string) => String(d.get(k) || "").trim();
            const nextStatus = s("status") as MaternalStatus;
            const patch = {
              contact: s("contact") || undefined,
              programType: (s("programType") || undefined) as ProgramType | undefined,
              facilityName: s("facilityName") || undefined,
              medicalHistory: s("history") || undefined,
            };
            if (nextStatus === "postpartum" && status === "pregnant") {
              // Closes the pregnancy record (kept as history) instead of overwriting it.
              await store.transitionToPostpartum(mother.id, undefined, patch);
            } else {
              await store.updateMotherProfile({
                ...mother,
                ...patch,
                maternalStatus: nextStatus,
                weeks: nextStatus === "pregnant" ? mother.weeks : 0,
              });
            }
            setEditing(false);
          }}
        >
          <div className="form-grid">
            <label>
              অবস্থা
              <select name="status" defaultValue={status}>
                {Object.entries(STATUS_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </select>
            </label>
            <label>
              মোবাইল (WhatsApp)
              <input name="contact" type="tel" defaultValue={mother.contact ?? ""} placeholder="01XXXXXXXXX" />
            </label>
          </div>
          <div className="form-grid">
            <label>
              প্রোগ্রাম
              <select name="programType" defaultValue={mother.programType ?? ""}>
                <option value="">—</option>
                {Object.entries(PROGRAM_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </select>
            </label>
            <label>
              কেন্দ্র / ফ্যাক্টরি
              <input name="facilityName" defaultValue={mother.facilityName ?? ""} maxLength={120} />
            </label>
          </div>
          <label>
            চিকিৎসা ইতিহাস
            <input name="history" defaultValue={mother.medicalHistory ?? ""} maxLength={300} />
          </label>
          <p className="small-note">
            নবজাতকসহ প্রসব নথিভুক্ত করতে রোগী তালিকার "প্রসব সম্পন্ন" ব্যবহার করুন — আগের গর্ভাবস্থার রেকর্ড সংরক্ষিত থাকে।
          </p>
          <button type="submit" className="button secondary full">সংরক্ষণ</button>
        </form>
      )}

      {!store.readOnly && <MotherLogin key={mother.id} patientId={mother.id} />}

      {history.length > 0 && (
        <div className="summary-subblock">
          <strong>
            <History size={14} /> গর্ভাবস্থার ইতিহাস <En>Pregnancy records</En>
          </strong>
          {history.map((p) => {
            const kids = (mother.children ?? []).filter((c) => p.childIds.includes(c.id));
            return (
              <div className="summary-row-item" key={p.id}>
                <span>
                  {p.status === "active" ? "চলমান" : p.status === "delivered" ? "প্রসব সম্পন্ন" : "সমাপ্ত"}
                  {kids.length ? ` · ${kids.map((k) => k.name).join(", ")}` : ""}
                </span>
                <span className="numeric">
                  {p.status === "active" ? `EDD ${p.edd ?? "—"}` : p.deliveredAt ?? "—"}
                </span>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
