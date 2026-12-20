import { describe, expect, it } from "vitest";
import { withoutNames } from "./spokenText";

const child = (name: string) => ({ id: name, name, months: 3, createdAt: "" });

describe("text sent away to be spoken", () => {
  it("carries no name of the mother or any child", () => {
    const text = "মোছাঃ ফাতেমা বেগম-এর রক্তস্বল্পতার সংকেত। আয়েশা ও রাফি ভালো আছে।";
    const out = withoutNames(text, {
      mother: " মোছাঃ ফাতেমা বেগম ",
      baby: "আয়েশা",
      children: [child("আয়েশা"), child("রাফি")],
    });
    expect(out).toBe("মা-এর রক্তস্বল্পতার সংকেত। শিশু ও শিশু ভালো আছে।");
  });

  it("replaces the longer name first when one contains the other", () => {
    expect(withoutNames("Rafi Khan, Rafi", { mother: "Rafi", baby: "Rafi Khan" })).toBe("শিশু, মা");
  });

  it("leaves text alone when no names are known", () => {
    expect(withoutNames("রক্ত পরীক্ষা করান।", { mother: "", baby: "" })).toBe("রক্ত পরীক্ষা করান।");
    expect(withoutNames("রক্ত পরীক্ষা করান।", undefined)).toBe("রক্ত পরীক্ষা করান।");
  });
});
