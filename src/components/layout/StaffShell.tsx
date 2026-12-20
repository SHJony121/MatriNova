import { useEffect, type ReactNode } from "react";
import { Link, Outlet, useLocation } from "react-router-dom";
import { Globe2, LogOut, UserRound } from "lucide-react";
import { useLanguage } from "../../hooks/useLanguage";
import { useSession, useUser } from "../../hooks/useSession";
import { ROLE_LABELS } from "../account/Account";
import { AmbientBackground } from "./AmbientBackground";
import { Brand } from "./UI";

/** Frame for the pages that always work against the server: admin and partner lab. */
export function StaffShell({ menu, className = "" }: { menu?: ReactNode; className?: string }) {
  const user = useUser();
  const { signOut } = useSession();
  const { bangla, setBangla } = useLanguage();
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return (
    <>
      <AmbientBackground />
      <div className={`staff-shell ${className}`}>
        <header className="staff-header">
          <Link to="/" aria-label="হোম · Home">
            <Brand />
          </Link>
          <span className="staff-role">{ROLE_LABELS[user.role].en}</span>
          <div className="staff-tools">
            <button type="button" className="language-button" onClick={() => setBangla(!bangla)}>
              <Globe2 size={14} /> {bangla ? "বাংলা" : "বাং+EN"}
            </button>
            <Link to="/account" className="language-button" aria-label="আমার অ্যাকাউন্ট · My account">
              <UserRound size={15} /> <span className="staff-name">{user.name}</span>
            </Link>
            <button
              type="button"
              className="language-button"
              aria-label="লগআউট · Sign out"
              onClick={() => void signOut()}
            >
              <LogOut size={15} />
            </button>
          </div>
        </header>
        {menu}
        <main className="staff-content">
          <Outlet />
        </main>
      </div>
    </>
  );
}
