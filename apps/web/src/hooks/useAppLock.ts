import { useEffect, useState } from 'react'
import { request } from '../services/auth'

export const lockMinutes = [1, 5, 15, 60] as const
type Minutes = (typeof lockMinutes)[number]
interface LockPolicy {
  salt: number[]
  verifier: number[]
  minutes: Minutes
  background: boolean
}

function savedPolicy(key: string): LockPolicy | null {
  try {
    const value = JSON.parse(localStorage.getItem(key) ?? 'null') as LockPolicy | null
    if (!value || value.salt?.length !== 16 || value.verifier?.length !== 32 || !lockMinutes.includes(value.minutes)) return null
    return value
  } catch { return null }
}

async function verifyPin(pin: string, salt: Uint8Array<ArrayBuffer>) {
  const material = await crypto.subtle.importKey('raw', new TextEncoder().encode(pin), 'PBKDF2', false, ['deriveBits'])
  const output = await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt, iterations: 600000 }, material, 256)
  return new Uint8Array(output)
}

async function protectPreviews(enabled: boolean) {
  if (!('serviceWorker' in navigator)) return
  const worker = await navigator.serviceWorker.getRegistration()
  worker?.active?.postMessage({ type: 'private-previews', enabled })
  if (enabled) for (const notice of await worker?.getNotifications() ?? []) notice.close()
}

export function useAppLock(accountId: string) {
  const key = `securechat-app-lock:${accountId}`
  const attemptKey = `${key}:attempts`
  const [policy, setPolicy] = useState(() => savedPolicy(key))
  const [locked, setLocked] = useState(() => Boolean(savedPolicy(key)))

  function lock() {
    if (!policy) return
    setLocked(true)
    localStorage.setItem(`${key}:locked`, String(Date.now()))
    void protectPreviews(true).catch(() => {})
  }

  useEffect(() => {
    const synchronize = (event: StorageEvent) => {
      if (event.key === `${key}:locked` && savedPolicy(key)) setLocked(true)
      if (event.key === key) {
        const current = savedPolicy(key)
        setPolicy(current)
        setLocked(Boolean(current))
      }
    }
    addEventListener('storage', synchronize)
    return () => removeEventListener('storage', synchronize)
  }, [key])

  useEffect(() => {
    void protectPreviews(Boolean(policy)).catch(() => {})
    if (!policy || locked) return
    const timer = { id: 0 }
    let last = Date.now()
    const expire = () => {
      setLocked(true)
      localStorage.setItem(`${key}:locked`, String(Date.now()))
    }
    const schedule = () => {
      window.clearTimeout(timer.id)
      timer.id = window.setTimeout(expire, policy.minutes * 60_000)
    }
    const activity = () => { last = Date.now(); schedule() }
    const visibility = () => {
      if ((policy.background && document.hidden) || Date.now() - last >= policy.minutes * 60_000) expire()
    }
    schedule()
    document.addEventListener('pointerdown', activity, true)
    document.addEventListener('keydown', activity, true)
    document.addEventListener('visibilitychange', visibility)
    return () => {
      window.clearTimeout(timer.id)
      document.removeEventListener('pointerdown', activity, true)
      document.removeEventListener('keydown', activity, true)
      document.removeEventListener('visibilitychange', visibility)
    }
  }, [policy, locked, key])

  async function configure(password: string, next?: { pin: string; minutes: Minutes; background: boolean }) {
    if (next && !/^\d{6}$/.test(next.pin)) throw new Error('Mã khóa phải có 6 chữ số.')
    await request('auth/confirm-password', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ password }) })
    if (next) {
      const salt = crypto.getRandomValues(new Uint8Array(16))
      const verifier = await verifyPin(next.pin, salt)
      const current = { salt: [...salt], verifier: [...verifier], minutes: next.minutes, background: next.background }
      localStorage.setItem(key, JSON.stringify(current))
      setPolicy(current)
    } else {
      localStorage.removeItem(key)
      setPolicy(null)
    }
    localStorage.removeItem(attemptKey)
    setLocked(false)
  }

  async function unlock(pin: string) {
    if (!policy) return
    const now = Date.now()
    const previous = JSON.parse(localStorage.getItem(attemptKey) ?? '{"attempts":0,"until":0}') as { attempts: number; until: number }
    if (now < previous.until) throw new Error('Đã thử quá nhiều lần. Vui lòng chờ hoặc dùng mật khẩu tài khoản.')
    const value = await verifyPin(pin, Uint8Array.from(policy.salt))
    if (value.reduce((difference, byte, index) => difference | (byte ^ policy.verifier[index]), 0)) {
      const attempts = previous.attempts + 1
      localStorage.setItem(attemptKey, JSON.stringify(attempts >= 5 ? { attempts: 0, until: now + 60_000 }
        : { attempts, until: 0 }))
      throw new Error('Mã khóa không đúng.')
    }
    localStorage.removeItem(attemptKey)
    setLocked(false)
  }
  return { policy, locked, lock, configure, unlock }
}

export type AppLock = ReturnType<typeof useAppLock>
