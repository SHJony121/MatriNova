import {
  Eye,
  Fingerprint,
  Baby,
  CheckCheck,
  CheckCircle2,
  AlertTriangle,
} from "lucide-react";
import type { Screening, Severity } from "../../types";
import { Listen, En } from "../layout/UI";
const names = {
  anemia: "অ্যানিমিয়া পরীক্ষা",
  diabetes: "ডায়াবেটিস ঝুঁকি",
  breathing: "শিশুর শ্বাস পরীক্ষা",
};
const severityLabels: Record<Severity, string> = {
  green: "স্বাভাবিক",
  yellow: "মনোযোগ প্রয়োজন",
  red: "জরুরি",
};
const icons = { anemia: Eye, diabetes: Fingerprint, breathing: Baby };
export function Timeline({
  records,
  compact = false,
}: {
  records: Screening[];
  compact?: boolean;
}) {
  if (!records.length)
    return (
      <div className="empty-state">
        <CheckCheck />
        <h3>নতুন যত্নের শুরু</h3>
        <p>প্রথম পরীক্ষা শেষে রিপোর্ট এখানে পাবেন।</p>
      </div>
    );
  return (
    <div className="timeline">
      {records.map((record) => {
        const home = record.doneBy === "mother";
        const label =
          home && record.severity === "green"
            ? "সতর্কতার লক্ষণ নেই"
            : severityLabels[record.severity];
        const Icon = icons[record.module];
        const SeverityIcon =
          record.severity === "green" ? CheckCircle2 : AlertTriangle;
        return (
          <article
            className={`timeline-card ${record.severity}`}
            key={record.id}
          >
            <div className="timeline-top">
              <span className="timeline-icon">
                <Icon size={17} />
              </span>
              <strong>{names[record.module]}</strong>
              <span className={`result-pill ${record.severity}`}>
                <SeverityIcon size={12} aria-hidden="true" />
                <span>{record.value}</span>
                <span className="sr-only">
                  {" "}
                  ({label})
                </span>
              </span>
            </div>
            <div className="timeline-body">
              <p>
                {record.summary} · {label}
              </p>
              <span className="timestamp">
                {new Date(record.createdAt).toLocaleString("bn-BD", {
                  month: "short",
                  day: "numeric",
                  hour: "2-digit",
                  minute: "2-digit",
                })}
                {home && " · ঘরে করা"}
                {record.demo && " · নমুনা"}
              </span>
            </div>
            {!compact && (
              <>
                <p className="record-action">{record.action}</p>
                {record.labs.length > 0 && (
                  <div className="lab-tags">
                    {record.labs.map((l) => (
                      <span key={l}>{l}</span>
                    ))}
                  </div>
                )}
                {record.waveform && (
                  <img
                    src={record.waveform}
                    className="waveform-snapshot"
                    alt="সংরক্ষিত সিগন্যাল"
                  />
                )}
              </>
            )}
            <div className="timeline-footer">
              <span>
                <CheckCheck size={13} />
                ফোনে সংরক্ষিত <En>Saved offline</En>
              </span>
              <Listen
                text={`${record.demo ? "এটি নমুনা ফল। " : ""}${record.summary}। ${record.action}`}
              />
            </div>
          </article>
        );
      })}
    </div>
  );
}
