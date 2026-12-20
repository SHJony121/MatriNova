import { Baby, Candy, Droplet, HeartHandshake, Hospital, Salad, Siren, type LucideIcon } from "lucide-react";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { QUESTIONS, orderedChapters, weekAlert, type GuideContext, type GuideIcon } from "../../services/audioGuide";
import { getPatientChildren } from "../../services/careCalculations";
import { En, Listen, PageTitle } from "../layout/UI";

const ICONS: Record<GuideIcon, LucideIcon> = {
  siren: Siren,
  salad: Salad,
  baby: Baby,
  hospital: Hospital,
  droplet: Droplet,
  candy: Candy,
  heart: HeartHandshake,
};

/** Zero-reading Bangla audio hub: big icons, one-tap offline speech, chapters for this week first. */
export function AudioGuide() {
  const { active } = useOfflineStore();
  const children = getPatientChildren(active);
  const ctx: GuideContext = {
    pregnant: active.weeks > 0 && active.maternalStatus !== "postpartum",
    weeks: active.weeks,
    hasChild: children.some((c) => c.months < 60) || (!!active.baby && active.babyMonths < 60),
    youngestMonths: children.length
      ? Math.min(...children.map((c) => c.months))
      : active.baby
        ? active.babyMonths
        : undefined,
  };
  const alert = weekAlert(ctx);
  return (
    <>
      <PageTitle title="শুনুন — মা ও শিশু অডিও গাইড" english="Listen: Bangla audio guide for mother and child" />
      {alert && (
        <section className="action-card" data-testid="week-alert">
          <h3>এই সপ্তাহের বার্তা <En>This week's alert</En></h3>
          <p>{alert}</p>
          <Listen full text={alert} />
        </section>
      )}
      <div className="guide-grid">
        {orderedChapters(ctx).map(({ chapter, now }) => {
          const Icon = ICONS[chapter.icon];
          return (
            <section key={chapter.id} className={`care-card guide-chapter ${now ? "now" : ""}`}>
              <span className="guide-icon" aria-hidden="true">
                <Icon size={28} />
              </span>
              <div>
                {now && <span className="now-tag">এখন শুনুন · For you now</span>}
                <h3>{chapter.title}</h3>
                <En>{chapter.english}</En>
                <Listen full text={chapter.text} />
              </div>
            </section>
          );
        })}
      </div>
      <section className="care-card guide-qa">
        <strong>প্রশ্ন ও উত্তর <En>Common questions</En></strong>
        {QUESTIONS.map((item) => (
          <details key={item.q}>
            <summary>{item.q}</summary>
            <p>{item.a}</p>
            <Listen text={`${item.q} ${item.a}`} />
          </details>
        ))}
      </section>
      <p className="small-note">
        ফোনের নিজস্ব বাংলা কণ্ঠে বাজে, ইন্টারনেট লাগে না। এটি পরামর্শ, চিকিৎসা নয়। কোনো ওষুধ ডাক্তারের পরামর্শ ছাড়া খাবেন না।{" "}
        <En>Plays offline with the phone's Bangla voice. Guidance only, no prescriptions.</En>
      </p>
    </>
  );
}
