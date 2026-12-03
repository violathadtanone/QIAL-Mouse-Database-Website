import { defineConfig } from '@playwright/test'
import { browserOptions } from './tests/support/browserOptions'

export default defineConfig({
  testDir: './tests',
  testMatch: 'neuroglancerValidation.spec.ts',
  workers: 1,
  timeout: 120_000,
  expect: { timeout: 45_000 },
  outputDir: '../artifacts/phase3/neuroglancer-output',
  reporter: [
    ['list'],
    [
      'json',
      { outputFile: '../artifacts/phase3/neuroglancer-results.json' },
    ],
  ],
  use: {
    baseURL: process.env.QIAL_PREVIEW_URL || 'http://127.0.0.1:5173/',
    launchOptions: browserOptions,
    viewport: { width: 1400, height: 950 },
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
