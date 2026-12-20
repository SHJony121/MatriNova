import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import {
  BookHeart,
  Headphones,
  CloudOff,
  Globe2,
  House,
  LogOut,
  RefreshCw,
  Settings2,
  Siren,
  UserRound,
  UsersRound,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { AmbientBackground } from "./AmbientBackground";
import { Brand, En, ErrorBox, Modal } from "./UI";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { useSession, useUser } from "../../hooks/useSession";
import { Referral } from "../passport/Referral";
import { PatientManager } from "../home/PatientCard";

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
    <>
      <AmbientBackground />
      <div className="app-shell">
        <header className="app-header">
          <div className="header-top">
            <Brand />
            <span className="chw-badge">{user.name}</span>
            {worker && store.demo && (
              <span className="mode-pill demo">
                <span className="mode-pill-badge">
                  <span className="status-dot" />
                  DEMO
                </span>
              </span>
            )}
            <button
              type="button"
              className="icon-button settings"
              aria-label="সেটিংস ও অ্যাকাউন্ট · Settings and account"
              onClick={() => setSettings(true)}
            >
              <Settings2 size={20} />
            </button>
          </div>
          <div className="header-bottom">
            <div className="offline-pill">
              {store.online ? <Wifi size={13} /> : <WifiOff size={13} />}
              <span>
                {store.online ? "অনলাইন" : "অফলাইন"}
                {worker && (
                  <>
                    {" "}
                    <i /> <b className="numeric">{store.pending}</b> {store.bangla ? "অপেক্ষমাণ" : "pending"}
                  </>
                )}
              </span>
            </div>
            <button
              type="button"
              className={`sync-button ${store.syncError ? "error" : ""}`}
              disabled={store.syncing}
              title={store.syncError || (store.lastSync ? `Last sync ${store.lastSync}` : "Never synced")}
              aria-label="সিঙ্ক করুন · Sync now"
              onClick={() => void store.syncNow()}
            >
              {store.syncError ? <CloudOff size={14} /> : <RefreshCw size={14} className={store.syncing ? "spin" : ""} />}
              <span>{store.syncing ? "সিঙ্ক হচ্ছে…" : worker ? "সিঙ্ক করুন" : "হালনাগাদ"}</span>
            </button>
            <button type="button" className="language-button" onClick={() => store.setBangla(!store.bangla)}>
              <Globe2 size={14} />
              {store.bangla ? "বাংলা" : "বাং+EN"}
            </button>
          </div>
        </header>
        <main key={location.pathname} className="page-content">
          {store.maintenance && (
            <div className="care-banner warn" role="status">
              <p>
                <b>রক্ষণাবেক্ষণ চলছে · Maintenance.</b> {store.maintenance}
              </p>
            </div>
          )}
          {store.notice && (
            <div className="care-banner warn" role="status">
              <p>{store.notice}</p>
              <button type="button" className="icon-button" aria-label="বন্ধ করুন · Dismiss" onClick={store.dismissNotice}>
                <X size={16} />
              </button>
            </div>
          )}
          {store.error ? (
            <div className="error-box" role="alert">
              {store.error}
            </div>
          ) : !store.ready ? (
            <p className="loading">তথ্য লোড হচ্ছে… Loading your records</p>
          ) : store.active || location.pathname === "/account" ? (
            <Outlet />
          ) : (
            <NoFamilies worker={worker} problem={store.syncError} />
          )}
        </main>
        <nav className={`bottom-nav ${worker ? "five" : ""}`} aria-label="প্রধান নেভিগেশন">
          <NavLink to="/" end>
            <House />
            <span>হোম</span>
            <En>Home</En>
          </NavLink>
          {worker && (
            <NavLink to="/patients">
              <UsersRound />
              <span>পরিবার</span>
              <En>Families</En>
            </NavLink>
          )}
          <NavLink to="/passport">
            <BookHeart />
            <span>পাসপোর্ট</span>
            <En>Passport</En>
          </NavLink>
          <NavLink to="/guide">
            <Headphones />
            <span>শুনুন</span>
            <En>Listen</En>
          </NavLink>
          <button type="button" className="sos-nav" onClick={() => setSos(true)}>
            <Siren />
            <span>জরুরি সেবা</span>
            <En>Emergency</En>
          </button>
        </nav>
        {sos && (
          <Modal title="জরুরি রেফারেল" onClose={() => setSos(false)}>
            <Referral emergency />
          </Modal>
        )}
        {settings && (
          <Modal title="সেটিংস ও অ্যাকাউন্ট" onClose={() => setSettings(false)}>
            {worker && (
              <>
                <div className="setting-row">
                  <div>
                    <strong>ডেমো মোড · Demo mode</strong>
                    <p>
                      {store.demo
                        ? "স্ক্যানের ফল নমুনা এবং সেভাবেই চিহ্নিত থাকে।"
                        : "আসল ছবি ও ভিডিও সার্ভারে বিশ্লেষণ হয়।"}
                      <En>{store.demo ? "Scans return labelled sample results." : "Scans are analysed by the server."}</En>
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
                  <strong>সার্ভারে পাঠানো · Sync</strong>
                  <p className="numeric">
                    অপেক্ষমাণ {store.pending - store.failed} · ব্যর্থ {store.failed} · শেষ সিঙ্ক:{" "}
                    {store.lastSync ? new Date(store.lastSync).toLocaleString("bn-BD") : "কখনো নয় · never"}
                  </p>
                  {store.syncError && <ErrorBox>{store.syncError}</ErrorBox>}
                </div>
              </>
            )}
            <div className="patient-action-stack">
              <Link className="button secondary full" to="/account" onClick={() => setSettings(false)}>
                <UserRound size={16} /> আমার অ্যাকাউন্ট · My account
              </Link>
              <button
                type="button"
                className="button subtle full"
                disabled={store.syncing}
                onClick={() => {
                  setSettings(false);
                  void leave();
                }}
              >
                <LogOut size={16} /> লগআউট · Sign out
              </button>
            </div>
          </Modal>
        )}
        {leaving && (
          <Modal title="তথ্য এখনও পাঠানো হয়নি" onClose={() => setLeaving(false)}>
            <p>
              <b className="numeric">{store.pending}</b>টি পরিবর্তন শুধু এই ডিভাইসে আছে।
              <En>
                {store.pending} change(s) exist only on this device. If you sign out, they stay here and are sent the next
                time you sign in on this device.
              </En>
            </p>
            <div className="patient-action-stack">
              <button type="button" className="button full" onClick={() => setLeaving(false)}>
                লগইন থাকুন · Stay signed in
              </button>
              <button type="button" className="button subtle full" onClick={() => void signOut({ keepData: true })}>
                রেখে লগআউট করুন · Sign out, keep them here
              </button>
            </div>
          </Modal>
        )}
      </div>
    </>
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
