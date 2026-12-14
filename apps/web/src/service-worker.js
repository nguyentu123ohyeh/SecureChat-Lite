const cacheName = 'securechat-static-__BUILD__'
const staticAssets = new Set(__ASSETS__)
const offline = '/offline.html'

self.addEventListener('install', event => {
  event.waitUntil(caches.open(cacheName).then(cache => cache.addAll([offline, ...staticAssets])))
})

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key.startsWith('securechat-static-') && key !== cacheName) await caches.delete(key)
    }
    await self.clients.claim()
  })())
})

self.addEventListener('message', event => {
  if (event.data === 'UPDATE') event.waitUntil(self.skipWaiting())
})

self.addEventListener('fetch', event => {
  const { request } = event
  const url = new URL(request.url)
  if (request.method !== 'GET' || url.origin !== self.location.origin) return
  if (url.pathname === '/api' || url.pathname.startsWith('/api/') || url.pathname.startsWith('/uploads/')) return
  if (request.mode === 'navigate') {
    event.respondWith(fetch(request).catch(async () => {
      const cache = await caches.open(cacheName)
      return await cache.match(offline) ?? Response.error()
    }))
  } else if (!url.search && staticAssets.has(url.pathname)) {
    event.respondWith(caches.open(cacheName).then(async cache => await cache.match(url.pathname) ?? fetch(request)))
  }
})

const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i
self.addEventListener('push', event => {
  let id
  try { id = event.data?.json()?.conversation_id } catch { return }
  if (typeof id !== 'string' || !uuid.test(id)) return
  event.waitUntil(Promise.all([
    self.registration.showNotification('SecureChat Lite', {
      body: 'Bạn có tin nhắn mới.',
      icon: '/icons/icon-192.png',
      tag: 'securechat-message',
      data: { id },
    }),
    self.navigator.setAppBadge?.(1)?.catch(() => {}),
  ]))
})

self.addEventListener('notificationclick', event => {
  event.notification.close()
  const url = new URL('/', self.location.origin)
  const id = event.notification.data?.id
  if (typeof id === 'string' && uuid.test(id)) url.searchParams.set('chat', id)
  event.waitUntil(self.clients.openWindow(url.href))
})
