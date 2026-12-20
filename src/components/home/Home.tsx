import { Link } from "react-router-dom";
import {
  ArrowUpRight,
  ArrowRight,
  Eye,
  Fingerprint,
  Baby,
  ShieldCheck,
  Heart,
  Sun,
  Activity,
} from "lucide-react";
import { PatientCard } from "./PatientCard";
import { PriorityList } from "./PriorityList";
import { PregnancyDashboard } from "./PregnancyDashboard";
import { En } from "../layout/UI";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { Timeline } from "../passport/Timeline";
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
export function Home() {
  const { screenings, active, demo, bangla } = useOfflineStore();
  const records = screenings.filter((s) => s.patientId === active.id);
  return (
    <>
      <section className="grid-band grid-crosshairs">
        <div className="greeting">
          <div className="greeting-kicker">
            <Sun size={14} />
            সুস্থতার পথে, একসাথে
          </div>
          <h1>
            যত্ন শুরু হোক এখানেই<span>.</span>
          </h1>
          <En>A little care. A healthier tomorrow.</En>
        </div>
        <PatientCard />
        <PregnancyDashboard />
      </section>
      <PriorityList />
      <section className="grid-band grid-crosshairs screening-section">
        <div className="section-heading">
          <div>
            <h2>স্বাস্থ্য পরীক্ষা</h2>
            <En>QUICK SCREENINGS</En>
          </div>
          <span className="section-tag">
            <span className="status-dot" />
            সবগুলো প্রস্তুত
          </span>
        </div>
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
        <div className="trust-note">
          <ShieldCheck size={18} />
          <span>
            বাড়তি যন্ত্র নয়। আপনার ফোনই যথেষ্ট।
            <En>No extra device needed. Records are kept when offline.</En>
          </span>
        </div>
      </section>
      <section className="grid-band grid-crosshairs recent-section">
        <div className="section-heading">
          <div>
            <h2>সাম্প্রতিক পরীক্ষা</h2>
            <En>RECENT ACTIVITY</En>
          </div>
          <Link className="text-link" to="/passport">
            সব দেখুন <ArrowRight size={15} />
          </Link>
        </div>
        <Timeline records={records.slice(0, 3)} compact />
      </section>
      <section className="grid-band grid-footer-band">
        <div className="home-footer">
          <Heart size={13} />
          <span>
            মায়ের সুস্থতা, শিশুর সুন্দর আগামী · From Pregnancy to Parenthood
          </span>
        </div>
        {demo && (
          <div className="demo-footer">
            <Activity size={12} />
            {bangla
              ? "ডেমো পরিবেশ · ফল নমুনা মাত্র"
              : "DEMO WORKSPACE · SAMPLE RESULTS"}
          </div>
        )}
      </section>
    </>
  );
}
