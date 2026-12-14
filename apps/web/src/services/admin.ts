import type { Account } from '../types/chat'
import { request } from './auth'

export interface ManagedUser extends Account {
  is_active: boolean
  created_at: string
  updated_at: string
}

export type UserFields = Pick<Account, 'username' | 'display_name' | 'role'>
export type UserAction = 'lock' | 'unlock' | 'revoke-sessions' | 'reset-password'

interface UserList {
  items: ManagedUser[]
  has_more: boolean
}

const usersPath = 'admin/users'

export async function listUsers(search: string, offset: number, limit: number, signal: AbortSignal) {
  const query = new URLSearchParams({ search, offset: String(offset), limit: String(limit) })
  const response = await request(`${usersPath}?${query}`, { signal })
  return await response.json() as UserList
}

function jsonOptions(method: 'POST' | 'PATCH', body: object): RequestInit {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
}

export async function createUser(fields: UserFields & { password: string }) {
  const response = await request(usersPath, jsonOptions('POST', fields))
  return await response.json() as ManagedUser
}

export async function updateUser(id: string, fields: Partial<UserFields>) {
  await request(`${usersPath}/${id}`, jsonOptions('PATCH', fields))
}

export async function runUserAction(id: string, action: UserAction, password: string) {
  await request(`${usersPath}/${id}/${action}`, action === 'reset-password'
    ? jsonOptions('POST', { password })
    : { method: 'POST' })
}
