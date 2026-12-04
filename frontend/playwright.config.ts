import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  workers: 1,
  timeout: 40000,
  expect: { timeout: process.env.PLAYGROUND_URL ? 15000 : 5000 },
  use: {
    baseURL: process.env.PLAYGROUND_URL || "http://127.0.0.1:3100",
    launchOptions: { executablePath: process.env.CHROME_PATH },
    trace: "retain-on-failure",
  },
});
