import { useState } from "react";
import { KeyRound, ShieldCheck } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import {
  openMotherAccount,
  requestMotherResetOtp,
  type ResetOtpSent,
  type TemporaryLogin,
} from "../../services/platformApi";
import { En, ErrorBox } from "../layout/UI";

/** Shown once: the server keeps only a hash, so it cannot be looked up later. */
export function NewLogin({ login }: { login: TemporaryLogin }) {
  return (
    <div className="info-box new-login" role="status">
      <strong>লগইন তথ্য<En>Login details</En></strong>
      <dl>
        <dt>ব্যবহারকারীর নাম<En>Username</En></dt>
        <dd className="numeric">{login.username}</dd>
        <dt>অস্থায়ী পাসওয়ার্ড<En>Temporary password</En></dt>
        <dd className="numeric">{login.temporaryPassword}</dd>
      </dl>
      <p>
        এখনই দিয়ে দিন, পরে আর দেখা যাবে না। প্রথম লগইনে নিজের পাসওয়ার্ড দিতে হবে।
        <En>Share these details now. They appear once. Choose a new password at first sign-in.</En>
      </p>
    </div>
  );
}

/** Lets the assigned health worker open a mother's account, or reset it ONLY with her OTP approval. */
export function MotherLogin({ patientId }: { patientId: string }) {
  const store = useOfflineStore();
  const [login, setLogin] = useState<TemporaryLogin>();
  const [otpSent, setOtpSent] = useState<ResetOtpSent>();
  const [otpCode, setOtpCode] = useState("");
  const [phoneInput, setPhoneInput] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const exists = store.withAccount.includes(patientId);
  const activePhone =
    store.active?.id === patientId ? store.active.phone || store.active.contact || "" : "";

  const sendOtp = async () => {
    setBusy(true);
    setError("");
    setLogin(undefined);
    try {
      if (store.pending) await store.syncNow();
      const sent = await requestMotherResetOtp(patientId);
      setOtpSent(sent);
      setOtpCode("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  if (!exists) {
    return (
      <div className="mother-login form-stack">
        {!activePhone && (
          <label>
            মায়ের মোবাইল নম্বর (OTP নিরাপত্তার জন্য, ঐচ্ছিক)
            <En>Mother&apos;s mobile number (for OTP security, optional)</En>
            <input
              type="tel"
              inputMode="tel"
              value={phoneInput}
              onChange={(e) => setPhoneInput(e.target.value)}
              placeholder="017XXXXXXXX"
              maxLength={20}
            />
          </label>
        )}
        <button
          type="button"
          className="button subtle full"
          disabled={busy || !store.online}
          onClick={async () => {
            setBusy(true);
            setError("");
            try {
              if (store.pending) await store.syncNow();
              const chosenPhone = (activePhone || phoneInput).trim() || undefined;
              setLogin(await openMotherAccount(patientId, chosenPhone ? { phone: chosenPhone } : undefined));
              setPhoneInput("");
              void store.syncNow();
            } catch (e) {
              setError((e as Error).message);
            } finally {
              setBusy(false);
            }
          }}
        >
          <KeyRound size={16} />
          মায়ের অ্যাকাউন্ট খুলুন
          <En>Create account</En>
        </button>
        {login && <NewLogin login={login} />}
        <ErrorBox>{error}</ErrorBox>
      </div>
    );
  }

  return (
    <div className="mother-login form-stack">
      {!otpSent ? (
        <button
          type="button"
          className="button subtle full"
          disabled={busy || !store.online}
          onClick={() => void sendOtp()}
        >
          <ShieldCheck size={16} />
          {busy ? "OTP পাঠানো হচ্ছে…" : "মায়ের ফোনে OTP পাঠান"}
          <En>Send reset OTP to mother</En>
        </button>
      ) : (
        <form
          className="info-box form-stack"
          onSubmit={async (e) => {
            e.preventDefault();
            const clean = otpCode.trim();
            if (!/^\d{6}$/.test(clean)) {
              setError("৬ সংখ্যার OTP কোডটি লিখুন। Enter the 6-digit OTP code.");
              return;
            }
            setBusy(true);
            setError("");
            try {
              setLogin(await openMotherAccount(patientId, { otp: clean }));
              setOtpSent(undefined);
              setOtpCode("");
              void store.syncNow();
            } catch (err) {
              setError((err as Error).message);
            } finally {
              setBusy(false);
            }
          }}
        >
          <strong>
            মায়ের অনুমতি (OTP) প্রয়োজন
            <En>Mother&apos;s OTP approval required</En>
          </strong>
          <p className="small-note">
            <b>{otpSent.phoneMasked}</b> নম্বরে (এবং মায়ের অ্যাপের হোম পেজে) ৬ সংখ্যার OTP পাঠানো হয়েছে।
            মায়ের কাছ থেকে কোডটি নিয়ে নিচে লিখুন — ৫ মিনিট মেয়াদ।
            <En>
              A 6-digit OTP was sent to {otpSent.phoneMasked} and shown in the mother&apos;s app.
              Ask her for the code to reset her password (valid 5 min).
            </En>
          </p>
          <input
            type="text"
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            placeholder="৬ সংখ্যার OTP · 6-digit OTP"
            value={otpCode}
            onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
            required
          />
          <div className="referral-actions">
            <button type="submit" className="button" disabled={busy || otpCode.length !== 6}>
              <KeyRound size={16} /> OTP যাচাই ও রিসেট
            </button>
            <button type="button" className="button subtle" disabled={busy} onClick={() => void sendOtp()}>
              পুনরায় পাঠান
            </button>
          </div>
        </form>
      )}
      {login && <NewLogin login={login} />}
      <ErrorBox>{error}</ErrorBox>
    </div>
  );
}
