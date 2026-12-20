import { Link } from "react-router-dom";
import { ArrowUpRight, Baby, Eye, Fingerprint } from "lucide-react";
import { En } from "../layout/UI";

const modules = [
  {
    id: "anemia",
    title: "অ্যানিমিয়া স্ক্যানার",
    english: "Anemia Scanner",
    desc: "৫ সেকেন্ডে চোখের ছবি",
    detail: "Card-free conjunctiva scan",
    time: "৫ সেকেন্ড",
    icon: Eye,
  },
  {
    id: "diabetes",
    title: "ডায়াবেটিস ঝুঁকি",
    english: "Diabetes & HbA1c Risk",
    desc: "৩০ সেকেন্ডে আঙুলের ফ্ল্যাশ ভিডিও",
    detail: "PPG vascular risk screening",
    time: "৩০ সেকেন্ড",
    icon: Fingerprint,
  },
  {
    id: "breathing",
    title: "শিশুর শ্বাস-প্রশ্বাস",
    english: "Baby Breathing & Pneumonia",
    desc: "৩০ সেকেন্ডে বুকের ভিডিও",
    detail: "Contactless IMCI monitor",
    time: "৩০ সেকেন্ড",
    icon: Baby,
  },
];

/** The three checks, for health workers and for mothers at home. */
export function ScreeningCards() {
  return (
    <div className="module-list">
      {modules.map(
        ({ id, title, english, desc, detail, time, icon: Icon }, i) => (
          <Link
            key={id}
            to={`/screen/${id}`}
            className={`module-card ${id}`}
          >
            <div className="module-top">
              <div className="module-icon">
                <Icon size={24} strokeWidth={1.6} />
              </div>
              <div className="module-title">
                <h3>{title}</h3>
                <En>{english}</En>
              </div>
              <ArrowUpRight size={20} className="module-arrow" />
            </div>
            <div className="module-bottom">
              <div>
                <p>{desc}</p>
                <En>{detail}</En>
              </div>
              <span className="duration">
                <span className="tiny-clock" />
                {time}
              </span>
            </div>
            <span className="module-number">0{i + 1}</span>
          </Link>
        ),
      )}
    </div>
  );
}
