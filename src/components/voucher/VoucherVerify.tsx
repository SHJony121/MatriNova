import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { BadgeCheck, FlaskConical, RefreshCw } from "lucide-react";
import { useUser } from "../../hooks/useSession";
import { ApiError, fetchVoucher, redeemVoucher, type PublicVoucher } from "../../services/platformApi";
import { when } from "../../services/format";
import { PageTitle, En, ErrorBox } from "../layout/UI";
import { VOUCHER_STATUS_BN } from "../passport/VoucherCard";

/** Opened by the QR code. Shows no patient details; only a signed-in lab can redeem, and only once. */
export function VoucherVerify() {
  const { code = "" } = useParams();
  const { role } = useUser();
  const [voucher, setVoucher] = useState<PublicVoucher>();
  const [error, setError] = useState("");
  const [ok, setOk] = useState(false);
  const [busy, setBusy] = useState(true);

  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      setVoucher(await fetchVoucher(code));
    } catch (e) {
      setVoucher(undefined);
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }, [code]);

  useEffect(() => {
    setOk(false);
    void load();
  }, [load]);

  const redeemed = voucher?.status === "completed" || !!voucher?.redeemedAt;

  return (
    <div className="narrow-page">
      <PageTitle title="পার্টনার ল্যাব যাচাই" english="Partner lab voucher" />
      <div className="voucher-verify">
        <div className="voucher-head">
          <FlaskConical size={22} />
          <div>
            <strong className="voucher-code numeric">{code}</strong>
            <En>{voucher ? "Checked with the MatriNova server" : busy ? "Checking…" : "Not verified"}</En>
          </div>
        </div>
        {voucher && (
          <dl className="voucher-dl">
            <dt>পরীক্ষা<En>Test</En></dt>
            <dd>{voucher.test}</dd>
            <dt>প্রস্তাবিত ছাড়<En>Proposed discount</En></dt>
            <dd className="numeric">{voucher.discountPct}%</dd>
            <dt>মেয়াদ<En>Valid until</En></dt>
            <dd className="numeric">{voucher.expiresAt.slice(0, 10)}</dd>
            <dt>অবস্থা<En>Status</En></dt>
            <dd>
              <span className={`followup-status ${voucher.status}`}>{VOUCHER_STATUS_BN[voucher.status]}</span>
              {voucher.expired && <b className="danger-text"> · মেয়াদোত্তীর্ণ<En>Expired</En></b>}
            </dd>
            {voucher.redeemedAt && (
              <>
                <dt>সম্পন্ন<En>Completed at</En></dt>
                <dd className="numeric">{when(voucher.redeemedAt)}</dd>
              </>
            )}
          </dl>
        )}
        <p className="small-note">
          রোগীর নাম, ফোন বা রোগ নির্ণয় এখানে দেখানো হয় না।
          <En>No patient name, phone or diagnosis is shown here.</En>
        </p>
        {role === "lab" && voucher && !redeemed && !voucher.expired && (
          <button
            type="button"
            className="button full"
            disabled={busy}
            onClick={async () => {
              setBusy(true);
              setError("");
              try {
                setVoucher(await redeemVoucher(code));
                setOk(true);
              } catch (e) {
                // Someone else was faster: show the current state with the reason.
                if (e instanceof ApiError && e.status === 409) await load();
                setError((e as Error).message);
              } finally {
                setBusy(false);
              }
            }}
          >
            <BadgeCheck size={18} /> পরীক্ষা সম্পন্ন, ভাউচার ব্যবহার করুন<En>Mark as used</En>
          </button>
        )}
        {redeemed && (
          <div className="info-box" role="status">
            <strong>{ok ? "সম্পন্ন হয়েছে" : "আগেই ব্যবহার হয়েছে"}<En>{ok ? "Marked as used" : "Already used"}</En></strong>
          </div>
        )}
        <ErrorBox>{error}</ErrorBox>
        <button type="button" className="button subtle full" disabled={busy} onClick={() => void load()}>
          <RefreshCw size={16} /> আবার যাচাই<En>Check again</En>
        </button>
      </div>
    </div>
  );
}
