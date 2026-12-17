import { defineConfig } from "@playwright/test";
if (
  !process.env.DATABASE_URL ||
  !process.env.LOCAL_PASSWORD ||
  !["127.0.0.1", "localhost"].includes(
    new URL(process.env.DATABASE_URL).hostname,
  )
)
  throw Error(
    "Set DATABASE_URL for a separate local browser-test database and LOCAL_PASSWORD.",
  );
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 90000,
  webServer: [
    {
      command: "python -m uvicorn app.main:app --host 127.0.0.1 --port 8100",
      cwd: "../../backend",
      url: "http://127.0.0.1:8100/health",
      env: {
        ALLOWED_ORIGIN: "http://127.0.0.1:5174",
        MEMORY_PROVIDER: "local",
        GITHUB_USE_CLI: "false",
        GITHUB_TOKEN: "",
        LOCAL_GITHUB_ID: "",
        APP_MODE: "local",
      },
    },
    {
      command: "npm run preview -- --port 5174 --host 127.0.0.1 --strictPort",
      url: "http://127.0.0.1:5174",
      env: { LOOP_API_PROXY: "http://127.0.0.1:8100" },
    },
  ],
  use: {
    baseURL: "http://127.0.0.1:5174",
    channel: process.env.LOOP_CHROME || undefined,
    viewport: { width: 1366, height: 900 },
  },
});
