import { NavLink } from "react-router-dom";
import { ChartColumn, Gauge, HeartPulse, LogIn, ScrollText, Server, UsersRound } from "lucide-react";
import { StaffShell } from "../layout/StaffShell";
import { En } from "../layout/UI";

const PAGES = [
  { to: "/", bn: "সারসংক্ষেপ", en: "Overview", icon: Gauge },
  { to: "/people", bn: "ব্যবহারকারী", en: "People", icon: UsersRound },
  { to: "/sign-ins", bn: "লগইন ও লগআউট", en: "Sign-ins", icon: LogIn },
  { to: "/families", bn: "পরিবার বণ্টন", en: "Families", icon: HeartPulse },
  { to: "/programme", bn: "কার্যক্রম", en: "Programme", icon: ChartColumn },
  { to: "/activity", bn: "কার্যবিবরণী", en: "Activity log", icon: ScrollText },
  { to: "/system", bn: "সিস্টেম", en: "System", icon: Server },
];

export function AdminShell() {
  return (
    <StaffShell
      className="admin"
      menu={
        <nav className="admin-menu" aria-label="অ্যাডমিন মেনু · Admin menu">
          {PAGES.map(({ to, bn, en, icon: Icon }) => (
            <NavLink key={to} to={to} end={to === "/"}>
              <Icon size={18} />
              <span>
                {bn}
                <En>{en}</En>
              </span>
            </NavLink>
          ))}
        </nav>
      }
    />
  );
}
