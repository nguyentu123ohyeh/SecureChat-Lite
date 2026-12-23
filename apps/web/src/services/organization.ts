import { request } from './auth'

export type FolderIconName = 'folder' | 'star' | 'briefcase' | 'people' | 'bookmark'

export interface Folder {
  id: string
  name: string
  position: number
  icon?: FolderIconName
  conversation_ids: string[]
}

export interface Department {
  id: string
  name: string
  description: string
  position: number
  archived: boolean
  avatar_url?: string | null
}

export interface DepartmentMember {
  id: string
  username: string
  display_name: string
  role: 'manager' | 'member'
  is_active: boolean
}

export interface DepartmentGroup { id: string; name: string }
export interface DepartmentDetail extends Department { members: DepartmentMember[]; groups: DepartmentGroup[] }
export interface Organization {
  folders: Folder[]
  departments: (Department & { role: DepartmentMember['role']; conversation_ids: string[] })[]
}

function write(path: string, method: string, body?: object) {
  return request(path, body ? { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : { method })
}

async function read<T>(path: string, signal?: AbortSignal): Promise<T> {
  return (await request(path, { signal, cache: 'no-store' })).json() as Promise<T>
}

export const getOrganization = (signal?: AbortSignal) => read<Organization>('organization', signal)
export const createFolder = (name: string, icon?: FolderIconName, conversationIds?: string[]) =>
  write('folders', 'POST', { name, icon, conversation_ids: conversationIds })
export const renameFolder = (id: string, name: string, icon?: FolderIconName) => write(`folders/${id}`, 'PATCH', { name, icon })
export const deleteFolder = (id: string) => write(`folders/${id}`, 'DELETE')
export const orderFolders = (ids: string[]) => write('folders/order', 'PUT', { ids })
export const linkFolder = (id: string, conversation: string, linked: boolean) =>
  write(`folders/${id}/conversations/${conversation}`, linked ? 'PUT' : 'DELETE')
export const updateFolderMemberships = (id: string, add: string[], remove: string[]) =>
  write(`folders/${id}/memberships`, 'PATCH', { add, remove })

const adminPath = 'admin/departments'
export const getDepartments = (signal?: AbortSignal) => read<Department[]>(adminPath, signal)
export const getDepartment = (id: string, signal?: AbortSignal) => read<DepartmentDetail>(`${adminPath}/${id}`, signal)
export const getDepartmentMembers = (id: string, signal?: AbortSignal) =>
  read<DepartmentMember[]>(`organization/departments/${id}/members`, signal)
export const updateDepartmentAvatar = (id: string, file?: File) => request(`organization/departments/${id}/avatar`,
  file ? { method: 'POST', body: file } : { method: 'DELETE' })
export const findDepartmentGroups = (q: string, signal?: AbortSignal) =>
  read<DepartmentGroup[]>(`${adminPath}/groups?${new URLSearchParams({ q })}`, signal)
export const saveDepartment = (fields: Pick<Department, 'name' | 'description' | 'archived'>, id?: string) =>
  write(id ? `${adminPath}/${id}` : adminPath, id ? 'PUT' : 'POST', fields)
export const orderDepartments = (ids: string[]) => write(`${adminPath}/order`, 'PUT', { ids })
export const linkDepartmentUser = (id: string, user: string, role?: DepartmentMember['role']) =>
  write(`${adminPath}/${id}/members/${user}`, role ? 'PUT' : 'DELETE', role ? { role } : undefined)
export const linkDepartmentGroup = (id: string, group: string, linked: boolean) =>
  write(`${adminPath}/${id}/groups/${group}`, linked ? 'PUT' : 'DELETE')
