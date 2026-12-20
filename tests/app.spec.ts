import { test, expect } from "@playwright/test";
import { addDays, formatISO } from "date-fns";

// The app now loads the signed-in user's records from the server. Keep every
// browser test isolated from real accounts and from any running API.
test.beforeEach(async ({ page }) => {
  const now = new Date();
  const day = (offset: number) => formatISO(addDays(now, offset), { representation: "date" });
  const profile = {
    id: "worker",
    role: "health_worker",
    name: "স্বাস্থ্যকর্মী",
    username: "worker",
    patientId: null,
    facility: null,
    program: null,
    mustChangePassword: false,
  };
  const patient = {
    id: "family1",
    mother: "সাবিনা",
    age: 24,
    weeks: 28,
    baby: "আয়ান",
    babyMonths: 8,
    maternalStatus: "pregnant",
    createdAt: now.toISOString(),
  };
  const sample = {
    patientId: patient.id,
    demo: true,
    labs: [],
    metrics: {},
    action: "নমুনা",
    severity: "green",
  };
  const records: Record<string, { id: string; [key: string]: unknown }[]> = {
    patients: [
      patient,
      { ...patient, id: "family2", mother: "রুবিনা", maternalStatus: "postpartum", weeks: 0, baby: "নূর" },
    ],
    screenings: [
      { ...sample, id: "a", module: "anemia", value: "12 g/dL", summary: "নমুনা", createdAt: day(-2) },
      {
        ...sample,
        id: "b",
        module: "diabetes",
        severity: "yellow",
        value: "Moderate Risk",
        summary: "নমুনা",
        createdAt: day(-5),
      },
    ],
    followUps: [
      {
        id: "visit",
        patientId: patient.id,
        scheduledAt: day(4) + "T10:00",
        title: "সাক্ষাৎ",
        kind: "anc",
        status: "upcoming",
        createdAt: day(-1),
      },
    ],
  };
  await page.addInitScript(() => {
    if (!localStorage.getItem("matrinova-demo")) localStorage.setItem("matrinova-demo", "true");
  });
  await page.route("**/api/**", (route) => route.abort());
  await page.route("**/api/auth/me", (route) => route.fulfill({ json: profile }));
  await page.route("**/api/records", (route) =>
    route.fulfill({
      json: { ...records, withAccount: [], careWorker: null, serverTime: new Date().toISOString() },
    }),
  );
  await page.route("**/api/sync", (route) => {
    const changes = route.request().postDataJSON();
    const syncedIds: string[] = [];
    for (const [key, entity] of [
      ["patients", "patient"],
      ["screenings", "screening"],
      ["followUps", "followUp"],
    ]) {
      for (const item of changes[key]) {
        records[key] = [...records[key].filter((old) => old.id !== item.id), item];
        syncedIds.push(`${entity}:${item.id}`);
      }
    }
    return route.fulfill({ json: { syncedIds } });
  });
});

