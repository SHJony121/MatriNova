import { Cpu } from "lucide-react";
import type { Screening } from "../../types";
import { En } from "../layout/UI";

const num = (v: unknown) => (typeof v === "number" ? v : undefined);

/** The steps each engine took for this result, with its honest test figures. */
export function aiSteps(result: Screening): { steps: string[]; tested: string } {
  const m = result.metrics;
  if (result.module === "anemia") {
    return {
      steps: [
        "চোখের নিচের পাতা আর সাদা অংশ খুঁজে বের করেছে (নিজস্ব U-Net মডেল)।",
        "চোখের সাদা অংশ দিয়ে ছবির আলো ও রঙ ঠিক করেছে।",
        "পাতার ভেতরের ৬৭টি রঙের বৈশিষ্ট্য থেকে Hb আন্দাজ করেছে (SVR + LightGBM)।",
        `গর্ভের সপ্তাহ অনুযায়ী সীমার সাথে তুলনা করে রঙ (সবুজ / হলুদ / লাল) ঠিক করেছে${num(m.hb) !== undefined ? `: ${m.hb} g/dL` : ""}।`,
        ...(m.ida_thal_flag === true ? ["উত্তর অনুযায়ী HbE / থ্যালাসেমিয়ার সংকেত দিয়েছে।"] : []),
      ],
      tested: `যাচাই: EYES-DEFY-ANEMIA ডেটায় গড় ভুল ${num(m.hb_mae) ?? 1.23} g/dL। গর্ভবতী মায়েদের উপর এখনো যাচাই হয়নি।`,
    };
  }
  if (result.module === "diabetes") {
    return {
      steps: [
        `আঙুলের ভিডিও থেকে পালস বের করেছে: হৃদস্পন্দন ${m.hr ?? "?"}, HRV ${m.hrv ?? "?"} ms।`,
        "পালসের আকার থেকে রক্তনালীর শক্তভাব মেপেছে এবং PaPaGei-S মডেল দিয়ে বৈশিষ্ট্য বের করেছে।",
        `মহিলাদের জন্য ওজন দেওয়া মডেল ঝুঁকি দিয়েছে: ${m.risk ?? result.value}${m.top_driver ? ` (মূল কারণ: ${m.top_driver})` : ""}।`,
        "রক্তস্বল্পতা বা HbE থাকলে HbA1c-র বদলে OGTT পরামর্শ দিয়েছে।",
      ],
      tested: "যাচাই: VitalDB-তে AUROC 0.748, কিন্তু বাইরের ১১৫ জন নারীর ডেটায় মাত্র 0.589। তাই এটি পরীক্ষামূলক।",
    };
  }
  return {
    steps: [
      "ভিডিওতে বুক আর পেটের নড়াচড়া মেপেছে (optical flow), হাত কাঁপার নড়াচড়া বাদ দিয়েছে।",
      `মিনিটে শ্বাস গুনেছে: ${m.rr ?? "?"}, বয়সের WHO সীমা ${m.threshold ?? "?"}।`,
      `বুক আর পেটের সময়ের পার্থক্য ${m.phase ?? "?"}° (১১০°-এর বেশি হলে বুক দেবে যাওয়া)।`,
      ...(num(m.sqi) !== undefined ? [`ভিডিওর মান ${m.sqi}। খারাপ হলে আবার নিতে বলে।`] : []),
    ],
    tested: "যাচাই: ৩২৩ জন বাংলাদেশি শিশুর ভিডিওতে ৯১.৪% দ্রুত শ্বাস ধরেছে, গড় ভুল ৩.৬৫ শ্বাস/মিনিট।",
  };
}

export function HowAiDecided({ result }: { result: Screening }) {
  if (result.demo) return null;
  const { steps, tested } = aiSteps(result);
  return (
    <details className="info-box how-ai" data-testid="how-ai">
      <summary>
        <Cpu size={16} /> AI কীভাবে সিদ্ধান্ত নিল? <En>How the AI decided</En>
      </summary>
      <ol>{steps.map((s) => <li key={s}>{s}</li>)}</ol>
      <p className="small-note">{tested} সব হিসাব আমাদের নিজস্ব সার্ভারে হয়, বাইরের AI-তে পাঠানো হয় না।</p>
    </details>
  );
}
