import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Eye, EyeOff, LogIn, UserPlus } from "lucide-react";
import { useSession } from "../../hooks/useSession";
import type { ProgramType } from "../../types";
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
  const { signIn, signUp, notice } = useSession();
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [role, setRole] = useState<"mother" | "health_worker">("mother");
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
              if (mode === "login") {
                await signIn(String(form.get("username")), String(form.get("password")));
              } else {
                const phone = String(form.get("phone") || "").replace(/[\s().-]+/g, "");
                if (!/^(?:\+?880|0)1[3-9]\d{8}$|^\+?[0-9]{10,15}$/.test(phone)) {
                  throw new Error("সঠিক মোবাইল নম্বর দিন (যেমন: 017XXXXXXXX)। Enter a valid mobile number.");
                }
                const password = String(form.get("password"));
                const confirm = String(form.get("confirm"));
                if (password.length < 8) {
                  throw new Error("পাসওয়ার্ড কমপক্ষে ৮ অক্ষরের হতে হবে। Password must be at least 8 characters.");
                }
                if (password !== confirm) {
                  throw new Error("পাসওয়ার্ড দুটি মেলেনি। Passwords do not match.");
                }
                const babyName = role === "mother" ? String(form.get("baby") || "").trim() : "";
                await signUp({
                  name: String(form.get("name") || "").trim(),
                  username: String(form.get("username") || "").trim(),
                  phone,
                  password,
                  role,
                  age: role === "mother" ? Number(form.get("age")) || 25 : undefined,
                  weeks: role === "mother" ? Number(form.get("weeks")) || 0 : undefined,
                  baby: babyName || undefined,
                  babyMonths: babyName ? Number(form.get("babyMonths")) || 0 : undefined,
                  program: role === "health_worker" ? (String(form.get("program") || "brac_chw") as ProgramType) : undefined,
                  facility: role === "health_worker" ? String(form.get("facility") || "").trim() || undefined : undefined,
                });
              }
              navigate("/", { replace: true });
            } catch (problem) {
              setError((problem as Error).message);
              setBusy(false);
            }
          }}
        >
          <div className="lens-switch" role="tablist" aria-label="লগইন বা নিবন্ধন · Sign in or register">
            <button
              type="button"
              role="tab"
              aria-selected={mode === "login"}
              className={`passport-tab ${mode === "login" ? "active" : ""}`}
              onClick={() => {
                setMode("login");
                setError("");
              }}
            >
              লগইন <En>Sign in</En>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === "register"}
              className={`passport-tab ${mode === "register" ? "active" : ""}`}
              onClick={() => {
                setMode("register");
                setError("");
              }}
            >
              নিবন্ধন <En>Register</En>
            </button>
          </div>

          <div>
            <h1>{mode === "login" ? "লগইন" : "নতুন অ্যাকাউন্ট"}</h1>
            <En>{mode === "login" ? "Sign in" : "Create account"}</En>
          </div>

          {notice && !error && (
            <p className="info-box" role="status">
              {notice}
            </p>
          )}

          {mode === "register" && (
            <>
              <div className="lens-switch" role="radiogroup" aria-label="ভূমিকা · Role">
                <button
                  type="button"
                  role="radio"
                  aria-checked={role === "mother"}
                  className={`passport-tab ${role === "mother" ? "active" : ""}`}
                  onClick={() => setRole("mother")}
                >
                  মা <En>Mother</En>
                </button>
                <button
                  type="button"
                  role="radio"
                  aria-checked={role === "health_worker"}
                  className={`passport-tab ${role === "health_worker" ? "active" : ""}`}
                  onClick={() => setRole("health_worker")}
                >
                  স্বাস্থ্যকর্মী <En>Health worker</En>
                </button>
              </div>
              <label>
                পূর্ণ নাম<En>Full name</En>
                <input name="name" required maxLength={80} autoComplete="name" placeholder="যেমন: ফাতেমা বেগম" />
              </label>
            </>
          )}

          <label>
            ব্যবহারকারীর নাম<En>Username</En>
            <input
              name="username"
              required
              autoFocus={mode === "login"}
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              minLength={mode === "register" ? 3 : 1}
              maxLength={64}
              placeholder={mode === "register" ? "যেমন: fatema26" : undefined}
            />
          </label>

          {mode === "register" && (
            <label>
              মোবাইল নম্বর<En>Mobile number</En>
              <input
                name="phone"
                type="tel"
                inputMode="tel"
                required
                autoComplete="tel"
                maxLength={20}
                placeholder="017XXXXXXXX"
              />
            </label>
          )}

          {mode === "register" && role === "mother" && (
            <>
              <div className="form-grid">
                <label>
                  বয়স (বছর)<En>Age</En>
                  <input name="age" type="number" min={12} max={60} defaultValue={25} />
                </label>
                <label>
                  গর্ভকাল (সপ্তাহ)<En>Weeks (0 if not)</En>
                  <input name="weeks" type="number" min={0} max={42} defaultValue={0} />
                </label>
              </div>
              <div className="form-grid">
                <label>
                  শিশুর নাম (ঐচ্ছিক)<En>Baby name (optional)</En>
                  <input name="baby" maxLength={80} placeholder="যেমন: আয়েশা" />
                </label>
                <label>
                  শিশুর বয়স (মাস)<En>Baby months</En>
                  <input name="babyMonths" type="number" min={0} max={59} defaultValue={0} />
                </label>
              </div>
            </>
          )}

          {mode === "register" && role === "health_worker" && (
            <div className="form-grid">
              <label>
                প্রোগ্রাম<En>Programme</En>
                <select name="program" defaultValue="brac_chw">
                  <option value="brac_chw">BRAC / NGO CHW</option>
                  <option value="dghs_clinic">DGHS Community Clinic</option>
                  <option value="rmg_factory">RMG Factory Clinic</option>
                </select>
              </label>
              <label>
                স্বাস্থ্যকেন্দ্র<En>Facility (optional)</En>
                <input name="facility" maxLength={120} placeholder="যেমন: Sylhet Sadar CC" />
              </label>
            </div>
          )}

          <label>
            পাসওয়ার্ড<En>{mode === "register" ? "Password (min 8 chars)" : "Password"}</En>
            <span className="password-field">
              <input
                name="password"
                type={shown ? "text" : "password"}
                required
                minLength={mode === "register" ? 8 : 1}
                autoComplete={mode === "register" ? "new-password" : "current-password"}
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

          {mode === "register" && (
            <label>
              পাসওয়ার্ড নিশ্চিত করুন<En>Confirm password</En>
              <input
                name="confirm"
                type={shown ? "text" : "password"}
                required
                minLength={8}
                autoComplete="new-password"
                maxLength={128}
              />
            </label>
          )}

          <ErrorBox>{error}</ErrorBox>

          <button type="submit" className="button full" disabled={busy}>
            {mode === "login" ? <LogIn size={18} /> : <UserPlus size={18} />}{" "}
            {busy ? (
              "অপেক্ষা করুন…"
            ) : mode === "login" ? (
              <>
                লগইন করুন<En>Sign in</En>
              </>
            ) : (
              <>
                অ্যাকাউন্ট তৈরি করুন<En>Create account</En>
              </>
            )}
          </button>

          <p className="small-note">
            {mode === "login" ? (
              <>
                লগইনে সমস্যা হলে মায়েরা স্বাস্থ্যকর্মীকে আর কর্মীরা অ্যাডমিনকে জানান।
                <En>For help, contact your health worker or staff administrator.</En>
              </>
            ) : (
              <>
                পার্টনার ল্যাব ও অ্যাডমিন অ্যাকাউন্ট শুধু অ্যাডমিন তৈরি করতে পারেন।
                <En>Partner lab and admin accounts are provisioned by an administrator.</En>
              </>
            )}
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
