import { fileURLToPath } from 'node:url'
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'
import type { Plugin } from 'vite'

const envDir = fileURLToPath(new URL('../..', import.meta.url))

const previewSecurity = {
  name: 'securechat-preview-security',
  configurePreviewServer(server: import('vite').PreviewServer) {
    const sockets = `ws://127.0.0.1:${server.config.preview.port ?? 4173}`
    server.middlewares.use((request, response, next) => {
      if (!request.url?.startsWith('/api/')) {
        const mlsWorker = process.env.SECURECHAT_E2EE_CIPHERTEXT_RELAY === 'true'
          && request.url === '/securechat-test-mls/openMlsWorker.mjs'
        response.setHeader('Content-Security-Policy', [
          "default-src 'none'", mlsWorker ? "script-src 'self' 'wasm-unsafe-eval'" : "script-src 'self'",
          "style-src 'self'", "img-src 'self'",
          `connect-src 'self' ${sockets}`, "object-src 'none'", "frame-ancestors 'none'",
          "base-uri 'none'", "form-action 'self'", "media-src 'self'",
          "worker-src 'self'", "manifest-src 'self'",
        ].join('; '))
        response.setHeader('Referrer-Policy', 'no-referrer')
      }
      next()
    })
  },
}

const pwa: Plugin = {
  name: 'securechat-pwa',
  apply: 'build',
  generateBundle(_options, bundle) {
    const urls = Object.keys(bundle).filter(path => /^assets\/[^/]+\.(?:js|css)$/.test(path) && !/pdf/i.test(path)).sort()
      .map(path => `/${path}`)
    const worker = readFileSync(new URL('./src/service-worker.js', import.meta.url), 'utf8')
    const offline = readFileSync(new URL('./public/offline.html', import.meta.url))
    const reconnect = readFileSync(new URL('./public/offline-reconnect.js', import.meta.url))
    const manifest = readFileSync(new URL('./public/manifest.webmanifest', import.meta.url), 'utf8')
    const html = readFileSync(new URL('./index.html', import.meta.url), 'utf8')
    const icons = [...new Set(`${manifest}\n${html}`.match(/\/icons\/app-v\d+-[a-z0-9-]+\.png/g))].sort()
    const hash = createHash('sha256').update(worker).update(offline).update(reconnect).update(manifest)
    for (const icon of icons) hash.update(readFileSync(new URL(`./public${icon}`, import.meta.url)))
    urls.push(...icons)
    const version = hash.update(JSON.stringify(urls)).digest('hex').slice(0, 16)
    this.emitFile({ type: 'asset', fileName: 'sw.js', source: worker.replace('__BUILD__', version)
      .replace('__ASSETS__', JSON.stringify(urls)) })
    this.emitFile({ type: 'asset', fileName: 'release.json',
      source: JSON.stringify({ revision: process.env.VITE_RELEASE_ID || 'development' }) })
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
    plugins: [react(), previewSecurity, pwa],
    worker: { format: 'es' },
    envDir,
    server: { host: '127.0.0.1', strictPort: true, proxy },
    preview: { host: '127.0.0.1', strictPort: true, proxy },
  }
})
