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

export async function login(username: string, password: string): Promise<Account> {
  const response = await request('auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
  return await response.json() as Account
}

export async function logout(): Promise<void> {
  await request('auth/logout', { method: 'POST' })
}

export async function changePassword(current: string, replacement: string): Promise<void> {
  await request('auth/password', { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ current_password: current, new_password: replacement }) })
}
