import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  timeout: 45000,
  workers: 1,
  use: { baseURL: process.env.FLIGHT_URL || 'http://127.0.0.1:18427', browserName: 'chromium',
    trace: 'retain-on-failure' },
  outputDir: process.env.FLIGHT_PLAYWRIGHT_OUTPUT || '../data/playwright',
  reporter: [['list'], ['json', { outputFile: process.env.FLIGHT_PLAYWRIGHT_REPORT || '../data/playwright-results.json' }]],
});
