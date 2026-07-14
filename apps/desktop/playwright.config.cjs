const path = require("node:path");
const { defineConfig } = require("@playwright/test");

const projectRoot = path.resolve(__dirname, "..", "..");

module.exports = defineConfig({
  testDir: path.join(__dirname, "e2e"),
  fullyParallel: false,
  workers: 1,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: "line",
  outputDir: path.join(projectRoot, "test-results", "desktop-e2e"),
  use: {
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
  webServer: {
    command: "npm --workspace apps/web run dev -- --host 127.0.0.1 --port 5173 --strictPort",
    cwd: projectRoot,
    url: "http://127.0.0.1:5173",
    reuseExistingServer: true,
    timeout: 30_000,
  },
});
