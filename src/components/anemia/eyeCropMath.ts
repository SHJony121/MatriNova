/**
 * Pure crop math for the in-app eye aligner.
 *
 * The guide box inside the 4:3 viewport keeps ~1.6:1 aspect ratio so the cropped JPEG
 * satisfies `backend/app/anemia/roi_extraction.py` (`0.5 <= w / h <= 2.3`, `min_side >= 240`).
 */

export const GUIDE_RATIO_W = 0.82;
export const GUIDE_RATIO_H = 0.68;
export const MIN_ZOOM = 1;
export const MAX_ZOOM = 5;
export const CROP_MAX_SIDE = 960;

export interface CropRect {
  sx: number;
  sy: number;
  sw: number;
  sh: number;
  outW: number;
  outH: number;
}

/** Size of the image rendered at `zoom = 1` so it covers the entire guide box. */
export function baseCoverSize(
  naturalW: number,
  naturalH: number,
  viewW: number,
  viewH: number,
  guideRatioW = GUIDE_RATIO_W,
  guideRatioH = GUIDE_RATIO_H,
): { baseW: number; baseH: number; guideW: number; guideH: number } {
  const guideW = viewW * guideRatioW;
  const guideH = viewH * guideRatioH;
  if (naturalW <= 0 || naturalH <= 0 || guideW <= 0 || guideH <= 0) {
    return { baseW: guideW, baseH: guideH, guideW, guideH };
  }
  const coverScale = Math.max(guideW / naturalW, guideH / naturalH);
  return {
    baseW: naturalW * coverScale,
    baseH: naturalH * coverScale,
    guideW,
    guideH,
  };
}

/** Clamp pan offsets (in CSS px) so the zoomed image always covers the guide box. */
export function clampPan(
  panX: number,
  panY: number,
  naturalW: number,
  naturalH: number,
  viewW: number,
  viewH: number,
  zoom: number,
  guideRatioW = GUIDE_RATIO_W,
  guideRatioH = GUIDE_RATIO_H,
): { x: number; y: number } {
  const safeZoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, zoom));
  const { baseW, baseH, guideW, guideH } = baseCoverSize(
    naturalW,
    naturalH,
    viewW,
    viewH,
    guideRatioW,
    guideRatioH,
  );
  const drawW = baseW * safeZoom;
  const drawH = baseH * safeZoom;
  const maxX = Math.max(0, (drawW - guideW) / 2);
  const maxY = Math.max(0, (drawH - guideH) / 2);
  return {
    x: Math.min(maxX, Math.max(-maxX, panX)),
    y: Math.min(maxY, Math.max(-maxY, panY)),
  };
}

/** Map the centered guide cutout back into natural source image pixel coordinates. */
export function computeSourceCropRect(
  naturalW: number,
  naturalH: number,
  viewW: number,
  viewH: number,
  zoom: number,
  panX: number,
  panY: number,
  guideRatioW = GUIDE_RATIO_W,
  guideRatioH = GUIDE_RATIO_H,
  maxSide = CROP_MAX_SIDE,
): CropRect {
  const safeZoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, zoom));
  const { baseW, baseH, guideW, guideH } = baseCoverSize(
    naturalW,
    naturalH,
    viewW,
    viewH,
    guideRatioW,
    guideRatioH,
  );
  const clamped = clampPan(panX, panY, naturalW, naturalH, viewW, viewH, safeZoom, guideRatioW, guideRatioH);
  const drawW = baseW * safeZoom;
  const drawH = baseH * safeZoom;

  // Center of viewport is (viewW/2, viewH/2). Guide box is centered there.
  const imgLeft = viewW / 2 - drawW / 2 + clamped.x;
  const imgTop = viewH / 2 - drawH / 2 + clamped.y;
  const guideLeft = (viewW - guideW) / 2;
  const guideTop = (viewH - guideH) / 2;

  const scaleX = naturalW / drawW;
  const scaleY = naturalH / drawH;

  let sx = (guideLeft - imgLeft) * scaleX;
  let sy = (guideTop - imgTop) * scaleY;
  let sw = guideW * scaleX;
  let sh = guideH * scaleY;

  sx = Math.max(0, Math.min(naturalW - 1, sx));
  sy = Math.max(0, Math.min(naturalH - 1, sy));
  sw = Math.max(1, Math.min(naturalW - sx, sw));
  sh = Math.max(1, Math.min(naturalH - sy, sh));

  const outScale = Math.min(1, maxSide / Math.max(sw, sh));
  const outW = Math.max(1, Math.round(sw * outScale));
  const outH = Math.max(1, Math.round(sh * outScale));

  return {
    sx: Math.round(sx),
    sy: Math.round(sy),
    sw: Math.round(sw),
    sh: Math.round(sh),
    outW,
    outH,
  };
}
