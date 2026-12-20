import { useState } from "react";
import { KeyRound, LogOut, MonitorX, UserRound } from "lucide-react";
import { useSession, useUser } from "../../hooks/useSession";
import { changePassword, type Role } from "../../services/platformApi";
import { AmbientBackground } from "../layout/AmbientBackground";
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
        if (next !== data.get("again")) return setError("দুটি নতুন পাসওয়ার্ড এক নয়। The new passwords do not match.");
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
        <En>{first ? `Welcome, ${user.name}. Choose your own password to continue.` : "Change your password"}</En>
      </div>
      {/* Lets password managers file the new password under the right account. */}
      <input type="text" name="username" autoComplete="username" value={user.username} readOnly hidden />
      <label>
        {first ? "পাওয়া অস্থায়ী পাসওয়ার্ড · Temporary password" : "বর্তমান পাসওয়ার্ড · Current password"}
        <input name="current" type="password" required autoComplete="current-password" maxLength={128} />
      </label>
      <label>
        নতুন পাসওয়ার্ড (অন্তত ৮ অক্ষর) · New password (8 or more)
        <input name="next" type="password" required minLength={8} maxLength={128} autoComplete="new-password" />
      </label>
      <label>
        আবার লিখুন · Repeat new password
        <input name="again" type="password" required minLength={8} maxLength={128} autoComplete="new-password" />
      </label>
      <ErrorBox>{error}</ErrorBox>
      {done && (
        <p className="info-box" role="status">
          পাসওয়ার্ড বদলেছে। অন্য ডিভাইসগুলো লগআউট হয়েছে। Password changed; other devices were signed out.
        </p>
      )}
      <button type="submit" className="button full" disabled={busy}>
        <KeyRound size={17} /> সংরক্ষণ · Save
      </button>
      {first && (
        <button type="button" className="button subtle full" onClick={() => void signOut()}>
          <LogOut size={17} /> লগআউট · Sign out
        </button>
      )}
    </form>
  );
  if (!first) return form;
  return (
    <>
      <AmbientBackground />
      <main className="sign-in">
        <Brand />
        {form}
      </main>
    </>
  );
}

export function Account() {
  const user = useUser();
  const { signOut } = useSession();
  return (
    <div className="narrow-page">
      <PageTitle title="আমার অ্যাকাউন্ট" english="My account" kicker="অ্যাকাউন্ট" />
      <section className="care-card">
        <div className="care-card-head">
          <UserRound size={22} />
          <div>
            <strong>{user.name}</strong>
            <span className="small-note">
              {user.username} · {ROLE_LABELS[user.role].bn} ({ROLE_LABELS[user.role].en})
              {user.facility ? ` · ${user.facility}` : ""}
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
        <button type="button" className="button secondary full" onClick={() => void signOut({ everywhere: true, keepData: true })}>
          <MonitorX size={17} /> সব জায়গায় লগআউট · Sign out everywhere
        </button>
      </section>
    </div>
  );
}
