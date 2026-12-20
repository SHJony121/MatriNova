import { useEffect, useRef, type ReactNode } from "react";
import { ArrowLeft, Volume2, Square, X, HeartHandshake } from "lucide-react";
import { Link } from "react-router-dom";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { useLanguage } from "../../hooks/useLanguage";
import { useBanglaTTS } from "../../hooks/useBanglaTTS";
export function En({ children }: { children: ReactNode }) {
  const { bangla } = useLanguage();
  return bangla ? null : <span className="en">{children}</span>;
}
export function Brand() {
  return (
    <div className="brand">
      <div className="brand-symbol">
        <HeartHandshake size={25} />
      </div>
      <div>
        <strong>ম্যাট্রিনোভা</strong>
        <span>MatriNova</span>
      </div>
    </div>
  );
}
export function PageTitle({
  title,
  english,
  kicker,
}: {
  title: string;
  english: string;
  kicker?: string;
}) {
  return (
    <>
      <div className="page-back">
        <Link to="/" aria-label="হোমে ফিরুন">
          <ArrowLeft size={20} />
        </Link>
        <span>{kicker || "মা ও শিশুর যত্ন"}</span>
      </div>
      <div className="page-title">
        <h1>{title}</h1>
        <En>{english}</En>
      </div>
    </>
  );
}
export function Listen({
  text,
  full = false,
  label,
}: {
  text: string;
  full?: boolean;
  label?: string;
}) {
  const tts = useBanglaTTS();
  return (
    <>
      <button
        type="button"
        className={full ? "button secondary full" : "listen"}
        onClick={() => tts.speak(text)}
      >
        {tts.speaking ? <Square size={15} /> : <Volume2 size={16} />}{" "}
        {tts.speaking ? "থামুন" : label ?? (full ? "বাংলায় শুনুন" : "শুনুন")}
      </button>
      {tts.fallback && (
        <div className="audio-fallback" role="status">
          এই ফোনে বাংলা কণ্ঠ নেই। স্বাস্থ্যকর্মী পড়ে শোনান: {tts.fallback}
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
    ref.current?.showModal();
    const previous = document.activeElement as HTMLElement;
    return () => previous?.focus();
  }, []);
  return (
    <dialog
      ref={ref}
      className="modal"
      onCancel={onClose}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="modal-head">
        <h2>{title}</h2>
        <button
          type="button"
          className="icon-button"
          onClick={onClose}
          aria-label="বন্ধ করুন"
        >
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}
export function DemoNotice() {
  const { demo, setDemo } = useOfflineStore();
  return (
    <div className={`mode-notice ${demo ? "" : "live"}`}>
      <span className="status-dot" />
      <span>
        {demo
          ? "ডেমো মোড · সব ফল নমুনা, চিকিৎসার জন্য নয়"
          : "লাইভ মোড · বিশ্লেষণ সার্ভার প্রয়োজন"}
      </span>
      <button
        type="button"
        className="mode-notice-toggle"
        onClick={() => setDemo(!demo)}
      >
        <span>{demo ? "লাইভ করুন" : "ডেমো করুন"}</span>
      </button>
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
