import { useState } from "react";
import { KeyRound } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { openMotherAccount, type TemporaryLogin } from "../../services/platformApi";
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

/** Lets the assigned health worker open, or reset, the mother's own account. */
export function MotherLogin({ patientId }: { patientId: string }) {
  const store = useOfflineStore();
  const [login, setLogin] = useState<TemporaryLogin>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const exists = store.withAccount.includes(patientId);
  return (
    <div className="mother-login">
      <button
        type="button"
        className="button subtle full"
        disabled={busy || !store.online}
        onClick={async () => {
          if (
            exists &&
            !window.confirm("নতুন পাসওয়ার্ড দেবেন? আগেরটি আর চলবে না।\nSet a new password? The old one stops working.")
          )
            return;
          setBusy(true);
          setError("");
          try {
            // A family added a moment ago has to reach the server first.
            if (store.pending) await store.syncNow();
            setLogin(await openMotherAccount(patientId));
            void store.syncNow();
          } catch (e) {
            setError((e as Error).message);
          } finally {
            setBusy(false);
          }
        }}
      >
        <KeyRound size={16} />
        {exists ? "মায়ের পাসওয়ার্ড বদলান" : "মায়ের অ্যাকাউন্ট খুলুন"}
        <En>{exists ? "Reset password" : "Create account"}</En>
      </button>
      {login && <NewLogin login={login} />}
      <ErrorBox>{error}</ErrorBox>
    </div>
  );
}
