import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { onSignedOut } from "../services/http";
import { ApiError, fetchMe, login, logout, register, type RegisterInput, type Role, type User } from "../services/platformApi";
import { deleteOwnDatabase, selectDatabase } from "../services/offlineStore";

const PROFILE = "matrinova-user";
const SIGN_OUT_LATER = "matrinova-sign-out-later";
/** How long a profile may be used without reaching the server. Matches the server's own limits. */
const OFFLINE_DAYS: Partial<Record<Role, number>> = { health_worker: 7, mother: 30 };

export const usesRecords = (user: User) => user.role === "mother" || user.role === "health_worker";

function remember(user: User) {
  const days = OFFLINE_DAYS[user.role];
  if (days && !user.mustChangePassword)
    localStorage.setItem(PROFILE, JSON.stringify({ user, until: Date.now() + days * 86400000 }));
  else localStorage.removeItem(PROFILE);
}

function remembered(): User | undefined {
  try {
    const saved = JSON.parse(localStorage.getItem(PROFILE) || "null");
    if (saved && saved.until > Date.now()) return saved.user as User;
  } catch {
    // A damaged entry means signing in again.
  }
  return undefined;
}

function useSessionState() {
  const [user, setUser] = useState<User>();
  const [checking, setChecking] = useState(true);
  const [notice, setNotice] = useState("");

  const accept = useCallback((next: User) => {
    // Each person has a separate local store, so one never opens another's records.
    selectDatabase(usesRecords(next) ? next.id : "none");
    remember(next);
    setNotice("");
    setUser(next);
  }, []);

  const forget = useCallback((message = "") => {
    localStorage.removeItem(PROFILE);
    localStorage.removeItem("matrinova-patient");
    localStorage.removeItem("matrinova-clinic");
    setNotice(message);
    setUser(undefined);
  }, []);

  const check = useCallback(async () => {
    setChecking(true);
    try {
      if (localStorage.getItem(SIGN_OUT_LATER)) {
        await logout().catch((e) => {
          if (e instanceof ApiError && e.unreachable) throw e;
        });
        localStorage.removeItem(SIGN_OUT_LATER);
      }
      accept(await fetchMe());
    } catch (e) {
      const offline = e instanceof ApiError && e.unreachable;
      const saved = offline && !localStorage.getItem(SIGN_OUT_LATER) ? remembered() : undefined;
      if (saved) accept(saved);
      else forget(offline ? "সার্ভারে সংযোগ হয়নি। ইন্টারনেট দেখে আবার চেষ্টা করুন। Server unreachable." : "");
    } finally {
      setChecking(false);
    }
  }, [accept, forget]);

  useEffect(() => {
    // Older versions let anyone point the app at another server from its settings.
    localStorage.removeItem("matrinova-endpoints");
    void check();
  }, [check]);

  useEffect(
    () =>
      onSignedOut(() =>
        setUser((current) => {
          if (current) forget("আপনার লগইনের সময় শেষ হয়েছে। আবার লগইন করুন। Your session ended, please sign in again.");
          return undefined;
        }),
      ),
    [forget],
  );

  return {
    user,
    checking,
    notice,
    accept,
    signIn: async (username: string, password: string) => accept(await login(username, password)),
    signUp: async (input: RegisterInput) => accept(await register(input)),
    /** `keepData` leaves unsent records on this device for this person's next sign-in. */
    signOut: async ({ everywhere = false, keepData = false } = {}) => {
      const owner = user;
      try {
        await logout(everywhere);
      } catch (e) {
        // Script cannot clear the cookie, so end the session as soon as the server answers.
        if (e instanceof ApiError && e.unreachable) localStorage.setItem(SIGN_OUT_LATER, "1");
      }
      forget();
      if (owner && usesRecords(owner) && !keepData) await deleteOwnDatabase();
    },
  };
}

type Session = ReturnType<typeof useSessionState>;
const Context = createContext<Session | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  return <Context.Provider value={useSessionState()}>{children}</Context.Provider>;
}

export function useSession() {
  const session = useContext(Context);
  if (!session) throw new Error("Missing SessionProvider");
  return session;
}

/** The signed-in user; only for screens that are shown after sign-in. */
export function useUser() {
  const { user } = useSession();
  if (!user) throw new Error("Not signed in");
  return user;
}
