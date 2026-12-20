import { useEffect, useRef, type ReactNode } from "react";
import { ArrowLeft, Volume2, Square, X, Languages } from "lucide-react";
import { Link } from "react-router-dom";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { useLanguage } from "../../hooks/useLanguage";
import { useBanglaTTS } from "../../hooks/useBanglaTTS";
import { withoutNames } from "../../services/spokenText";
export function En({ children }: { children: ReactNode }) {
  const { bangla } = useLanguage();
  return bangla ? null : <span className="en" lang="en">{children}</span>;
}
export function Brand() {
  return (
    <div className="brand">
      <img src="/icon.svg" width="40" height="40" alt="" />
      <strong>মাতৃনোভা</strong>
    </div>
  );
}

export function LanguageButton() {
  const { bangla, setBangla } = useLanguage();
  return (
    <button
      type="button"
      className="language-button"
      title="ভাষা পরিবর্তন করুন · Switch language"
      onClick={() => setBangla(!bangla)}
    >
      <Languages size={16} />
      {bangla ? "বাংলা" : "বাং+EN"}
    </button>
  );
}

export function PageTitle({ title, english, kicker }: { title: string; english: string; kicker?: string }) {
  return (
    <div className="page-title">
      <Link to="/" className="icon-button page-back" aria-label="হোমে ফিরুন">
        <ArrowLeft size={20} />
      </Link>
      <div>
        <h1>{title}</h1>
        <En>{english}</En>
      </div>
      {kicker && <span className="step-count">{kicker}</span>}
    </div>
  );
}
export function Listen({
  text,
  full = false,
  label,
  iconOnly = false,
  audioSrc,
}: {
  text: string;
  full?: boolean;
  label?: string;
  iconOnly?: boolean;
  audioSrc?: string;
}) {
  const tts = useBanglaTTS();
  const { active } = useOfflineStore();
  return (
    <>
      <button
        type="button"
        className={full ? "button secondary full" : iconOnly ? "listen listen-icon" : "listen"}
        aria-label={iconOnly ? (tts.speaking ? "থামুন" : label) : undefined}
        onClick={() => tts.speak(text, { audioSrc, serverText: withoutNames(text, active) })}
      >
        {tts.speaking ? <Square size={16} /> : <Volume2 size={iconOnly ? 20 : 16} />}
        {!iconOnly &&
          (tts.speaking
            ? "থামুন"
            : tts.loading
              ? "অডিও লোড হচ্ছে…"
              : (label ?? (full ? "বাংলায় শুনুন" : "শুনুন")))}
      </button>
      {tts.fallback && (
        <div className="audio-fallback" role="status">
          এই ফোনে বাংলা কণ্ঠ নেই। {tts.fallback}
        </div>
      )}
    </>
  );
}
export function Modal({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const previous = document.activeElement as HTMLElement;
    ref.current?.showModal();
    return () => previous?.focus();
  }, []);
  return (
    <dialog
      ref={ref}
      className="modal"
      aria-label={title}
      onCancel={onClose}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="modal-head">
        <h2>{title}</h2>
        <button type="button" className="icon-button" onClick={onClose} aria-label="বন্ধ করুন">
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}
export function DemoNotice() {
  const { demo } = useOfflineStore();
  return (
    <div className={`mode-notice ${demo ? "" : "live"}`}>
      <span className="status-dot" />
      <span>{demo ? "ডেমো মোড · সব ফল নমুনা, চিকিৎসার জন্য নয়" : "লাইভ মোড · বিশ্লেষণ সার্ভার প্রয়োজন"}</span>
    </div>
  );
}
export function ErrorBox({ children }: { children: ReactNode }) {
  return children ? (
    <div role="alert" className="error-box">
      {children}
    </div>
  ) : null;
}
