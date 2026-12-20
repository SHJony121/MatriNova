import { useState } from "react";
import { useLabel } from "../../hooks/useLanguage";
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
import { Calculator, Download } from "lucide-react";
import { useLive } from "../../hooks/useLive";
import { admin, downloadExport } from "../../services/platformApi";
import { COST_LENSES, bdt, costModel, type CostInputs } from "../../services/supervisorMetrics";
import type { ProgramType } from "../../types";
import { En } from "../layout/UI";
import { PROGRAM_LABELS } from "../care/MotherProfileCard";
import { Kpi, Loading, Title } from "./parts";
import { CalibrationCard, LabLedger, ResearchCard, SdgStrip, SupplyForecast } from "./Insights";

/** Programme totals without names, the cost model, and exports for partners. */
export function Programme() {
  const label = useLabel();
  const [program, setProgram] = useState<ProgramType | "">("");
  const { data: a, error, refresh } = useLive(() => admin.analytics(program || undefined), 60000);
  const [problem, setProblem] = useState("");
  const heading = (
    <Title bn="কার্যক্রমের ফলাফল" en="Programme results" error={error || problem} onRefresh={refresh}>
      <select
        aria-label="প্রোগ্রাম · Programme"
        value={program}
        onChange={(e) => {
          setProgram(e.target.value as ProgramType | "");
          // Ask again once the new choice is in place.
          window.setTimeout(() => void refresh());
        }}
      >
        <option value="">{label("সব প্রোগ্রাম", "All programmes")}</option>
        {Object.entries(PROGRAM_LABELS).map(([k, v]) => (
          <option key={k} value={k}>{v}</option>
        ))}
      </select>
    </Title>
  );
  if (!a) return error ? heading : <Loading />;
  return (
    <>
      {heading}
      {a.demoRecords > 0 && (
        <p className="data-source offline">
          {a.demoRecords}টি নমুনা রেকর্ডসহ<En>Includes {a.demoRecords} sample records</En>
        </p>
      )}

      <div className="kpi-grid wide">
        <Kpi label="স্ক্রিন করা মা" en="Mothers screened" value={a.mothersScreened} />
        <Kpi label="স্ক্রিন করা শিশু" en="Children screened" value={a.childrenScreened} />
        <Kpi label="লাল সতর্কতা" en="Red alerts" value={a.alerts.red} tone="red" />
        <Kpi label="হলুদ সতর্কতা" en="Yellow alerts" value={a.alerts.yellow} tone="yellow" />
        <Kpi label="সম্পন্ন ল্যাব রেফারেল" en="Completed lab referrals" value={a.referrals.completed} tone="green" />
        <Kpi label="অপেক্ষমাণ রেফারেল" en="Pending referrals" value={a.referrals.pending} />
        <Kpi label="রেফারেল সম্পন্নের হার" en="Referral completion" value={`${a.referrals.completionRate}%`} />
        <Kpi label="মোট স্ক্রিনিং" en="Total screenings" value={a.screeningsTotal} />
      </div>

      <SdgStrip a={a} />
      <CalibrationCard a={a} />
      <ResearchCard a={a} />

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
        <div className="table-scroll">
          <table className="mini-table fit">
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
        </div>
      </section>

      <CostCalculator initial={program || "brac_chw"} />
      <LabLedger a={a} />
      <SupplyForecast a={a} />

      <section className="care-card">
        <strong>PII-মুক্ত এক্সপোর্ট <En>PII-stripped exports (pseudonymous refs only)</En></strong>
        <div className="referral-actions">
          {(["csv", "dhis2"] as const).map((f) => (
            <button
              key={f}
              type="button"
              className="button secondary"
              onClick={async () => {
                setProblem("");
                try {
                  await downloadExport(f);
                } catch (e) {
                  setProblem((e as Error).message);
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

const FIELDS: { key: keyof CostInputs; label: string }[] = [
  { key: "units", label: "সক্রিয় ইউনিট" },
  { key: "screensPerUnitMonth", label: "মাসিক স্ক্রিনিং / ইউনিট" },
  { key: "hemocueDeviceBdt", label: "HemoCue যন্ত্র (৳)" },
  { key: "hemocueLifeMonths", label: "যন্ত্রের আয়ু (মাস)" },
  { key: "cuvetteBdt", label: "কিউভেট / টেস্ট (৳)" },
  { key: "glucoseStripBdt", label: "গ্লুকোজ স্ট্রিপ (৳)" },
  { key: "matrinovaPerUnitMonthBdt", label: "MatriNova সাবস্ক্রিপশন / ইউনিট / মাস (৳)" },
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
