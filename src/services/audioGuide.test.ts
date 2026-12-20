import { describe, expect, it } from "vitest";
import { CHAPTERS, QUESTIONS, orderedChapters, weekAlert } from "./audioGuide";

describe("audio guide", () => {
  it("puts birth preparedness first-tier at week 32, not week 12", () => {
    const at32 = orderedChapters({ pregnant: true, weeks: 32, hasChild: false });
    const at12 = orderedChapters({ pregnant: true, weeks: 12, hasChild: false });
    expect(at32.find((c) => c.chapter.id === "birth-prep")!.now).toBe(true);
    expect(at12.find((c) => c.chapter.id === "birth-prep")!.now).toBe(false);
    expect(at32.findIndex((c) => !c.now)).toBeGreaterThan(at32.findIndex((c) => c.chapter.id === "birth-prep"));
  });

  it("highlights child pneumonia for a mother with a young child", () => {
    const list = orderedChapters({ pregnant: false, weeks: 0, hasChild: true });
    expect(list[0].now).toBe(true);
    expect(list.filter((c) => c.now).map((c) => c.chapter.id)).toContain("child-pneumonia");
  });

  it("keeps newborn care for babies under a year, not toddlers", () => {
    const now = (youngestMonths: number) =>
      orderedChapters({ pregnant: false, weeks: 0, hasChild: true, youngestMonths }).find(
        (c) => c.chapter.id === "newborn-care",
      )!.now;
    expect(now(3)).toBe(true);
    expect(now(30)).toBe(false);
  });

  it("gives the week-triggered alert", () => {
    expect(weekAlert({ pregnant: true, weeks: 32, hasChild: false })).toContain("রক্তদাতা");
    expect(weekAlert({ pregnant: true, weeks: 32, hasChild: false })).toContain("৩২ সপ্তাহ");
    expect(weekAlert({ pregnant: true, weeks: 26, hasChild: false })).toContain("OGTT");
    expect(weekAlert({ pregnant: false, weeks: 0, hasChild: true })).toBeNull();
  });

  it("never names a dose", () => {
    const all = [...CHAPTERS.map((c) => c.text), ...QUESTIONS.map((q) => q.q + q.a)].join(" ");
    expect(all).not.toMatch(/\d+\s?(mg|মিলিগ্রাম)|দিনে \S+ বার বড়ি/);
    expect(QUESTIONS).toHaveLength(22);
  });
});

describe("audio guide contexts", () => {
  it("early pregnancy: danger signs and food first, no birth preparation or newborn yet", () => {
    const now = orderedChapters({ pregnant: true, weeks: 12, hasChild: false }).filter((c) => c.now).map((c) => c.chapter.id);
    expect(now).toEqual(["danger-signs", "village-nutrition", "hbe-iron"]);
    expect(weekAlert({ pregnant: true, weeks: 12, hasChild: false })).toContain("১২ সপ্তাহ");
  });

  it("postpartum with a 2-month-old: newborn chapters, no pregnancy alert", () => {
    const ctx = { pregnant: false, weeks: 0, hasChild: true, youngestMonths: 2 };
    const now = orderedChapters(ctx).filter((c) => c.now).map((c) => c.chapter.id);
    expect(now).toEqual(["village-nutrition", "child-pneumonia", "newborn-care"]);
    expect(weekAlert(ctx)).toBeNull();
  });

  it("week 36: near-term alert", () => {
    expect(weekAlert({ pregnant: true, weeks: 36, hasChild: false })).toContain("যেকোনো দিন প্রসব");
  });
});
