import type {
  AnalysisInput,
  EndpointConfig,
  Module,
  OcrLabExtraction,
  Screening,
  ScreeningService,
} from "../types";
import { anemiaSeverity, fastBreathingThreshold } from "./clinical";

const ENDPOINT_STORAGE_KEY = "matrinova-endpoints";

function getDefaultEndpoints(): EndpointConfig {
  return {
    baseUrl: (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, ""),
    anemia: "/api/anemia/analyze",
    diabetes: "/api/ppg/analyze",
    breathing: "/api/breathing/analyze",
  };
}

function normalizePath(path: string, fallback: string): string {
  const trimmed = path.trim();
  if (!trimmed) return fallback;
  return trimmed.startsWith("/") ? trimmed : `/${trimmed}`;
}

function sanitizeBaseUrl(url: string): string {
  const trimmed = url.trim().replace(/\/+$/, "");
  if (!trimmed) return "";
  if (/^https?:\/\//i.test(trimmed)) return trimmed;
  throw new Error("সার্ভার URL অবশ্যই http:// বা https:// দিয়ে শুরু হতে হবে।");
}

function readStoredEndpoints(): EndpointConfig {
  const defaults = getDefaultEndpoints();
  try {
    const raw = localStorage.getItem(ENDPOINT_STORAGE_KEY);
    if (!raw) return defaults;
    const parsed = JSON.parse(raw) as Partial<EndpointConfig>;
    return {
      baseUrl:
        typeof parsed.baseUrl === "string"
          ? parsed.baseUrl.replace(/\/+$/, "")
          : defaults.baseUrl,
      anemia:
        typeof parsed.anemia === "string"
          ? normalizePath(parsed.anemia, defaults.anemia)
          : defaults.anemia,
      diabetes:
        typeof parsed.diabetes === "string"
          ? normalizePath(parsed.diabetes, defaults.diabetes)
          : defaults.diabetes,
      breathing:
        typeof parsed.breathing === "string"
          ? normalizePath(parsed.breathing, defaults.breathing)
          : defaults.breathing,
    };
  } catch {
    return defaults;
  }
}

function buildDemoResult(
  module: Module,
  input: AnalysisInput,
  base: Pick<
    Screening,
    "id" | "patientId" | "module" | "createdAt" | "demo" | "waveform"
  >,
): Screening {
  if (module === "anemia") {
    const redFlag = ["iron", "pallor", "family"].some(
      (k) => input.answers?.[k] === true,
    );
    const hb = 9.8;
    return {
      ...base,
      severity: anemiaSeverity(hb, input.patient.weeks),
      value: `${hb} g/dL`,
      summary: redFlag
        ? "রক্তস্বল্পতার সম্ভাবনা · HbE / থ্যালাসেমিয়া স্ক্রিনিংয়ের সংকেত"
        : "রক্তস্বল্পতার সম্ভাবনা · আয়রনের ঘাটতির সন্দেহ (IDA)",
      action: redFlag
        ? "চিকিৎসকের পরামর্শে CBC ও Hb Electrophoresis / HPLC করুন। নিশ্চিত হওয়ার আগে আয়রনের মাত্রা বাড়াবেন না।"
        : "CBC পরীক্ষায় নিশ্চিত করুন। আয়রন ও ফলিক অ্যাসিড সম্পর্কে স্বাস্থ্যকর্মীর পরামর্শ নিন।",
      labs: redFlag ? ["CBC", "Hb Electrophoresis", "HPLC (বিকল্প)"] : ["CBC"],
      metrics: {
        hb,
        whiteBalance: "Demo only",
        ida_thal_flag: redFlag,
        pregnancy_weeks: input.patient.weeks,
      },
    };
  }
  if (module === "diabetes") {
    return {
      ...base,
      severity: "yellow",
      value: "Moderate Risk",
      summary: "ডায়াবেটিসের মাঝারি ঝুঁকি",
      action:
        "স্বাস্থ্যকেন্দ্রে HbA1c / OGTT পরীক্ষার পরামর্শ নিন। গর্ভাবস্থায় চিকিৎসক উপযুক্ত পরীক্ষা নির্ধারণ করবেন।",
      labs: ["HbA1c / OGTT"],
      metrics: {
        hr: 76,
        hrv: 42,
        sqi: 94,
        risk: "Moderate",
        pulse: "Illustrative pulse morphology",
      },
    };
  }
  const opposed = input.answers?.opposed === true;
  return {
    ...base,
    severity: opposed ? "red" : "green",
    value: opposed ? "54 BPM • Indrawing" : "38 BPM • In-sync",
    summary: opposed ? "বুক দেবে যাওয়ার নমুনা শনাক্ত" : "শ্বাসের স্বাভাবিক নমুনা",
    action: opposed
      ? "শিশুর শ্বাসকষ্ট বা বুক দেবে গেলে দ্রুত স্বাস্থ্যকেন্দ্রে নিয়ে যান।"
      : "শ্বাসকষ্ট হলে ফলের অপেক্ষা না করে স্বাস্থ্যকর্মীর সাহায্য নিন।",
    labs: opposed ? ["IMCI Pediatric Exam"] : [],
    metrics: {
      rr: opposed ? 54 : 38,
      threshold: fastBreathingThreshold(input.patient.babyMonths),
      indrawing: opposed ? "Detected" : "None",
      phase: opposed ? 170 : 8,
      apnea: "None in demo",
      ie: "1:1.5",
    },
  };
}

/** Creates a typed, mockable screening analysis service with configurable endpoints. */
export function createScreeningService(
  fetcher: typeof fetch = (...args) => fetch(...args),
): ScreeningService {
  const getEndpoints = () => readStoredEndpoints();

  const setEndpoints = (next: Partial<EndpointConfig>): EndpointConfig => {
    const current = readStoredEndpoints();
    const updated: EndpointConfig = {
      baseUrl:
        next.baseUrl !== undefined
          ? sanitizeBaseUrl(next.baseUrl)
          : current.baseUrl,
      anemia:
        next.anemia !== undefined
          ? normalizePath(next.anemia, current.anemia)
          : current.anemia,
      diabetes:
        next.diabetes !== undefined
          ? normalizePath(next.diabetes, current.diabetes)
          : current.diabetes,
      breathing:
        next.breathing !== undefined
          ? normalizePath(next.breathing, current.breathing)
          : current.breathing,
    };
    localStorage.setItem(ENDPOINT_STORAGE_KEY, JSON.stringify(updated));
    return updated;
  };

  const resetEndpoints = (): EndpointConfig => {
    localStorage.removeItem(ENDPOINT_STORAGE_KEY);
    return getDefaultEndpoints();
  };

  const analyze = async (
    module: Module,
    input: AnalysisInput,
    demo: boolean,
  ): Promise<Screening> => {
    const base = {
      id: crypto.randomUUID(),
      patientId: input.patient.id,
      module,
      createdAt: new Date().toISOString(),
      demo,
      waveform: input.waveform,
    };

    if (!demo) {
      if (!input.media?.size) throw new Error("প্রথমে ছবি বা ভিডিও ধারণ করুন।");
      const data = new FormData();
      data.append(
        "media",
        input.media,
        `capture.${input.media.type.includes("png") ? "png" : input.media.type.includes("mp4") ? "mp4" : input.media.type.includes("webm") ? "webm" : module === "anemia" ? "jpg" : "webm"}`,
      );
      data.append(
        "context",
        JSON.stringify(
          module === "anemia"
            ? {
                patient: { weeks: input.patient.weeks },
                answers: input.answers,
                debug_overlay: input.debugOverlay === true,
              }
            : { patient: input.patient, answers: input.answers },
        ),
      );
      const endpoints = getEndpoints();
      const targetUrl = `${endpoints.baseUrl}${endpoints[module]}`;
      let response: Response;
      try {
        response = await fetcher(targetUrl, {
          method: "POST",
          body: data,
          signal: AbortSignal.timeout(45000),
        });
      } catch {
        throw new Error(
          "বিশ্লেষণ সেবায় সংযোগ হয়নি। আবার চেষ্টা করুন বা ডেমো মোড ব্যবহার করুন।",
        );
      }
      if (!response.ok) {
        let detail;
        try {
          detail = (await response.json()).detail;
        } catch {
          // A gateway may return plain text or HTML.
        }
        if (typeof detail?.message === "string")
          throw new Error(`${detail.message} (${response.status})`);
        throw new Error(`বিশ্লেষণ ব্যর্থ (${response.status})। আবার চেষ্টা করুন।`);
      }
      const result = await response.json().catch(() => null);
      if (
        !result ||
        !["green", "yellow", "red"].includes(result.severity) ||
        typeof result.value !== "string" ||
        typeof result.summary !== "string" ||
        typeof result.action !== "string" ||
        !Array.isArray(result.labs) ||
        !result.labs.every((v: unknown) => typeof v === "string") ||
        !result.metrics ||
        typeof result.metrics !== "object" ||
        Array.isArray(result.metrics) ||
        !Object.values(result.metrics).every(
          (v) =>
            typeof v === "string" ||
            Number.isFinite(v) ||
            (module === "anemia" && typeof v === "boolean"),
        ) ||
        (module === "anemia" &&
          (result.demo === true ||
            ["ida_thal_flag", "possible_icterus", "research_only"].some(
              (key) =>
                result.metrics[key] !== undefined &&
                typeof result.metrics[key] !== "boolean",
            ) ||
            !Number.isFinite(result.metrics.hb) ||
            result.metrics.hb <= 0 ||
            (result.metrics.referral_cutoff !== undefined &&
              typeof result.metrics.referral_cutoff !== "number") ||
            result.severity !==
              anemiaSeverity(
                result.metrics.hb,
                input.patient.weeks,
                result.metrics.referral_cutoff,
              ) ||
            Number.parseFloat(result.value) !== result.metrics.hb ||
            (result.metrics.hb_mae !== undefined &&
              (!Number.isFinite(result.metrics.hb_mae) ||
                result.metrics.hb_mae < 0 ||
                !Number.isFinite(result.metrics.hb_lower) ||
                !Number.isFinite(result.metrics.hb_upper) ||
                result.metrics.hb_lower > result.metrics.hb ||
                result.metrics.hb_upper < result.metrics.hb))))
      )
        throw new Error("বিশ্লেষণ সেবার ফল সঠিক ফরম্যাটে নেই।");
      return {
        ...base,
        severity: result.severity,
        value: result.value,
        summary: result.summary,
        action: result.action,
        labs: result.labs,
        metrics: result.metrics,
        debug_overlay:
          module === "anemia" &&
          input.debugOverlay &&
          typeof result.debug_overlay === "string" &&
          result.debug_overlay.length < 1_000_000 &&
          /^data:image\/jpeg;base64,[A-Za-z0-9+/]+={0,2}$/.test(
            result.debug_overlay,
          )
            ? result.debug_overlay
            : undefined,
      };
    }

    await new Promise((resolve) => setTimeout(resolve, 650));
    return buildDemoResult(module, input, base);
  };

  return { analyze, getEndpoints, setEndpoints, resetEndpoints };
}

export const defaultScreeningService = createScreeningService();

export const analyze = (module: Module, input: AnalysisInput, demo: boolean) =>
  defaultScreeningService.analyze(module, input, demo);

export async function extractLabReportOcr(
  file: File,
  demo: boolean,
): Promise<OcrLabExtraction> {
  if (demo) {
    await new Promise((r) => setTimeout(r, 350));
    return {
      extracted: {
        testName: "CBC / Hemoglobin (Demo OCR)",
        hb: 9.9,
      },
      raw_text_preview:
        "DEMO OCR PREVIEW — Hemoglobin (Hb): 9.9 g/dL (বাস্তব পরিমাপ নয়, যাচাই করে সংরক্ষণ করুন)",
      engine: "demo-preview",
      needs_verification: true,
    };
  }
  const endpoints = defaultScreeningService.getEndpoints();
  const data = new FormData();
  data.append("media", file, file.name || "lab-report");
  let response: Response;
  try {
    response = await fetch(`${endpoints.baseUrl}/api/ocr/lab-report`, {
      method: "POST",
      body: data,
      signal: AbortSignal.timeout(30000),
    });
  } catch {
    throw new Error(
      "OCR সার্ভারে সংযোগ হয়নি। নিচের ঘরে হাতে লিখে ল্যাব ফল যাচাই করুন।",
    );
  }
  if (!response.ok) {
    let detail;
    try {
      detail = (await response.json()).detail;
    } catch {
      // ignore non-json gateway error
    }
    if (typeof detail?.message === "string") {
      throw new Error(`${detail.message} (${response.status})`);
    }
    throw new Error(`OCR ব্যর্থ (${response.status})। হাতে লিখে মান দিন।`);
  }
  return (await response.json()) as OcrLabExtraction;
}
