import { useEffect, useRef, type RefObject } from "react";
export interface Quality {
  brightness: number;
  sharpness: number;
  motion: number;
  good: boolean;
}
export function Waveform({
  kind = "ppg",
  running,
  demo,
  opposed = false,
  videoRef,
  onQuality,
  onSnapshot,
}: {
  kind?: "ppg" | "breathing";
  running: boolean;
  demo: boolean;
  opposed?: boolean;
  videoRef: RefObject<HTMLVideoElement | null>;
  onQuality: (q: Quality) => void;
  onSnapshot: (url: string) => void;
}) {
  const ref = useRef<HTMLCanvasElement>(null),
    callbacks = useRef({ onQuality, onSnapshot });
  callbacks.current = { onQuality, onSnapshot };
  useEffect(() => {
    const canvas = ref.current!;
    const ctx = canvas.getContext("2d")!;
    const probe = document.createElement("canvas");
    probe.width = 32;
    probe.height = 24;
    const pctx = probe.getContext("2d", { willReadFrequently: true })!;
    let frame = 0,
      last = 0,
      lastQuality = 0,
      lastSnapshot = 0,
      prior: Uint8ClampedArray | undefined;
    const a: number[] = [],
      b: number[] = [];
    const draw = (now: number) => {
      if (running) frame = requestAnimationFrame(draw);
      if (now - last < 33) return;
      last = now;
      let v1 = 0,
        v2 = 0;
      if (demo) {
        const phase = (now / 1000) * (kind === "ppg" ? 7.96 : 3.98);
        v1 =
          kind === "ppg"
            ? Math.sin(phase) * 0.5 +
              Math.pow(Math.max(0, Math.sin(phase)), 12) * 0.6
            : Math.sin(phase);
        v2 = Math.sin(phase + (opposed ? Math.PI * 0.94 : 0.14));
        if (running && now - lastQuality >= 200) {
          lastQuality = now;
          callbacks.current.onQuality({
            brightness: 145,
            sharpness: 30,
            motion: 0,
            good: true,
          });
        }
      } else if (
        videoRef.current?.readyState &&
        videoRef.current.readyState >= 2
      ) {
        pctx.drawImage(videoRef.current, 0, 0, 32, 24);
        const data = pctx.getImageData(0, 0, 32, 24).data;
        let sum = 0,
          edge = 0,
          delta = 0,
          upper = 0,
          lower = 0;
        for (let i = 0; i < data.length; i += 4) {
          sum += data[i];
          if (i >= 4) edge += Math.abs(data[i] - data[i - 4]);
          if (prior) delta += Math.abs(data[i] - prior[i]);
          if (i < data.length / 2) upper += data[i];
          else lower += data[i];
        }
        const mean = sum / 768,
          motion = delta / 768,
          sharpness = edge / 768;
        v1 = (upper / 384 - 128) / 128;
        v2 = (lower / 384 - 128) / 128;
        prior = new Uint8ClampedArray(data);
        if (running && now - lastQuality >= 200) {
          lastQuality = now;
          callbacks.current.onQuality({
            brightness: mean,
            sharpness,
            motion,
            good: mean > 25 && mean < 245 && (kind === "ppg" || motion < 18),
          });
        }
      }
      if (running) {
        a.push(v1);
        b.push(v2);
        if (a.length > 180) {
          a.shift();
          b.shift();
        }
      }
      ctx.fillStyle = "#f8f0f5";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.strokeStyle = "#e5d0dd";
      ctx.lineWidth = 1;
      for (let x = 0; x < canvas.width; x += 24) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, canvas.height);
        ctx.stroke();
      }
      for (let y = 0; y < canvas.height; y += 24) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(canvas.width, y);
        ctx.stroke();
      }
      const trace = (values: number[], color: string) => {
        ctx.strokeStyle = color;
        ctx.lineWidth = 2.2;
        ctx.beginPath();
        values.forEach((value, i) => {
          const x = (i * canvas.width) / 179,
            y = canvas.height / 2 - value * 30;
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        });
        ctx.stroke();
      };
      trace(a, "#763f60");
      if (kind === "breathing") trace(b, "#16455e");
      if (running && now - lastSnapshot > 1000) {
        lastSnapshot = now;
        callbacks.current.onSnapshot(canvas.toDataURL("image/png"));
      }
    };
    frame = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(frame);
      callbacks.current.onSnapshot(canvas.toDataURL("image/png"));
    };
  }, [kind, running, demo, opposed, videoRef]);
  return (
    <canvas
      ref={ref}
      width={640}
      height={160}
      className="waveform"
      aria-label={
        kind === "ppg" ? "PPG waveform" : "Chest and abdomen phase graph"
      }
      role="img"
    />
  );
}
