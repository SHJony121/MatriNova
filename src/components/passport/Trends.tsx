import {
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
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

interface TooltipEntry {
  dataKey?: string | number;
  value?: unknown;
  name?: string;
  color?: string;
}

function LabSquareDot(props: { cx?: number; cy?: number; size?: number }) {
  const { cx, cy, size = 9 } = props;
  if (typeof cx !== "number" || typeof cy !== "number") return null;
  const half = size / 2;
  return (
    <rect
      x={cx - half}
      y={cy - half}
      width={size}
      height={size}
      rx={1.5}
      fill="var(--primary)"
      stroke="#fff"
      strokeWidth={1.5}
    />
  );
}

function CustomTrendTooltip({
  active,
  payload,
  label,
  unit,
}: {
  active?: boolean;
  payload?: TooltipEntry[];
  label?: unknown;
  unit: string;
}) {
  if (!active || !payload?.length) return null;
  const seen = new Set<string>();
  const rows = payload.filter((entry) => {
    const key = String(entry.dataKey ?? "");
    if (key !== "ai" && key !== "lab") return false;
    if (typeof entry.value !== "number" || !Number.isFinite(entry.value)) return false;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
  if (!rows.length) return null;

  const ts = typeof label === "number" ? label : Number(label);
  const dateText = Number.isFinite(ts) ? format(ts, "dd MMM yyyy") : "";

  return (
    <div
      style={{
        background: "#fff",
        border: "1px solid var(--border)",
        borderRadius: 10,
        padding: "8px 10px",
        fontSize: 12,
        boxShadow: "0 4px 12px rgba(0,0,0,0.08)",
        pointerEvents: "none",
      }}
    >
      {dateText && (
        <div style={{ fontWeight: 700, marginBottom: 4, color: "var(--text)" }}>
          {dateText}
        </div>
      )}
      {rows.map((row) => {
        const isAi = row.dataKey === "ai";
        return (
          <div
            key={String(row.dataKey)}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 6,
              color: isAi ? "var(--blue)" : "var(--primary)",
              marginTop: 2,
            }}
          >
            <span
              style={{
                width: 8,
                height: 8,
                borderRadius: isAi ? "50%" : 2,
                border: isAi ? "2px solid var(--blue)" : "none",
                background: isAi ? "#fff" : "var(--primary)",
                flexShrink: 0,
              }}
            />
            <span>{isAi ? "AI অনুমান" : "ল্যাব নিশ্চিত"}:</span>
            <strong style={{ color: "var(--text)" }}>
              {String(row.value)} {unit}
            </strong>
          </div>
        );
      })}
    </div>
  );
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
        <div style={{ width: "100%", height: 220 }}>
          <ResponsiveContainer>
            <ComposedChart data={data} margin={{ top: 14, right: 14, left: -16, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis
                dataKey="t"
                type="number"
                scale="time"
                domain={["dataMin - 86400000", "dataMax + 86400000"]}
                padding={{ left: 16, right: 16 }}
                tickFormatter={(t: number) => format(t, "dd MMM")}
                tick={{ fontSize: 10 }}
              />
              <YAxis domain={domain} tick={{ fontSize: 10 }} unit="" />
              <Tooltip
                cursor={{ stroke: "var(--muted)", strokeDasharray: "3 3", strokeWidth: 1 }}
                content={<CustomTrendTooltip unit={unit} />}
              />
              <Legend wrapperStyle={{ fontSize: 11, paddingTop: 4 }} />
              <ReferenceLine
                y={threshold}
                stroke="var(--rose)"
                strokeDasharray="3 4"
                label={{
                  value: thresholdLabel,
                  fontSize: 10,
                  fill: "var(--rose)",
                  position: "insideTopRight",
                }}
              />
              <Line
                name={`AI অনুমান · AI estimate (${unit})`}
                dataKey="ai"
                stroke="var(--blue)"
                strokeWidth={2.5}
                strokeDasharray="6 4"
                dot={{ r: 4.5, fill: "#fff", stroke: "var(--blue)", strokeWidth: 2 }}
                activeDot={{ r: 6.5, fill: "#fff", stroke: "var(--blue)", strokeWidth: 2.5 }}
                connectNulls
                isAnimationActive={false}
              />
              <Line
                name={`ল্যাব নিশ্চিত · Lab-confirmed (${unit})`}
                dataKey="lab"
                stroke="var(--primary)"
                strokeOpacity={0}
                strokeWidth={0}
                legendType="square"
                dot={<LabSquareDot size={9} />}
                activeDot={<LabSquareDot size={12} />}
                connectNulls={false}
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
