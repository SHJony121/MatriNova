import { useState, useEffect } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import {
  House,
  UsersRound,
  BookHeart,
  Siren,
  Wifi,
  WifiOff,
  Globe2,
  Settings2,
  RefreshCw,
  CloudOff,
  LayoutDashboard,
} from "lucide-react";
import { AmbientBackground } from "./AmbientBackground";
import { Brand, Modal, En, ErrorBox } from "./UI";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { defaultScreeningService } from "../../services/screeningApi";
import { Referral } from "../passport/Referral";

export function Shell() {
  const store = useOfflineStore(),
    [sos, setSos] = useState(false),
    [settings, setSettings] = useState(false),
    [endpoints, setEndpoints] = useState(() =>
      defaultScreeningService.getEndpoints(),
    ),
    [endpointMsg, setEndpointMsg] = useState(""),
    [endpointErr, setEndpointErr] = useState("");
  const location = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [location.pathname]);

  const openSettings = () => {
    setEndpoints(defaultScreeningService.getEndpoints());
    setEndpointMsg("");
    setEndpointErr("");
    setSettings(true);
  };

  return (
    <>
      <AmbientBackground />
      <div className="app-shell">
        <header className="app-header">
          <div className="header-top">
            <Brand />
            <span className="chw-badge">CHW MODE</span>
            <button
              type="button"
              className={`mode-pill ${store.demo ? "demo" : "live"}`}
              aria-label="ডেমো বা লাইভ মোড পরিবর্তন করুন"
              onClick={() => store.setDemo(!store.demo)}
            >
              <span className="mode-pill-badge">
                <span className="status-dot" />
                {store.demo ? "DEMO" : "LIVE"}
              </span>
            </button>
            <button
              type="button"
              className="icon-button settings"
              aria-label="সেটিংস"
              onClick={openSettings}
            >
              <Settings2 size={20} />
            </button>
          </div>
          <div className="header-bottom">
            <div className="offline-pill">
              {store.online ? <Wifi size={13} /> : <WifiOff size={13} />}
              <span>
                {store.online ? "অফলাইন রেডি" : "অফলাইন"} <i />{" "}
                <b className="numeric">{store.pending}</b>{" "}
                {store.bangla ? "অপেক্ষমাণ" : "pending"}
                {store.failed > 0 && (
                  <>
                    {" "}
                    <i /> <b className="numeric danger-text">{store.failed}</b> {store.bangla ? "ব্যর্থ" : "failed"}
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
              <span>{store.syncing ? "সিঙ্ক হচ্ছে…" : "সিঙ্ক করুন"}</span>
            </button>
            <button
              type="button"
              className="language-button"
              onClick={() => store.setBangla(!store.bangla)}
            >
              <Globe2 size={14} />
              {store.bangla ? "বাংলা" : "বাং+EN"}
            </button>
          </div>
        </header>
        <main key={location.pathname} className="page-content">
          {store.error ? (
            <div className="error-box" role="alert">
              {store.error}
            </div>
          ) : !store.ready ? (
            <p className="loading">তথ্য লোড হচ্ছে…</p>
          ) : (
            <Outlet />
          )}
        </main>
        <nav className="bottom-nav" aria-label="প্রধান নেভিগেশন">
          <NavLink to="/" end>
            <House />
            <span>হোম</span>
            <En>Home</En>
          </NavLink>
          <NavLink to="/patients">
            <UsersRound />
            <span>রোগী</span>
            <En>Patients</En>
          </NavLink>
          <NavLink to="/passport">
            <BookHeart />
            <span>পাসপোর্ট</span>
            <En>Passport</En>
          </NavLink>
          <button type="button" className="sos-nav" onClick={() => setSos(true)}>
            <Siren />
            <span>জরুরি সেবা</span>
            <En>SOS Referral</En>
          </button>
        </nav>
        {sos && (
          <Modal title="জরুরি রেফারেল" onClose={() => setSos(false)}>
            <Referral emergency />
          </Modal>
        )}
        {settings && (
          <Modal title="অ্যাপ সেটিংস" onClose={() => setSettings(false)}>
            <div className="setting-row">
              <div>
                <strong>ডেমো / মক মোড</strong>
                <p>নমুনা ফল দিয়ে সব স্ক্রিন পরীক্ষা করুন।</p>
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
            <p className="small-note">
              {store.demo
                ? "ডেমো ফল স্পষ্টভাবে চিহ্নিত থাকবে।"
                : "লাইভ ফলের জন্য বিশ্লেষণ সেবা সংযুক্ত থাকতে হবে। ব্যর্থ হলে কোনো নমুনা ফল দেখানো হবে না।"}
            </p>
            <form
              className="endpoint-form"
              onSubmit={(e) => {
                e.preventDefault();
                setEndpointErr("");
                setEndpointMsg("");
                try {
                  const saved = defaultScreeningService.setEndpoints(endpoints);
                  setEndpoints(saved);
                  setEndpointMsg("এন্ডপয়েন্ট কনফিগারেশন সংরক্ষিত হয়েছে।");
                } catch (err) {
                  setEndpointErr((err as Error).message);
                }
              }}
            >
              <strong>ভবিষ্যৎ API এন্ডপয়েন্ট</strong>
              <label>
                সার্ভার Base URL (ঐচ্ছিক)
                <input
                  type="url"
                  placeholder="https://api.example.org"
                  value={endpoints.baseUrl}
                  onChange={(e) =>
                    setEndpoints({ ...endpoints, baseUrl: e.target.value })
                  }
                />
              </label>
              <div className="form-grid">
                <label>
                  অ্যানিমিয়া পথ
                  <input
                    type="text"
                    value={endpoints.anemia}
                    onChange={(e) =>
                      setEndpoints({ ...endpoints, anemia: e.target.value })
                    }
                  />
                </label>
                <label>
                  ডায়াবেটিস পথ
                  <input
                    type="text"
                    value={endpoints.diabetes}
                    onChange={(e) =>
                      setEndpoints({ ...endpoints, diabetes: e.target.value })
                    }
                  />
                </label>
              </div>
              <label>
                শ্বাস-প্রশ্বাস পথ
                <input
                  type="text"
                  value={endpoints.breathing}
                  onChange={(e) =>
                    setEndpoints({ ...endpoints, breathing: e.target.value })
                  }
                />
              </label>
              <ErrorBox>{endpointErr}</ErrorBox>
              {endpointMsg && (
                <p className="small-note" role="status">
                  {endpointMsg}
                </p>
              )}
              <div className="referral-actions">
                <button type="submit" className="button secondary">
                  এন্ডপয়েন্ট সংরক্ষণ
                </button>
                <button
                  type="button"
                  className="button subtle"
                  onClick={() => {
                    setEndpoints(defaultScreeningService.resetEndpoints());
                    setEndpointErr("");
                    setEndpointMsg("ডিফল্ট এন্ডপয়েন্ট ফিরিয়ে আনা হয়েছে।");
                  }}
                >
                  রিসেট
                </button>
              </div>
            </form>
            <div className="info-box sync-panel">
              <strong>অফলাইন ↔ সার্ভার সিঙ্ক · Sync</strong>
              <p className="numeric">
                অপেক্ষমাণ {store.pending - store.failed} · ব্যর্থ {store.failed} · শেষ সিঙ্ক:{" "}
                {store.lastSync ? new Date(store.lastSync).toLocaleString("bn-BD") : "কখনো নয় · never"}
              </p>
              <p className="small-note">
                সার্ভার স্বীকার না করা পর্যন্ত রেকর্ড "অপেক্ষমাণ" থাকে; কোনো স্থানীয় তথ্য মোছা হয় না। ইন্টারনেট ফিরলে স্বয়ংক্রিয় সিঙ্ক হয়।
                Records stay pending until the server acknowledges them; nothing local is deleted.
              </p>
              {store.syncError && <ErrorBox>{store.syncError}</ErrorBox>}
              <button
                type="button"
                className="button secondary full"
                disabled={store.syncing}
                onClick={() => void store.syncNow()}
              >
                <RefreshCw size={16} /> {store.syncing ? "সিঙ্ক হচ্ছে…" : "সিঙ্ক করুন · Sync now"}
              </button>
            </div>
            <Link className="button subtle full" to="/supervisor" onClick={() => setSettings(false)}>
              <LayoutDashboard size={16} /> সুপারভাইজার ড্যাশবোর্ড (PIN) · Supervisor
            </Link>
            {store.active && (
              <div className="setting-row">
                <div>
                  <strong>ব্যবহারকারী-নিয়ন্ত্রিত ডেটা মুছুন</strong>
                  <p>{store.active.mother}-এর স্থানীয় স্ক্রিনিং ও ল্যাব ডেটা মুছে ফেলুন।</p>
                </div>
                <button
                  type="button"
                  className="button subtle"
                  onClick={async () => {
                    await store.deleteFamilyData(store.active.id);
                    setSettings(false);
                  }}
                >
                  ডেটা মুছুন
                </button>
              </div>
            )}
            <p className="small-note">
              শেয়ার করা ফোনে ব্রাউজারের তথ্য অন্য ব্যবহারকারী দেখতে পারেন। এই
              প্রোটোটাইপে লগইন বা এনক্রিপশন নেই।
            </p>
          </Modal>
        )}
      </div>
    </>
  );
}
