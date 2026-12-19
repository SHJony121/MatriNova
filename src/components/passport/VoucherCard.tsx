import { useState } from "react";
import { Link } from "react-router-dom";
import { QRCodeSVG } from "qrcode.react";
import { Ticket, ScanLine } from "lucide-react";
import { addDays } from "date-fns";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import {
  hbeOgttSignal,
  newVoucherCode,
  recommendedTest,
} from "../../services/careSchedule";
import { patchVoucherStatus } from "../../services/platformApi";
import type { FollowUpStatus, Screening, Voucher } from "../../types";
import { En } from "../layout/UI";

export const VOUCHER_STATUS_BN: Record<FollowUpStatus, string> = {
  upcoming: "আসন্ন · Upcoming",
  completed: "সম্পন্ন · Completed",
  missed: "মিস হয়েছে · Missed",
  rescheduled: "পুনর্নির্ধারিত · Rescheduled",
};

export const voucherUrl = (code: string) =>
  `${typeof window !== "undefined" ? window.location.origin : ""}/voucher/${code}`;

/** Latest Yellow/Red screening of the patient, most urgent first. */
export function referralTrigger(screenings: Screening[], patientId: string) {
  const latestByModule = screenings
    .filter((s) => s.patientId === patientId)
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
    .filter((s, i, arr) => arr.findIndex((x) => x.module === s.module) === i)
    .filter((s) => s.severity !== "green");
  // Diabetes first (lab test with discount), then red before yellow.
  return latestByModule.sort(
    (a, b) =>
      Number(b.module === "diabetes") - Number(a.module === "diabetes") ||
      Number(b.severity === "red") - Number(a.severity === "red"),
  )[0];
}

/** QR partner-lab voucher. The QR encodes only the opaque voucher URL — zero PII. */
export function VoucherCard({ compact = false }: { compact?: boolean }) {
  const store = useOfflineStore();
  const { active } = store;
  const [msg, setMsg] = useState("");
  const voucher = store.vouchers.find((v) => v.patientId === active.id && v.status !== "completed")
    ?? store.vouchers.find((v) => v.patientId === active.id);
  const trigger = referralTrigger(store.screenings, active.id);

  if (!voucher && !trigger) return null;

  if (!voucher && trigger) {
    const hbe = hbeOgttSignal(store.screenings, store.labReports, active.id).flagged;
    const rec = recommendedTest(trigger, hbe);
    return (
      <div className="voucher-card">
        <Ticket size={20} />
        <p>
          {trigger.severity === "red" ? "লাল" : "হলুদ"} সতর্কতা: <b>{rec.test}</b> এর জন্য পার্টনার ল্যাব ভাউচার তৈরি করুন।
        </p>
        <button
          type="button"
          className="button full"
          onClick={async () => {
            const now = new Date();
            const v: Voucher = {
              id: crypto.randomUUID(),
              code: newVoucherCode(rec.slug),
              patientId: active.id,
              screeningId: trigger.id,
              test: rec.test,
              discountPct: 10,
              status: "upcoming",
              issuedAt: now.toISOString(),
              expiresAt: addDays(now, 30).toISOString(),
              history: [{ status: "upcoming", at: now.toISOString(), note: "issued" }],
              updatedAt: now.toISOString(),
            };
            await store.saveVoucher(v);
            if (store.online) void store.syncNow();
          }}
        >
          ভাউচার তৈরি করুন · Generate lab voucher
        </button>
      </div>
    );
  }

  const v = voucher!;
  return (
    <div className="voucher-card issued" data-testid="voucher-card">
      <div className="voucher-head">
        <Ticket size={20} />
        <div>
          <strong>পার্টনার ল্যাব ভাউচার</strong>
          <En>Partner lab discount voucher</En>
        </div>
        <span className={`followup-status ${v.status}`}>{VOUCHER_STATUS_BN[v.status]}</span>
      </div>
      <div className="voucher-body">
        <div className="voucher-qr" aria-label={`QR code for voucher ${v.code}`}>
          <QRCodeSVG value={voucherUrl(v.code)} size={compact ? 96 : 128} level="M" marginSize={2} />
        </div>
        <div className="voucher-info">
          <span className="voucher-code numeric">{v.code}</span>
          <span>পরীক্ষা: <b>{v.test}</b></span>
          <span>প্রস্তাবিত ছাড়: <b className="numeric">{v.discountPct}%</b> <small>(proposed partner-lab discount)</small></span>
          <span className="numeric small-note">মেয়াদ: {v.expiresAt.slice(0, 10)}</span>
          <small className="small-note">QR-এ শুধু ভাউচার কোড — নাম/ফোন/রোগ নেই। Opaque code only, no PII.</small>
        </div>
      </div>
      {!compact && (
        <div className="voucher-actions">
          <label>
            রেফারেল অবস্থা
            <select
              value={v.status}
              disabled={!!v.redeemedAt}
              onChange={async (e) => {
                const status = e.target.value as FollowUpStatus;
                const at = new Date().toISOString();
                await store.saveVoucher({ ...v, status, history: [...v.history, { status, at }] });
                setMsg("");
                try {
                  await patchVoucherStatus(v.code, status);
                } catch {
                  setMsg("অফলাইনে সংরক্ষিত — সিঙ্কের সময় পাঠানো হবে। Saved offline; will sync.");
                }
              }}
            >
              {(Object.keys(VOUCHER_STATUS_BN) as FollowUpStatus[]).map((s) => (
                <option key={s} value={s}>{VOUCHER_STATUS_BN[s]}</option>
              ))}
            </select>
          </label>
          <Link className="button secondary" to={`/voucher/${v.code}`}>
            <ScanLine size={16} /> ল্যাব যাচাই · Lab verify
          </Link>
        </div>
      )}
      {msg && <p className="small-note" role="status">{msg}</p>}
    </div>
  );
}
