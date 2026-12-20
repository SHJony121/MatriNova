/**
 * "প্রশ্ন করুন": a small question assistant that runs on the phone, with no
 * outside AI service. It matches a spoken or typed Bangla question to the
 * closest reviewed answer (character n-gram similarity), sends danger words
 * straight to emergency advice, explains her own latest results, and says
 * "ask your health worker" when it does not know. It cannot invent advice.
 */
import type { LabReport, Patient, Screening } from "../types";
import { CHAPTERS, QUESTIONS } from "./audioGuide";
import { buildCarePlan, carePlanSpeech } from "./carePlan";

export type AnswerKind = "emergency" | "personal" | "answer" | "unknown";

export interface AssistantAnswer {
  kind: AnswerKind;
  text: string;
  /** The reviewed question this answer came from, shown so she can check it was understood. */
  matched?: string;
  phone?: string;
}

/** Words that mean "go now", in the ways village mothers say them. */
const DANGER: RegExp[] = [
  /রক্ত\s?(যাচ্ছে|পড়ছে|পড়ছে|ভাঙছে|স্রাব|পাত)|রক্তস্রাব|ব্লিডিং/,
  /খিঁচুনি|খিচুনি|অজ্ঞান|জ্ঞান নেই|হুঁশ নেই/,
  /চোখে ঝাপসা|ঝাপসা দেখ|প্রচণ্ড মাথা|খুব মাথা ?ব্যথা/,
  /নড়াচড়া (করছে না|নেই|কমে|টের পাচ্ছি না)|নড়ছে না/,
  /পানি ভেঙে|পানি ভাঙ/,
  /শ্বাস (নিতে )?(পারছে না|কষ্ট)|বুক দেবে|নীল হয়ে/,
  /দুধ (টানতে|খেতে) পারছে না|নিস্তেজ/,
  /ব্যথা (১২|বারো) ঘণ্টা|পেটে তীব্র ব্যথা|প্রচণ্ড পেট ?ব্যথা/,
];

const PERSONAL = /আমার (রিপোর্ট|ফল|রেজাল্ট|পরীক্ষার ফল|অবস্থা)|রিপোর্ট বোঝা|কী করব এখন|এখন কী করব/;

