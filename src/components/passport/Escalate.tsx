import { useState } from "react";
import { MessageCircle, MessageSquareText } from "lucide-react";
import type { Screening } from "../../types";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { hasHbeFlag, smsCode, smsLink, whatsappLink, whatsappSlip } from "../../services/escalation";
import { En } from "../layout/UI";

/** 1-tap WhatsApp slip or zero-data SMS code to the Upazila Health Complex for Yellow/Red results. */
export function Escalate({ result }: { result: Screening }) {
  const store = useOfflineStore();
  const patient = store.active;
  const [phone, setPhone] = useState(patient.emergencyContacts?.hospitalPhone ?? "");
  if (result.severity === "green") return null;
  const voucher = store.vouchers.find((v) => v.patientId === patient.id && v.status !== "completed")?.code;
  const hbe = hasHbeFlag(store.screenings, store.labReports, patient.id);
  const sms = smsCode(result, patient, voucher, hbe);
  return (
    <section className="action-card escalate" data-testid="escalate">
      <h3>
        উপজেলা স্বাস্থ্য কমপ্লেক্সে জানান <En>Escalate to the Upazila Health Complex</En>
      </h3>
      <label>
        ক্লিনিক / ডাক্তারের নম্বর <En>Clinic or doctor number (optional)</En>
        <input
          type="tel"
          inputMode="tel"
          placeholder="01XXXXXXXXX"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
        />
      </label>
      <div className="referral-actions">
        <a
          className="button secondary"
          href={whatsappLink(phone, whatsappSlip(result, patient, voucher, hbe))}
          target="_blank"
          rel="noreferrer"
        >
          <MessageCircle size={17} /> WhatsApp রেফারেল
        </a>
        <a className="button secondary" href={smsLink(phone, sms)}>
          <MessageSquareText size={17} /> SMS (ইন্টারনেট ছাড়া)
        </a>
      </div>
      <p className="small-note">
        নাম বা ঠিকানা পাঠানো হয় না, শুধু ছদ্মনাম কোড: <code className="numeric">{sms}</code>{" "}
        <En>Pseudonymous only. SMS works with 0 KB data; WhatsApp needs internet.</En>
      </p>
    </section>
  );
}