test("home fits mobile widths, seeds records, and language persists", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "স্বাস্থ্য পরীক্ষা", exact: true })).toBeVisible();
  for (const width of [320, 375, 390, 430]) {
    await page.setViewportSize({ width, height: 900 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.screenshot({
      path: `test-results/home-${width}.png`,
      fullPage: true,
    });
  }
  await expect(page.locator(".recent-row")).toHaveCount(2);
  await expect(page.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "70");
  await expect(page.getByText("Anemia", { exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: "বাংলা", exact: true }).click();
  await expect(page.getByText("Anemia", { exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("button", { name: "বাং+EN", exact: true })).toBeVisible();
  expect(errors).toEqual([]);
});
test("home stays in one centered column with both language settings", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator(".priority-list")).toBeVisible();
  for (const bilingual of [false, true]) {
    if (bilingual) await page.locator(".language-button").click();
    await page.evaluate(() => document.fonts.ready);
    for (const width of [320, 448, 768, 1440]) {
      await page.setViewportSize({ width, height: 780 });
      const layout = await page.evaluate(() => {
        const box = (selector: string) => document.querySelector(selector)!.getBoundingClientRect();
        const shell = box(".app-shell");
        const sections = [".patient-card", ".priority-list", ".module-list", ".recent-list"].map(box);
        const bars = [box(".app-header"), box(".bottom-nav")];
        const overflows = [...document.querySelectorAll(".app-shell, .app-shell *")].filter(
          (el) => el.clientWidth && !el.classList.contains("sr-only") && el.scrollWidth > el.clientWidth + 1,
        );
        return {
          width: shell.width,
          centered: Math.abs(shell.left + shell.right - document.documentElement.clientWidth) < 1,
          aligned: bars.every((bar) => bar.left === shell.left && bar.right === shell.right),
          stacked: sections.every(
            (rect, i) =>
              rect.left === sections[0].left &&
              rect.width === sections[0].width &&
              (i === 0 || rect.top >= sections[i - 1].bottom),
          ),
          overflows: overflows.map((el) => el.className),
        };
      });
      expect(layout).toEqual({
        width: Math.min(width, 448),
        centered: true,
        aligned: true,
        stacked: true,
        overflows: [],
      });
    }
    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    const nav = await page.locator(".bottom-nav").boundingBox();
    const last = await page.locator(".recent-list").boundingBox();
    expect(nav!.y + nav!.height).toBeCloseTo(780, 0);
    expect(last!.y + last!.height).toBeLessThanOrEqual(nav!.y);
    await page.evaluate(() => window.scrollTo(0, 0));
  }
});

test("anemia result saves offline, remains in passport, and offers TTS fallback", async ({
  page,
  context,
}) => {
  await page.goto("/screen/anemia");
  await page.getByRole("button", { name: "নমুনা ছবি", exact: true }).click();
  for (const button of await page.getByRole("button", { name: "না", exact: true }).all())
    await button.click();
  await page.getByRole("button", { name: "স্ক্রিনিং ফল দেখুন" }).click();
  await expect(page.getByText("9.8 g/dL", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "রিপোর্ট ফোনে সংরক্ষণ করুন" }).click();
  await page.getByRole("link", { name: "পাসপোর্টে রিপোর্ট দেখুন" }).click();
  await expect(page.getByText("3টি সংরক্ষিত রিপোর্ট")).toBeVisible();
  await page.evaluate(async () => {
    await navigator.serviceWorker.ready;
  });
  await page.reload();
  await page.unrouteAll({ behavior: "wait" });
  await context.setOffline(true);
  await page.reload();
  await expect(page.getByText("3টি সংরক্ষিত রিপোর্ট")).toBeVisible();
  await page.getByRole("button", { name: "শুনুন", exact: true }).first().click();
  await expect(page.getByRole("status")).toContainText("বাংলা কণ্ঠ নেই");
  await page.screenshot({
    path: "test-results/passport-offline.png",
    fullPage: true,
  });
});
test("patient creation, selection, and separate passport persist", async ({ page }) => {
  await page.goto("/patients");
  await page.getByRole("button", { name: "নতুন মা ও শিশু যোগ করুন" }).click();
  await page.getByLabel("মায়ের নাম").fill("রহিমা বেগম");
  await page.getByLabel("শিশুর নাম").fill("শিশু নূর");
  await page.getByRole("button", { name: "ফোনে সংরক্ষণ করুন", exact: true }).click();
  await page.getByRole("link", { name: "পাসপোর্ট" }).click();
  await expect(page.getByText("0টি সংরক্ষিত রিপোর্ট")).toBeVisible();
  await page.reload();
  await expect(page.locator(".patient-card").getByText(/রহিমা বেগম/)).toBeVisible();
});
test("PPG completes a full demo capture and saves waveform", async ({ page }) => {
  await page.goto("/screen/diabetes");
  await page.getByRole("button", { name: "পরবর্তী ধাপ · পালস স্ক্যান" }).click();
  await page.getByRole("button", { name: "৩০ সেকেন্ড স্ক্যান শুরু করুন" }).click();
  await expect(page.getByText("Moderate Risk", { exact: true })).toBeVisible({
    timeout: 40000,
  });
  await expect(page.getByText("এটি রক্তে গ্লুকোজ বা HbA1c পরিমাপ নয়।", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "রিপোর্ট ফোনে সংরক্ষণ করুন" }).click();
  await page.getByRole("link", { name: "পাসপোর্টে রিপোর্ট দেখুন" }).click();
  await expect(page.getByAltText("সংরক্ষিত সিগন্যাল")).toBeVisible();
});
test("breathing gate pauses, indrawing sample saves red referral, SOS opens", async ({ page }) => {
  await page.goto("/screen/breathing");
  await page.getByLabel("বুক দেবে যাওয়ার নমুনা").check();
  await page.getByLabel("নড়াচড়ার নমুনা (সময় থামান)").check();
  await page.getByRole("button", { name: "৩০ সেকেন্ড স্ক্যান শুরু করুন" }).click();
  await expect(page.getByText("শিশু নড়ছে / হাত স্থির রাখুন — সময় থেমেছে")).toBeVisible();
  await page.waitForTimeout(1100);
  await expect(page.getByText("0/30s", { exact: true })).toBeVisible();
  await page.getByLabel("নড়াচড়ার নমুনা (সময় থামান)").uncheck();
  await expect(page.getByText("54 BPM • Indrawing", { exact: true })).toBeVisible({ timeout: 40000 });
  await page.getByRole("button", { name: "রিপোর্ট ফোনে সংরক্ষণ করুন" }).click();
  await page.getByRole("button", { name: /জরুরি সেবা/ }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page.getByRole("link", { name: "৯৯৯ · জরুরি সাহায্য" })).toHaveAttribute("href", "tel:999");
  await expect(page.locator('dialog a[href="tel:999"]')).toBeInViewport();
  await page.screenshot({ path: "test-results/emergency.png", fullPage: true });
});
test("camera denial is recoverable and live API errors do not generate results", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "mediaDevices", {
      value: {
        getUserMedia: async () => {
          throw new DOMException("Denied", "NotAllowedError");
        },
      },
    });
  });
  await page.goto("/screen/anemia");
  await page.getByRole("button", { name: "ক্যামেরা চালু করুন" }).click();
  await expect(page.getByRole("alert")).toContainText("ক্যামেরা চালু হয়নি");
  await page.getByRole("button", { name: "নমুনা ছবি" }).click();
  await expect(page.getByRole("heading", { name: "তিনটি ছোট প্রশ্ন" })).toBeVisible();
  await page.getByRole("button", { name: "সেটিংস", exact: true }).click();
  await page.getByRole("switch", { name: "ডেমো মোড" }).click();
  await page.getByRole("button", { name: "বন্ধ করুন" }).click();
  await page.getByRole("button", { name: "আবার ছবি তুলুন" }).click();
  await page.getByLabel("ছবি আপলোড", { exact: true }).setInputFiles("public/icon-192.png");
  await page.route("**/api/anemia/analyze", (route) => route.fulfill({ status: 503, body: "Unavailable" }));
  const failedRequest = page.waitForResponse("**/api/anemia/analyze");
  for (const button of await page.getByRole("button", { name: "না", exact: true }).all())
    await button.click();
  await page.getByRole("button", { name: "স্ক্রিনিং ফল দেখুন" }).click();
  expect((await failedRequest).status()).toBe(503);
  await expect(page.getByRole("alert")).toContainText("সার্ভারে সংযোগ হয়নি");
  await expect(page.getByRole("button", { name: "রিপোর্ট ফোনে সংরক্ষণ করুন" })).toHaveCount(0);
});

