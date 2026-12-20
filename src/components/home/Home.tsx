import { ChevronRight, Info } from "lucide-react";
import { Link } from "react-router-dom";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { needsAttention } from "../../services/priorities";
import { En } from "../layout/UI";
import { Timeline } from "../passport/Timeline";
import { MotherCare } from "./MotherHome";
import { HowToUse } from "./HowToUse";
import { PatientCard } from "./PatientCard";
import { PriorityList } from "./PriorityList";
import { ScreeningCards } from "./ScreeningCards";

export function Home() {
  const { active, screenings, readOnly, patients, followUps, labReports } = useOfflineStore();
  const priorities = readOnly ? [] : needsAttention(patients, screenings, followUps, undefined, labReports);
  const records = screenings.filter((s) => s.patientId === active.id);
  return (
    <div className="home">
      <section className="home-section" aria-labelledby="profile-heading">
        <div>
          <h1 id="profile-heading">{readOnly ? "আমার প্রোফাইল" : "রোগীর প্রোফাইল"}</h1>
          <En>{readOnly ? "My profile" : "Patient profile"}</En>
        </div>
        <PatientCard withBanner />
      </section>

      <HowToUse mother={readOnly} />

      {priorities.length > 0 && <PriorityList list={priorities} />}

      <section className="home-section" aria-labelledby="screenings-heading">
        <div>
          <h2 id="screenings-heading">স্বাস্থ্য পরীক্ষা</h2>
          <En>Screenings</En>
        </div>
        <ScreeningCards />
        <p className="screening-note">
          <Info size={16} />
          <span>
            {readOnly ? (
              <>
                ফল স্বাস্থ্যকর্মীও দেখতে পাবেন। অসুস্থ লাগলে ফলের অপেক্ষা না করে সাহায্য নিন।
                <En>Your health worker can see results. If unwell, get help now.</En>
              </>
            ) : (
              <>
                জরুরি অবস্থায় ডাক্তার দেখান।<En>Seek urgent care in an emergency.</En>
              </>
            )}
          </span>
        </p>
      </section>

      <section className="home-section recent-section" aria-labelledby="activity-heading">
        <div className="section-heading">
          <div>
            <h2 id="activity-heading">সাম্প্রতিক পরীক্ষা</h2>
            <En>Recent screenings</En>
          </div>
          <Link className="all-results" to="/passport?tab=history">
            সব <En>All</En>
            <ChevronRight size={16} />
          </Link>
        </div>
        <Timeline records={records.slice(0, 3)} compact />
        {readOnly && (
          <p className="small-note">
            এগুলো প্রাথমিক পরীক্ষা, রোগ নির্ণয় নয়।
            <En>Screening results only. They cannot confirm a diagnosis.</En>
          </p>
        )}
      </section>

      {readOnly && <MotherCare />}
    </div>
  );
}
