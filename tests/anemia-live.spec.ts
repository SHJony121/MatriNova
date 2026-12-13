import { test, expect } from "@playwright/test";

// Opt-in against a local FastAPI process with a consented research fixture.
// Never retain an image in trace files or screenshots.
test.use({ trace: "off", screenshot: "off", video: "off" });
test("FastAPI accepts an actual eye, displays an overlay, and saves metrics only", async ({
  page,
}) => {
  const image = process.env.MATRINOVA_TEST_EYE;
  test.skip(
    !image,
    "Set MATRINOVA_TEST_EYE and start the local anemia backend",
  );
  await page.addInitScript(() =>
    localStorage.setItem("matrinova-demo", "false"),
  );
  await page.goto("/screen/anemia");
  const upload = page.getByLabel("ছবি আপলোড", { exact: true });
  const submit = page.getByRole("button", { name: "স্ক্রিনিং ফল দেখুন" });
  await upload.setInputFiles("public/icon-192.png");
  for (const button of await page
    .getByRole("button", { name: "না", exact: true })
    .all())
    await button.click();
  await submit.click();
  await expect(page.getByRole("alert")).toContainText("রেজোলিউশনে");
  await page.getByRole("button", { name: "আবার ছবি তুলুন" }).click();
  await upload.setInputFiles(image!);
  await page.getByRole("checkbox").check();
  const reply = page.waitForResponse("**/api/anemia/analyze");
  await submit.click();
  const response = await reply;
  expect(response.status()).toBe(200);
  const result = await response.json();
  expect(result.metrics.research_only).toBe(true);
  await expect(page.getByText(result.value, { exact: true })).toBeVisible();
  await expect(page.getByText(/Hb ± MAE/)).toBeVisible();
  await page.getByText("ছবির বিশ্লেষণ দেখুন").click();
  const overlay = page.getByAltText("চোখের চিহ্নিত অংশ ও রঙের তুলনা");
  await expect(overlay).toBeVisible();
  await expect
    .poll(() => overlay.evaluate((node: HTMLImageElement) => node.naturalWidth))
    .toBeGreaterThan(0);
  await page.getByRole("button", { name: "রিপোর্ট ফোনে সংরক্ষণ করুন" }).click();
  await expect(
    page.getByRole("link", { name: "পাসপোর্টে রিপোর্ট দেখুন" }),
  ).toBeVisible();
  const saved = await page.evaluate(
    () =>
      new Promise<boolean>((resolve) => {
        const request = indexedDB.open("matrinova");
        request.onsuccess = () => {
          const records = request.result
            .transaction("screenings")
            .objectStore("screenings")
            .getAll();
          records.onsuccess = () =>
            resolve(
              records.result.some(
                (r) =>
                  !r.demo &&
                  r.metrics.model_version &&
                  !("debug_overlay" in r) &&
                  !JSON.stringify(r).includes("data:image"),
              ),
            );
        };
      }),
  );
  expect(saved).toBe(true);
});
