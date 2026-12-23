import type { Account } from '../types/chat'

export const apiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(readonly status: number, readonly detail?: string) {
    super(`HTTP ${status}`)
  }
}

export async function request(path: string, options?: RequestInit): Promise<Response> {
  const response = await fetch(`${apiBase}/api/${path}`, {
    credentials: 'include',
    ...options,
  })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new ApiError(response.status, typeof body?.detail === 'string' ? body.detail : undefined)
  }
  return response
}

export async function getAccount(): Promise<Account | null> {
  try {
    return await (await request('auth/me')).json() as Account
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null
    throw error
  }
}

export interface DeviceChallenge { challenge: true; expires_in: number }

export async function login(username: string, password: string, rememberSession = false): Promise<Account | DeviceChallenge> {
  const response = await request('auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password, remember_session: rememberSession,
      device_mode: matchMedia('(display-mode: standalone)').matches ? 'pwa' : 'web' }),
  })
  return await response.json() as Account | DeviceChallenge
}

export async function completeDeviceChallenge(code: string) {
  return (await request('auth/challenge', { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ code }) })).json() as Promise<Account>
}

export async function logout(): Promise<void> {
  await request('auth/logout', { method: 'POST' })
}

export async function changePassword(current: string, replacement: string): Promise<void> {
  await request('auth/password', { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ current_password: current, new_password: replacement }) })
}
