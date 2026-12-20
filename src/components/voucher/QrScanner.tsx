import { useEffect, useRef, useState } from "react";
import jsQR from "jsqr";
import { Camera, Upload } from "lucide-react";
import { extractVoucherCode } from "../../services/voucherCode";
import { En, ErrorBox, Modal } from "../layout/UI";

/**
 * Cross-browser in-app QR scanner modal for Partner Lab counters.
 * Uses pure-JS `jsqr` on camera frames (works on Android Chrome, iPhone Safari, and desktop)
 * plus a screenshot/photo upload fallback when a webcam is unavailable.
 */
export function QrScanner({
  onDetected,
  onClose,
}: {
  onDetected: (code: string) => void;
  onClose: () => void;
}) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const detectedRef = useRef(false);
  const [status, setStatus] = useState("ক্যামেরা চালু হচ্ছে…");
  const [error, setError] = useState("");
  const [cameraReady, setCameraReady] = useState(false);

  const handleRaw = (raw: string) => {
    const code = extractVoucherCode(raw);
    if (!code) {
      setError("এটি MatriNova ভাউচার QR কোড নয়। Not a valid MatriNova voucher QR code.");
      return false;
    }
    if (!detectedRef.current) {
      detectedRef.current = true;
      onDetected(code);
    }
    return true;
  };

  useEffect(() => {
    let cancelled = false;
    let rafId = 0;
    let stream: MediaStream | null = null;
    let lastScanAt = 0;

    const stopStream = () => {
      if (rafId) cancelAnimationFrame(rafId);
      stream?.getTracks().forEach((t) => t.stop());
      stream = null;
    };

    const tick = (ts: number) => {
      if (cancelled || detectedRef.current) return;
      const video = videoRef.current;
      const canvas = canvasRef.current;
      if (video && canvas && video.readyState >= 2 && ts - lastScanAt >= 180) {
        lastScanAt = ts;
        const w = Math.min(video.videoWidth || 640, 640);
        const scale = w / Math.max(video.videoWidth || 1, 1);
        const h = Math.max(1, Math.round((video.videoHeight || 480) * scale));
        if (canvas.width !== w || canvas.height !== h) {
          canvas.width = w;
          canvas.height = h;
        }
        const ctx = canvas.getContext("2d", { willReadFrequently: true });
        if (ctx) {
          ctx.drawImage(video, 0, 0, w, h);
          const img = ctx.getImageData(0, 0, w, h);
          const result = jsQR(img.data, w, h, { inversionAttempts: "dontInvert" });
          if (result?.data && handleRaw(result.data)) {
            stopStream();
            return;
          }
        }
      }
      rafId = requestAnimationFrame(tick);
    };

    const startCamera = async () => {
      if (!navigator.mediaDevices?.getUserMedia) {
        setStatus("");
        setError(
          "এই ব্রাউজারে ক্যামেরা পাওয়া যায়নি। নিচ থেকে QR ছবি আপলোড করুন অথবা কোড লিখুন।",
        );
        return;
      }
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: "environment" } },
          audio: false,
        });
        if (cancelled) {
          stopStream();
          return;
        }
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play();
        }
        setCameraReady(true);
        setStatus("QR কোডটি ফ্রেমের ভেতরে ধরুন…");
        rafId = requestAnimationFrame(tick);
      } catch {
        setStatus("");
        setError(
          "ক্যামেরা অনুমতি পাওয়া যায়নি বা ক্যামেরা নেই। QR ছবি আপলোড করুন অথবা কোড লিখুন।",
        );
      }
    };

    void startCamera();

    return () => {
      cancelled = true;
      stopStream();
    };
  }, []);

  const scanFile = async (file: File | undefined) => {
    if (!file) return;
    setError("");
    try {
      const url = URL.createObjectURL(file);
      try {
        const img = await new Promise<HTMLImageElement>((resolve, reject) => {
          const el = new Image();
          el.onload = () => resolve(el);
          el.onerror = () => reject(new Error("unreadable"));
          el.src = url;
        });
        const maxSide = 1024;
        const scale = Math.min(1, maxSide / Math.max(img.width, img.height, 1));
        const w = Math.max(1, Math.round(img.width * scale));
        const h = Math.max(1, Math.round(img.height * scale));
        const canvas = document.createElement("canvas");
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext("2d", { willReadFrequently: true });
        if (!ctx) throw new Error("canvas");
        ctx.drawImage(img, 0, 0, w, h);
        const data = ctx.getImageData(0, 0, w, h);
        const result = jsQR(data.data, w, h, { inversionAttempts: "attemptBoth" });
        if (!result?.data) {
          setError("ছবিতে কোনো QR কোড পাওয়া যায়নি। পরিষ্কার ছবি দিন।");
          return;
        }
        handleRaw(result.data);
      } finally {
        URL.revokeObjectURL(url);
      }
    } catch {
      setError("ছবিটি পড়া যায়নি। অন্য ছবি দিন বা কোডটি হাতে লিখুন।");
    }
  };

  return (
    <Modal title="QR কোড স্ক্যান করুন" onClose={onClose}>
      <div className="form-stack">
        <div
          style={{
            position: "relative",
            width: "100%",
            aspectRatio: "1 / 1",
            maxHeight: 320,
            borderRadius: 16,
            overflow: "hidden",
            background: "#1c131b",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          <video
            ref={videoRef}
            muted
            playsInline
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
          <div
            aria-hidden="true"
            style={{
              position: "absolute",
              width: "66%",
              height: "66%",
              border: "3px solid rgba(255,255,255,0.85)",
              borderRadius: 16,
              boxShadow: "0 0 0 9999px rgba(0,0,0,0.32)",
              pointerEvents: "none",
            }}
          />
          {!cameraReady && !error && (
            <Camera
              size={36}
              color="rgba(255,255,255,0.75)"
              style={{ position: "absolute" }}
            />
          )}
        </div>
        <canvas ref={canvasRef} hidden />
        {status && (
          <p className="small-note" role="status">
            {status}
            <En>Hold the voucher QR code steady inside the frame.</En>
          </p>
        )}
        <ErrorBox>{error}</ErrorBox>
        <label className="button secondary full" style={{ cursor: "pointer" }}>
          <Upload size={17} /> QR ছবি আপলোড করুন
          <En>Upload QR image</En>
          <input
            type="file"
            accept="image/*"
            hidden
            onChange={(e) => {
              const f = e.target.files?.[0];
              e.target.value = "";
              void scanFile(f);
            }}
          />
        </label>
        <button type="button" className="button subtle full" onClick={onClose}>
          বন্ধ করুন<En>Close</En>
        </button>
      </div>
    </Modal>
  );
}
