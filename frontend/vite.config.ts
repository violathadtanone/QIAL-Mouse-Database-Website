import { fileURLToPath, URL } from 'node:url'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  // Read the approved root .env.local; never copy credentials into frontend/.
  envDir: fileURLToPath(new URL('..', import.meta.url)),
  // Relative assets plus hash routes support a GitHub Pages repository path.
  base: './',
  server: { host: '127.0.0.1', port: 5173, strictPort: true },
  test: {
    include: ['src/**/*.test.{ts,tsx}'],
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    clearMocks: true,
  },
})
