import { defineConfig } from '@playwright/test'
import { browserOptions } from './tests/support/browserOptions'

const baseURL = process.env.QIAL_PAGES_PREVIEW_URL
if (!baseURL) {
  throw new Error(
    'QIAL_PAGES_PREVIEW_URL must point to the isolated Pages preview.',
  )
}

export default defineConfig({
  testDir: './tests',
  testMatch: 'pagesFrontendOnly.spec.ts',
  workers: 1,
  timeout: 30_000,
  expect: { timeout: 10_000 },
  reporter: 'list',
  outputDir: process.env.QIAL_TEST_OUTPUT_DIR ?? '../artifacts/pages-browser-output',
  use: {
    baseURL,
    launchOptions: browserOptions,
    viewport: { width: 390, height: 844 },
    trace: 'off',
  },
})
