const cacheName = 'securechat-static-__BUILD__'
const staticAssets = new Set(__ASSETS__)
staticAssets.add('/offline-reconnect.js')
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
  if (event.data?.type === 'notification-sound' && typeof event.data.enabled === 'boolean') {
    event.waitUntil(devicePreference('notification-sound', event.data.enabled))
  }
  if (event.data?.type === 'private-previews' && typeof event.data.enabled === 'boolean') {
    event.waitUntil(devicePreference('private-previews', event.data.enabled))
  }
})

function devicePreference(key, enabled) {
  return new Promise(resolve => {
    const unavailable = key === 'private-previews'
    const opening = indexedDB.open('securechat-device-options', 1)
    opening.onupgradeneeded = () => opening.result.createObjectStore('preferences')
    opening.onerror = () => resolve(unavailable)
    opening.onsuccess = () => {
      const db = opening.result
      const tx = db.transaction('preferences', enabled === undefined ? 'readonly' : 'readwrite')
      const store = tx.objectStore('preferences')
      const reading = enabled === undefined ? store.get(key) : store.put(enabled, key)
      tx.oncomplete = () => { const value = reading.result; db.close(); resolve(value === true) }
      tx.onabort = tx.onerror = () => { db.close(); resolve(unavailable) }
    }
  })
}

self.addEventListener('fetch', event => {
  const { request } = event
  const url = new URL(request.url)
  if (request.method !== 'GET' || url.origin !== self.location.origin) return
  if (url.pathname === '/api' || url.pathname.startsWith('/api/') || url.pathname.startsWith('/uploads/')) return
  if (request.mode === 'navigate') {
    event.respondWith(fetch(request, { cache: 'no-store' }).catch(async () => {
      const cache = await caches.open(cacheName)
      return await cache.match(offline) ?? Response.error()
    }))
  } else if (!url.search && staticAssets.has(url.pathname)) {
    event.respondWith(caches.open(cacheName).then(async cache => await cache.match(url.pathname) ?? fetch(request)))
  }
})

const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i
self.addEventListener('push', event => {
  let data
  try { data = event.data?.json() } catch { return }
  const id = data?.conversation_id
  if (typeof id !== 'string' || !uuid.test(id)) return
  const message = data.message_id
  if (typeof message !== 'string' || !uuid.test(message)) return
  const bodies = new Map([['mention', 'Bạn được nhắc đến trong một hội thoại.'], ['invite', 'Bạn được thêm vào một nhóm.'],
    ['pin', 'Có một tin nhắn mới được ghim.']])
  const kind = bodies.has(data.kind) ? data.kind : 'message'
  event.waitUntil((async () => {
    // Recheck visibility, mute and unread state with the current cookie. Provider payloads contain no content.
    const response = await fetch(`/api/push/display/${id}/${message}?kind=${kind}`, {
      cache: 'no-store', credentials: 'same-origin', signal: AbortSignal.timeout(4500),
    })
    if (response.status === 401) await self.navigator.clearAppBadge?.().catch(() => {})
    if (!response.ok) return
    const state = await response.json()
    const [sound, windows, privatePreview] = await Promise.all([
      devicePreference('notification-sound').catch(() => false), self.clients.matchAll({ type: 'window' }),
      devicePreference('private-previews').catch(() => true),
    ])
    const count = state.count
    await Promise.all([
      count > 0 ? self.navigator.setAppBadge?.(count)?.catch(() => {}) : self.navigator.clearAppBadge?.()?.catch(() => {}),
      self.registration.showNotification((!privatePreview && state.sender) || 'SecureChat Lite', {
      body: (!privatePreview && state.content) || bodies.get(kind) || 'Bạn có tin nhắn mới.',
      icon: '/icons/app-v31-192.png',
      tag: kind === 'mention' ? 'securechat-mention' : 'securechat-message',
      silent: !sound || windows.some(client => client.visibilityState === 'visible'),
      data: { id, message },
    })])
  })().catch(() => {}))
})

self.addEventListener('notificationclick', event => {
  event.notification.close()
  const url = new URL('/', self.location.origin)
  const id = event.notification.data?.id
  if (typeof id === 'string' && uuid.test(id)) url.searchParams.set('chat', id)
  const message = event.notification.data?.message
  if (typeof message === 'string' && uuid.test(message)) url.searchParams.set('message', message)
  event.waitUntil((async () => {
    const active = (await self.clients.matchAll({ type: 'window', includeUncontrolled: true }))
      .find(client => new URL(client.url).origin === url.origin && new URL(client.url).pathname === '/')
    if (active && 'navigate' in active) {
      if (url.searchParams.has('chat')) {
        const channel = new MessageChannel()
        const handled = await new Promise(resolve => {
          const timer = setTimeout(() => resolve(false), 650)
          channel.port1.onmessage = event => { clearTimeout(timer); resolve(event.data === true) }
          active.postMessage({ type: 'open-chat', id, message }, [channel.port2])
        })
        channel.port1.close()
        if (handled) { await active.focus(); return }
      }
      const opened = await active.navigate(url.href).catch(() => null)
      if (opened) { await opened.focus(); return }
    }
    await self.clients.openWindow(url.href)
  })())
})
