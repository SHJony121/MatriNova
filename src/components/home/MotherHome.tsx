import { useEffect, useState } from "react";
import { Baby, PhoneCall, ShieldAlert, Stethoscope } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import {
  denyMotherResetOtp,
  fetchMotherResetOtp,
  recordMotherDelivery,
  type MotherResetOtp,
} from "../../services/platformApi";
import { En, ErrorBox } from "../layout/UI";
import { HbeOgttBanner } from "../care/HbeOgttBanner";
import { EpiTimeline } from "../care/EpiTimeline";
import { VoucherCard } from "../passport/VoucherCard";

export function MotherCare() {
  const { active, careWorker, online, syncNow } = useOfflineStore();
  const [birthOpen, setBirthOpen] = useState(false);
  const [birthBusy, setBirthBusy] = useState(false);
  const [birthError, setBirthError] = useState("");
  const [resetOtp, setResetOtp] = useState<MotherResetOtp>();
  const [otpBusy, setOtpBusy] = useState(false);
  const [otpNotice, setOtpNotice] = useState("");
  const today = new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD, local day
  const isPregnant = active?.maternalStatus === "pregnant" || (active?.weeks ?? 0) > 0;

  useEffect(() => {
    if (!online) return;
    let alive = true;
    const load = () => {
      fetchMotherResetOtp()
        .then((res) => {
          if (alive) setResetOtp(res);
        })
        .catch(() => {
          // Offline or temporary network issue: stay quiet on the home card.
        });
    };
    load();
    window.addEventListener("focus", load);
    return () => {
      alive = false;
      window.removeEventListener("focus", load);
    };
  }, [online]);

  return (
    <>
      {resetOtp?.pending && (
        <section className="care-card care-plan yellow" role="alert">
          <div className="care-card-head">
            <ShieldAlert size={22} />
            <div>
              <strong>পাসওয়ার্ড বদলানোর OTP কোড</strong>
              <En>Password reset OTP requested</En>
            </div>
          </div>
          <p>
            <b>{resetOtp.requestedBy || "স্বাস্থ্যকর্মী"}</b> আপনার অ্যাকাউন্টের পাসওয়ার্ড বদলাতে চেয়েছেন (
            {resetOtp.phoneMasked})। আপনার অনুমতি থাকলে নিচের ৬ সংখ্যার কোডটি শুধু তাঁকে বলুন:
          </p>
          <div className="info-box numeric" style={{ textAlign: "center", fontSize: "1.6rem", fontWeight: 700, letterSpacing: "0.25em" }}>
            {resetOtp.otp}
          </div>
          <p className="small-note">
            অনুমতি না দিলে কাউকে কোড বলবেন না — নিচে চাপ দিয়ে বাতিল করুন।
            <En>If you did not ask for this, do NOT share the code — tap Deny below.</En>
          </p>
          <button
            type="button"
            className="button danger full"
            disabled={otpBusy}
            onClick={async () => {
              setOtpBusy(true);
              try {
                await denyMotherResetOtp();
                setResetOtp({ pending: false });
                setOtpNotice("অনুরোধটি বাতিল করা হয়েছে। আপনার পাসওয়ার্ড নিরাপদ আছে।");
              } finally {
                setOtpBusy(false);
              }
            }}
          >
            আমি অনুমতি দিইনি — বাতিল করুন <En>Deny request</En>
          </button>
        </section>
      )}
      {otpNotice && (
        <p className="info-box" role="status">
          {otpNotice}
        </p>
      )}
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
