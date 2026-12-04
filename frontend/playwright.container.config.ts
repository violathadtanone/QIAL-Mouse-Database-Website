import { defineConfig } from '@playwright/test'
import { browserOptions } from './tests/support/browserOptions'

const baseURL = process.env.QIAL_PREVIEW_URL
if (!baseURL) {
  throw new Error(
    'QIAL_PREVIEW_URL must point to the running synthetic Docker app.',
  )
}

export default defineConfig({
  testDir: './tests',
  testMatch: 'containerResearch.spec.ts',
  workers: 1,
  timeout: 30_000,
  expect: { timeout: 10_000 },
  reporter: 'list',
  outputDir:
    process.env.QIAL_TEST_OUTPUT_DIR ??
    '../artifacts/phase11/container-browser-output',
  use: {
    baseURL,
    launchOptions: browserOptions,
    viewport: { width: 1280, height: 900 },
    trace: 'off',
  },
})
