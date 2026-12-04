import { fileURLToPath, URL } from 'node:url'
import { loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig(({ mode }) => {
  const projectRoot = fileURLToPath(new URL('..', import.meta.url))
  const env = loadEnv(mode, projectRoot, '')
  const backendPort = Number(env.QIAL_BACKEND_PORT || 8000)
  const hostedApiBase = env.VITE_API_BASE_URL?.trim()
  const isDockerBuild = env.QIAL_DOCKER_BUILD === 'true'
  const isGitHubPagesBuild = env.QIAL_GITHUB_PAGES === 'true'
  if (isDockerBuild && isGitHubPagesBuild) {
    throw new Error(
      'Choose either Docker or GitHub Pages as the production target.',
    )
  }
  if (
    !Number.isInteger(backendPort) ||
    backendPort < 1 ||
    backendPort > 65535
  ) {
    throw new Error('QIAL_BACKEND_PORT must be a valid TCP port.')
  }
  if (mode === 'production' && isDockerBuild && hostedApiBase !== '/api') {
    throw new Error(
      'Docker builds must use the same-origin VITE_API_BASE_URL=/api.',
    )
  }
  if (
    mode === 'production' &&
    hostedApiBase &&
    !(isDockerBuild && hostedApiBase === '/api')
  ) {
    let hostedApiUrl: URL
    try {
      hostedApiUrl = new URL(hostedApiBase)
    } catch {
      throw new Error(
        'Production VITE_API_BASE_URL must be an absolute HTTPS URL.',
      )
    }
    if (
      hostedApiUrl.protocol !== 'https:' ||
      ['localhost', '127.0.0.1', '0.0.0.0', '::1'].includes(
        hostedApiUrl.hostname,
      ) ||
      hostedApiUrl.username ||
      hostedApiUrl.password ||
      hostedApiUrl.search ||
      hostedApiUrl.hash
    ) {
      throw new Error(
        'Production VITE_API_BASE_URL must be a public HTTPS endpoint.',
      )
    }
    if (hostedApiUrl.pathname.replace(/\/+$/, '') !== '/api') {
      throw new Error(
        'Production VITE_API_BASE_URL must end in /api to match the FastAPI routes.',
      )
    }
  }
  const githubPagesBase = '/QIAL-Mouse-Database-Website/'

  return {
    plugins: [react()],
    // Read the approved root .env.local; never copy credentials into frontend/.
    envDir: projectRoot,
    base:
      mode === 'production' && isGitHubPagesBuild
        ? githubPagesBase
        : mode === 'production' && isDockerBuild
          ? '/'
          : './',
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
