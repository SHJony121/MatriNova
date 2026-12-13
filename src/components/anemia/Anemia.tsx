import { useState, useEffect, useRef } from "react";
import { Camera, Upload, Eye, CheckCircle2, AlertTriangle } from "lucide-react";
import { useCameraTorch } from "../../hooks/useCameraTorch";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { PageTitle, DemoNotice, ErrorBox, En } from "../layout/UI";
import { ResultView } from "../passport/ResultView";
import { analyze } from "../../services/screeningApi";
import type { Screening } from "../../types";
export function Anemia() {
  const store = useOfflineStore(),
    camera = useCameraTorch();
  const [media, setMedia] = useState<Blob>(),
    [preview, setPreview] = useState(""),
    [captured, setCaptured] = useState(false),
    [answers, setAnswers] = useState<Record<string, boolean>>({}),
    [result, setResult] = useState<Screening>(),
    [busy, setBusy] = useState(false),
    [debugOverlay, setDebugOverlay] = useState(false),
    [error, setError] = useState(""),
    [quality, setQuality] = useState("ক্যামেরা চালু করে আলো পরীক্ষা করুন"),
    [good, setGood] = useState(false);
  const alive = useRef(true);
  useEffect(
    () => () => {
      alive.current = false;
    },
    [],
  );
  useEffect(() => {
    if (!camera.active) return;
    const canvas = document.createElement("canvas");
    canvas.width = 80;
    canvas.height = 60;
    const ctx = canvas.getContext("2d", { willReadFrequently: true })!;
    const id = setInterval(() => {
      if (!camera.videoRef.current?.videoWidth) return;
      ctx.drawImage(camera.videoRef.current, 0, 0, 80, 60);
      const d = ctx.getImageData(0, 0, 80, 60).data;
      let mean = 0,
        edge = 0;
      for (let i = 0; i < d.length; i += 4) {
        mean += d[i];
        if (i >= 4) edge += Math.abs(d[i] - d[i - 4]);
      }
      mean /= 4800;
      edge /= 4800;
      const ok = mean > 55 && mean < 230 && edge > 3;
      setGood(ok);
      setQuality(
        mean < 55
          ? "আলো কম — জানালার পাশে যান"
          : mean > 230
            ? "আলো বেশি — সরাসরি আলো এড়িয়ে চলুন"
            : edge <= 3
              ? "ছবি ঝাপসা — ফোন স্থির রাখুন"
              : "আলো সঠিক — ছবি তুলুন",
      );
    }, 350);
    return () => clearInterval(id);
  }, [camera.active]);
  useEffect(
    () => () => {
      if (preview) URL.revokeObjectURL(preview);
    },
    [preview],
  );
  const accept = (blob: Blob) => {
    setError("");
    setMedia(blob);
    setPreview(URL.createObjectURL(blob));
    setCaptured(true);
    camera.stop();
  };
  return (
    <>
      <PageTitle
        title="অ্যানিমিয়া স্ক্যানার"
        english="Card-free maternal anemia screening"
        kicker="পরীক্ষা ০১ / মায়ের যত্ন"
      />
      <DemoNotice />
      {result ? (
        <ResultView
          result={result}
          onReset={() => {
            setResult(undefined);
            setCaptured(false);
            setMedia(undefined);
            setPreview("");
            setAnswers({});
            setDebugOverlay(false);
          }}
        />
      ) : (
        <>
          {!store.demo && (
            <div className="info-box">
              শুধু গবেষণার জন্য। গর্ভবতীদের ক্ষেত্রে যাচাই হয়নি। গুরুতর রক্তস্বল্পতাও বাদ
              পড়তে পারে। চিকিৎসার সিদ্ধান্তে এই ফল ব্যবহার করবেন না।
            </div>
          )}
          <div className="step-heading">
            <span>১</span>
            <div>
              <h2>চোখের নিচের পাতা ফ্রেমে রাখুন</h2>
              <En>Align the lower eyelid. Use natural light.</En>
            </div>
          </div>
          <div className="camera-viewport anemia-camera">
            <video ref={camera.videoRef} autoPlay playsInline muted />
            {preview ? (
              <img
                src={preview}
                alt="ক্যাপচার করা ছবি"
                onError={() => {
                  setPreview("");
                  setMedia(undefined);
                  setCaptured(false);
                  setError("ছবিটি পড়া যায়নি। সঠিক ছবি আপলোড করুন।");
                }}
              />
            ) : (
              !camera.active && (
                <div className="camera-placeholder">
                  <Eye size={82} strokeWidth={1} />
                  <strong>
                    {captured ? "নমুনা চোখের ছবি (ডেমো)" : "চোখের ছবি প্রস্তুত করুন"}
                  </strong>
                  <span>
                    {captured
                      ? "বাস্তব রোগীর ছবি নয় — প্রদর্শনের জন্য নমুনা"
                      : "কোনো ক্যালিব্রেশন কার্ড লাগবে না"}
                  </span>
                </div>
              )
            )}
            <div className="eyelid-overlay" />
            <span className="viewport-badge">LOWER EYELID ALIGNMENT</span>
          </div>
          {!captured ? (
            <>
              <div className={`quality-pill ${good ? "good" : ""}`}>
                {good ? (
                  <CheckCircle2 size={16} />
                ) : (
                  <AlertTriangle size={16} />
                )}
                <span>{quality}</span>
              </div>
              <button
                type="button"
                className="button full"
                disabled={camera.active && !good}
                onClick={async () => {
                  if (!camera.active) {
                    await camera.start();
                    return;
                  }
                  try {
                    accept(await camera.capture());
                  } catch {
                    setError("ছবি তোলা যায়নি। আবার চেষ্টা করুন।");
                  }
                }}
              >
                <Camera size={18} />
                {camera.active ? "ছবি তুলুন" : "ক্যামেরা চালু করুন"}
              </button>
              <div className="capture-options">
                <label className="button secondary">
                  <Upload size={16} />
                  ছবি আপলোড
                  <input
                    type="file"
                    aria-label="ছবি আপলোড"
                    accept="image/png,image/jpeg,image/webp"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      e.target.value = "";
                      if (!f) return;
                      if (
                        !["image/jpeg", "image/png", "image/webp"].includes(
                          f.type,
                        ) ||
                        f.size === 0 ||
                        f.size > 15 * 1024 * 1024
                      ) {
                        setError("১৫ MB-এর মধ্যে JPEG, PNG বা WebP ছবি দিন।");
                        return;
                      }
                      accept(f);
                    }}
                  />
                </label>
                {store.demo && (
                  <button
                    type="button"
                    className="button secondary"
                    onClick={() => {
                      setError("");
                      setCaptured(true);
                      camera.stop();
                    }}
                  >
                    নমুনা ছবি
                  </button>
                )}
              </div>
            </>
          ) : (
            <>
              <div className="quality-pill good">
                <CheckCircle2 size={17} />
                {store.demo
                  ? "Sclera White-Balance · Demo"
                  : "Sclera white-balance · server analysis pending"}
              </div>
              <p className="small-note">
                No card needed ·{" "}
                {store.demo
                  ? "নমুনা; প্রকৃত হোয়াইট-ব্যালান্স প্রয়োগ করা হয়নি।"
                  : "ছবির মান ও হোয়াইট-ব্যালান্স সার্ভারে যাচাই হবে।"}
              </p>
              <div className="step-heading">
                <span>২</span>
                <div>
                  <h2>তিনটি ছোট প্রশ্ন</h2>
                  <En>Help guide the right follow-up.</En>
                </div>
              </div>
              <div className="question-card">
                {[
                  ["iron", "নিয়মিত আয়রন ট্যাবলেট খান?"],
                  ["pallor", "দীর্ঘদিন ধরে ফ্যাকাশে ভাব আছে?"],
                  ["family", "পরিবারে রক্ত নেওয়ার ইতিহাস আছে?"],
                ].map(([key, title]) => (
                  <div className="question" key={key}>
                    <p>{title}</p>
                    <div>
                      {[true, false].map((value) => (
                        <button
                          type="button"
                          key={String(value)}
                          className={answers[key] === value ? "selected" : ""}
                          aria-pressed={answers[key] === value}
                          disabled={busy}
                          onClick={() =>
                            setAnswers({ ...answers, [key]: value })
                          }
                        >
                          {value ? "হ্যাঁ" : "না"}
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
              {!store.demo && (
                <label className="small-note">
                  <input
                    type="checkbox"
                    checked={debugOverlay}
                    disabled={busy}
                    onChange={(event) => setDebugOverlay(event.target.checked)}
                  />{" "}
                  ছবির চিহ্নিত অংশ দেখুন (রিপোর্টে সংরক্ষিত হবে না)
                </label>
              )}
              {busy && !store.demo && (
                <p role="status">
                  ছবির মান ও চোখের দুই অংশ যাচাই করে Hb অনুমান করা হচ্ছে…
                </p>
              )}
              <button
                type="button"
                className="button full"
                disabled={busy || Object.keys(answers).length < 3}
                onClick={async () => {
                  setBusy(true);
                  setError("");
                  try {
                    const r = await analyze(
                      "anemia",
                      { patient: store.active, answers, media, debugOverlay },
                      store.demo,
                    );
                    if (alive.current) {
                      setResult(r);
                      setPreview("");
                      setMedia(undefined);
                    }
                  } catch (e) {
                    if (alive.current) setError((e as Error).message);
                  } finally {
                    if (alive.current) setBusy(false);
                  }
                }}
              >
                {busy ? "বিশ্লেষণ হচ্ছে…" : "স্ক্রিনিং ফল দেখুন"}
              </button>
              <button
                type="button"
                className="button subtle full"
                disabled={busy}
                onClick={() => {
                  setError("");
                  setCaptured(false);
                  setPreview("");
                  setMedia(undefined);
                }}
              >
                আবার ছবি তুলুন
              </button>
            </>
          )}
          <ErrorBox>{error || camera.error}</ErrorBox>
          <div className="info-box">
            চোখে স্পর্শ করার আগে হাত পরিষ্কার করুন। চোখে আঘাত বা ব্যথা থাকলে ছবি না
            তুলে স্বাস্থ্যকর্মীর পরামর্শ নিন।
          </div>
        </>
      )}
    </>
  );
}
