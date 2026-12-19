import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { BadgeCheck, FlaskConical, RefreshCw } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import {
  ApiError,
  fetchVoucher,
  redeemVoucher,
  type PublicVoucher,
} from "../../services/platformApi";
import { PageTitle, En, ErrorBox } from "../layout/UI";
import { VOUCHER_STATUS_BN } from "../passport/VoucherCard";

/**
 * Partner-lab verification screen. Shows ONLY non-PII voucher fields and lets lab
 * staff mark it redeemed; the server rejects a second redemption with HTTP 409.
 */
export function VoucherVerify() {
  const { code = "" } = useParams();
  const store = useOfflineStore();
  const [voucher, setVoucher] = useState<PublicVoucher>();
  const [source, setSource] = useState<"server" | "local">("server");
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");
  const [busy, setBusy] = useState(false);
  const [labName, setLabName] = useState("");

  const load = useCallback(async () => {
    setError("");
    try {
      // Push any locally issued voucher first so a freshly generated code is known to the server.
      await store.syncNow();
      setVoucher(await fetchVoucher(code));
      setSource("server");
    } catch (e) {
      const local = store.vouchers.find((v) => v.code === code);
      if (local) {
        setVoucher({
          code: local.code,
          test: local.test,
          discountPct: local.discountPct,
          status: local.status,
          issuedAt: local.issuedAt,
          expiresAt: local.expiresAt,
          redeemedAt: local.redeemedAt,
          expired: false,
          history: local.history,
        });
        setSource("local");
      }
      setError(
        e instanceof ApiError && e.status === 404
          ? "এই কোডের কোনো ভাউচার সার্ভারে নেই। Voucher not found."
          : `${(e as Error).message} — সার্ভার ছাড়া রিডিম করা যাবে না। Redemption needs the server.`,
      );
    }
  }, [code]);

  useEffect(() => {
    void load();
  }, [load]);

  const redeemed = voucher?.status === "completed" || !!voucher?.redeemedAt;

  return (
    <>
      <PageTitle title="পার্টনার ল্যাব যাচাই" english="Partner lab verify / redeem" kicker="ল্যাব স্টাফ" />
      <div className="voucher-verify">
        <div className="voucher-head">
          <FlaskConical size={22} />
          <div>
            <strong className="voucher-code numeric">{code}</strong>
            <En>{source === "server" ? "Verified with MatriNova server" : "Local preview (not verified)"}</En>
          </div>
        </div>
        {voucher && (
          <dl className="voucher-dl">
            <dt>কোড · Code</dt>
            <dd className="numeric">{voucher.code}</dd>
            <dt>প্রস্তাবিত পরীক্ষা · Recommended test</dt>
            <dd>{voucher.test}</dd>
            <dt>পার্টনার ছাড় · Partner discount</dt>
            <dd className="numeric">{voucher.discountPct}%</dd>
            <dt>অবস্থা · Status</dt>
            <dd>
              <span className={`followup-status ${voucher.status}`}>{VOUCHER_STATUS_BN[voucher.status]}</span>
              {voucher.expired && <b className="danger-text"> · মেয়াদোত্তীর্ণ / Expired</b>}
            </dd>
            {voucher.redeemedAt && (
              <>
                <dt>রিডিম সময় · Redeemed at</dt>
                <dd className="numeric">{voucher.redeemedAt.replace("T", " ").slice(0, 16)}</dd>
              </>
            )}
          </dl>
        )}
        <p className="small-note">
          রোগীর নাম, ফোন বা রোগ নির্ণয় এখানে দেখানো হয় না। No patient name, phone or diagnosis is shown.
        </p>
        {source === "server" && voucher && !redeemed && !voucher.expired && (
          <>
            <label>
              ল্যাবের নাম (ঐচ্ছিক)
              <input value={labName} maxLength={120} onChange={(e) => setLabName(e.target.value)} />
            </label>
            <button
              type="button"
              className="button full"
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                setError("");
                try {
                  setVoucher(await redeemVoucher(code, labName || undefined));
                  setOk("রিডিম সম্পন্ন · Marked redeemed. Supervisor stats updated.");
                  await store.syncNow();
                } catch (e) {
                  setError(
                    e instanceof ApiError && e.status === 409
                      ? "এই ভাউচার আগেই ব্যবহার হয়েছে — দ্বিতীয়বার রিডিম করা যাবে না। Already redeemed (409)."
                      : (e as Error).message,
                  );
                  if (e instanceof ApiError && e.status === 409) void load();
                } finally {
                  setBusy(false);
                }
              }}
            >
              <BadgeCheck size={18} /> রিডিম করুন · Mark redeemed
            </button>
          </>
        )}
        {redeemed && (
          <div className="info-box" role="status">
            <strong>ইতিমধ্যে রিডিম হয়েছে · Already redeemed</strong>
          </div>
        )}
        {ok && <p className="small-note" role="status">{ok}</p>}
        <ErrorBox>{error}</ErrorBox>
        <button type="button" className="button subtle full" onClick={() => void load()}>
          <RefreshCw size={16} /> আবার যাচাই · Re-check
        </button>
      </div>
    </>
  );
}
