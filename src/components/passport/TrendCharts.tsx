import type { LabReport, Screening } from "../../types";
import { fastBreathingThreshold } from "../../services/clinical";
import { En } from "../layout/UI";

interface Point {
  label: string;
  value: number;
  kind: "ai" | "lab";
}

function SvgTrend({
  title,
  english,
  unit,
  aiPoints,
  labPoints,
  threshold,
  thresholdLabel,
  yMin,
  yMax,
}: {
  title: string;
  english: string;
  unit: string;
  aiPoints: Point[];
  labPoints: Point[];
  threshold?: number;
  thresholdLabel?: string;
  yMin: number;
  yMax: number;
}) {
  const all = [...aiPoints, ...labPoints].sort((a, b) =>
    a.label.localeCompare(b.label),
  );
  if (!all.length) {
    return (
      <div className="trend-card">
        <div className="trend-head">
          <strong>{title}</strong>
          <En>{english}</En>
        </div>
        <p className="small-note">
          গ্রাফ দেখতে অন্তত একটি পরীক্ষা বা ল্যাব রিপোর্ট সংরক্ষণ করুন।
        </p>
      </div>
    );
  }

  const W = 320,
    H = 140,
    padL = 32,
    padR = 14,
    padT = 16,
    padB = 26;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;
  const xFor = (idx: number, total: number) =>
    total <= 1 ? padL + plotW / 2 : padL + (idx / (total - 1)) * plotW;
  const yFor = (val: number) => {
    const clamped = Math.max(yMin, Math.min(yMax, val));
    return padT + ((yMax - clamped) / Math.max(1, yMax - yMin)) * plotH;
  };

  const labels = [...new Set(all.map((p) => p.label))];
  const idxMap = new Map(labels.map((l, i) => [l, i]));
  const aiSorted = [...aiPoints].sort((a, b) => a.label.localeCompare(b.label));
  const labSorted = [...labPoints].sort((a, b) =>
    a.label.localeCompare(b.label),
  );

  const pathFor = (pts: Point[]) =>
    pts
      .map((p, i) => {
        const x = xFor(idxMap.get(p.label) ?? 0, labels.length);
        const y = yFor(p.value);
        return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");

  return (
    <div className="trend-card">
      <div className="trend-head">
        <div>
          <strong>{title}</strong>
          <En>{english}</En>
        </div>
        <div className="trend-legend">
          <span>
            <i className="dot-ai" /> AI অনুমান
          </span>
          <span>
            <i className="dot-lab" /> ল্যাব নিশ্চিত
          </span>
        </div>
      </div>

      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="trend-svg"
        role="img"
        aria-label={title}
      >
        {[yMin, (yMin + yMax) / 2, yMax].map((tick) => {
          const y = yFor(tick);
          return (
            <g key={tick}>
              <line
                x1={padL}
                y1={y}
                x2={W - padR}
                y2={y}
                stroke="rgba(104,95,140,0.22)"
                strokeDasharray="3 3"
              />
              <text
                x={padL - 4}
                y={y + 3}
                textAnchor="end"
                fontSize="9"
                fill="#5c6670"
              >
                {Math.round(tick)}
              </text>
            </g>
          );
        })}
        {threshold !== undefined && (
          <g>
            <line
              x1={padL}
              y1={yFor(threshold)}
              x2={W - padR}
              y2={yFor(threshold)}
              stroke="#d97706"
              strokeWidth="1.2"
              strokeDasharray="4 3"
            />
            {thresholdLabel && (
              <text
                x={W - padR}
                y={yFor(threshold) - 3}
                textAnchor="end"
                fontSize="8.5"
                fill="#a36729"
              >
                {thresholdLabel}
              </text>
            )}
          </g>
        )}
        {aiSorted.length > 1 && (
          <path
            d={pathFor(aiSorted)}
            fill="none"
            stroke="#567a6b"
            strokeWidth="2.2"
          />
        )}
        {labSorted.length > 1 && (
          <path
            d={pathFor(labSorted)}
            fill="none"
            stroke="#3f6678"
            strokeWidth="2.2"
            strokeDasharray="4 2"
          />
        )}
        {aiSorted.map((p, i) => {
          const x = xFor(idxMap.get(p.label) ?? 0, labels.length);
          const y = yFor(p.value);
          return (
            <g key={`ai-${i}`}>
              <circle cx={x} cy={y} r="4.2" fill="#567a6b" stroke="#fff" strokeWidth="1.2" />
              <text x={x} y={y - 7} textAnchor="middle" fontSize="8.5" fill="#1c2822">
                {p.value.toFixed(unit === "g/dL" ? 1 : 0)}
              </text>
            </g>
          );
        })}
        {labSorted.map((p, i) => {
          const x = xFor(idxMap.get(p.label) ?? 0, labels.length);
          const y = yFor(p.value);
          return (
            <g key={`lab-${i}`}>
              <rect
                x={x - 4}
                y={y - 4}
                width="8"
                height="8"
                rx="1.5"
                fill="#3f6678"
                stroke="#fff"
                strokeWidth="1.2"
              />
              <text x={x} y={y + 14} textAnchor="middle" fontSize="8.5" fill="#3f6678">
                {p.value.toFixed(unit === "g/dL" ? 1 : 0)}
              </text>
            </g>
          );
        })}
        {labels.map((lbl, i) => {
          if (labels.length > 4 && i !== 0 && i !== labels.length - 1 && i !== Math.floor(labels.length / 2))
            return null;
          return (
            <text
              key={lbl}
              x={xFor(i, labels.length)}
              y={H - 6}
              textAnchor="middle"
              fontSize="8.5"
              fill="#5c6670"
            >
              {lbl.slice(5)}
            </text>
          );
        })}
      </svg>
    </div>
  );
}

export function TrendCharts({
  screenings,
  labReports,
  babyMonths,
}: {
  screenings: Screening[];
  labReports: LabReport[];
  babyMonths: number;
}) {
  const hbAi: Point[] = screenings
    .filter((s) => s.module === "anemia" && typeof s.metrics.hb === "number")
    .map((s) => ({
      label: s.createdAt.slice(0, 10),
      value: Number(s.metrics.hb),
      kind: "ai",
    }));
  const hbLab: Point[] = labReports
    .filter((l) => typeof l.hb === "number")
    .map((l) => ({
      label: l.testedAt.slice(0, 10),
      value: Number(l.hb),
      kind: "lab",
    }));

  const rrAi: Point[] = screenings
    .filter((s) => s.module === "breathing" && typeof s.metrics.rr === "number")
    .map((s) => ({
      label: s.createdAt.slice(0, 10),
      value: Number(s.metrics.rr),
      kind: "ai",
    }));
  const rrLab: Point[] = labReports
    .filter((l) => typeof l.respiratoryRate === "number")
    .map((l) => ({
      label: l.testedAt.slice(0, 10),
      value: Number(l.respiratoryRate),
      kind: "lab",
    }));

  const diabetesHistory = screenings.filter((s) => s.module === "diabetes");
  const diabetesLabs = labReports.filter(
    (l) =>
      l.category === "diabetes" ||
      typeof l.hba1c === "number" ||
      typeof l.ogtt2h === "number" ||
      typeof l.fastingGlucose === "number",
  );

  return (
    <div className="trend-stack">
      <SvgTrend
        title="হিমোগ্লোবিন (Hb) প্রবণতা"
        english="Hemoglobin trend · AI estimate vs Lab"
        unit="g/dL"
        aiPoints={hbAi}
        labPoints={hbLab}
        threshold={11}
        thresholdLabel="WHO 11.0 g/dL"
        yMin={5}
        yMax={16}
      />

      <SvgTrend
        title="শিশুর শ্বাস-প্রশ্বাসের হার (BPM)"
        english="Baby respiratory rate history"
        unit="BPM"
        aiPoints={rrAi}
        labPoints={rrLab}
        threshold={fastBreathingThreshold(babyMonths)}
        thresholdLabel={`WHO ≥${fastBreathingThreshold(babyMonths)} BPM`}
        yMin={15}
        yMax={80}
      />

      <div className="trend-card">
        <div className="trend-head">
          <div>
            <strong>ডায়াবেটিস ঝুঁকি ও ল্যাব ইতিহাস</strong>
            <En>Diabetes risk screenings &amp; lab results (kept separate)</En>
          </div>
        </div>
        {diabetesHistory.length === 0 && diabetesLabs.length === 0 ? (
          <p className="small-note">এখনও কোনো ডায়াবেটিস স্ক্রিনিং বা ল্যাব রিপোর্ট নেই।</p>
        ) : (
          <div className="diabetes-history-list">
            {diabetesHistory.slice(0, 5).map((s) => (
              <div key={s.id} className="history-chip-row">
                <span className="numeric">{s.createdAt.slice(0, 10)}</span>
                <span className={`result-pill ${s.severity}`}>
                  AI · {s.value}
                </span>
              </div>
            ))}
            {diabetesLabs.slice(0, 5).map((l) => (
              <div key={l.id} className="history-chip-row">
                <span className="numeric">{l.testedAt.slice(0, 10)}</span>
                <span className="lab-badge-pill">
                  ল্যাব ·{" "}
                  {[
                    typeof l.hba1c === "number" ? `HbA1c ${l.hba1c}%` : "",
                    typeof l.ogtt2h === "number" ? `OGTT 2h ${l.ogtt2h}` : "",
                    typeof l.fastingGlucose === "number"
                      ? `Fasting ${l.fastingGlucose}`
                      : "",
                  ]
                    .filter(Boolean)
                    .join(" · ") || l.testName}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
