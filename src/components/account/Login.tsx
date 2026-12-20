import { useState } from "react";
import { Eye, EyeOff, LogIn } from "lucide-react";
import { useSession } from "../../hooks/useSession";
import banner from "../../assets/mother-child.webp";
import { Brand, En, ErrorBox, LanguageButton } from "../layout/UI";

export function Splash() {
  return (
    <main className="sign-in" aria-busy="true">
      <Brand />
      <p className="loading">লোড হচ্ছে…</p>
    </main>
  );
}

export function Login() {
  const { signIn, notice } = useSession();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [shown, setShown] = useState(false);

  return (
    <main className="sign-in">
      <div className="sign-in-head">
        <Brand />
        <LanguageButton />
      </div>
      <div className="sign-in-panel">
        <img className="profile-banner" src={banner} alt="" />
        <form
          className="form-stack sign-in-card"
          onSubmit={async (e) => {
            e.preventDefault();
            const form = new FormData(e.currentTarget);
            setBusy(true);
            setError("");
            try {
              await signIn(String(form.get("username")), String(form.get("password")));
            } catch (problem) {
              setError((problem as Error).message);
              setBusy(false);
            }
          }}
        >
          <div>
            <h1>লগইন</h1>
            <En>Sign in</En>
          </div>
          {notice && !error && (
            <p className="info-box" role="status">
              {notice}
            </p>
          )}
          <label>
            ব্যবহারকারীর নাম<En>Username</En>
            <input
              name="username"
              required
              autoFocus
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              maxLength={64}
            />
          </label>
          <label>
            পাসওয়ার্ড<En>Password</En>
            <span className="password-field">
              <input
                name="password"
                type={shown ? "text" : "password"}
                required
                autoComplete="current-password"
                maxLength={128}
              />
              <button
                type="button"
                className="icon-button"
                aria-label={shown ? "পাসওয়ার্ড লুকান · Hide password" : "পাসওয়ার্ড দেখুন · Show password"}
                onClick={() => setShown(!shown)}
              >
                {shown ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </span>
          </label>
          <ErrorBox>{error}</ErrorBox>
          <button type="submit" className="button full" disabled={busy}>
            <LogIn size={18} />{" "}
            {busy ? (
              "অপেক্ষা করুন…"
            ) : (
              <>
                লগইন করুন<En>Sign in</En>
              </>
            )}
          </button>
          <p className="small-note">
            লগইনে সমস্যা হলে মায়েরা স্বাস্থ্যকর্মীকে আর কর্মীরা অ্যাডমিনকে জানান।
            <En>For help, contact your health worker or staff administrator.</En>
          </p>
        </form>
      </div>
      <p className="small-note sign-in-foot">
        <a href="tel:999">
          জরুরি সেবা ৯৯৯<En>Emergency 999</En>
        </a>
      </p>
    </main>
  );
}
