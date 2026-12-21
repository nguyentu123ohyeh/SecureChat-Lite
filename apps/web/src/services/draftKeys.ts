import { request } from './auth'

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

export async function loadDraftKey(stillActive: () => boolean) {
  const response = await request('auth/draft-scope', { cache: 'no-store', signal: AbortSignal.timeout(3500) })
  const { scope } = await response.json() as { scope: string }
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
