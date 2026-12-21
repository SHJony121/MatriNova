import { useState } from "react";
import { KeyRound, LogOut, MonitorX, UserRound } from "lucide-react";
import { useSession, useUser } from "../../hooks/useSession";
import { changePassword, type Role } from "../../services/platformApi";
import { Brand, En, ErrorBox, PageTitle } from "../layout/UI";

export const ROLE_LABELS: Record<Role, { bn: string; en: string }> = {
  admin: { bn: "অ্যাডমিন", en: "Admin" },
  health_worker: { bn: "স্বাস্থ্যকর্মী", en: "Health worker" },
  lab: { bn: "পার্টনার ল্যাব", en: "Partner lab" },
  mother: { bn: "মা", en: "Mother" },
};

/** `first`: shown instead of the app until a temporary password has been replaced. */
export function PasswordForm({ first = false }: { first?: boolean }) {
  const { accept, signOut } = useSession();
  const user = useUser();
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);
  const form = (
    <form
      className={`form-stack ${first ? "sign-in-card" : "care-card"}`}
      onSubmit={async (e) => {
        e.preventDefault();
        const target = e.currentTarget;
        const data = new FormData(target);
        const next = String(data.get("next"));
        setDone(false);
        if (next !== data.get("again"))
          return setError("দুটি নতুন পাসওয়ার্ড এক নয়। The new passwords do not match.");
        setError("");
        setBusy(true);
        try {
          accept(await changePassword(String(data.get("current")), next));
          target.reset();
          setDone(true);
        } catch (problem) {
          setError((problem as Error).message);
        } finally {
          setBusy(false);
        }
      }}
    >
      <div>
        {first ? <h1>নিজের পাসওয়ার্ড দিন</h1> : <h2>পাসওয়ার্ড বদলান</h2>}
        <En>{first ? "Choose a password" : "Change password"}</En>
      </div>
      {/* Lets password managers file the new password under the right account. */}
      <input type="text" name="username" autoComplete="username" value={user.username} readOnly hidden />
      <label>
        {first ? "অস্থায়ী পাসওয়ার্ড" : "বর্তমান পাসওয়ার্ড"}
        <En>{first ? "Temporary password" : "Current password"}</En>
        <input name="current" type="password" required autoComplete="current-password" maxLength={128} />
      </label>
      <label>
        নতুন পাসওয়ার্ড (অন্তত ৮ অক্ষর)<En>New password (8+ characters)</En>
        <input
          name="next"
          type="password"
          required
          minLength={8}
          maxLength={128}
          autoComplete="new-password"
        />
      </label>
      <label>
        আবার লিখুন<En>Repeat new password</En>
        <input
          name="again"
          type="password"
          required
          minLength={8}
          maxLength={128}
          autoComplete="new-password"
        />
      </label>
      <ErrorBox>{error}</ErrorBox>
      {done && (
        <p className="info-box" role="status">
          পাসওয়ার্ড বদলেছে। অন্য ডিভাইসগুলো লগআউট হয়েছে।<En>Password changed. Other devices signed out.</En>
        </p>
      )}
      <button type="submit" className="button full" disabled={busy}>
        <KeyRound size={17} /> সংরক্ষণ<En>Save</En>
      </button>
      {first && (
        <button type="button" className="button subtle full" onClick={() => void signOut()}>
          <LogOut size={17} /> লগআউট<En>Sign out</En>
        </button>
      )}
    </form>
  );
  if (!first) return form;
  return (
    <main className="sign-in">
      <Brand />
      {form}
    </main>
  );
}

export function Account() {
  const user = useUser();
  const { signOut } = useSession();
  return (
    <div className="narrow-page">
      <PageTitle title="আমার অ্যাকাউন্ট" english="My account" />
      <section className="care-card">
        <div className="care-card-head">
          <UserRound size={22} />
          <div>
            <strong>{user.name}</strong>
            <span className="small-note">
              {user.username} · {ROLE_LABELS[user.role].bn}
              {user.phone ? ` · ${user.phone}` : ""}
              {user.facility ? ` · ${user.facility}` : ""}
              <En>{ROLE_LABELS[user.role].en}</En>
            </span>
          </div>
        </div>
      </section>
      <PasswordForm />
      <section className="care-card">
        <strong>সব ডিভাইস থেকে লগআউট</strong>
        <p className="small-note">
          ফোন হারালে বা অন্যের ডিভাইসে লগইন থেকে গেলে ব্যবহার করুন।
          <En>Use this if you lost a phone or stayed signed in somewhere else.</En>
        </p>
        <button
          type="button"
          className="button secondary full"
          onClick={() => void signOut({ everywhere: true, keepData: true })}
        >
          <MonitorX size={17} /> সব জায়গায় লগআউট<En>Sign out everywhere</En>
        </button>
      </section>
    </div>
  );
}
