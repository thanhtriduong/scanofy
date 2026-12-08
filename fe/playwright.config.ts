import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,
  timeout: 60_000,
  use: { baseURL: "http://127.0.0.1:3104", browserName: "chromium", trace: "retain-on-failure" },
  webServer: [{
    command: "npm run dev -- --hostname 127.0.0.1 --port 3104",
    env: { SCANOFY_VIEWER_TEST: "1", SCANOFY_API_BASE_URL: "http://127.0.0.1:8314" },
    url: "http://127.0.0.1:3104", reuseExistingServer: false, timeout: 120_000,
  }, {
    command: "..\\be\\.venv\\Scripts\\python.exe ..\\be\\tests\\serve_viewer_backend.py",
    url: "http://127.0.0.1:8314/health", reuseExistingServer: false, timeout: 60_000,
  }],
});
