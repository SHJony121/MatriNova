import type { ReactNode } from "react";
import { RefreshCw } from "lucide-react";
import type { SignInState } from "../../services/platformApi";
import { En, ErrorBox } from "../layout/UI";

export function Title({
  bn,
  en,
  error,
  onRefresh,
  children,
}: {
  bn: string;
  en: string;
  error?: string;
  onRefresh?: () => void;
  children?: ReactNode;
}) {
  return (
    <>
      <div className="staff-title">
        <div>
          <h1>{bn}</h1>
          <En>{en}</En>
        </div>
        <div className="staff-tools">
          {children}
          {onRefresh && (
            <button type="button" className="button subtle" aria-label="রিফ্রেশ · Refresh" onClick={onRefresh}>
              <RefreshCw size={16} />
            </button>
          )}
        </div>
      </div>
      <ErrorBox>{error}</ErrorBox>
    </>
  );
}

export function Kpi({ label, en, value, tone = "" }: { label: string; en: string; value: ReactNode; tone?: string }) {
  return (
    <div className={`kpi ${tone}`}>
      <strong className="numeric">{value}</strong>
      <span>{label}</span>
      <En>{en}</En>
    </div>
  );
}

const STATES: Record<SignInState, { bn: string; en: string; tone: string }> = {
  online: { bn: "অনলাইন", en: "Online", tone: "good" },
  signed_in: { bn: "লগইন আছে", en: "Signed in", tone: "warn" },
  signed_out: { bn: "লগআউট", en: "Signed out", tone: "off" },
};

export const StateBadge = ({ state }: { state: SignInState }) => (
  <span className={`state-badge ${STATES[state].tone}`}>{STATES[state].bn}<En>{STATES[state].en}</En></span>
);

export const Loading = () => <p className="loading">লোড হচ্ছে…</p>;
