import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

const envDir = fileURLToPath(new URL('../..', import.meta.url))

const previewSecurity = {
  name: 'securechat-preview-security',
  configurePreviewServer(server: import('vite').PreviewServer) {
    const sockets = `ws://127.0.0.1:${server.config.preview.port ?? 4173}`
    server.middlewares.use((request, response, next) => {
      if (!request.url?.startsWith('/api/')) {
        response.setHeader('Content-Security-Policy', [
          "default-src 'none'", "script-src 'self'", "style-src 'self'", "img-src 'self'",
          `connect-src 'self' ${sockets}`, "object-src 'none'", "frame-ancestors 'none'",
          "base-uri 'none'", "form-action 'self'",
        ].join('; '))
        response.setHeader('Referrer-Policy', 'no-referrer')
      }
      next()
    })
  },
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, envDir, 'SECURECHAT_DEV_')
  const proxy = {
    '/api': {
      target: env.SECURECHAT_DEV_API_TARGET || 'http://127.0.0.1:8000',
      ws: true,
    },
  }

  return {
    plugins: [react(), previewSecurity],
    envDir,
    server: { host: '127.0.0.1', strictPort: true, proxy },
    preview: { host: '127.0.0.1', strictPort: true, proxy },
  }
})
