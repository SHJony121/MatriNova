import { useState, useRef, useEffect } from "react";
import { PageTitle, DemoNotice, En, ErrorBox } from "../layout/UI";
import { CaptureSession } from "../layout/CaptureSession";
import { ResultView } from "../passport/ResultView";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { fastBreathingThreshold } from "../../services/clinical";
import { getActiveChild } from "../../services/careCalculations";
import { analyze } from "../../services/screeningApi";
import type { Screening } from "../../types";
export function Breathing() {
  const store = useOfflineStore();
  const [result, setResult] = useState<Screening>(),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [attempt, setAttempt] = useState(0);
  const alive = useRef(true);
  useEffect(
    () => () => {
      alive.current = false;
    },
    [],
  );
  return (
    <>
      <PageTitle
        title="শিশুর শ্বাস-প্রশ্বাস"
        english="Contactless breathing & pneumonia screening"
        kicker="পরীক্ষা ০৩ / শিশুর যত্ন"
      />
      <DemoNotice />
      {result ? (
        <ResultView
          result={result}
          onReset={() => {
            setResult(undefined);
            setAttempt((a) => a + 1);
          }}
        />
      ) : !getActiveChild(store.active) ? (
        <div className="empty-state">
          <h3>এখনও কোনো শিশু যুক্ত নেই</h3>
          <p>
            শিশুর বয়স ছাড়া শ্বাসের সীমা ঠিক করা যায় না।{" "}
            {store.readOnly ? "স্বাস্থ্যকর্মীকে শিশুর তথ্য যোগ করতে বলুন।" : "আগে শিশুর তথ্য যোগ করুন।"}
            <En>
              The breathing limit depends on the baby's age.{" "}
              {store.readOnly ? "Ask your health worker to add your baby." : "Add the baby's details first."}
            </En>
          </p>
        </div>
      ) : (
        <>
          <div className="infant-age-card">
            <strong>
              {store.active.baby} · {store.active.babyMonths} মাস
            </strong>
            <span>
              দ্রুত শ্বাসের সীমা: ≥
              {fastBreathingThreshold(store.active.babyMonths)} / মিনিট
            </span>
          </div>
          <p className="small-note">
            শিশু শান্ত থাকলে স্ক্যান করুন। ৩০ সেকেন্ডের এই প্রোটোটাইপ WHO-এর পুরো এক
            মিনিট শ্বাস গণনার বিকল্প নয়।
          </p>
          {busy ? (
            <div className="analysis-wait">সিগন্যাল বিশ্লেষণ হচ্ছে…</div>
          ) : (
            <CaptureSession
              key={attempt}
              kind="breathing"
              onComplete={async (media, waveform, opposed) => {
                setBusy(true);
                setError("");
                try {
                  const r = await analyze(
                    "breathing",
                    {
                      patient: store.active,
                      media,
                      waveform,
                      answers: { opposed },
                    },
                    store.demo,
                  );
                  if (alive.current) setResult(r);
                } catch (e) {
                  if (alive.current) {
                    setError((e as Error).message);
                    setAttempt((a) => a + 1);
                  }
                } finally {
                  if (alive.current) setBusy(false);
                }
              }}
            />
          )}
          <ErrorBox>{error}</ErrorBox>
          <div className="info-box">
            এই প্রোটোটাইপ অ্যাপনিয়া অ্যালার্ম বা চিকিৎসা মনিটর নয়। শ্বাস বন্ধ, নীল হয়ে
            যাওয়া বা গুরুতর শ্বাসকষ্ট হলে অবিলম্বে জরুরি সাহায্য নিন।
          </div>
        </>
      )}
    </>
  );
}
