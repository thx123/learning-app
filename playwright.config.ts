import { defineConfig, devices } from "@playwright/test";

// Set APP_URL to test a deployed copy instead of a local build.
const deployed = process.env.APP_URL;
const port = process.env.PORT ?? "3210";
const local = `http://127.0.0.1:${port}`;
const apiPort = process.env.API_PORT ?? "3211";
const api = `http://127.0.0.1:${apiPort}`;
// The tests read this too, to move answers into the past.
process.env.BROWSER_DATABASE_URL ??= "postgresql+psycopg://learning:learning@127.0.0.1:5433/learning_app_browser";

export default defineConfig({
  testDir: "tests",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0, // Python comes over the network.
  reporter: "list",
  use: { baseURL: deployed ?? local, trace: "retain-on-failure" },
  webServer: deployed
    ? undefined
    : [
        {
          command: `uv run --directory api --locked ./start.sh --port ${apiPort}`,
          url: `${api}/health`,
          env: { DATABASE_URL: process.env.BROWSER_DATABASE_URL },
        },
        {
          command: `npm run build && npx next start -H 127.0.0.1 -p ${port}`,
          url: local,
          env: {
            API_URL: api,
            DEMO_LINK: "http://localhost:3000/try/example/",
            TEMPORAL_UI: "http://temporal.example.com",
          },
          timeout: 180_000,
        },
      ],
  projects: [
    { name: "chrome", use: devices["Desktop Chrome"] },
    { name: "firefox", use: devices["Desktop Firefox"] },
    { name: "safari", use: devices["Desktop Safari"] },
    { name: "phone", use: devices["iPhone 15"] },
  ],
});