test("speech selects a Bengali voice and reads demo provenance", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(window, "SpeechSynthesisUtterance", {
      value: class {
        text: string;
        constructor(text: string) {
          this.text = text;
        }
      },
    });
    Object.defineProperty(window, "speechSynthesis", {
      value: {
        getVoices: () => [{ lang: "bn-BD", name: "Test Bengali" }],
        cancel: () => {},
        speak: (utterance: SpeechSynthesisUtterance) => {
          (window as unknown as { spoken: { text: string; lang: string } }).spoken = {
            text: utterance.text,
            lang: utterance.lang,
          };
          utterance.onend?.(new Event("end") as SpeechSynthesisEvent);
        },
      },
    });
  });
  await page.goto("/passport?tab=history");
  await page.getByRole("button", { name: "শুনুন", exact: true }).first().click();
  const spoken = await page.evaluate(
    () => (window as unknown as { spoken: { text: string; lang: string } }).spoken,
  );
  expect(spoken.lang).toBe("bn-BD");
  expect(spoken.text).toContain("নমুনা");
});

test("live image capture sends multipart media and releases camera tracks", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("matrinova-demo", "false");
    const canvas = document.createElement("canvas");
    canvas.width = 320;
    canvas.height = 240;
    const ctx = canvas.getContext("2d")!;
    for (let x = 0; x < 320; x += 4) {
      ctx.fillStyle = x % 8 ? "#444" : "#ddd";
      ctx.fillRect(x, 0, 4, 240);
    }
    const stream = canvas.captureStream(10);
    const original = stream.getTracks()[0].stop.bind(stream.getTracks()[0]);
    stream.getTracks()[0].stop = () => {
      original();
      (window as unknown as { cameraStopped: boolean }).cameraStopped = true;
    };
    Object.defineProperty(navigator, "mediaDevices", {
      value: { getUserMedia: async () => stream },
    });
  });
  let multipart = false;
  await page.route("**/api/anemia/analyze", (route) => {
    const body = route.request().postData() || "";
    multipart = body.includes('name="media"') && body.includes('name="context"');
    return route.fulfill({
      json: {
        severity: "yellow",
        value: "10.2 g/dL",
        summary: "পরীক্ষার ফল",
        action: "CBC পরীক্ষা করুন।",
        labs: ["CBC"],
        metrics: { hb: 10.2 },
      },
    });
  });
  await page.goto("/screen/anemia");
  await page.getByRole("button", { name: "ক্যামেরা চালু করুন" }).click();
  await page.getByRole("button", { name: "ছবি তুলুন", exact: true }).click();
  await expect(page.getByRole("heading", { name: "তিনটি ছোট প্রশ্ন" })).toBeVisible();
  expect(await page.evaluate(() => (window as unknown as { cameraStopped: boolean }).cameraStopped)).toBe(
    true,
  );
  for (const button of await page.getByRole("button", { name: "না", exact: true }).all())
    await button.click();
  await page.getByRole("button", { name: "স্ক্রিনিং ফল দেখুন" }).click();
  await expect(page.getByText("10.2 g/dL", { exact: true })).toBeVisible();
  expect(multipart).toBe(true);
  await expect(page.getByText("নমুনা রিপোর্ট · বাস্তব পরিমাপ নয়", { exact: true })).toHaveCount(0);
});

