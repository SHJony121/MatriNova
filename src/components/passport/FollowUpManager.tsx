import { useState } from "react";
import { CalendarPlus, Check, RotateCcw, Trash2, XCircle } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import type { FollowUp, FollowUpKind, FollowUpStatus } from "../../types";
import { En, ErrorBox, Listen } from "../layout/UI";

const kindLabels: Record<FollowUpKind, string> = {
  doctor: "ডাক্তার সাক্ষাৎ",
  lab: "ল্যাব পরীক্ষা",
  anc: "গর্ভকালীন চেকআপ (ANC)",
  postpartum: "প্রসবোত্তর ফলো-আপ",
  child: "শিশুর স্বাস্থ্য পরীক্ষা",
};

const statusLabels: Record<FollowUpStatus, string> = {
  upcoming: "আসন্ন",
  completed: "সম্পন্ন",
  missed: "মিস হয়েছে",
  rescheduled: "পুনঃনির্ধারিত",
};

export function FollowUpManager() {
  const store = useOfflineStore();
  const items = store.followUps.filter((f) => f.patientId === store.active.id);

  const [title, setTitle] = useState(""),
    [kind, setKind] = useState<FollowUpKind>("lab"),
    [date, setDate] = useState(() => {
      const d = new Date(Date.now() + 7 * 86400000);
      return d.toISOString().slice(0, 10);
    }),
    [time, setTime] = useState("10:00"),
    [notes, setNotes] = useState(""),
    [error, setError] = useState("");

  const addFollowUp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (!title.trim() || !date) {
      setError("ফলো-আপের শিরোনাম ও তারিখ দিন।");
      return;
    }
    const item: FollowUp = {
      id: crypto.randomUUID(),
      patientId: store.active.id,
      childId: kind === "child" ? store.active.activeChildId : undefined,
      title: title.trim(),
      kind,
      scheduledAt: `${date}T${time || "10:00"}`,
      status: "upcoming",
      notes: notes.trim() || undefined,
      createdAt: new Date().toISOString(),
    };
    await store.saveFollowUp(item);
    setTitle("");
    setNotes("");
  };

  const updateStatus = async (item: FollowUp, status: FollowUpStatus) => {
    let scheduledAt = item.scheduledAt;
    if (status === "rescheduled") {
      const next = new Date(Date.now() + 7 * 86400000)
        .toISOString()
        .slice(0, 10);
      scheduledAt = `${next}T10:00`;
    }
    await store.saveFollowUp({ ...item, status, scheduledAt });
  };

  return (
    <div className="followup-section">
      <div className="section-heading">
        <div>
          <h2>স্মার্ট ফলো-আপ ও রিমাইন্ডার</h2>
          <En>{store.readOnly ? "Your appointments and lab visits" : "Schedule appointments, lab visits & track completion"}</En>
        </div>
      </div>

      {!store.readOnly && <form className="form-stack clinical-form" onSubmit={addFollowUp}>
        <label>
          ফলো-আপের ধরন
          <select
            value={kind}
            onChange={(e) => setKind(e.target.value as FollowUpKind)}
          >
            {Object.entries(kindLabels).map(([k, lbl]) => (
              <option key={k} value={k}>
                {lbl}
              </option>
            ))}
          </select>
        </label>
        <label>
          শিরোনাম
          <input
            type="text"
            required
            maxLength={100}
            placeholder="যেমন: CBC বা 75g OGTT ল্যাব পরীক্ষা"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
        </label>
        <div className="form-grid">
          <label>
            তারিখ
            <input
              type="date"
              required
              value={date}
              onChange={(e) => setDate(e.target.value)}
            />
          </label>
          <label>
            সময়
            <input
              type="time"
              value={time}
              onChange={(e) => setTime(e.target.value)}
            />
          </label>
        </div>
        <label>
          নির্দেশনা / নোট (ঐচ্ছিক)
          <input
            type="text"
            maxLength={160}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
          />
        </label>
        <ErrorBox>{error}</ErrorBox>
        <button type="submit" className="button full">
          <CalendarPlus size={17} />
          ফলো-আপ যোগ করুন
        </button>
      </form>}

      <div className="followup-list">
        {items.length === 0 ? (
          <p className="small-note">এখনও কোনো ফলো-আপ নির্ধারিত নেই।</p>
        ) : (
          items.map((item) => (
            <article className={`followup-card ${item.status}`} key={item.id}>
              <div className="followup-top">
                <div>
                  <span className="followup-kind">{kindLabels[item.kind]}</span>
                  <strong>{item.title}</strong>
                  <p className="numeric">{item.scheduledAt.replace("T", " · ")}</p>
                </div>
                <span className={`followup-status ${item.status}`}>
                  {statusLabels[item.status]}
                </span>
              </div>
              {item.notes && <p className="small-note">{item.notes}</p>}
              {!store.readOnly && <div className="followup-actions">
                <button
                  type="button"
                  className="button secondary"
                  onClick={() => updateStatus(item, "completed")}
                >
                  <Check size={15} /> সম্পন্ন
                </button>
                <button
                  type="button"
                  className="button subtle"
                  onClick={() => updateStatus(item, "rescheduled")}
                >
                  <RotateCcw size={15} /> +৭ দিন
                </button>
                <button
                  type="button"
                  className="button subtle"
                  onClick={() => updateStatus(item, "missed")}
                >
                  <XCircle size={15} /> মিস
                </button>
                <button
                  type="button"
                  className="icon-button"
                  aria-label="ফলো-আপ মুছুন"
                  onClick={() => store.removeFollowUp(item.id)}
                >
                  <Trash2 size={16} />
                </button>
              </div>}
              <Listen
                text={`মনে করিয়ে দেওয়া হচ্ছে: ${store.active.mother}-এর ${item.title} নির্ধারিত তারিখ ${item.scheduledAt.slice(0, 10)}।`}
              />
            </article>
          ))
        )}
      </div>
    </div>
  );
}
