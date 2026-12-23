import { request } from './auth'

export type EncryptionDevice = { id: string; signing_key: string; created_at: string; revoked_at: string | null }
type DeviceIdentity = { id: string; signingKey: CryptoKeyPair }
const storeName = 'identities'
const encoder = new TextEncoder()

async function localDevices<T>(mode: IDBTransactionMode,
  run: (store: IDBObjectStore, finish: (result: T) => void) => void): Promise<T> {
  const database = await new Promise<IDBDatabase>((resolve, reject) => {
    const query = indexedDB.open('securechat-encryption-devices', 1)
    query.onupgradeneeded = () => { query.result.createObjectStore(storeName) }
    query.onsuccess = () => resolve(query.result)
    query.onerror = () => reject(query.error)
    query.onblocked = () => {
      query.onsuccess = () => query.result.close()
      reject(new Error('Encryption device storage is blocked'))
    }
  })
  database.onversionchange = () => database.close()
  try {
    return await new Promise<T>((resolve, reject) => {
      const transaction = database.transaction(storeName, mode)
      let result: T
      transaction.onabort = () => reject(transaction.error)
      transaction.oncomplete = () => resolve(result)
      run(transaction.objectStore(storeName), value => { result = value })
    })
  } finally { database.close() }
}

function hexadecimal(buffer: ArrayBuffer) {
  return Array.from(new Uint8Array(buffer), value => value.toString(16).padStart(2, '0')).join('')
}

export function localEncryptionDevice(account: string) {
  return localDevices<DeviceIdentity | undefined>('readonly', (store, finish) => {
    const existing = store.get(account)
    existing.onsuccess = () => finish(existing.result)
  })
}

export async function listEncryptionDevices(signal?: AbortSignal) {
  const response = await request('auth/encryption-devices', { cache: 'no-store', signal })
  return await response.json() as EncryptionDevice[]
}

export async function enrollEncryptionDevice(account: string) {
  const existing = await localEncryptionDevice(account)
  const candidate: DeviceIdentity = existing ?? {
    id: crypto.randomUUID(),
    signingKey: await crypto.subtle.generateKey('Ed25519', false, ['sign', 'verify']) as CryptoKeyPair,
  }
  // Concurrent tabs must use the same identity. Save it before attempting network I/O.
  const local = await localDevices<DeviceIdentity>('readwrite', (store, finish) => {
    const existing = store.get(account)
    existing.onsuccess = () => {
      if (!existing.result) store.add(candidate, account)
      finish(existing.result ?? candidate)
    }
  })
  if (local.signingKey.privateKey.extractable || local.signingKey.privateKey.algorithm.name !== 'Ed25519') {
    throw new Error('Stored encryption device key is invalid')
  }
  const scopeResponse = await request('auth/encryption-devices/scope', { cache: 'no-store' })
  const { scope } = await scopeResponse.json() as { scope: string }
  if (!/^[0-9a-f]{64}$/.test(scope)) throw new Error('Invalid device enrollment scope')
  const signing_key = hexadecimal(await crypto.subtle.exportKey('raw', local.signingKey.publicKey))
  const payload = encoder.encode(`securechat:device-enrollment:v1\n${account}\n${local.id}\n${signing_key}\n${scope}`)
  const proof = hexadecimal(await crypto.subtle.sign('Ed25519', local.signingKey.privateKey, payload))
  const result = await request('auth/encryption-devices', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id: local.id, signing_key, proof }),
  })
  return await result.json() as EncryptionDevice
}

export async function removeRevokedLocalDevice(account: string, id: string) {
  return localDevices<void>('readwrite', (store, finish) => {
    const existing = store.get(account)
    existing.onsuccess = () => {
      if (existing.result?.id === id) store.delete(account)
      finish()
    }
  })
}

export function revokeEncryptionDevice(id: string) {
  return request(`auth/encryption-devices/${id}/revoke`, { method: 'POST' })
}
