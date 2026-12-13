import { describe, it, expect, vi, afterEach, beforeEach } from "vitest";
import { analyze, createScreeningService } from "./screeningApi";

const patient = {
  id: "test",
  mother: "Mother",
  age: 28,
  weeks: 32,
  baby: "Baby",
  babyMonths: 4,
  createdAt: "",
};

const store = new Map<string, string>();
beforeEach(() => {
  store.clear();
  vi.stubGlobal("localStorage", {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => store.set(k, v),
    removeItem: (k: string) => store.delete(k),
  });
});

afterEach(() => vi.unstubAllGlobals());

describe("analysis service contract", () => {
  it("surfaces Bengali retake instructions without returning demo data", async () => {
    const service = createScreeningService(async () =>
      Response.json(
        {
          detail: { code: "blur", message: "ফোন স্থির রাখুন" },
        },
        { status: 422 },
      ),
    );
    await expect(
      service.analyze("anemia", { patient, media: new Blob(["x"]) }, false),
    ).rejects.toThrow("ফোন স্থির রাখুন");
  });
  it("rejects contradictory live Hb results", async () => {
    const service = createScreeningService(async () =>
      Response.json({
        severity: "green",
        value: "7.0 g/dL",
        summary: "x",
        action: "x",
        labs: [],
        metrics: { hb: 7 },
      }),
    );
    await expect(
      service.analyze("anemia", { patient, media: new Blob(["x"]) }, false),
    ).rejects.toThrow("ফরম্যাট");
  });
  it("keeps the live overlay opt-in and sends only the required patient context", async () => {
    const service = createScreeningService(async (_url, options) => {
      const context = JSON.parse(
        (options?.body as FormData).get("context") as string,
      );
      expect(context.patient).toEqual({ weeks: 32 });
      return Response.json({
        severity: "yellow",
        value: "9.7 g/dL",
        summary: "x",
        action: "x",
        labs: ["CBC"],
        metrics: {
          hb: 9.7,
          ida_thal_flag: true,
          hb_mae: 1,
          hb_lower: 8.7,
          hb_upper: 10.7,
        },
        debug_overlay: "data:image/jpeg;base64,AAAA",
      });
    });
    const input = { patient, media: new Blob(["x"]) };
    expect(
      (await service.analyze("anemia", input, false)).debug_overlay,
    ).toBeUndefined();
    const live = await service.analyze(
      "anemia",
      { ...input, debugOverlay: true },
      false,
    );
    expect(live.debug_overlay).toBe("data:image/jpeg;base64,AAAA");
    expect(live.demo).toBe(false);
  });
  it("labels all simulated outputs and routes family history to confirmation tests", async () => {
    const result = await analyze(
      "anemia",
      { patient, answers: { family: true } },
      true,
    );
    expect(result.demo).toBe(true);
    expect(result.labs).toContain("Hb Electrophoresis");
    expect(result.patientId).toBe(patient.id);
  });
  it("does not fabricate a result when a live endpoint fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ ok: false, status: 503 }),
    );
    await expect(
      analyze("diabetes", { patient, media: new Blob(["capture"]) }, false),
    ).rejects.toThrow("503");
  });
  it("rejects malformed backend results", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ severity: "green", value: "8" }),
      }),
    );
    await expect(
      analyze("anemia", { patient, media: new Blob(["capture"]) }, false),
    ).rejects.toThrow("ফরম্যাট");
  });
  it("keeps patient identity and live provenance controlled by the client", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          severity: "green",
          value: "Normal",
          summary: "Summary",
          action: "Action",
          labs: [],
          metrics: { rr: 38 },
          patientId: "wrong",
          demo: true,
        }),
      }),
    );
    const result = await analyze(
      "breathing",
      { patient, media: new Blob(["capture"]) },
      false,
    );
    expect(result.patientId).toBe("test");
    expect(result.demo).toBe(false);
  });
  it("supports configurable endpoints behind a mockable service interface", async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        severity: "green",
        value: "12.4 g/dL",
        summary: "স্বাভাবিক",
        action: "নিয়মিত যত্ন",
        labs: [],
        metrics: { hb: 12.4 },
      }),
    });
    const service = createScreeningService(
      mockFetch as unknown as typeof fetch,
    );
    service.setEndpoints({
      baseUrl: "https://health.example.org/",
      anemia: "v2/anemia",
    });
    await service.analyze(
      "anemia",
      { patient, media: new Blob(["capture"]) },
      false,
    );
    expect(mockFetch).toHaveBeenCalledWith(
      "https://health.example.org/v2/anemia",
      expect.objectContaining({ method: "POST" }),
    );
    const defaults = service.resetEndpoints();
    expect(defaults.anemia).toBe("/api/anemia/analyze");
  });
});
