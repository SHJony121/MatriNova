import { defineConfig } from "@playwright/test";
const port = Number(process.env.PLAYWRIGHT_PORT || 4173);
export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,
  timeout: 60000,
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    viewport: { width: 390, height: 844 },
    headless: true,
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
    launchOptions: {
      executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE,
    },
  },
  webServer: [
    {
      command: `node node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port ${port} --strictPort`,
      url: `http://127.0.0.1:${port}`,
      reuseExistingServer: !process.env.PLAYWRIGHT_PORT,
    },
    ...(process.env.MATRINOVA_TEST_EYE
      ? [
          {
            command:
              "python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000",
            url: "http://127.0.0.1:8000/openapi.json",
            reuseExistingServer: false,
          },
        ]
      : []),
  ],
});
