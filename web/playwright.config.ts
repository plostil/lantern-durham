import { defineConfig } from "@playwright/test";

// The same site and tests run twice: from the saved file, and from the server when DATABASE_URL is set.
const live = !!process.env.DATABASE_URL;
const python = process.env.LANTERN_PYTHON ?? (process.platform === "win32" ? "..\\.venv\\Scripts\\python.exe" : "../.venv/bin/python");
if (process.env.CI && !live) throw new Error("DATABASE_URL must be set, or half the tests would be skipped.");

export default defineConfig({
  testDir: "tests",
  fullyParallel: true,
  workers: 2,
  timeout: 40_000,
  expect: { timeout: 15_000 },
  forbidOnly: !!process.env.CI,
  projects: [
    { name: "saved", testIgnore: "members.spec.ts", use: { baseURL: "http://localhost:4173" } },
    ...(live ? [{ name: "live", use: { baseURL: "http://localhost:8000" } }] : []),
  ],
  use: { launchOptions: { executablePath: process.env.CHROMIUM, args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] } },
  webServer: [
    { command: "npm run preview", url: "http://localhost:4173", reuseExistingServer: !process.env.CI },
    ...(live ? [{ command: `${python} -m lantern load && ${python} -m lantern serve`, url: "http://localhost:8000/api/health", reuseExistingServer: false }] : []),
  ],
});
