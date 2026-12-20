import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Camera, ScanLine } from "lucide-react";
import { useUser } from "../../hooks/useSession";
import { fetchRedemptions, type PublicVoucher } from "../../services/platformApi";
import { when } from "../../services/format";
import { StaffShell } from "../layout/StaffShell";
import { En, ErrorBox } from "../layout/UI";
import { QrScanner } from "./QrScanner";

export const LabShell = () => <StaffShell className="lab" />;

/** A partner lab can look up a voucher code and see its own redemptions, nothing about patients. */
export function LabHome() {
  const user = useUser();
  const navigate = useNavigate();
  const [done, setDone] = useState<{ total: number; vouchers: PublicVoucher[] }>();
  const [error, setError] = useState("");
  const [scanning, setScanning] = useState(false);
  useEffect(() => {
    fetchRedemptions().then(setDone, (e: Error) => setError(e.message));
  }, []);
  return (
    <>
      <div className="staff-title">
        <div>
          <h1>ভাউচার যাচাই</h1>
          <En>Check a voucher · {user.facility ?? user.name}</En>
        </div>
      </div>
      <form
        className="form-stack care-card"
        onSubmit={(e) => {
          e.preventDefault();
          const code = String(new FormData(e.currentTarget).get("code")).trim().toUpperCase();
          navigate(`/voucher/${encodeURIComponent(code)}`);
        }}
      >
        <label>
          ভাউচার কোড<En>Voucher code</En>
          <input
            name="code"
            className="numeric"
            required
            autoFocus
            maxLength={24}
            placeholder="MN-OGTT-482137"
            autoCapitalize="characters"
            autoComplete="off"
          />
        </label>
        <button type="submit" className="button full">
          <ScanLine size={17} /> যাচাই করুন<En>Check</En>
        </button>
        <button
          type="button"
          className="button secondary full"
          onClick={() => setScanning(true)}
        >
          <Camera size={17} /> QR কোড স্ক্যান করুন<En>Scan QR code</En>
        </button>
        <p className="small-note">
          রোগীর QR কোড সরাসরি ক্যামেরায় স্ক্যান করুন অথবা উপরে কোড লিখুন।
          <En>Scan the patient's QR code in-app, upload a QR image, or enter the code above.</En>
        </p>
      </form>
      {scanning && (
        <QrScanner
          onClose={() => setScanning(false)}
          onDetected={(code) => {
            setScanning(false);
            navigate(`/voucher/${encodeURIComponent(code)}`);
          }}
        />
      )}
      <section className="care-card">
        <strong>
          ব্যবহৃত ভাউচার {done && <span className="numeric">({done.total})</span>}
          <En>Vouchers completed by your lab</En>
        </strong>
        <ErrorBox>{error}</ErrorBox>
        {done && !done.vouchers.length && <p className="small-note">এখনও নেই।<En>None yet.</En></p>}
        {!!done?.vouchers.length && (
          <div className="table-scroll">
            <table className="mini-table">
              <thead>
                <tr>
                  <th>কোড<En>Code</En></th>
                  <th>পরীক্ষা<En>Test</En></th>
                  <th>সময়<En>When</En></th>
                </tr>
              </thead>
              <tbody>
                {done.vouchers.map((v) => (
                  <tr key={v.code}>
                    <td className="numeric">{v.code}</td>
                    <td>{v.test}</td>
                    <td className="numeric">{when(v.redeemedAt)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
