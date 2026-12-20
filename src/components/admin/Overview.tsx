import { Link } from "react-router-dom";
import { AlertTriangle, CheckCircle2 } from "lucide-react";
import { useLive } from "../../hooks/useLive";
import { ago } from "../../services/format";
import { admin, type AdminUser } from "../../services/platformApi";
import { ROLE_LABELS } from "../account/Account";
import { En } from "../layout/UI";
import { describe } from "./Activity";
import { Kpi, Loading, StateBadge, Title } from "./parts";

const load = async () => {
  const [status, users, families, activity] = await Promise.all([
    admin.status(),
    admin.users(),
    admin.families(),
    admin.activity(),
  ]);
  return { status, users, families, activity };
};

const ORDER = { online: 0, signed_in: 1, signed_out: 2 };
const byPresence = (a: AdminUser, b: AdminUser) =>
  ORDER[a.state] - ORDER[b.state] || (b.lastSeenAt ?? "").localeCompare(a.lastSeenAt ?? "");

/** Everything that needs the admin's attention, then who is here and what happened last. */
export function Overview() {
  const { data, error, refresh } = useLive(load);
  if (!data)
    return error ? <Title bn="সারসংক্ষেপ" en="Overview" error={error} onRefresh={refresh} /> : <Loading />;
  const { status, users, families, activity } = data;
  const unassigned = families.filter((f) => !f.workerId).length;
  const locked = users.filter((u) => u.lockedSeconds > 0);
  const errors = status.traffic.serverErrors;
  const todo = [
    !status.database.ok && {
      to: "/system",
      bn: "ডেটাবেস কাজ করছে না",
      en: "The database is not responding",
    },
    !status.anemia.ok && {
      to: "/system",
      bn: "অ্যানিমিয়া স্ক্যান সেবা বন্ধ",
      en: "The anemia scan service is down",
    },
    !status.engines.ok && {
      to: "/system",
      bn: "পালস ও শ্বাস স্ক্যান সেবা বন্ধ",
      en: "The pulse and breathing scan service is down",
    },
    status.maintenance.on && {
      to: "/system",
      bn: "রক্ষণাবেক্ষণ মোড চালু, অন্যরা ব্যবহার করতে পারছে না",
      en: "Maintenance mode is on; nobody else can use the app",
    },
    unassigned > 0 && {
      to: "/families",
      bn: `${unassigned}টি পরিবারের কোনো স্বাস্থ্যকর্মী নেই`,
      en: `Families without a health worker: ${unassigned}`,
    },
    locked.length > 0 && {
      to: "/people",
      bn: `${locked.length}টি অ্যাকাউন্ট ভুল পাসওয়ার্ডে সাময়িক লক`,
      en: `Locked after wrong passwords: ${locked.map((u) => u.username).join(", ")}`,
    },
    errors > 0 && {
      to: "/system",
      bn: `সম্প্রতি ${errors}টি সার্ভার ত্রুটি`,
      en: `Recent server errors: ${errors}`,
    },
  ].filter((t) => !!t);
  const here = users.filter((u) => u.state !== "signed_out").sort(byPresence);
  const workers = users.filter((u) => u.role === "health_worker" && u.active).length;

  return (
    <>
      <Title bn="সারসংক্ষেপ" en={`Overview · updated ${ago(status.checkedAt)}`} error={error} onRefresh={refresh} />
      <div className="kpi-grid wide">
        <Kpi label="এখন অনলাইন" en="Online now" value={status.people.online} tone="green" />
        <Kpi
          label="অনলাইন স্বাস্থ্যকর্মী"
          en="Health workers online"
          value={`${status.people.workersOnline}/${workers}`}
        />
        <Kpi label="মোট পরিবার" en="Families" value={families.length} />
        <Kpi
          label="ভুল লগইন, ২৪ ঘণ্টা"
          en="Failed sign-ins, 24 h"
          value={status.security.failedLogins24h}
          tone={status.security.failedLogins24h > 10 ? "red" : ""}
        />
      </div>

      <section className="care-card">
        <strong>
          করণীয় <En>Needs your attention</En>
        </strong>
        {todo.length ? (
          <ul className="todo-list">
            {todo.map((t) => (
              <li key={t.en}>
                <AlertTriangle size={16} />
                <Link to={t.to}>
                  {t.bn}
                  <En>{t.en}</En>
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <p className="all-good">
            <CheckCircle2 size={17} /> সব ঠিক আছে<En>All systems running</En>
          </p>
        )}
      </section>

      <div className="admin-columns">
        <section className="care-card">
          <strong>
            কারা লগইন আছেন <En>Who is signed in</En>
          </strong>
          {here.map((u) => (
            <div className="summary-row-item" key={u.id}>
              <span>
                {u.name} <small className="small-note">{ROLE_LABELS[u.role].bn}<En>{ROLE_LABELS[u.role].en}</En></small>
              </span>
              <span>
                <StateBadge state={u.state} /> <small className="numeric small-note">{ago(u.lastSeenAt)}</small>
              </span>
            </div>
          ))}
          <Link className="text-link" to="/sign-ins">
            লগইন ইতিহাস<En>Sign-in history</En>
          </Link>
        </section>
        <section className="care-card">
          <strong>
            সাম্প্রতিক কাজ <En>Latest activity</En>
          </strong>
          {activity.slice(0, 8).map((a) => (
            <div className="summary-row-item" key={a.id}>
              <span>{describe(a)}</span>
              <span className="numeric small-note">{ago(a.at)}</span>
            </div>
          ))}
          <Link className="text-link" to="/activity">
            সব কাজ<En>Full log</En>
          </Link>
        </section>
      </div>
    </>
  );
}
