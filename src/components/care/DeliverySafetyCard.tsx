import { useState } from "react";
import { Droplet, Phone, Hospital, Pencil } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { latestHb, needsDeliverySafetyCard } from "../../services/careSchedule";
import type { BloodDonor } from "../../types";
import { En } from "../layout/UI";

const BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];

/** Weeks 28–40 with Hb < 11 g/dL: blood group, two local donors, nearest C-section hospital. */
export function DeliverySafetyCard() {
  const store = useOfflineStore();
  const mother = store.rawActive;
  const [editing, setEditing] = useState(false);
  if (!mother || store.active.maternalStatus !== "pregnant") return null;
  const hb = latestHb(store.screenings, store.labReports, mother.id);
  if (!needsDeliverySafetyCard(store.active.weeks, hb?.value)) return null;

  const ec = mother.emergencyContacts ?? { donors: [] };
  const donors: BloodDonor[] = [0, 1].map((i) => ec.donors[i] ?? { name: "", phone: "" });

  return (
    <section className="care-card safety" aria-label="প্রসব নিরাপত্তা কার্ড" data-testid="delivery-safety-card">
      <div className="care-card-head">
        <Droplet size={20} />
        <div>
          <strong>প্রসব নিরাপত্তা ও রক্তদাতা কার্ড</strong>
          <En>
            3rd-trimester delivery safety · Hb {hb!.value.toFixed(1)} g/dL ({hb!.source === "lab" ? "lab" : "AI estimate"})
          </En>
        </div>
        {!store.readOnly && (
          <button type="button" className="icon-button" aria-label="সম্পাদনা" onClick={() => setEditing(!editing)}>
            <Pencil size={16} />
          </button>
        )}
      </div>

      {editing ? (
        <form
          className="form-stack care-inline-form"
          onSubmit={async (e) => {
            e.preventDefault();
            const d = new FormData(e.currentTarget);
            const s = (k: string) => String(d.get(k) || "").trim();
            await store.updateMotherProfile({
              ...mother,
              bloodGroup: s("bloodGroup") || undefined,
              emergencyContacts: {
                donors: [0, 1]
                  .map((i) => ({ name: s(`dn${i}`), phone: s(`dp${i}`), bloodGroup: s(`dg${i}`) || undefined }))
                  .filter((x) => x.name || x.phone),
                hospitalName: s("hospitalName") || undefined,
                hospitalPhone: s("hospitalPhone") || undefined,
              },
            });
            setEditing(false);
          }}
        >
          <label>
            মায়ের রক্তের গ্রুপ
            <select name="bloodGroup" defaultValue={mother.bloodGroup ?? ""}>
              <option value="">জানা নেই</option>
              {BLOOD_GROUPS.map((g) => <option key={g}>{g}</option>)}
            </select>
          </label>
          {donors.map((dn, i) => (
            <div className="form-grid" key={i}>
              <label>
                রক্তদাতা {i + 1}
                <input name={`dn${i}`} defaultValue={dn.name} maxLength={80} />
              </label>
              <label>
                ফোন
                <input name={`dp${i}`} type="tel" defaultValue={dn.phone} pattern="^\+?[0-9 ()-]{6,20}$" />
              </label>
              <label>
                গ্রুপ
                <select name={`dg${i}`} defaultValue={dn.bloodGroup ?? ""}>
                  <option value="">—</option>
                  {BLOOD_GROUPS.map((g) => <option key={g}>{g}</option>)}
                </select>
              </label>
            </div>
          ))}
          <div className="form-grid">
            <label>
              নিকটতম C-section হাসপাতাল
              <input name="hospitalName" defaultValue={ec.hospitalName ?? ""} maxLength={120} />
            </label>
            <label>
              হাসপাতালের ফোন
              <input name="hospitalPhone" type="tel" defaultValue={ec.hospitalPhone ?? ""} />
            </label>
          </div>
          <button type="submit" className="button secondary full">সংরক্ষণ</button>
        </form>
      ) : (
        <>
          <div className="safety-grid">
            <div className="safety-blood">
              <span>রক্তের গ্রুপ</span>
              <strong className="numeric">{mother.bloodGroup ?? "—"}</strong>
            </div>
            {donors.map((dn, i) =>
              dn.phone ? (
                <a key={i} className="safety-contact" href={`tel:${dn.phone.replace(/[^+\d]/g, "")}`}>
                  <Phone size={15} />
                  <span>
                    {dn.name || `রক্তদাতা ${i + 1}`}
                    {dn.bloodGroup ? ` (${dn.bloodGroup})` : ""}
                    <small className="numeric">{dn.phone}</small>
                  </span>
                </a>
              ) : (
                <div key={i} className="safety-contact empty">রক্তদাতা {i + 1} {store.readOnly ? "যুক্ত নেই" : "যোগ করুন"}</div>
              ),
            )}
            {ec.hospitalName && (
              <a
                className="safety-contact hospital"
                href={ec.hospitalPhone ? `tel:${ec.hospitalPhone.replace(/[^+\d]/g, "")}` : undefined}
              >
                <Hospital size={15} />
                <span>
                  {ec.hospitalName}
                  {ec.hospitalPhone && <small className="numeric">{ec.hospitalPhone}</small>}
                </span>
              </a>
            )}
          </div>
          <p className="small-note">
            রক্তদাতা বা হাসপাতালের সেবা পাওয়ার নিশ্চয়তা নেই — আগে থেকে ফোন করে নিশ্চিত করুন।
            <En>Donor and hospital availability is not guaranteed; confirm in advance.</En>
          </p>
        </>
      )}
    </section>
  );
}
