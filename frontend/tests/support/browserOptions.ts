import { existsSync } from 'node:fs'
import type { LaunchOptions } from '@playwright/test'

// Reuse installed Chrome when available. Otherwise run `npx playwright install chromium`.
const installedChrome =
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
export const browserOptions: LaunchOptions = {
  executablePath:
    process.env.QIAL_CHROME_EXECUTABLE ||
    (existsSync(installedChrome) ? installedChrome : undefined),
  args: [
    '--disable-gpu',
    '--use-angle=swiftshader',
    '--enable-unsafe-swiftshader',
  ],
}
