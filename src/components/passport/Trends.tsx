import {
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { format } from "date-fns";
import type { LabReport, Screening } from "../../types";
import { anemiaThreshold, fastBreathingThreshold } from "../../services/clinical";
import { En } from "../layout/UI";

interface Point {
  t: number;
  ai?: number;
  lab?: number;
}

/** Merge AI estimates and lab values on one time axis. */
export function trendSeries(
  screenings: Screening[],
  labs: LabReport[],
  aiKey: "hb" | "rr",
  labKey: "hb" | "respiratoryRate",
  module: Screening["module"],
): Point[] {
  const pts: Point[] = [];
  for (const s of screenings) {
    const v = s.metrics[aiKey];
    if (s.module === module && typeof v === "number") pts.push({ t: Date.parse(s.createdAt), ai: v });
  }
  for (const l of labs) {
    const v = l[labKey];
    if (typeof v === "number") pts.push({ t: Date.parse(l.testedAt), lab: v });
  }
  return pts.filter((p) => Number.isFinite(p.t)).sort((a, b) => a.t - b.t);
}

function TrendChart({
  title,
  english,
  unit,
  data,
  threshold,
  thresholdLabel,
  domain,
}: {
  title: string;
  english: string;
  unit: string;
  data: Point[];
  threshold: number;
  thresholdLabel: string;
  domain: [number, number];
}) {
  return (
    <div className="trend-card">
      <div className="trend-head">
        <strong>{title}</strong>
        <En>{english}</En>
      </div>
      {data.length ? (
        <div style={{ width: "100%", height: 210 }}>
          <ResponsiveContainer>
            <ComposedChart data={data} margin={{ top: 8, right: 10, left: -18, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis
                dataKey="t"
                type="number"
                scale="time"
                domain={["dataMin - 86400000", "dataMax + 86400000"]}
                tickFormatter={(t: number) => format(t, "dd MMM")}
                tick={{ fontSize: 10 }}
              />
              <YAxis domain={domain} tick={{ fontSize: 10 }} unit="" />
              <Tooltip
                labelFormatter={(t) => format(Number(t), "yyyy-MM-dd")}
                formatter={(v, name) => [`${v} ${unit}`, name]}
              />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <ReferenceLine y={threshold} stroke="var(--rose)" strokeDasharray="2 4" label={{ value: thresholdLabel, fontSize: 10, fill: "var(--rose)", position: "insideTopRight" }} />
              <Line
                name={`AI অনুমান · AI estimate (${unit})`}
                dataKey="ai"
                stroke="var(--blue)"
                strokeWidth={2}
                strokeDasharray="6 4"
                dot={{ r: 4, fill: "#fff", stroke: "var(--blue)", strokeWidth: 2 }}
                connectNulls
                isAnimationActive={false}
              />
              <Scatter
                name={`ল্যাব নিশ্চিত · Lab-confirmed (${unit})`}
                dataKey="lab"
                fill="var(--primary)"
                shape="square"
                isAnimationActive={false}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <p className="small-note">গ্রাফ দেখতে অন্তত একটি পরীক্ষা বা ল্যাব রিপোর্ট সংরক্ষণ করুন।</p>
      )}
    </div>
  );
}

/** Longitudinal Hb (g/dL) and infant respiratory rate (BPM): dashed hollow = AI, solid square = lab. */
export function Trends({
  screenings,
  labReports,
  weeks,
  babyMonths,
}: {
  screenings: Screening[];
  labReports: LabReport[];
  weeks: number;
  babyMonths: number;
}) {
  const hb = trendSeries(screenings, labReports, "hb", "hb", "anemia");
  const rr = trendSeries(
    screenings,
    labReports.filter((l) => l.category === "breathing"),
    "rr",
    "respiratoryRate",
    "breathing",
  );
  const hbCut = anemiaThreshold(weeks);
  const rrCut = fastBreathingThreshold(babyMonths);
  return (
    <div className="trend-stack">
      <TrendChart
        title="হিমোগ্লোবিন প্রবণতা"
        english="Hemoglobin over time (g/dL)"
        unit="g/dL"
        data={hb}
        threshold={hbCut}
        thresholdLabel={`<${hbCut} anemia`}
        domain={[6, 15]}
      />
      <TrendChart
        title="শিশুর শ্বাসের হার"
        english="Infant respiratory rate (breaths/min)"
        unit="BPM"
        data={rr}
        threshold={rrCut}
        thresholdLabel={`≥${rrCut} fast`}
        domain={[20, 80]}
      />
      <p className="small-note">
        ড্যাশ রেখা ও ফাঁপা বিন্দু = AI অনুমান; পূর্ণ বর্গ = ল্যাব-নিশ্চিত মান। এটি গবেষণামূলক অনুমান — চূড়ান্ত রোগ নির্ণয় নয়।
        <En>Dashed line / hollow dot = AI estimate; solid square = lab-confirmed. Research-based estimation only — not a clinical diagnosis.</En>
      </p>
    </div>
  );
}
