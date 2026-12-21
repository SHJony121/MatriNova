import { useCallback, useEffect, useRef, useState } from "react";
import { Check, Crop, Minus, Plus, RotateCcw } from "lucide-react";
import { En } from "../layout/UI";
import {
  baseCoverSize,
  clampPan,
  computeSourceCropRect,
  GUIDE_RATIO_H,
  GUIDE_RATIO_W,
  MAX_ZOOM,
  MIN_ZOOM,
} from "./eyeCropMath";

interface EyeCropperProps {
  src: string;
  blob: Blob;
  onConfirm: (cropped: Blob) => void;
  onSkip: () => void;
  onRetake: () => void;
}

const isHeicLike = (blob: Blob) => {
  const mime = (blob.type || "").toLowerCase();
  const name = blob instanceof File ? blob.name.toLowerCase() : "";
  return mime.includes("heic") || mime.includes("heif") || /\.(heic|heif)$/.test(name);
};

export function EyeCropper({ src, blob, onConfirm, onSkip, onRetake }: EyeCropperProps) {
  const stageRef = useRef<HTMLDivElement>(null);
  const imgRef = useRef<HTMLImageElement>(null);
  const pointers = useRef<Map<number, { x: number; y: number }>>(new Map());
  const pinchStart = useRef<{ dist: number; zoom: number } | null>(null);
  const lastDrag = useRef<{ x: number; y: number } | null>(null);

  const [view, setView] = useState({ w: 360, h: 270 });
  const [natural, setNatural] = useState({ w: 0, h: 0 });
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [busy, setBusy] = useState(false);
  const [previewFailed, setPreviewFailed] = useState(false);
  const [cropError, setCropError] = useState("");

  useEffect(() => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
    setPreviewFailed(false);
    setCropError("");
  }, [src]);

  useEffect(() => {
    const el = stageRef.current;
    if (!el) return;
    const update = () => {
      const rect = el.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) setView({ w: rect.width, h: rect.height });
    };
    update();
    const obs = new ResizeObserver(update);
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  const applyZoom = useCallback(
    (nextZoom: number) => {
      const clampedZ = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, Number(nextZoom.toFixed(2))));
      setZoom(clampedZ);
      setPan((prev) =>
        clampPan(prev.x, prev.y, natural.w, natural.h, view.w, view.h, clampedZ),
      );
    },
    [natural.w, natural.h, view.w, view.h],
  );

  const onPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (previewFailed || !natural.w) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.current.size === 1) {
      lastDrag.current = { x: e.clientX, y: e.clientY };
      pinchStart.current = null;
    } else if (pointers.current.size === 2) {
      const pts = [...pointers.current.values()];
      const dist = Math.hypot(pts[1].x - pts[0].x, pts[1].y - pts[0].y);
      pinchStart.current = { dist, zoom };
      lastDrag.current = null;
    }
  };

  const onPointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!pointers.current.has(e.pointerId)) return;
    pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY });

    if (pointers.current.size === 2 && pinchStart.current && pinchStart.current.dist > 10) {
      const pts = [...pointers.current.values()];
      const dist = Math.hypot(pts[1].x - pts[0].x, pts[1].y - pts[0].y);
      applyZoom((pinchStart.current.zoom * dist) / pinchStart.current.dist);
      return;
    }

    if (pointers.current.size === 1 && lastDrag.current) {
      const dx = e.clientX - lastDrag.current.x;
      const dy = e.clientY - lastDrag.current.y;
      lastDrag.current = { x: e.clientX, y: e.clientY };
      setPan((prev) =>
        clampPan(prev.x + dx, prev.y + dy, natural.w, natural.h, view.w, view.h, zoom),
      );
    }
  };

  const onPointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    pointers.current.delete(e.pointerId);
    if (pointers.current.size < 2) pinchStart.current = null;
    if (pointers.current.size === 1) {
      const [only] = pointers.current.values();
      lastDrag.current = { x: only.x, y: only.y };
    } else {
      lastDrag.current = null;
    }
  };

  const onWheel = (e: React.WheelEvent<HTMLDivElement>) => {
    if (previewFailed || !natural.w) return;
    e.preventDefault();
    const step = e.deltaY < 0 ? 0.18 : -0.18;
    applyZoom(zoom + step);
  };

  const confirmCrop = async () => {
    const img = imgRef.current;
    if (!img || !natural.w || !natural.h) return;
    setBusy(true);
    setCropError("");
    try {
      const rect = computeSourceCropRect(
        natural.w,
        natural.h,
        view.w,
        view.h,
        zoom,
        pan.x,
        pan.y,
      );
      const canvas = document.createElement("canvas");
      canvas.width = rect.outW;
      canvas.height = rect.outH;
      const ctx = canvas.getContext("2d");
      if (!ctx) throw new Error("Canvas unavailable");
      ctx.drawImage(img, rect.sx, rect.sy, rect.sw, rect.sh, 0, 0, rect.outW, rect.outH);
      const cropped = await new Promise<Blob>((resolve, reject) => {
        canvas.toBlob(
          (out) => (out ? resolve(out) : reject(new Error("Crop failed"))),
          "image/jpeg",
          0.92,
        );
      });
      onConfirm(cropped);
    } catch {
      setCropError("ছবি ক্রপ করা যায়নি। পূর্ণ ছবি ব্যবহার করুন বা আবার তুলুন।");
    } finally {
      setBusy(false);
    }
  };

  const { baseW, baseH } = baseCoverSize(natural.w, natural.h, view.w, view.h);

  if (previewFailed) {
    return (
      <div className="eye-cropper-card">
        <div className="info-box">
          {isHeicLike(blob) ? (
            <>
              <strong>এই ব্রাউজারে HEIC প্রিভিউ দেখা যাচ্ছে না</strong>
              <p className="small-note">
                তবে সরাসরি সার্ভারে পাঠিয়ে বিশ্লেষণ করা যাবে। (iPhone Safari-তে প্রিভিউ ও ক্রপ দুটোই দেখা যায়।)
                <En>
                  This browser cannot preview HEIC images, but you can upload it directly for server analysis.
                </En>
              </p>
            </>
          ) : (
            <p className="small-note">ছবিটি প্রিভিউ করা যায়নি। সঠিক ছবি দিন বা সরাসরি চেষ্টা করুন।</p>
          )}
        </div>
        <div className="eye-cropper-actions">
          {isHeicLike(blob) && (
            <button type="button" className="button full" onClick={onSkip}>
              <Check size={17} /> সরাসরি বিশ্লেষণে এগিয়ে যান <En>Continue directly</En>
            </button>
          )}
          <button type="button" className="button subtle full" onClick={onRetake}>
            <RotateCcw size={16} /> আবার ছবি তুলুন <En>Retake</En>
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="eye-cropper-card">
      <div className="eye-cropper-tip">
        <Crop size={16} />
        <span>
          আঙুল দিয়ে সরিয়ে ও জুম করে <b>একটি চোখ (সাদা অংশ ও নিচের পাতাসহ)</b> বক্সের ভেতর রাখুন।
          <En>Drag & zoom to place one eye (with lower eyelid) inside the frame.</En>
        </span>
      </div>

      <div
        ref={stageRef}
        className="eye-cropper-stage"
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
        onWheel={onWheel}
      >
        <img
          ref={imgRef}
          src={src}
          alt="চোখের ছবি ক্রপ করুন"
          draggable={false}
          className="eye-cropper-img"
          style={
            natural.w
              ? {
                  width: `${baseW}px`,
                  height: `${baseH}px`,
                  transform: `translate(-50%, -50%) translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                }
              : { opacity: 0 }
          }
          onLoad={(e) => {
            const target = e.currentTarget;
            setNatural({ w: target.naturalWidth, h: target.naturalHeight });
          }}
          onError={() => setPreviewFailed(true)}
        />
        <div
          className="eye-cropper-guide"
          style={{
            width: `${GUIDE_RATIO_W * 100}%`,
            height: `${GUIDE_RATIO_H * 100}%`,
          }}
        >
          <div className="eye-cropper-midline" />
        </div>
      </div>

      <div className="eye-cropper-zoom">
        <button
          type="button"
          className="icon-button"
          aria-label="জুম কমান · Zoom out"
          onClick={() => applyZoom(zoom - 0.25)}
          disabled={zoom <= MIN_ZOOM}
        >
          <Minus size={16} />
        </button>
        <input
          type="range"
          min={MIN_ZOOM}
          max={MAX_ZOOM}
          step={0.05}
          value={zoom}
          aria-label="জুম · Zoom"
          onChange={(e) => applyZoom(Number(e.target.value))}
        />
        <button
          type="button"
          className="icon-button"
          aria-label="জুম বাড়ান · Zoom in"
          onClick={() => applyZoom(zoom + 0.25)}
          disabled={zoom >= MAX_ZOOM}
        >
          <Plus size={16} />
        </button>
        <span className="eye-cropper-zoom-val numeric">{zoom.toFixed(1)}×</span>
      </div>

      {cropError && <p className="error-box">{cropError}</p>}

      <div className="eye-cropper-actions">
        <button type="button" className="button full" disabled={busy || !natural.w} onClick={() => void confirmCrop()}>
          <Check size={17} /> {busy ? "ক্রপ হচ্ছে…" : "চোখ ক্রপ করে নিশ্চিত করুন"}
          <En>Confirm eye crop</En>
        </button>
        <div className="capture-options">
          <button type="button" className="button secondary" disabled={busy} onClick={onSkip}>
            ক্রপ ছাড়া ব্যবহার করুন
          </button>
          <button type="button" className="button subtle" disabled={busy} onClick={onRetake}>
            <RotateCcw size={15} /> আবার তুলুন
          </button>
        </div>
      </div>
    </div>
  );
}
