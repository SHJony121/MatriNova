import { useEffect, type ReactNode } from "react";
import { Link, Outlet, useLocation } from "react-router-dom";
import { LogOut, UserRound } from "lucide-react";
import { useLabel } from "../../hooks/useLanguage";
import { useSession, useUser } from "../../hooks/useSession";
import { ROLE_LABELS } from "../account/Account";
import { Brand, LanguageButton } from "./UI";

/** Frame for the pages that always work against the server: admin and partner lab. */
export function StaffShell({ menu, className = "" }: { menu?: ReactNode; className?: string }) {
  const user = useUser();
  const label = useLabel();
  const { signOut } = useSession();
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return (
    <div className={`staff-shell ${className}`}>
      <header className="staff-header">
        <Link to="/" aria-label="হোম · Home">
          <Brand />
        </Link>
        <span className="staff-role">{label(ROLE_LABELS[user.role].bn, ROLE_LABELS[user.role].en)}</span>
        <div className="staff-tools">
          <LanguageButton />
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
  );
}
