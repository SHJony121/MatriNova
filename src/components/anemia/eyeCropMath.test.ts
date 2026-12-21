import { describe, expect, it } from "vitest";
import { clampPan, computeSourceCropRect, GUIDE_RATIO_H, GUIDE_RATIO_W } from "./eyeCropMath";

describe("eyeCropMath", () => {
  it("keeps centered 1x landscape and portrait crops in-bounds with valid aspect ratio", () => {
    const land = computeSourceCropRect(4032, 3024, 360, 270, 1, 0, 0);
    expect(land.sx).toBeGreaterThanOrEqual(0);
    expect(land.sy).toBeGreaterThanOrEqual(0);
    expect(land.sx + land.sw).toBeLessThanOrEqual(4032);
    expect(land.sy + land.sh).toBeLessThanOrEqual(3024);
    expect(land.outW).toBeLessThanOrEqual(960);
    const landAspect = land.sw / land.sh;
    expect(landAspect).toBeGreaterThanOrEqual(0.5);
    expect(landAspect).toBeLessThanOrEqual(2.3);

    const port = computeSourceCropRect(3024, 4032, 360, 270, 1, 0, 0);
    expect(port.sx).toBe(0);
    expect(port.sw).toBe(3024);
    expect(port.sy).toBeGreaterThan(0);
    expect(port.sy + port.sh).toBeLessThanOrEqual(4032);
    expect(port.outW).toBeLessThanOrEqual(960);
    const portAspect = port.sw / port.sh;
    expect(portAspect).toBeGreaterThanOrEqual(0.5);
    expect(portAspect).toBeLessThanOrEqual(2.3);
  });

  it("clamps pan offsets and produces a tighter crop when zoomed in", () => {
    const wide = computeSourceCropRect(4000, 3000, 400, 300, 1, 0, 0);
    const zoomed = computeSourceCropRect(4000, 3000, 400, 300, 3, 9999, -9999);
    expect(zoomed.sw).toBeLessThan(wide.sw / 2.8);
    expect(zoomed.sh).toBeLessThan(wide.sh / 2.8);
    expect(zoomed.sx).toBe(0); // panned all the way right shifts crop window to left edge
    expect(zoomed.sy + zoomed.sh).toBeLessThanOrEqual(3000);

    const pan = clampPan(5000, 5000, 4000, 3000, 400, 300, 1, GUIDE_RATIO_W, GUIDE_RATIO_H);
    expect(pan.x).toBe(0); // width already matches guide box at 1x (4:3 photo inside 1.61:1 guide)
    expect(pan.y).toBeCloseTo(21, 5); // vertical slack = (246 - 204) / 2 = 21 px
  });
});
