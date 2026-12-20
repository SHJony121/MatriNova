import { useState } from "react";
import { Baby, PhoneCall, Stethoscope } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { recordMotherDelivery } from "../../services/platformApi";
import { En, ErrorBox } from "../layout/UI";
import { HbeOgttBanner } from "../care/HbeOgttBanner";
import { EpiTimeline } from "../care/EpiTimeline";
import { VoucherCard } from "../passport/VoucherCard";

export function MotherCare() {
  const { active, careWorker, syncNow } = useOfflineStore();
  const [birthOpen, setBirthOpen] = useState(false);
  const [birthBusy, setBirthBusy] = useState(false);
  const [birthError, setBirthError] = useState("");
  const today = new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD, local day
  const isPregnant = active?.maternalStatus === "pregnant" || (active?.weeks ?? 0) > 0;
  return (
    <>
      {isPregnant && (
        <section className="care-card">
          <div className="care-card-head">
            <Baby size={20} />
            <div>
              <strong>সন্তান জন্ম হয়েছে? নবজাতক যোগ করুন</strong>
              <En>Baby born? Record birth to unlock newborn breathing & EPI vaccines</En>
            </div>
          </div>
          {birthOpen ? (
            <form
              className="form-stack care-inline-form"
              onSubmit={async (e) => {
                e.preventDefault();
                const form = new FormData(e.currentTarget);
                const babyName = String(form.get("babyName") || "").trim();
                const dob = String(form.get("dob") || "").trim();
                const sexRaw = String(form.get("sex") || "");
                const weightRaw = String(form.get("weight") || "").trim();
                setBirthBusy(true);
                setBirthError("");
                try {
                  await recordMotherDelivery({
                    babyName,
                    dob,
                    sex: sexRaw === "male" || sexRaw === "female" ? sexRaw : undefined,
                    birthWeightKg: weightRaw ? Number(weightRaw) : undefined,
                  });
                  await syncNow();
                  setBirthOpen(false);
                } catch (err) {
                  setBirthError((err as Error).message);
                } finally {
                  setBirthBusy(false);
                }
              }}
            >
              <div className="form-grid">
                <label>
                  নবজাতকের নাম<En>Newborn name</En>
                  <input name="babyName" required maxLength={80} placeholder="যেমন: আয়েশা" />
                </label>
                <label>
                  জন্মতারিখ<En>Date of birth</En>
                  <input name="dob" type="date" required max={today} defaultValue={today} />
                </label>
              </div>
              <div className="form-grid">
                <label>
                  লিঙ্গ (ঐচ্ছিক)<En>Sex (optional)</En>
                  <select name="sex" defaultValue="">
                    <option value="">নির্বাচন করুন</option>
                    <option value="female">মেয়ে · Female</option>
                    <option value="male">ছেলে · Male</option>
                  </select>
                </label>
                <label>
                  জন্ম ওজন (কেজি, ঐচ্ছিক)<En>Birth weight kg</En>
                  <input name="weight" type="number" step="0.1" min={0.5} max={7} placeholder="2.9" />
                </label>
              </div>
              <ErrorBox>{birthError}</ErrorBox>
              <div className="referral-actions">
                <button type="submit" className="button" disabled={birthBusy}>
                  {birthBusy ? "সংরক্ষণ হচ্ছে…" : "প্রসব ও নবজাতক সংরক্ষণ করুন"}
                </button>
                <button type="button" className="button subtle" onClick={() => setBirthOpen(false)}>
                  বাতিল
                </button>
              </div>
            </form>
          ) : (
            <button type="button" className="button secondary full" onClick={() => setBirthOpen(true)}>
              <Baby size={17} /> প্রসব সম্পন্ন — নবজাতক যোগ করুন <En>Record birth</En>
            </button>
          )}
        </section>
      )}
      <section className="care-card">
        <div className="care-card-head">
          <Stethoscope size={20} />
          <div>
            <strong>স্বাস্থ্যকর্মী</strong>
            <En>Health worker</En>
            <p>
              {careWorker
                ? [careWorker.name, careWorker.facility].filter(Boolean).join(" · ")
                : "এখনও নির্ধারিত হয়নি"}
            </p>
          </div>
          <a className="button danger" href="tel:999">
            <PhoneCall size={17} /> ৯৯৯
          </a>
        </div>
      </section>
      <HbeOgttBanner />
      <VoucherCard />
      <EpiTimeline />
    </>
  );
}
