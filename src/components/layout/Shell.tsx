import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import {
  BookOpen,
  Headphones,
  CloudOff,
  House,
  LogOut,
  RefreshCw,
  Settings,
  PhoneCall,
  UserRound,
  UsersRound,
  X,
} from "lucide-react";
import { Brand, En, ErrorBox, LanguageButton, Modal } from "./UI";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { useSession, useUser } from "../../hooks/useSession";
import { Referral } from "../passport/Referral";
import { PatientManager } from "../home/PatientCard";

function CloudCheck({ size }: { size: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M6 18a6.5 6.5 0 1 1 10.9-7.5A4.5 4.5 0 0 1 20 19" />
      <path d="m9 17 3 3 5-5" />
    </svg>
  );
}

/** Frame for health workers and mothers. */
export function Shell() {
  const store = useOfflineStore();
  const user = useUser();
  const { signOut } = useSession();
  const [sos, setSos] = useState(false);
  const [settings, setSettings] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const location = useLocation();
  const worker = user.role === "health_worker";
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [location.pathname]);

  const leave = async () => {
    // Nothing recorded in the field may disappear because someone signed out.
    if (store.pending && !(await store.syncNow())) return setLeaving(true);
    await signOut();
  };

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="header-top">
          <Brand />
          <button
            type="button"
            className={`mode-pill ${store.demo ? "demo" : "live"}`}
            title={store.demo ? "ডেমো মোড · নমুনা ফল" : "লাইভ মোড · সার্ভারে বিশ্লেষণ"}
            aria-label="ডেমো বা লাইভ মোড পরিবর্তন করুন"
            aria-pressed={store.demo}
            onClick={() => store.setDemo(!store.demo)}
          >
            <span>{store.demo ? "DEMO" : "LIVE"}</span>
          </button>
          <LanguageButton />
          <button type="button" className="icon-button" aria-label="সেটিংস" onClick={() => setSettings(true)}>
            <Settings size={20} />
          </button>
        </div>
        <button
          type="button"
          className={`sync-button ${store.syncError ? "error" : ""}`}
          disabled={store.syncing}
          title={store.syncError || (store.lastSync ? `Last sync ${store.lastSync}` : "সিঙ্ক করুন")}
          onClick={() => void store.syncNow()}
        >
          <span className="status-dot" />
          {store.syncing ? (
            <RefreshCw size={14} className="spin" />
          ) : store.syncError || !store.online ? (
            <CloudOff size={14} />
          ) : (
            <CloudCheck size={14} />
          )}
          {store.syncing ? "সিঙ্ক হচ্ছে…" : !store.online ? "অফলাইন" : store.syncError ? "সিঙ্ক ব্যর্থ" : "অনলাইন"}
          {store.pending > 0 && ` · ${store.pending.toLocaleString("bn-BD")} অপেক্ষমাণ`}
          <span className="sr-only">সিঙ্ক করুন · Sync now</span>
        </button>
      </header>
      <main key={location.pathname} className="page-content">
        {store.maintenance && (
          <div className="care-banner warn" role="status">
            <p>
              <b>রক্ষণাবেক্ষণ চলছে।</b> {store.maintenance}
            </p>
          </div>
        )}
        {store.notice && (
          <div className="care-banner warn" role="status">
            <p>{store.notice}</p>
            <button
              type="button"
              className="icon-button"
              aria-label="বন্ধ করুন · Dismiss"
              onClick={store.dismissNotice}
            >
              <X size={16} />
            </button>
          </div>
        )}
        {store.error ? (
          <div className="error-box" role="alert">
            {store.error}
          </div>
        ) : !store.ready ? (
          <p className="loading">লোড হচ্ছে…</p>
        ) : store.active || location.pathname === "/account" ? (
          <Outlet />
        ) : (
          <NoFamilies worker={worker} problem={store.syncError} />
        )}
      </main>
      <nav className="bottom-nav" aria-label="প্রধান নেভিগেশন">
        <NavLink to="/" end>
          <House />
          <span>হোম</span>
          <En>Home</En>
        </NavLink>
        {worker && (
          <NavLink to="/patients">
            <UsersRound />
            <span>রোগী</span>
            <En>Patients</En>
          </NavLink>
        )}
        <NavLink to="/passport">
          <BookOpen />
          <span>পাসপোর্ট</span>
          <En>Passport</En>
        </NavLink>
        {!worker && (
          <NavLink to="/guide">
            <Headphones />
            <span>শুনুন</span>
            <En>Listen</En>
          </NavLink>
        )}
        <button type="button" className="sos-nav" onClick={() => setSos(true)}>
          <PhoneCall />
          <span>
            জরুরি<span className="sr-only"> সেবা</span>
          </span>
          <En>Emergency</En>
        </button>
      </nav>
      {sos && (
        <Modal title="জরুরি সেবা" onClose={() => setSos(false)}>
          <Referral emergency />
        </Modal>
      )}
      {settings && (
        <Modal title="সেটিংস" onClose={() => setSettings(false)}>
          <div className="setting-row">
            <div>
              <strong>
                ডেমো মোড<En>Demo mode</En>
              </strong>
              <p>
                {store.demo ? "ফল নমুনা হিসেবে দেখানো হবে।" : "আসল ছবি ও ভিডিও সার্ভারে বিশ্লেষণ হয়।"}
                <En>
                  {store.demo ? "Scans return labelled sample results." : "Scans are analysed by the server."}
                </En>
              </p>
            </div>
            <button
              type="button"
              className={`switch ${store.demo ? "on" : ""}`}
              role="switch"
              aria-checked={store.demo}
              aria-label="ডেমো মোড"
              onClick={() => store.setDemo(!store.demo)}
            >
              <span />
            </button>
          </div>
          <div className="info-box sync-panel">
            <strong>
              সিঙ্ক<En>Sync</En>
            </strong>
            <p className="numeric">
              {store.pending > 0 && (
                <>
                  অপেক্ষমাণ {(store.pending - store.failed).toLocaleString("bn-BD")} · ব্যর্থ{" "}
                  {store.failed.toLocaleString("bn-BD")}
                  <br />
                </>
              )}
              শেষ সিঙ্ক{" "}
              {store.lastSync
                ? new Date(store.lastSync).toLocaleString("bn-BD", {
                    day: "numeric",
                    month: "short",
                    hour: "numeric",
                    minute: "2-digit",
                  })
                : "এখনও হয়নি"}
            </p>
            {store.syncError && <ErrorBox>{store.syncError}</ErrorBox>}
          </div>
          <div className="patient-action-stack">
            <Link className="button secondary full" to="/account" onClick={() => setSettings(false)}>
              <UserRound size={16} /> {user.name} · অ্যাকাউন্ট
            </Link>
            {worker && (
              <Link className="button secondary full" to="/guide" onClick={() => setSettings(false)}>
                <Headphones size={16} /> অডিও গাইড<En>Audio guide</En>
              </Link>
            )}
            <button
              type="button"
              className="button subtle full"
              disabled={store.syncing}
              onClick={() => {
                setSettings(false);
                void leave();
              }}
            >
              <LogOut size={16} /> লগআউট<En>Sign out</En>
            </button>
          </div>
        </Modal>
      )}
      {leaving && (
        <Modal title="তথ্য এখনও পাঠানো হয়নি" onClose={() => setLeaving(false)}>
          <p>
            <b className="numeric">{store.pending}</b>টি পরিবর্তন শুধু এই ডিভাইসে আছে। আবার লগইন করলে সেগুলো
            পাঠানো হবে।
            <En>
              {store.pending} change(s) exist only on this device. If you sign out, they stay here and are
              sent the next time you sign in on this device.
            </En>
          </p>
          <div className="patient-action-stack">
            <button type="button" className="button full" onClick={() => setLeaving(false)}>
              লগইন থাকুন<En>Stay signed in</En>
            </button>
            <button
              type="button"
              className="button subtle full"
              onClick={() => void signOut({ keepData: true })}
            >
              তথ্য রেখে লগআউট করুন<En>Sign out and keep data</En>
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}

function NoFamilies({ worker, problem }: { worker: boolean; problem: string }) {
  return (
    <>
      <div className="empty-state">
        <UsersRound />
        <h3>{worker ? "এখনও কোনো পরিবার নেই" : "আপনার রেকর্ড এখনও যুক্ত হয়নি"}</h3>
        <p>
          {worker
            ? "প্রথম পরিবার যোগ করুন, অথবা অ্যাডমিনকে পরিবার দিতে বলুন।"
            : "আপনার স্বাস্থ্যকর্মীর সাথে যোগাযোগ করুন।"}
          <En>
            {worker
              ? "Add the first family, or ask the admin to assign one to you."
              : "Please contact your health worker."}
          </En>
        </p>
      </div>
      <ErrorBox>{problem}</ErrorBox>
      {worker && <PatientManager />}
    </>
  );
}
