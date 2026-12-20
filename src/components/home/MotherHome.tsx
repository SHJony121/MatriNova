import { CalendarClock, Phone, Stethoscope } from "lucide-react";
import { Link } from "react-router-dom";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { En } from "../layout/UI";
import { HbeOgttBanner } from "../care/HbeOgttBanner";
import { EpiTimeline } from "../care/EpiTimeline";
import { Timeline } from "../passport/Timeline";
import { VoucherCard } from "../passport/VoucherCard";
import { PatientCard } from "./PatientCard";
import { PregnancyDashboard } from "./PregnancyDashboard";
import { ScreeningCards } from "./ScreeningCards";

/** A mother's own page: her family, her results and what comes next. She can add home checks, not edit. */
export function MotherHome() {
  const { active, screenings, followUps, careWorker } = useOfflineStore();
  const results = screenings.filter((s) => s.patientId === active.id);
  const next = followUps.filter((f) => f.patientId === active.id && f.status !== "completed");
  return (
    <>
      <section className="grid-band grid-crosshairs">
        <div className="greeting">
          <h1>
            আসসালামু আলাইকুম<span>.</span>
          </h1>
          <En>Your health record, in one place.</En>
        </div>
        <PatientCard />
        <PregnancyDashboard />
      </section>

      <section className="grid-band grid-crosshairs screening-section">
        <div className="section-heading">
          <div>
            <h2>ঘরে বসে পরীক্ষা</h2>
            <En>CHECK AT HOME</En>
          </div>
        </div>
        <ScreeningCards />
        <p className="small-note">
          ফল আপনার স্বাস্থ্যকর্মীও দেখতে পাবেন। অসুস্থ লাগলে পরীক্ষার ফলের অপেক্ষা করবেন না, এখনই সাহায্য নিন।
          <En>Your health worker can see the results too. If you feel unwell, get help now, whatever the result says.</En>
        </p>
      </section>

      <section className="grid-band grid-crosshairs home-columns">
        <div className="care-card">
          <div className="care-card-head">
            <Stethoscope size={20} />
            <div>
              <strong>{careWorker ? careWorker.name : "স্বাস্থ্যকর্মী এখনও নির্ধারিত হয়নি"}</strong>
              <En>{careWorker ? `Your health worker${careWorker.facility ? ` · ${careWorker.facility}` : ""}` : "No health worker assigned yet"}</En>
            </div>
          </div>
          <p className="small-note">
            তথ্য ভুল মনে হলে বা কোনো প্রশ্ন থাকলে তাঁকে জানান।
            <En>Tell them if something here looks wrong or you have a question.</En>
          </p>
          <a className="button danger full" href="tel:999">
            <Phone size={17} /> জরুরি হলে ৯৯৯ · Emergency 999
          </a>
        </div>
        <div className="care-card">
          <div className="care-card-head">
            <CalendarClock size={20} />
            <div>
              <strong>পরবর্তী সাক্ষাৎ</strong>
              <En>Your next visits</En>
            </div>
          </div>
          {next.length ? (
            next.slice(0, 4).map((f) => (
              <div className="summary-row-item" key={f.id}>
                <span>{f.title}</span>
                <span className="numeric">{f.scheduledAt.slice(0, 10)}</span>
              </div>
            ))
          ) : (
            <p className="small-note">
              কোনো সাক্ষাৎ নির্ধারিত নেই। <En>Nothing is scheduled.</En>
            </p>
          )}
        </div>
      </section>

      <section className="grid-band grid-crosshairs">
        <HbeOgttBanner />
        <VoucherCard />
        <EpiTimeline />
      </section>

      <section className="grid-band grid-crosshairs recent-section">
        <div className="section-heading">
          <div>
            <h2>আমার পরীক্ষার ফল</h2>
            <En>MY RESULTS</En>
          </div>
          <Link className="text-link" to="/passport">
            সব দেখুন
          </Link>
        </div>
        <Timeline records={results.slice(0, 4)} compact />
        <p className="small-note">
          এগুলো প্রাথমিক পরীক্ষা, রোগ নির্ণয় নয়। <En>These are screening results, not a diagnosis.</En>
        </p>
      </section>
    </>
  );
}
