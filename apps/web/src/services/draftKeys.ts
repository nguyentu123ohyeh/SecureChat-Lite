import { ApiError, request } from './auth'

const databaseName = 'securechat-device-drafts'
const storeName = 'keys'

function openKeys() {
  return new Promise<IDBDatabase>((resolve, reject) => {
    const opening = indexedDB.open(databaseName, 1)
    opening.onupgradeneeded = () => { opening.result.createObjectStore(storeName) }
    opening.onsuccess = () => {
      const database = opening.result
      database.onversionchange = () => database.close()
      resolve(database)
    }
    opening.onerror = () => reject(opening.error)
  })
}

async function updateKeys<T>(update: (store: IDBObjectStore, finish: (value: T) => void) => void) {
  const database = await openKeys()
  try {
    return await new Promise<T>((resolve, reject) => {
      const transaction = database.transaction(storeName, 'readwrite')
      let result: T
      transaction.oncomplete = () => resolve(result)
      transaction.onabort = () => reject(transaction.error)
      update(transaction.objectStore(storeName), value => { result = value })
    })
  } finally {
    database.close()
  }
}

async function loadScope() {
  const options = () => ({ cache: 'no-store' as const, signal: AbortSignal.timeout(3500) })
  try {
    const response = await request('auth/draft-scope', options())
    const { scope } = await response.json() as { scope: string }
    return scope
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 404) throw error
    // Older backends expose a session-bound value through draft-key. Use a
    // domain-separated fingerprint as the scope, never as the device AES key.
    const legacy = await request('auth/draft-key', options())
    const { key } = await legacy.json() as { key: string }
    if (!/^[0-9a-f]{64}$/.test(key)) throw new Error('Draft scope unavailable')
    const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(`securechat-lite:draft-scope:compat:v2:${key}`))
    return [...new Uint8Array(hash)].map(byte => byte.toString(16).padStart(2, '0')).join('')
  }
}

export async function loadDraftKey(stillActive: () => boolean) {
  const scope = await loadScope()
  if (!/^[0-9a-f]{64}$/.test(scope)) throw new Error('Draft scope unavailable')
  const candidate = await crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt'])
  return updateKeys<{ scope: string; key: CryptoKey }>((store, finish) => {
    if (!stillActive()) { store.transaction.abort(); return }
    // A single read/write transaction makes simultaneous tabs agree on the key.
    const existing = store.get(scope)
    existing.onsuccess = () => {
      if (!stillActive()) { store.transaction.abort(); return }
      const key: CryptoKey = existing.result ?? candidate
      if (!existing.result) store.add(key, scope)
      finish({ scope, key })
    }
  })
}

export function clearDraftKeys() {
  return updateKeys<void>((store, finish) => { store.clear(); finish() })
}
