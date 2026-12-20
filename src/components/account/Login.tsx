import { useState } from "react";
import { Eye, EyeOff, Globe2, LogIn } from "lucide-react";
import { useLanguage } from "../../hooks/useLanguage";
import { useSession } from "../../hooks/useSession";
import { AmbientBackground } from "../layout/AmbientBackground";
import { Brand, En, ErrorBox } from "../layout/UI";

export function Splash() {
  return (
    <>
      <AmbientBackground />
      <main className="sign-in" aria-busy="true">
        <Brand />
        <p className="loading">লোড হচ্ছে… Loading</p>
      </main>
    </>
  );
}

export function Login() {
  const { signIn, notice } = useSession();
  const { bangla, setBangla } = useLanguage();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [shown, setShown] = useState(false);

  return (
    <>
      <AmbientBackground />
      <main className="sign-in">
        <div className="sign-in-head">
          <Brand />
          <button type="button" className="language-button" onClick={() => setBangla(!bangla)}>
            <Globe2 size={14} /> {bangla ? "বাংলা" : "বাং+EN"}
          </button>
        </div>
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
            <h1>লগইন করুন</h1>
            <En>Sign in to your account</En>
          </div>
          {notice && !error && (
            <p className="info-box" role="status">
              {notice}
            </p>
          )}
          <label>
            ব্যবহারকারীর নাম · Username
            <input name="username" required autoFocus autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={64} />
          </label>
          <label>
            পাসওয়ার্ড · Password
            <span className="password-field">
              <input name="password" type={shown ? "text" : "password"} required autoComplete="current-password" maxLength={128} />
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
            <LogIn size={18} /> {busy ? "অপেক্ষা করুন…" : "লগইন · Sign in"}
          </button>
          <p className="small-note">
            অ্যাকাউন্ট নেই বা পাসওয়ার্ড ভুলে গেছেন? মায়েরা স্বাস্থ্যকর্মীকে, কর্মীরা অ্যাডমিনকে জানান।
            <En>No account or forgot your password? Mothers ask their health worker; staff ask the admin.</En>
          </p>
        </form>
        <p className="small-note sign-in-foot">
          জরুরি অবস্থায় <a href="tel:999">৯৯৯</a> নম্বরে কল করুন। <En>In an emergency call 999.</En>
        </p>
      </main>
    </>
  );
}
