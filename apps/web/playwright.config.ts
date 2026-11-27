/**
 * End-to-end tests: start the real FastAPI backend and the Next.js dev server on
 * separate ports (8100 / 3100) with an isolated database, then drive Chromium.
 *
 * Run from apps/web:  npx playwright test
 * Requires the API virtualenv at apps/api/.venv (see README).
 */
import { defineConfig, devices } from "@playwright/test";
import os from "node:os";
import path from "node:path";

const API_PORT = 8100;
const WEB_PORT = 3100;
const apiDir = path.resolve(__dirname, "../api");
const python =
  process.env.PYTHON ??
  path.join(
    apiDir,
    ".venv",
    process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
  );
const dbFile = path.join(os.tmpdir(), `tokenwise-e2e-${Date.now()}.db`);
const sharedSecret = "e2e-api-token-secret-0123456789-abcdefghijklmnop";
const production = Boolean(process.env.E2E_PRODUCTION);

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL: `http://localhost:${WEB_PORT}`,
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: `"${python}" -m uvicorn app.main:app --port ${API_PORT}`,
      cwd: apiDir,
      url: `http://127.0.0.1:${API_PORT}/api/v1/health`,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        DATABASE_URL: `sqlite:///${dbFile.replace(/\\/g, "/")}`,
        API_TOKEN_SECRET: sharedSecret,
        CORS_ORIGINS: `http://localhost:${WEB_PORT},http://127.0.0.1:${WEB_PORT}`,
        SEMANTIC_RANKING: "false",
        ANTHROPIC_API_KEY: "",
        RATE_LIMIT_REQUESTS: "1000",
        RATE_LIMIT_USER_REQUESTS: "1000",
        ADMIN_EMAILS: "admin@dev.local",
      },
    },
    {
      // E2E_PRODUCTION=1 tests the optimized production build (what goes online):
      // security headers/CSP active, no developer login.
      command: production
        ? `npx next build && npx next start --port ${WEB_PORT}`
        : `npx next dev --port ${WEB_PORT}`,
      url: `http://localhost:${WEB_PORT}/`,
      reuseExistingServer: false,
      timeout: production ? 420_000 : 180_000,
      env: {
        NEXT_DIST_DIR: production ? ".next-e2e-prod" : ".next-e2e",
        NEXT_PUBLIC_API_URL: `http://127.0.0.1:${API_PORT}`,
        AUTH_SECRET: "e2e-auth-secret-0123456789-abcdefghijklmnopqrstu",
        API_TOKEN_SECRET: sharedSecret,
        AUTH_DEV_LOGIN: "true",
        ADMIN_EMAILS: "admin@dev.local",
        AUTH_URL: `http://localhost:${WEB_PORT}`,
        AUTH_GITHUB_ID: "",
        AUTH_GOOGLE_ID: "",
      },
    },
  ],
});
