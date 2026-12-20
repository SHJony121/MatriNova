import { useState, useRef, useEffect } from "react";
import {
  Camera,
  Upload,
  Play,
  ScanLine,
  Baby,
  Fingerprint,
  CheckCircle2,
  AlertTriangle,
} from "lucide-react";
import { useCameraTorch } from "../../hooks/useCameraTorch";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { Waveform, type Quality } from "./Waveform";
import { ErrorBox } from "./UI";
export function CaptureSession({
  kind,
  onComplete,
}: {
  kind: "diabetes" | "breathing";
  onComplete: (
    media: Blob | undefined,
    waveform: string,
    opposed: boolean,
  ) => void;
}) {
  const { demo } = useOfflineStore(),
    camera = useCameraTorch(),
    [running, setRunning] = useState(false),
    [seconds, setSeconds] = useState(0),
    [quality, setQuality] = useState<Quality>({
      brightness: 0,
      sharpness: 0,
      motion: 0,
      good: false,
    }),
    [paused, setPaused] = useState(false),
    [opposed, setOpposed] = useState(false),
    [file, setFile] = useState<Blob>(),
    [url, setUrl] = useState(""),
    [error, setError] = useState("");
  const snapshot = useRef(""),
    recording = useRef<ReturnType<typeof camera.record> | null>(null),
    runningRef = useRef(false),
    qualityRef = useRef(false),
    startRef = useRef(0),
    elapsed = useRef(0),
    completed = useRef(false),
    alive = useRef(true),
    done = useRef(onComplete);
  done.current = onComplete;
  qualityRef.current = (demo || quality.good) && !paused;
  useEffect(
    () => () => {
      alive.current = false;
    },
    [],
  );
  useEffect(() => {
    if (!url) return;
    return () => URL.revokeObjectURL(url);
  }, [url]);
  useEffect(() => {
    if (!running) return;
    const id = window.setInterval(async () => {
      const now = performance.now();
      if (document.visibilityState === "visible" && qualityRef.current) {
        // Do not count time lost to a suspended/backgrounded browser.
        elapsed.current += Math.min(now - startRef.current, 250);
        recording.current?.resume();
      } else recording.current?.pause();
      startRef.current = now;
      setSeconds(Math.min(30, Math.floor(elapsed.current / 1000)));
      if (elapsed.current >= 30000 && !completed.current) {
        completed.current = true;
        clearInterval(id);
        setRunning(false);
        runningRef.current = false;
        try {
          const media = recording.current
            ? await recording.current.finish()
            : file;
          camera.stop();
          if (alive.current) done.current(media, snapshot.current, opposed);
        } catch {
          camera.stop();
          if (alive.current)
            setError("ভিডিও সংরক্ষণ করা যায়নি। আবার ক্যাপচার করুন।");
        }
      }
    }, 100);
    return () => clearInterval(id);
  }, [running, file, opposed]);
  const begin = () => {
    setError("");
    try {
      if (!demo && !file && !camera.active)
        throw new Error("ক্যামেরা চালু করুন অথবা ভিডিও আপলোড করুন।");
      if (!demo && camera.active) recording.current = camera.record();
      if (file && camera.videoRef.current) {
        camera.videoRef.current.currentTime = 0;
        void camera.videoRef.current.play().catch(() => {
          setRunning(false);
          runningRef.current = false;
          setError("ভিডিও চালানো যায়নি। অন্য ভিডিও দিন।");
        });
      }
      elapsed.current = 0;
      setSeconds(0);
      completed.current = false;
      startRef.current = performance.now();
      runningRef.current = true;
      setRunning(true);
    } catch (e) {
      setError((e as Error).message);
    }
  };
  const upload = (f: File | undefined) => {
    if (!f) return;
    if (
      !f.type.startsWith("video/") ||
      f.size === 0 ||
      f.size > 100 * 1024 * 1024
    ) {
      setError("১০০ MB-এর কম একটি সঠিক ভিডিও দিন।");
      return;
    }
    camera.stop();
    setFile(f);
    setUrl(URL.createObjectURL(f));
    setError("");
  };
  const gated = running && ((!quality.good && !demo) || paused);
  return (
    <div className="capture-session">
      <div className="capture-tabs">
        <button
          type="button"
          className={!file ? "active" : ""}
          disabled={running}
          onClick={() => {
            setFile(undefined);
            setUrl("");
          }}
        >
          <Camera size={16} />
          লাইভ ক্যামেরা
        </button>
        <label className={`upload-tab ${file ? "active" : ""}`}>
          <Upload size={16} />
          ভিডিও আপলোড
          <input
            aria-label="ভিডিও আপলোড"
            type="file"
            accept="video/*"
            disabled={running}
            onChange={(e) => {
              const f = e.target.files?.[0];
              e.target.value = "";
              upload(f);
            }}
          />
        </label>
      </div>
      <div className={`camera-viewport ${kind}`}>
        <video
          ref={camera.videoRef}
          src={url || undefined}
          autoPlay
          muted
          playsInline
          onError={() => setError("ভিডিও চালানো যায়নি। অন্য ফরম্যাট দিন।")}
          onEnded={() => {
            if (runningRef.current) {
              if (elapsed.current >= 29500 && qualityRef.current) {
                elapsed.current = 30000;
                return;
              }
              setRunning(false);
              runningRef.current = false;
              setError("৩০ সেকেন্ড গ্রহণযোগ্য ভিডিও দরকার। দীর্ঘতর ভিডিও দিন।");
            }
          }}
        />
        {!camera.active && !file && (
          <div className="camera-placeholder">
            {kind === "breathing" ? (
              <Baby size={62} strokeWidth={1} />
            ) : (
              <Fingerprint size={64} strokeWidth={1} />
            )}
            <span>
              {kind === "breathing"
                ? "শিশুর বুক ও পেট ফ্রেমে রাখুন"
                : "ক্যামেরা ও ফ্ল্যাশে আঙুল আলতো করে রাখুন"}
            </span>
          </div>
        )}
        {kind === "breathing" && (camera.active || file) && (
          <>
            <div className="roi roi-chest">
              <span>বুকের নিচের অংশ</span>
            </div>
            <div className="roi roi-abdomen">
              <span>পেট</span>
            </div>
          </>
        )}
        <div className="viewport-badge">
          <ScanLine size={13} />
          {demo ? "নমুনা" : "লাইভ"}
        </div>
        <div
          className="countdown"
          style={
            {
              "--progress": `${(seconds / 30) * 360}deg`,
            } as React.CSSProperties
          }
        >
          <span className="numeric">
            {30 - seconds}
            <small>SEC</small>
          </span>
        </div>
      </div>
      {!running && (
        <button
          type="button"
          className="button secondary full"
          onClick={() => {
            setFile(undefined);
            setUrl("");
            void camera.start(kind === "diabetes");
          }}
        >
          <Camera size={18} />
          ক্যামেরা চালু করুন
        </button>
      )}
      {camera.torch === "unavailable" && (
        <div className="info-box">
          ফ্ল্যাশ নিয়ন্ত্রণ পাওয়া যায়নি। ক্যাপচারের মান কম হতে পারে; প্রয়োজনে আপলোড
          ব্যবহার করুন।
        </div>
      )}
      {camera.torch === "on" && (
        <p className="small-note">ফ্ল্যাশ চালু · আঙুল বা ফোন গরম হলে থামুন।</p>
      )}
      <div className={`quality-pill ${gated ? "bad" : "good"}`}>
        {gated ? <AlertTriangle size={16} /> : <CheckCircle2 size={16} />}
        <span>
          {gated
            ? "শিশু নড়ছে / হাত স্থির রাখুন — সময় থেমেছে"
            : running
              ? "সিগন্যাল সংগ্রহ হচ্ছে"
              : "৩০ সেকেন্ড স্থির রাখুন"}
        </span>
        <span className="numeric">{seconds}/30s</span>
      </div>
      <div className="telemetry">
        <div className="telemetry-heading">
          <span>
            {kind === "diabetes" ? "পালস (PPG)" : "বুক ও পেটের গতি"}
          </span>
          <span>{demo ? "নমুনা" : "সিগন্যাল"}</span>
        </div>
        <Waveform
          kind={kind === "diabetes" ? "ppg" : "breathing"}
          running={running}
          demo={demo}
          opposed={opposed}
          videoRef={camera.videoRef}
          onQuality={setQuality}
          onSnapshot={(snapUrl) => {
            snapshot.current = snapUrl;
          }}
        />
        <div className="vital-grid">
          <div>
            <span>SQI</span>
            <strong>
              {demo ? "94" : quality.good ? "Good" : "Low"}
              <small>{demo ? "%" : ""}</small>
            </strong>
          </div>
          <div>
            <span>{kind === "diabetes" ? "HR" : "CHEST"}</span>
            <strong>
              {demo ? (kind === "diabetes" ? "76" : "38") : "—"}
              <small>BPM</small>
            </strong>
          </div>
          <div>
            <span>{kind === "diabetes" ? "HRV · RMSSD" : "PHASE"}</span>
            <strong>
              {demo
                ? kind === "diabetes"
                  ? "42"
                  : opposed
                    ? "170"
                    : "8"
                : "—"}
              <small>{kind === "diabetes" ? "ms" : "°"}</small>
            </strong>
          </div>
        </div>
      </div>
      {demo && kind === "breathing" && (
        <div className="demo-controls">
          <div className="demo-mode-caption">
            <span>
              ডেমো ধরন:{" "}
              <strong>
                {opposed
                  ? "বুক দেবে যাওয়া (বিপরীত গতি)"
                  : "স্বাভাবিক শ্বাস (বুক ও পেট একসাথে)"}
              </strong>
            </span>
          </div>
          <label>
            <input
              type="checkbox"
              disabled={running}
              checked={opposed}
              onChange={(e) => setOpposed(e.target.checked)}
            />
            বুক দেবে যাওয়ার নমুনা
          </label>
          <label>
            <input
              type="checkbox"
              checked={paused}
              onChange={(e) => setPaused(e.target.checked)}
            />
            নড়াচড়ার নমুনা (সময় থামান)
          </label>
        </div>
      )}
      <ErrorBox>{error || camera.error}</ErrorBox>
      {running ? (
        <button
          type="button"
          className="button secondary full"
          onClick={() => {
            setRunning(false);
            runningRef.current = false;
            camera.stop();
            recording.current = null;
          }}
        >
          ক্যাপচার বাতিল করুন
        </button>
      ) : (
        <button type="button" className="button full" onClick={begin}>
          <Play size={17} />
          ৩০ সেকেন্ড স্ক্যান শুরু করুন
        </button>
      )}
      <p className="small-note">
        {demo
          ? "ডেমোতে গ্রাফ ও সংখ্যাগুলো কৃত্রিম নমুনা।"
          : "গ্রাফ কাঁচা ভিডিও সিগন্যাল। HR, HRV ও ক্লিনিক্যাল ফল সার্ভার বিশ্লেষণের পরে পাওয়া যাবে।"}{" "}
        {kind === "breathing"
          ? "শ্বাসকষ্ট হলে স্ক্যান শেষ হওয়ার অপেক্ষা করবেন না।"
          : ""}
      </p>
    </div>
  );
}