test("mauve home, screening tiles, touch targets and navigation", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator(".patient-card")).toBeVisible();
  await expect(page.locator("html")).toHaveCSS("background-color", "rgb(248, 240, 245)");
  await expect(page.locator(".app-header")).toHaveCSS("position", "sticky");
  await expect(page.locator(".bottom-nav > *")).toHaveCount(4);
  await expect(page.locator(".patient-card")).toHaveCSS("background-color", "rgb(229, 203, 217)");
  await expect(page.locator(".profile-banner")).toHaveJSProperty("complete", true);
  expect(
    await page.locator(".profile-banner").evaluate((img: HTMLImageElement) => img.naturalWidth),
  ).toBeGreaterThan(0);
  await expect(page.locator(".module-card")).toHaveCount(3);
  const tops = await page
    .locator(".module-card")
    .evaluateAll((cards) => cards.map((card) => card.getBoundingClientRect().top));
  expect(new Set(tops).size).toBe(1);

  // Verify minimum 48x48 touch targets on visible header & nav controls
  const smallTargets = await page.evaluate(() => {
    const els = Array.from(
      document.querySelectorAll("header button, nav a, nav button, main a, main button"),
    ) as HTMLElement[];
    return els
      .map((el) => {
        const r = el.getBoundingClientRect();
        return { text: el.innerText.trim(), w: r.width, h: r.height };
      })
      .filter((r) => r.w > 0 && r.h > 0 && (r.w < 47.5 || r.h < 47.5));
  });
  expect(smallTargets).toEqual([]);

  // Visible Demo/Live toggle in header
  const modePill = page.getByRole("button", {
    name: "ডেমো বা লাইভ মোড পরিবর্তন করুন",
  });
  await expect(modePill).toContainText("DEMO");
  await modePill.click();
  await expect(modePill).toContainText("LIVE");
  await modePill.click();
  await expect(modePill).toContainText("DEMO");

  // Navigation across routes and 404 fallback
  await page.getByRole("link", { name: "রোগী" }).click();
  await expect(page).toHaveURL(/\/patients$/);
  await page.getByRole("link", { name: "পাসপোর্ট" }).click();
  await expect(page).toHaveURL(/\/passport$/);
  await page.getByRole("link", { name: "হোম", exact: true }).click();
  await expect(page).toHaveURL(/\/$/);
  await page.goto("/non-existent-route");
  await expect(page.getByRole("heading", { name: "এই পৃষ্ঠাটি পাওয়া যায়নি" })).toBeVisible();
  await page.goto("/");
  await expect(page.locator(".patient-card")).toBeVisible();
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.screenshot({ path: "test-results/home-desktop.png" });
});

