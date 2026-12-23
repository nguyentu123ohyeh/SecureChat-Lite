import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { runInNewContext } from 'node:vm'

const worker = readFileSync(new URL('../src/service-worker.js', import.meta.url), 'utf8')
  .replace('__ASSETS__', '[]')
const conversation = '12345678-1234-1234-1234-123456789abc'
const message = '12345678-1234-1234-1234-123456789abd'

async function deliver(status, state = {}, privatePreviews = false) {
  const handlers = new Map()
  const notifications = []
  const badges = []
  const indexedDB = privatePreviews === null ? undefined : {
    open() {
      const opening = { result: {
        close() {},
        transaction() {
          const transaction = { objectStore: () => ({
            get: key => ({ result: key === 'private-previews' && privatePreviews }),
          }) }
          queueMicrotask(() => transaction.oncomplete())
          return transaction
        },
      } }
      queueMicrotask(() => opening.onsuccess())
      return opening
    },
  }
  runInNewContext(worker, {
    AbortSignal,
    indexedDB,
    fetch: async (path, options) => {
      assert.equal(path, `/api/push/display/${conversation}/${message}?kind=message`)
      assert.equal(options.credentials, 'same-origin')
      assert.equal(options.cache, 'no-store')
      return { status, ok: status === 200, json: async () => state }
    },
    self: {
      addEventListener(type, handler) { handlers.set(type, handler) },
      clients: { matchAll: async () => [] },
      navigator: {
        setAppBadge: async count => { badges.push(count) },
        clearAppBadge: async () => { badges.push(0) },
      },
      registration: { showNotification: async (title, notification) => { notifications.push({ title, notification }) } },
    },
  })
  let work
  handlers.get('push')({
    data: { json: () => ({ conversation_id: conversation, message_id: message, unread_count: 999, sender: 'ignored' }) },
    waitUntil(value) { work = value },
  })
  await work
  return { notifications, badges }
}

const generic = await deliver(200, { count: 2, sender: null, content: null })
assert.equal(generic.notifications[0].title, 'SecureChat Lite')
assert.equal(generic.notifications[0].notification.body, 'Bạn có tin nhắn mới.')
assert.deepEqual(generic.badges, [2])
const read = await deliver(200, { count: 0, sender: 'Fixture sender', content: 'Synthetic detail' })
assert.equal(read.notifications[0].title, 'Fixture sender')
assert.equal(read.notifications[0].notification.body, 'Synthetic detail')
assert.deepEqual(read.badges, [0])
for (const policy of [true, null]) {
  const locked = await deliver(200, { count: 2, sender: 'Fixture sender', content: 'Synthetic detail' }, policy)
  assert.equal(locked.notifications[0].title, 'SecureChat Lite')
  assert.equal(locked.notifications[0].notification.body, 'Bạn có tin nhắn mới.')
  assert.deepEqual(locked.badges, [2])
}
assert.deepEqual(await deliver(404), { notifications: [], badges: [] })
assert.deepEqual(await deliver(401), { notifications: [], badges: [0] })
console.log('PASS Day 18 worker authorization, privacy and authoritative badge')
