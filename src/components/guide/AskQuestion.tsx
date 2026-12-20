import { useState } from "react";
import { Baby, ClipboardList, Droplet, HeartHandshake, Mic, MicOff, Phone, Salad, Send, Siren, type LucideIcon } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { useBanglaTTS } from "../../hooks/useBanglaTTS";
import { answer, QUICK_ASKS, type AssistantAnswer } from "../../services/assistant";
import { withoutNames } from "../../services/spokenText";
import { En, Listen } from "../layout/UI";

const ICONS: Record<(typeof QUICK_ASKS)[number]["icon"], LucideIcon> = {
  report: ClipboardList,
  siren: Siren,
  salad: Salad,
  baby: Baby,
  droplet: Droplet,
  heart: HeartHandshake,
};

type Recognition = {
  lang: string;
  interimResults: boolean;
  onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
  onerror: () => void;
  onend: () => void;
  start: () => void;
  stop: () => void;
};

function recognizer(): Recognition | null {
  const w = window as unknown as { SpeechRecognition?: new () => Recognition; webkitSpeechRecognition?: new () => Recognition };
  const Ctor = w.SpeechRecognition ?? w.webkitSpeechRecognition;
  return Ctor ? new Ctor() : null;
}

/** Ask by voice, by a picture button or by typing; answers come only from the reviewed Bangla bank. */
export function AskQuestion() {
  const { active, screenings, labReports } = useOfflineStore();
  const tts = useBanglaTTS();
  const [text, setText] = useState(""),
    [reply, setReply] = useState<AssistantAnswer | null>(null),
    [asked, setAsked] = useState(""),
    [listening, setListening] = useState(false),
    [micError, setMicError] = useState("");
  const canListen = typeof window !== "undefined" && recognizer() !== null;

  const ask = (q: string) => {
    const a = answer(q, { patient: active, screenings, labReports });
    setAsked(q);
    setReply(a);
    setText("");
    if (!tts.speaking && !tts.loading) tts.speak(a.text, { serverText: withoutNames(a.text, active) });
  };

  const listen = () => {
    const r = recognizer();
    if (!r) return;
    setMicError("");
    r.lang = "bn-BD";
    r.interimResults = false;
    r.onresult = (e) => {
      const said = e.results[0]?.[0]?.transcript ?? "";
      if (said) ask(said);
    };
    r.onerror = () => setMicError("কথা শোনা যায়নি। আবার চেষ্টা করুন বা নিচের ছবিতে চাপুন।");
    r.onend = () => setListening(false);
    setListening(true);
    r.start();
  };

  return (
    <section className="care-card ask-card" data-testid="ask">
      <div className="care-card-head">
        <Mic size={22} />
        <div>
          <strong>প্রশ্ন করুন</strong>
          <En>Ask a question by voice or tap a picture</En>
        </div>
      </div>
      {canListen && (
        <button type="button" className={`ask-mic ${listening ? "on" : ""}`} onClick={listen} disabled={listening}>
          {listening ? <MicOff size={34} /> : <Mic size={34} />}
          <span>{listening ? "শুনছি… বলুন" : "চাপুন, তারপর বাংলায় বলুন"}</span>
        </button>
      )}
      {micError && <p className="small-note" role="status">{micError}</p>}
      <div className="ask-quick">
        {QUICK_ASKS.map((b) => {
          const Icon = ICONS[b.icon];
          return (
            <button key={b.q} type="button" onClick={() => ask(b.q)}>
              <Icon size={26} />
              <span>{b.label}</span>
            </button>
          );
        })}
      </div>
      <form
        className="ask-type"
        onSubmit={(e) => {
          e.preventDefault();
          if (text.trim()) ask(text);
        }}
      >
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="অথবা এখানে লিখুন…" aria-label="প্রশ্ন লিখুন" />
        <button type="submit" className="button" aria-label="জিজ্ঞেস করুন">
          <Send size={18} />
        </button>
      </form>
      {reply && (
        <div className={`ask-reply ${reply.kind}`} role="status" data-testid="ask-reply" data-kind={reply.kind}>
          <p className="small-note">
            আপনার প্রশ্ন: {asked}
            {reply.matched && reply.matched !== asked ? ` · যে প্রশ্নের উত্তর: ${reply.matched}` : ""}
          </p>
          <p>{reply.text}</p>
          {reply.kind === "emergency" && (
            <a className="button danger full" href={`tel:${reply.phone ?? "999"}`}>
              <Phone size={18} /> {reply.phone ? "হাসপাতালে ফোন করুন" : "৯৯৯-এ ফোন করুন"}
            </a>
          )}
          <Listen full text={reply.text} />
        </div>
      )}
      <p className="small-note">
        উত্তর আসে স্বাস্থ্য নির্দেশিকা থেকে লেখা আমাদের নিজস্ব তালিকা থেকে, ফোনেই। কোনো ওষুধের নাম বা মাত্রা বলা হয় না।
        {canListen ? " কথা বলে প্রশ্ন করতে ইন্টারনেট লাগে।" : ""}
        <En>Answers come from our reviewed list, on the phone. No medicines or doses.{canListen ? " Voice input needs internet." : ""}</En>
      </p>
    </section>
  );
}
