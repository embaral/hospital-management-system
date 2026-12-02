import { defineConfig, devices } from '@playwright/test';

// Runs against the app started with `docker compose up` (see README).
export default defineConfig({
  testDir: './e2e',
  // the tests share one database, so run them one at a time
  workers: 1,
  use: {
    baseURL: 'http://localhost:4200',
    ...devices['Desktop Chrome'],
  },
});
