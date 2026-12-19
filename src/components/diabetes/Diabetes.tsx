import { useState, useEffect, useRef } from "react";
import { PageTitle, DemoNotice, ErrorBox } from "../layout/UI";
import { HbeOgttBanner } from "../care/HbeOgttBanner";
import { CaptureSession } from "../layout/CaptureSession";
import { ResultView } from "../passport/ResultView";
import { useOfflineStore } from "../../hooks/useOfflineStore";
import { analyze } from "../../services/screeningApi";
import type { Screening } from "../../types";
export function Diabetes() {
  const store = useOfflineStore();
  const [step, setStep] = useState(1),
    [answers, setAnswers] = useState<Record<string, string | number | boolean>>(
      {
        age: store.active.age,
        bmi: "normal",
        pregnant: store.active.weeks > 0,
        family: false,
      },
    ),
    [result, setResult] = useState<Screening>(),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [attempt, setAttempt] = useState(0);
  const alive = useRef(true);
  useEffect(
    () => () => {
      alive.current = false;
    },
    [],
  );
  useEffect(() => {
    setAnswers((prev) => ({
      ...prev,
      age: store.active.age,
      pregnant: store.active.weeks > 0,
    }));
  }, [store.active.id, store.active.age, store.active.weeks]);

  // HbA1c is unreliable with anemia or HbE, so the latest live anemia screening
  // decides which confirmatory test the engine may recommend.
  const lastAnemia = store.screenings.find(
    (s) => s.patientId === store.active.id && s.module === "anemia" && !s.demo,
  );
  const anemia_or_hbe =
    lastAnemia !== undefined &&
    (lastAnemia.severity !== "green" ||
      lastAnemia.metrics.ida_thal_flag === true);

  return (
    <>
      <PageTitle
        title="ডায়াবেটিস ঝুঁকি"
        english="Diabetes & elevated HbA1c risk"
        kicker={`পরীক্ষা ০২ / ধাপ ${step} / ৩`}
      />
      <DemoNotice />
      <HbeOgttBanner />
      {result ? (
        <ResultView
          result={result}
          onReset={() => {
            setResult(undefined);
            setStep(1);
          }}
        />
      ) : step === 1 ? (
        <form
          className="form-stack clinical-form"
          onSubmit={(e) => {
            e.preventDefault();
            setStep(2);
          }}
        >
          <h2>আগে একটু জেনে নিই</h2>
          <p>চারটি তথ্য দিয়ে শুরু করুন।</p>
          <label>
            বয়স (বছর)
            <input
              type="number"
              min="10"
              max="100"
              required
              value={Number(answers.age)}
              onChange={(e) =>
                setAnswers({ ...answers, age: Number(e.target.value) })
              }
            />
          </label>
          <label>
            ওজন / BMI শ্রেণি
            <select
              value={String(answers.bmi)}
              onChange={(e) => setAnswers({ ...answers, bmi: e.target.value })}
            >
              <option value="normal">স্বাভাবিক / BMI &lt; 23</option>
              <option value="elevated">বেশি / BMI 23–27.4</option>
              <option value="high">খুব বেশি / BMI ≥ 27.5</option>
              <option value="unknown">জানা নেই</option>
            </select>
          </label>
          <label>
            গর্ভাবস্থা
            <select
              value={String(answers.pregnant)}
              onChange={(e) =>
                setAnswers({ ...answers, pregnant: e.target.value === "true" })
              }
            >
              <option value="true">গর্ভবতী (GDM মূল্যায়ন)</option>
              <option value="false">গর্ভবতী নন</option>
            </select>
          </label>
          <label>
            পরিবারে ডায়াবেটিস আছে?
            <select
              value={String(answers.family)}
              onChange={(e) =>
                setAnswers({ ...answers, family: e.target.value === "true" })
              }
            >
              <option value="false">না</option>
              <option value="true">হ্যাঁ</option>
            </select>
          </label>
          <button type="submit" className="button full">
            পরবর্তী ধাপ · পালস স্ক্যান
          </button>
        </form>
      ) : (
        <>
          {busy ? (
            <div className="analysis-wait">সিগন্যাল বিশ্লেষণ হচ্ছে…</div>
          ) : (
            <>
              <CaptureSession
                key={attempt}
                kind="diabetes"
                onComplete={async (media, waveform) => {
                  setBusy(true);
                  setError("");
                  try {
                    const r = await analyze(
                      "diabetes",
                      {
                        patient: store.active,
                        answers: { ...answers, anemia_or_hbe },
                        media,
                        waveform,
                      },
                      store.demo,
                    );
                    if (alive.current) {
                      setResult(r);
                      setStep(3);
                    }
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
              <button
                type="button"
                className="button subtle full"
                onClick={() => setStep(1)}
              >
                তথ্য পরিবর্তন করুন
              </button>
            </>
          )}
          <ErrorBox>{error}</ErrorBox>
        </>
      )}
      <p className="small-note">
        এটি গ্লুকোজ / HbA1c মাপার যন্ত্র নয়। ঝুঁকি যাচাইয়ের পর প্রয়োজনে ল্যাব পরীক্ষা
        করুন।
      </p>
    </>
  );
}
