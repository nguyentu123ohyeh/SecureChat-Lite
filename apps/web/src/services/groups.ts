import { ApiError, apiBase, request } from './auth'
import type { Person } from './chat'
import type { Conversation } from '../types/chat'

export type GroupRole = 'owner' | 'admin' | 'member'

export const groupRoleLabel = { owner: 'Chủ nhóm', admin: 'Quản trị nhóm', member: 'Thành viên' }

export interface GroupSummary {
  id: string
  name: string
  avatar_url: string | null
  member_count: number
}

export interface GroupMember {
  user: Person
  role: GroupRole
  joined_at: string
}

export interface GroupDetails extends GroupSummary {
  description: string | null
  created_by: string
  creator: Person
  membership_id: string
  my_role: GroupRole
  members: GroupMember[]
}

export function groupConversation(group: GroupSummary, membershipId: string): Conversation {
  return {
    id: group.id, kind: 'group', name: group.name, avatarUrl: groupAvatarUrl(group),
    memberCount: group.member_count, membershipId,
  }
}

export function groupAvatarUrl(group: GroupSummary) {
  return group.avatar_url?.startsWith('/api/') ? apiBase + group.avatar_url : group.avatar_url ?? undefined
}

function json(method: 'POST' | 'PATCH', body: object): RequestInit {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
}

async function groupRequest(path: string, options?: RequestInit): Promise<GroupDetails> {
  const response = await request(path, options)
  return await response.json() as GroupDetails
}

export function getGroup(id: string, signal: AbortSignal) {
  return groupRequest(`groups/${id}`, { signal })
}

export function createGroup(name: string, description: string, memberIds: string[]) {
  return groupRequest('groups', json('POST', { name, description: description || null, member_ids: memberIds }))
}

export function updateGroup(id: string, name: string, description: string, removeAvatar = false) {
  return groupRequest(`groups/${id}`, json('PATCH', { name, description: description || null, ...(removeAvatar ? { avatar_url: null } : {}) }))
}

export async function uploadGroupAvatar(id: string, file: File) {
  let body: Blob = file
  if (file.size > 2 * 1024 * 1024 || !['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) {
    try {
      const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
      try {
        const scale = Math.min(1, 384 / Math.max(bitmap.width, bitmap.height))
        const canvas = document.createElement('canvas')
        canvas.width = Math.max(1, Math.round(bitmap.width * scale))
        canvas.height = Math.max(1, Math.round(bitmap.height * scale))
        const context = canvas.getContext('2d')
        if (!context) throw new Error()
        context.fillStyle = '#fff'
        context.fillRect(0, 0, canvas.width, canvas.height)
        context.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
        body = await new Promise<Blob>((resolve, reject) => canvas.toBlob(
          value => value ? resolve(value) : reject(new Error()), 'image/jpeg', 0.88,
        ))
      } finally { bitmap.close() }
    } catch {
      throw new ApiError(415, 'Invalid avatar image')
    }
  }
  return groupRequest(`groups/${id}/avatar`, { method: 'POST', body })
}

export function addGroupMember(id: string, userId: string) {
  return groupRequest(`groups/${id}/members`, json('POST', { user_id: userId }))
}

export function changeGroupRole(id: string, userId: string, role: GroupRole) {
  return groupRequest(`groups/${id}/members/${userId}/role`, json('PATCH', { role }))
}

export async function removeGroupMember(id: string, userId: string) {
  await request(`groups/${id}/members/${userId}`, { method: 'DELETE' })
}

export async function leaveGroup(id: string) {
  await request(`groups/${id}/leave`, { method: 'POST' })
}

export function groupError(error: unknown) {
  if (error instanceof ApiError) {
    if (error.detail === 'Transfer ownership first') return 'Cần chuyển quyền sở hữu trước.'
    if (error.status === 403) return 'Bạn không có quyền thực hiện thao tác này.'
    if (error.status === 404) return 'Không tìm thấy nhóm hoặc tài khoản khả dụng.'
    if (error.status === 422) return 'Thông tin nhóm chưa hợp lệ.'
    if (error.status === 413) return 'Ảnh đại diện chỉ được tối đa 2 MB.'
    if (error.status === 415) return 'Ảnh đại diện phải là JPG, PNG hoặc WebP hợp lệ.'
  }
  return 'Không thể thực hiện thao tác. Vui lòng thử lại.'
}
