import { describe, it, expect } from "vitest";
import {
  anemiaSeverity,
  anemiaThreshold,
  fastBreathingThreshold,
} from "./clinical";
describe("clinical reference boundaries", () => {
  it("uses MatriNova referral tiers throughout pregnancy and separate nonpregnant tiers", () => {
    expect(anemiaThreshold(13)).toBe(11);
    expect(anemiaThreshold(27)).toBe(11);
    expect(anemiaThreshold(28)).toBe(11);
    expect(anemiaSeverity(10.5, 20)).toBe("yellow");
    expect(anemiaSeverity(11, 20)).toBe("green");
    expect(anemiaSeverity(7.9, 0)).toBe("red");
    expect(anemiaSeverity(12, 0)).toBe("green");
    expect(anemiaSeverity(10.5, 32)).toBe("yellow");
    expect(anemiaSeverity(6.9, 32)).toBe("red");
    expect(anemiaSeverity(7, 32)).toBe("yellow");
    expect(anemiaSeverity(11.9, 0)).toBe("yellow");
  });
  it("lets a model cutoff widen referral but never narrow it", () => {
    expect(anemiaSeverity(11.4, 20, 11.8)).toBe("yellow");
    expect(anemiaSeverity(11.8, 20, 11.8)).toBe("green");
    expect(anemiaSeverity(10.9, 20, 9)).toBe("yellow");
    expect(anemiaSeverity(11.9, 0, 11.8)).toBe("yellow");
    expect(anemiaSeverity(6.9, 20, 11.8)).toBe("red");
    expect(anemiaSeverity(11.4, 20, Number.NaN)).toBe("green");
  });
  it("changes breathing thresholds at two and twelve months", () => {
    expect(fastBreathingThreshold(0)).toBe(60);
    expect(fastBreathingThreshold(1)).toBe(60);
    expect(fastBreathingThreshold(2)).toBe(50);
    expect(fastBreathingThreshold(11)).toBe(50);
    expect(fastBreathingThreshold(12)).toBe(40);
  });
});