test("home shortcuts show the selected family's history and visits", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "সব", exact: true }).click();
  await expect(page.getByRole("tab", { name: "ইতিহাস" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator(".timeline-card")).toHaveCount(2);
  await page.goBack();
  await page.getByRole("link", { name: /৪ দিন/ }).click();
  await expect(page.locator(".followup-card")).toContainText("সাক্ষাৎ");
  await page.goBack();
  await page.getByRole("button", { name: "বদলান" }).click();
  await page.getByRole("button", { name: /রুবিনা/ }).click();
  await expect(page.locator(".patient-card")).toContainText("নূর");
  await expect(page.getByRole("progressbar")).toHaveCount(0);
  await expect(page.locator(".profile-visit")).toHaveCount(0);
  await expect(page.locator(".recent-section")).toContainText("কোনো পরীক্ষা নেই");
  await page.getByRole("button", { name: "সেটিংস" }).click();
  await page.getByRole("link", { name: "অডিও গাইড" }).click();
  await expect(page).toHaveURL(/\/guide$/);
});

test("sign-in and mother home keep the correct language and controls", async ({ page }) => {
  await page.route("**/api/auth/me", (route) => route.fulfill({ status: 401, json: {} }));
  await page.route("**/api/auth/login", (route) =>
    route.fulfill({
      json: { id: "mother", name: "সাবিনা", role: "mother", patientId: "family1", username: "sample" },
    }),
  );
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "লগইন" })).toBeVisible();
  await page.getByLabel("ব্যবহারকারীর নাম").fill("sample");
  await page.locator('input[name="password"]').fill("sample");
  await page.getByRole("button", { name: "লগইন করুন" }).click();
  await expect(page.getByRole("heading", { name: "আমার প্রোফাইল" })).toBeVisible();
  await expect(page.locator(".switch-patient")).toHaveCount(0);
  await expect(page.locator(".bottom-nav > *")).toHaveCount(4);
  await expect(page.getByRole("link", { name: "রোগী" })).toHaveCount(0);
  await page.getByRole("link", { name: "শুনুন" }).click();
  await expect(page.getByRole("heading", { name: "অডিও গাইড" })).toBeVisible();
});
