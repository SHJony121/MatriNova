import { useState } from "react";
import { useLabel } from "../../hooks/useLanguage";
import { Wrench } from "lucide-react";
import { useLive } from "../../hooks/useLive";
import { ago, duration } from "../../services/format";
import { admin, type SystemStatus } from "../../services/platformApi";
import { En, ErrorBox } from "../layout/UI";
import { Kpi, Loading, Title } from "./parts";

const TABLE_NAMES: Record<string, string> = {
  records: "Care records",
  vouchers: "Vouchers",
  users: "Accounts",
  sessions: "Sign-in sessions",
  assignments: "Family assignments",
  audit_log: "Activity entries",
  login_attempts: "Sign-in locks",
};

/** Is everything running, how busy is it, and the switch to pause the app for maintenance. */
export function System() {
  const label = useLabel();
  const { data, error, refresh } = useLive(admin.status, 10000);
  if (!data) return error ? <Title bn="সিস্টেম" en="System" error={error} onRefresh={refresh} /> : <Loading />;
  const { database, anemia, engines, traffic } = data;
  return (
    <>
      <Title
        bn="সিস্টেম ও রক্ষণাবেক্ষণ"
        en={`System and maintenance · checked ${ago(data.checkedAt)}`}
        error={error}
        onRefresh={refresh}
      />
      <div className="service-grid">
        <Service
          name={label("ডেটাবেস", "Database")}
          ok={database.ok}
          detail={`${database.kind === "postgresql" ? "PostgreSQL (Supabase)" : "SQLite (this computer)"} · ${database.ms} ms`}
        />
        <Service name={label("অ্যানিমিয়া স্ক্যান", "Anemia scan")} ok={anemia.ok} detail={`${anemia.ms} ms`} />
        <Service
          name={label("পালস ও শ্বাস স্ক্যান", "Pulse and breathing")}
          ok={engines.ok}
          detail={`${engines.running} of ${engines.limit} running · ${engines.waiting} waiting`}
        />
      </div>
      <div className="kpi-grid wide">
        <Kpi label="চালু আছে" en="Running for" value={duration(data.uptimeSeconds)} />
        <Kpi label="অনুরোধ" en={`Requests, last ${traffic.minutes} min`} value={traffic.requests} />
        <Kpi
          label="সাধারণ গতি"
          en={`Typical answer · slowest 5%: ${traffic.p95Ms} ms`}
          value={`${traffic.medianMs} ms`}
        />
        <Kpi
          label="সার্ভার ত্রুটি"
          en="Server errors"
          value={traffic.serverErrors}
          tone={traffic.serverErrors ? "red" : "green"}
        />
        <Kpi
          label="ব্যস্ত বলে ফেরত"
          en="Turned away as busy"
          value={traffic.busyReplies}
          tone={traffic.busyReplies ? "yellow" : ""}
        />
        <Kpi label="শেষ সিঙ্ক" en="Last sync from a health worker" value={ago(data.lastSyncAt)} />
        <Kpi
          label="ফাঁকা ডিস্ক"
          en="Free disk"
          value={`${data.diskFreeGb} GB`}
          tone={data.diskFreeGb < 1 ? "red" : ""}
        />
        <Kpi label="প্রবেশ প্রত্যাখ্যান" en="Refused access, 24 h" value={data.security.denied24h} />
      </div>
      <div className="admin-columns">
        <Maintenance key={String(data.maintenance.on)} current={data.maintenance} onChange={refresh} />
        <section className="care-card">
          <strong>
            সংরক্ষিত তথ্য <En>Stored rows</En>
          </strong>
          {Object.entries(data.rows).map(([table, n]) => (
            <div className="summary-row-item" key={table}>
              <span>{TABLE_NAMES[table] ?? table}</span>
              <span className="numeric">{n.toLocaleString("en-IN")}</span>
            </div>
          ))}
          <p className="small-note numeric">
            Version {data.version}
            {data.memoryMb ? ` · memory ${data.memoryMb} MB` : ""}
          </p>
        </section>
      </div>
    </>
  );
}

function Service({ name, ok, detail }: { name: string; ok: boolean; detail: string }) {
  return (
    <div className="care-card service">
      <span className={`state-badge ${ok ? "good" : "bad"}`}>{ok ? "চলছে" : "বন্ধ"}<En>{ok ? "Running" : "Down"}</En></span>
      <strong>{name}</strong>
      <span className="small-note numeric">{detail}</span>
    </div>
  );
}

function Maintenance({
  current,
  onChange,
}: {
  current: SystemStatus["maintenance"];
  onChange: () => Promise<void>;
}) {
  const label = useLabel();
  const [message, setMessage] = useState(current.message);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <form
      className="care-card form-stack"
      onSubmit={async (e) => {
        e.preventDefault();
        if (
          !current.on &&
          !window.confirm("সবার জন্য অ্যাপ সাময়িক বন্ধ করবেন?\nPause the app for everyone except admins?")
        )
          return;
        setBusy(true);
        setError("");
        try {
          await admin.maintenance(!current.on, message.trim());
          await onChange();
        } catch (problem) {
          setError((problem as Error).message);
        } finally {
          setBusy(false);
        }
      }}
    >
      <strong>
        রক্ষণাবেক্ষণ মোড <En>Maintenance mode</En>
      </strong>
      <p className="small-note">
        {current.on ? "চালু আছে: শুধু অ্যাডমিন ব্যবহার করতে পারছেন।" : "বন্ধ আছে: সবাই ব্যবহার করতে পারছেন।"}
        <En>
          {current.on
            ? "On: only admins can use the app. Unsent work stays safe on phones."
            : "Off: everyone can use the app."}
        </En>
      </p>
      <label>
        বার্তা<En>Message to users</En>
        <input
          value={message}
          maxLength={200}
          disabled={current.on}
          placeholder={label("সন্ধ্যা ৬টায় আবার চালু হবে", "Back at 6 pm")}
          onChange={(e) => setMessage(e.target.value)}
        />
      </label>
      <ErrorBox>{error}</ErrorBox>
      <button type="submit" className={`button full ${current.on ? "" : "danger"}`} disabled={busy}>
        <Wrench size={16} /> {current.on ? label("আবার চালু করুন", "Resume") : label("সাময়িক বন্ধ করুন", "Pause the app")}
      </button>
    </form>
  );
}
