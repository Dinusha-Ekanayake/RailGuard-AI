import { defineConfig, devices } from "@playwright/test";

// End-to-end click-through of the dashboard against the real API on synthetic demo data.
// `npm run e2e` seeds a throwaway SQLite database, starts the API on port 8100 and the
// production dashboard on port 3100, then runs every test in e2e/ in Chromium.
// PYTHON is the project interpreter, as a path from the repository root or an absolute path
// (default .venv/bin/python; on Windows set PYTHON=.venv\\Scripts\\python.exe).

const python = process.env.PYTHON ?? ".venv/bin/python";
const apiPort = 8100;
const webPort = 3100;
const apiUrl = `http://127.0.0.1:${apiPort}`;
const apiEnv = {
  RAILGUARD_DATABASE_URL: "sqlite:///./e2e.db",
  RAILGUARD_CORS_ORIGINS: `http://127.0.0.1:${webPort},http://localhost:${webPort}`,
  MLFLOW_DISABLE_TELEMETRY: "true",
};

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  timeout: 60_000,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: `http://127.0.0.1:${webPort}`,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: `cd .. && ${python} -m scripts.seed_db --reset --demo && ${python} -m uvicorn railguard.api.main:app --port ${apiPort}`,
      url: `${apiUrl}/api/health`,
      env: apiEnv,
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      // Same standalone server as the Docker image (next.config.ts sets output: "standalone").
      command: "npm run build && cp -r .next/static .next/standalone/.next/ && node .next/standalone/server.js",
      url: `http://127.0.0.1:${webPort}`,
      env: {
        NEXT_PUBLIC_API_URL: apiUrl,
        NEXT_TELEMETRY_DISABLED: "1",
        PORT: String(webPort),
        HOSTNAME: "127.0.0.1",
      },
      reuseExistingServer: false,
      timeout: 300_000,
    },
  ],
});
