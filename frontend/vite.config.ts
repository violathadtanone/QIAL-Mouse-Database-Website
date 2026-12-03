import { fileURLToPath, URL } from 'node:url'
import { loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig(({ mode }) => {
  const projectRoot = fileURLToPath(new URL('..', import.meta.url))
  const env = loadEnv(mode, projectRoot, '')
  const backendPort = Number(env.QIAL_BACKEND_PORT || 8000)
  if (
    !Number.isInteger(backendPort) ||
    backendPort < 1 ||
    backendPort > 65535
  ) {
    throw new Error('QIAL_BACKEND_PORT must be a valid TCP port.')
  }

  return {
    plugins: [react()],
    // Read the approved root .env.local; never copy credentials into frontend/.
    envDir: projectRoot,
    // Relative assets plus hash routes support a GitHub Pages repository path.
    base: './',
    server: {
      host: '127.0.0.1',
      port: 5173,
      strictPort: true,
      proxy: {
        '/api': {
          target: `http://127.0.0.1:${backendPort}`,
          changeOrigin: true,
        },
      },
    },
    test: {
      include: ['src/**/*.test.{ts,tsx}'],
      environment: 'jsdom',
      setupFiles: ['./src/test/setup.ts'],
      clearMocks: true,
    },
  }
})
