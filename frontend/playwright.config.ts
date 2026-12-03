import { defineConfig } from '@playwright/test'
import { browserOptions } from './tests/support/browserOptions'

export default defineConfig({
  testDir: './tests',
  testMatch: 'researchWebsite.spec.ts',
  workers: 1,
  timeout: 90_000,
  expect: { timeout: 20_000 },
  forbidOnly: !!process.env.CI,
  outputDir: '../artifacts/phase3/browser-output',
  reporter: [
    ['list'],
    [
      'json',
      {
        outputFile:
          process.env.QIAL_BROWSER_REPORT ||
          '../artifacts/phase3/browser-results.json',
      },
    ],
  ],
  use: {
    baseURL: process.env.QIAL_PREVIEW_URL || 'http://127.0.0.1:5173/',
    launchOptions: browserOptions,
    viewport: { width: 1440, height: 1050 },
    reducedMotion: 'reduce',
    trace: 'off',
  },
  webServer: process.env.QIAL_PREVIEW_URL
    ? undefined
    : {
        command: 'npm run dev',
        url: 'http://127.0.0.1:5173/',
        reuseExistingServer: !process.env.CI,
      },
})
