import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir: './tests/e2e',
  timeout: 60000,
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 2 : 0,
  use: {
    baseURL: 'http://127.0.0.1:3000',
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: 'npm run backend:dev',
      url: 'http://127.0.0.1:8000/api/v1/health/live',
      reuseExistingServer: !process.env.CI,
      env: {
        LMS_DATABASE_URL: 'postgresql://lms_fastapi:lms_fastapi_password@127.0.0.1:5433/lms_test',
        LMS_PORTAL_DATABASE_URL: 'postgresql://postgres:postgres_test_password@127.0.0.1:5433/lms_test',
        LMS_ENVIRONMENT: 'test',
      },
    },
    {
      command: 'node frontend/.output/server/index.mjs',
      url: 'http://127.0.0.1:3000',
      reuseExistingServer: !process.env.CI,
      timeout: 30000,
    },
  ],
})
