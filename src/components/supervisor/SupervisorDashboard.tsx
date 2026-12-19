import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Lock, Download, RefreshCw, LogOut, Calculator } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import {
  downloadExport,
  fetchAnalytics,
  type Analytics,
} from "../../services/platformApi";
import {
  COST_LENSES,
  bdt,
  costModel,
  localAnalytics,
  type CostInputs,
} from "../../services/supervisorMetrics";
import type { ProgramType } from "../../types";
import { PageTitle, En, ErrorBox } from "../layout/UI";
import { PROGRAM_LABELS } from "../care/MotherProfileCard";

const PIN_KEY = "matrinova-supervisor-pin";

/** Prototype PIN gate. Default demo PIN is 1234 (MATRINOVA_SUPERVISOR_PIN on the server). */
function PinGate({ onUnlock }: { onUnlock: (pin: string) => void }) {
  const [pin, setPin] = useState("");
  return (
    <form
      className="form-stack clinical-form"
      onSubmit={(e) => {
        e.preventDefault();
        if (/^\d{4,8}$/.test(pin)) onUnlock(pin);
      }}
    >
      <Lock size={28} />
      <h2>সুপারভাইজার প্রবেশ</h2>
      <p>NGO / RMG / DGHS সুপারভাইজারদের জন্য। Supervisor access only.</p>
      <label>
        PIN
        <input type="password" inputMode="numeric" autoComplete="off" value={pin} onChange={(e) => setPin(e.target.value)} />
      </label>
      <button type="submit" className="button full">প্রবেশ করুন</button>
      <p className="small-note">
        প্রোটোটাইপ নোট: ডেমো PIN <b className="numeric">1234</b>। এটি হালকা ভূমিকা-গেট, পূর্ণ লগইন বা এনক্রিপশন নয়।
        Prototype gate; the server re-checks the PIN on every request.
      </p>
    </form>
  );
}

