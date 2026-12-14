import type { Attachment, ChatMessage, Conversation } from '../types/chat'
import { apiBase, request } from './auth'
import { groupConversation } from './groups'
import type { GroupSummary } from './groups'

export interface Person {
  id: string
  username: string
  display_name: string
}

export interface ServerMessage {
  id: string
  conversation_id: string
  sender: Person
  content: string
  created_at: string
  edited_at: string | null
  attachments?: Attachment[]
  has_reply?: boolean
  reply?: { id: string; sender: Person; content: string } | null
  forwarded?: boolean
  recalled?: boolean
}

interface ServerConversationBase {
  id: string
  last_message: ServerMessage | null
  unread_count: number
  last_read_at: string | null
}

type ServerConversation = ServerConversationBase & (
  | { type: 'direct'; peer: Person }
  | { type: 'group'; group: GroupSummary; membership_id: string }
)

export interface HistoryPage {
  messages: ChatMessage[]
  before: string | null
}

type GroupEvent = 'group.created' | 'group.updated' | 'group.member_added'
  | 'group.member_removed' | 'group.member_left' | 'group.member_role_updated'

export type ChatEvent =
  | { type: 'message.new' | 'message.updated'; conversation_id: string; message: ServerMessage }
  | { type: 'message.changed'; conversation_id: string; message_id: string }
  | { type: 'conversation.updated'; conversation_id: string }
  | { type: 'typing.start' | 'typing.stop'; conversation_id: string; user_id: string; display_name?: string }
  | { type: GroupEvent; conversation_id: string }
  | { type: 'conversations.invalidated' }

export function toMessage(message: ServerMessage): ChatMessage {
  return {
    id: message.id, text: message.content, sentAt: message.created_at, attachments: message.attachments ?? [],
    sender: { id: message.sender.id, name: message.sender.display_name },
    editedAt: message.edited_at, forwarded: message.forwarded, hasReply: message.has_reply, recalled: message.recalled,
    reply: message.reply ? { ...message.reply, sender: message.reply.sender.display_name } : undefined,
  }
}

function toConversation(conversation: ServerConversation): Conversation {
  const base: Conversation = conversation.type === 'group' ? groupConversation(conversation.group, conversation.membership_id) : {
    id: conversation.id, name: conversation.peer.display_name, kind: conversation.type,
    username: conversation.peer.username,
  }
  const latest = conversation.last_message
  return {
    ...base, unreadCount: conversation.unread_count, lastReadAt: conversation.last_read_at,
    lastMessage: latest ? {
      sentAt: latest.created_at,
      text: latest.content || latest.attachments?.find(file => !file.deleted_at)?.original_filename || 'Tệp đã gỡ',
    } : undefined,
  }
}

const json = (body: object): RequestInit => ({
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
})

export async function searchPeople(query: string, signal: AbortSignal) {
  const response = await request(`users/search?${new URLSearchParams({ q: query })}`, { signal })
  return await response.json() as Person[]
}

export async function listConversations(signal: AbortSignal) {
  const response = await request('conversations', { signal })
  return (await response.json() as ServerConversation[]).map(toConversation)
}

export async function openDirect(userId: string) {
  const response = await request('conversations/direct', json({ user_id: userId }))
  return toConversation(await response.json() as ServerConversation)
}

export async function getHistory(id: string, signal: AbortSignal, before?: string): Promise<HistoryPage> {
  const query = new URLSearchParams({ limit: '40', include_recalled: 'true' })
  if (before) query.set('before', before)
  const response = await request(`conversations/${id}/messages?${query}`, { signal })
  const data = await response.json() as { items: ServerMessage[]; next_before: string | null }
  return { messages: data.items.map(toMessage), before: data.next_before }
}

export async function searchMessages(id: string, query: string, signal: AbortSignal, before?: string) {
  const response = await request(`conversations/${id}/messages/search`, { ...json({ query, before }), signal })
  const page = await response.json() as { items: ServerMessage[]; next_before: string | null }
  return { messages: page.items.map(toMessage), before: page.next_before }
}

export async function sendMessage(id: string, content: string, clientId: string, reply?: string) {
  const response = await request(`conversations/${id}/messages`, json({ content, client_id: clientId, reply_to_id: reply }))
  return toMessage(await response.json() as ServerMessage)
}

export async function getMessage(id: string, message: string, signal?: AbortSignal, includeRecalled = false) {
  const response = await request(`conversations/${id}/messages/${message}?include_recalled=${includeRecalled}`, { signal })
  return toMessage(await response.json() as ServerMessage)
}

export async function editMessage(id: string, message: string, content: string) {
  const response = await request(`conversations/${id}/messages/${message}`, { ...json({ content }), method: 'PATCH' })
  return toMessage(await response.json() as ServerMessage)
}

export async function removeMessage(id: string, message: string, recall: boolean) {
  await request(`conversations/${id}/messages/${message}?recall=${recall}`, { method: 'DELETE' })
}

export async function forwardMessage(source: string, message: string, target: string, clientId: string) {
  await request(`conversations/${source}/messages/${message}/forward`, json({ conversation_id: target, client_id: clientId }))
}

export async function markRead(id: string, messageId: string) {
  await request(`conversations/${id}/read`, json({ message_id: messageId }))
}

export function socketUrl() {
  const url = new URL(`${apiBase}/api/ws`, window.location.origin)
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  return url
}
