import { Camera, Headphones, ListChecks } from "lucide-react";
import { En, Listen } from "../layout/UI";

const STEPS = [
  { Icon: ListChecks, bn: "পরীক্ষা বাছুন", en: "Pick a check" },
  { Icon: Camera, bn: "ছবি বা ভিডিও তুলুন", en: "Take a photo or video" },
  { Icon: Headphones, bn: "ফল বাংলায় শুনুন", en: "Listen to the result" },
];

/** Three pictures and one speaker button: how to use the app without reading. */
export function HowToUse({ mother }: { mother: boolean }) {
  const speech = mother
    ? "মাতৃনোভা ব্যবহার করা সহজ। এক, নিচের ছবিগুলো থেকে একটি পরীক্ষা বেছে নিন: চোখ, আঙুল বা শিশুর শ্বাস। দুই, ফোন যেভাবে বলে সেভাবে ছবি বা ভিডিও তুলুন। তিন, ফল এলে স্পিকারের ছবিতে চাপুন, ফোন বাংলায় পড়ে শোনাবে। " +
      "নিচে শুনুন বোতামে চাপলে গর্ভকাল ও শিশুর যত্নের কথা শুনতে পাবেন, আর মাইকে চেপে মুখে প্রশ্ন করতে পারবেন। বিপদে লাল এসওএস বোতাম চাপুন।"
    : "মাকে এভাবে দেখান। এক, একটি পরীক্ষা বাছুন। দুই, ফোন যেভাবে বলে সেভাবে ছবি বা ভিডিও তুলুন। তিন, ফল এলে স্পিকারের ছবিতে চাপুন, ফোন বাংলায় পড়ে শোনাবে। ফলের নিচে সব পরীক্ষা মিলিয়ে যত্ন পরিকল্পনা থাকে।";
  return (
    <section className="care-card how-to" data-testid="how-to">
      <div className="how-to-steps">
        {STEPS.map(({ Icon, bn, en }, i) => (
          <div key={bn}>
            <span className="how-to-icon"><Icon size={26} /></span>
            <strong>{(i + 1).toLocaleString("bn-BD")}. {bn}</strong>
            <En>{en}</En>
          </div>
        ))}
      </div>
      <Listen full label="কীভাবে ব্যবহার করবেন — শুনুন" text={speech} />
    </section>
  );
}