function clean(text: string) {
  return text.toLowerCase().replace(/[?？।,.!'"()\-–—:;]/g, " ").replace(/\s+/g, " ").trim();
}

function grams(text: string): Map<string, number> {
  const out = new Map<string, number>();
  for (const word of clean(text).split(" ")) {
    const w = ` ${word} `;
    for (let i = 0; i + 3 <= w.length; i++) {
      const g = w.slice(i, i + 3);
      out.set(g, (out.get(g) ?? 0) + 1);
    }
  }
  return out;
}

function cosine(a: Map<string, number>, b: Map<string, number>) {
  let dot = 0,
    na = 0,
    nb = 0;
  for (const [g, v] of a) {
    na += v * v;
    dot += v * (b.get(g) ?? 0);
  }
  for (const v of b.values()) nb += v * v;
  return na && nb ? dot / Math.sqrt(na * nb) : 0;
}

interface Entry {
  q: string;
  a: string;
  /** The words of the question and its other wordings, for whole-word hits. */
  words: string;
  parts: Map<string, number>[];
}

/** Question words that say nothing about the topic. */
const STOP = new Set(
  "কী কি কিভাবে কীভাবে কেন কখন কোথায় কোথা কত কতটা কতদিন করব করবো করবেন করি করে হলে হয় হবে আমার আমি আমাকে আর বা ও এখন দেব দিব দিতে খুব একটু না নেই আছে কিনা যে এটা এটি এই কোন কোনো"
    .split(" "),
);
const content = (text: string) => clean(text).split(" ").filter((w) => w.length > 1 && !STOP.has(w));

const RAW = [
  ...QUESTIONS.map((x) => ({ q: x.q, a: x.a, alt: x.tags ?? "" })),
  ...CHAPTERS.map((c) => ({ q: c.title, a: c.text, alt: c.english })),
];
const vecs = RAW.map((e) => [grams(content(e.q).join(" ")), grams(content(e.alt).join(" "))]);
// Rare pieces of words (জন্ডিস) count more than common ones (শিশু).
const DF = new Map<string, number>();
for (const v of vecs.flat()) for (const g of v.keys()) DF.set(g, (DF.get(g) ?? 0) + 1);
const idf = (g: string) => Math.log((vecs.length * 2 + 1) / ((DF.get(g) ?? 0) + 1));
function weigh(v: Map<string, number>) {
  const out = new Map<string, number>();
  for (const [g, n] of v) out.set(g, n * idf(g));
  return out;
}
const BANK: Entry[] = RAW.map((e, i) => ({
  q: e.q,
  a: e.a,
  words: ` ${content(e.q + " " + e.alt).join(" ")} `,
  parts: vecs[i].map(weigh),
}));

function score(words: string[], vec: Map<string, number>, e: Entry) {
  const near = Math.max(...e.parts.map((p) => cosine(vec, p)));
  // A whole word she said that is in the question or its other wordings.
  const hits = words.filter((w) => e.words.includes(` ${w}`)).length;
  return near + 0.25 * (hits / words.length);
}

/** Below this, the closest answer is probably about something else. */
export const MIN_SCORE = 0.3;

export function answer(
  question: string,
  context?: { patient: Patient; screenings: Screening[]; labReports: LabReport[] },
): AssistantAnswer {
  const q = clean(question);
  const phone = context?.patient.emergencyContacts?.hospitalPhone;
  if (!q) return { kind: "unknown", text: "প্রশ্নটি বুঝতে পারিনি। আবার বলুন।" };
  if (DANGER.some((r) => r.test(q))) {
    return {
      kind: "emergency",
      phone,
      text:
        "এটি বিপদের লক্ষণ হতে পারে। অপেক্ষা করবেন না। এখনই নিকটস্থ উপজেলা স্বাস্থ্য কমপ্লেক্স বা হাসপাতালে যান, অথবা নয়-নয়-নয় নম্বরে ফোন করুন। " +
        "আপনার স্বাস্থ্যকর্মীকেও জানান।",
    };
  }
  if (context && PERSONAL.test(q)) {
    const plan = buildCarePlan(context);
    return { kind: "personal", text: carePlanSpeech(plan), matched: "আমার রিপোর্ট বুঝিয়ে বলুন" };
  }
  const words = content(q);
  const vec = weigh(grams(words.join(" ")));
  let best: Entry | undefined,
    top = 0;
  for (const e of words.length ? BANK : []) {
    const s = score(words, vec, e);
    if (s > top) {
      top = s;
      best = e;
    }
  }
  if (!best || top < MIN_SCORE) {
    return {
      kind: "unknown",
      text: "এই প্রশ্নের নিশ্চিত উত্তর আমার কাছে নেই। আপনার স্বাস্থ্যকর্মীকে জিজ্ঞেস করুন। শরীর খারাপ লাগলে অপেক্ষা না করে স্বাস্থ্যকেন্দ্রে যান।",
    };
  }
  return { kind: "answer", text: best.a, matched: best.q };
}

/** Big picture buttons for mothers who cannot type. */
export const QUICK_ASKS = [
  { icon: "report", label: "আমার রিপোর্ট বোঝান", q: "আমার রিপোর্ট বুঝিয়ে বলুন" },
  { icon: "siren", label: "বিপদচিহ্ন কী?", q: "গর্ভকালের বিপদচিহ্ন কী" },
  { icon: "salad", label: "কী খাবো?", q: "কম টাকায় কী খেলে রক্ত বাড়বে" },
  { icon: "baby", label: "শিশুর শ্বাস", q: "শিশুর শ্বাস দ্রুত কিনা কীভাবে বুঝব" },
  { icon: "droplet", label: "রক্তদাতা কেন?", q: "রক্তদাতা কেন আগে থেকে ঠিক রাখতে হবে" },
  { icon: "heart", label: "বুকের দুধ", q: "শিশু যথেষ্ট বুকের দুধ পাচ্ছে কিনা" },
] as const;