export function SupervisorDashboard() {
  const store = useOfflineStore();
  const [pin, setPin] = useState(() => sessionStorage.getItem(PIN_KEY) || "");
  const [program, setProgram] = useState<ProgramType | "">("");
  const [server, setServer] = useState<Analytics>();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const local = useMemo(
    () => localAnalytics(store.patients, store.screenings, store.vouchers, program || undefined),
    [store.patients, store.screenings, store.vouchers, program],
  );

  const load = useCallback(async () => {
    if (!pin) return;
    setLoading(true);
    setError("");
    try {
      await store.syncNow();
      setServer(await fetchAnalytics(pin, program || undefined));
    } catch (e) {
      setServer(undefined);
      const status = (e as { status?: number }).status;
      if (status === 401) {
        sessionStorage.removeItem(PIN_KEY);
        setPin("");
        setError("PIN সঠিক নয়। Incorrect PIN.");
      } else setError(`${(e as Error).message}`);
    } finally {
      setLoading(false);
    }
  }, [pin, program]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!pin)
    return (
      <>
        <PageTitle title="সুপারভাইজার ড্যাশবোর্ড" english="NGO · RMG · DGHS supervisor" />
        <PinGate
          onUnlock={(p) => {
            sessionStorage.setItem(PIN_KEY, p);
            setPin(p);
          }}
        />
        <ErrorBox>{error}</ErrorBox>
      </>
    );

  const a = server ?? local;
  return (
    <>
      <PageTitle title="সুপারভাইজার ড্যাশবোর্ড" english="NGO · RMG · DGHS supervisor" />
      <div className={`data-source ${server ? "live" : "offline"}`} role="status">
        {server
          ? `সার্ভার-সিঙ্কড লাইভ ডেটা · Live synced data (${a.generatedAt.slice(0, 16).replace("T", " ")})`
          : "অফলাইন লোকাল প্রিভিউ — শুধু এই ফোনের তথ্য · Offline local preview (server unreachable)"}
        {a.demoRecords > 0 && <small> · {a.demoRecords} demo records included</small>}
      </div>
      <ErrorBox>{error}</ErrorBox>

      <div className="supervisor-toolbar">
        <select aria-label="প্রোগ্রাম" value={program} onChange={(e) => setProgram(e.target.value as ProgramType | "")}>
          <option value="">সব প্রোগ্রাম · All programs</option>
          {Object.entries(PROGRAM_LABELS).map(([k, v]) => (
            <option key={k} value={k}>{v}</option>
          ))}
        </select>
        <button type="button" className="button secondary" disabled={loading} onClick={() => void load()}>
          <RefreshCw size={16} /> {loading ? "…" : "রিফ্রেশ"}
        </button>
        <button
          type="button"
          className="button subtle"
          onClick={() => {
            sessionStorage.removeItem(PIN_KEY);
            setPin("");
          }}
        >
          <LogOut size={16} />
        </button>
      </div>

      <div className="kpi-grid">
        <Kpi label="স্ক্রিন করা মা" en="Mothers screened" value={a.mothersScreened} />
        <Kpi label="স্ক্রিন করা শিশু" en="Children screened" value={a.childrenScreened} />
        <Kpi label="লাল সতর্কতা" en="Red alerts" value={a.alerts.red} tone="red" />
        <Kpi label="হলুদ সতর্কতা" en="Yellow alerts" value={a.alerts.yellow} tone="yellow" />
        <Kpi label="সম্পন্ন ল্যাব রেফারেল" en="Completed lab referrals" value={a.referrals.completed} tone="green" />
        <Kpi label="অপেক্ষমাণ রেফারেল" en="Pending referrals" value={a.referrals.pending} />
        <Kpi label="রেফারেল সম্পন্নের হার" en="Referral completion" value={`${a.referrals.completionRate}%`} />
        <Kpi label="মোট স্ক্রিনিং" en="Total screenings" value={a.screeningsTotal} />
      </div>

      <section className="care-card">
        <strong>স্ক্রিনিং কার্যক্রম <En>Screening activity over time</En></strong>
        {a.screeningsOverTime.length ? (
          <div style={{ width: "100%", height: 220 }}>
            <ResponsiveContainer>
              <BarChart data={a.screeningsOverTime} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#c9c3dc" />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} tickFormatter={(d: string) => d.slice(5)} />
                <YAxis allowDecimals={false} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="green" stackId="a" name="Green" fill="#059669" />
                <Bar dataKey="yellow" stackId="a" name="Yellow" fill="#d97706" />
                <Bar dataKey="red" stackId="a" name="Red" fill="#dc2626" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p className="small-note">এখনও কোনো স্ক্রিনিং নেই।</p>
        )}
      </section>

      <section className="care-card">
        <strong>প্রোগ্রাম অনুযায়ী <En>Program / facility breakdown</En></strong>
        <table className="mini-table">
          <thead>
            <tr><th>Program</th><th>Mothers</th><th>Screens</th><th>Alerts</th></tr>
          </thead>
          <tbody>
            {a.programs.map((p) => (
              <tr key={p.program}>
                <td>{PROGRAM_LABELS[p.program]}<small>{p.facilities.join(", ")}</small></td>
                <td className="numeric">{p.mothers}</td>
                <td className="numeric">{p.screenings}</td>
                <td className="numeric">{p.alerts}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <CostCalculator initial={program || "brac_chw"} />

      <section className="care-card">
        <strong>PII-মুক্ত এক্সপোর্ট <En>PII-stripped exports (pseudonymous refs only)</En></strong>
        <div className="referral-actions">
          {(["csv", "dhis2"] as const).map((f) => (
            <button
              key={f}
              type="button"
              className="button secondary"
              onClick={async () => {
                setError("");
                try {
                  await downloadExport(pin, f);
                } catch (e) {
                  setError(`এক্সপোর্টের জন্য সার্ভার প্রয়োজন · ${(e as Error).message}`);
                }
              }}
            >
              <Download size={16} /> {f === "csv" ? "CSV" : "DHIS2 CSV"}
            </button>
          ))}
        </div>
        <p className="small-note">নাম, ফোন, মান বা রোগ নির্ণয়ের বিবরণ এক্সপোর্টে থাকে না।</p>
      </section>
    </>
  );
}

function Kpi({ label, en, value, tone }: { label: string; en: string; value: number | string; tone?: string }) {
  return (
    <div className={`kpi ${tone ?? ""}`}>
      <strong className="numeric">{value}</strong>
      <span>{label}</span>
      <En>{en}</En>
    </div>
  );
}

const FIELDS: { key: keyof CostInputs; label: string }[] = [
  { key: "units", label: "সক্রিয় ইউনিট" },
  { key: "screensPerUnitMonth", label: "মাসিক স্ক্রিনিং / ইউনিট" },
  { key: "hemocueDeviceBdt", label: "HemoCue যন্ত্র (৳)" },
  { key: "hemocueLifeMonths", label: "যন্ত্রের আয়ু (মাস)" },
  { key: "cuvetteBdt", label: "কিউভেট / টেস্ট (৳)" },
  { key: "glucoseStripBdt", label: "গ্লুকোজ স্ট্রিপ (৳)" },
  { key: "matrinovaPerScanBdt", label: "MatriNova / স্ক্যান (৳)" },
];

function CostCalculator({ initial }: { initial: ProgramType }) {
  const [lens, setLens] = useState<ProgramType>(initial);
  const [inputs, setInputs] = useState<CostInputs>(COST_LENSES.find((l) => l.id === initial)!.defaults);
  const current = COST_LENSES.find((l) => l.id === lens)!;
  const r = costModel(inputs);
  return (
    <section className="care-card cost-card">
      <strong>
        <Calculator size={16} /> খরচ সাশ্রয় ক্যালকুলেটর <En>BDT cost-savings calculator (modeled estimate)</En>
      </strong>
      <div className="lens-switch" role="radiogroup" aria-label="Program lens">
        {COST_LENSES.map((l) => (
          <button
            key={l.id}
            type="button"
            role="radio"
            aria-checked={lens === l.id}
            className={`passport-tab ${lens === l.id ? "active" : ""}`}
            onClick={() => {
              setLens(l.id);
              setInputs(l.defaults);
            }}
          >
            {l.label}
          </button>
        ))}
      </div>
      <div className="form-grid cost-inputs">
        {FIELDS.map((f) => (
          <label key={f.key}>
            {f.key === "units" ? current.unitLabel : f.label}
            <input
              type="number"
              min={0}
              value={inputs[f.key]}
              onChange={(e) => setInputs({ ...inputs, [f.key]: Number(e.target.value) || 0 })}
            />
          </label>
        ))}
      </div>
      <div className="cost-result">
        <div><span>প্রচলিত (HemoCue + স্ট্রিপ)/মাস</span><b className="numeric">{bdt(r.conventional)}</b></div>
        <div><span>MatriNova/মাস</span><b className="numeric">{bdt(r.matrinova)}</b></div>
        <div className="highlight"><span>মাসিক সাশ্রয় ({r.savingsPct}%)</span><b className="numeric">{bdt(r.monthlySavings)}</b></div>
        <div className="highlight"><span>বার্ষিক সাশ্রয়</span><b className="numeric">{bdt(r.annualSavings)}</b></div>
      </div>
      <p className="small-note">
        মডেলকৃত অনুমান — সব অনুমান সম্পাদনযোগ্য, অডিটকৃত মূল্য নয়। MatriNova স্ক্রিনিং ল্যাব নিশ্চিতকরণের বিকল্প নয়।
        Modeled estimate with editable assumptions; screening does not replace confirmatory lab tests.
      </p>
    </section>
  );
}
