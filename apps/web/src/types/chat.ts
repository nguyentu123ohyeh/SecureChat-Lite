export interface Account {
  id: string
  username: string
  display_name: string
  role: 'admin' | 'member'
  avatar_url?: string | null
}

export interface Conversation {
  id: string
  name: string
  username?: string
  peerId?: string
  kind: 'direct' | 'group'
  avatarUrl?: string
  presence?: 'online' | 'away' | 'offline'
  unreadCount?: number
  lastReadAt?: string | null
  unreadMention?: string | null
  memberCount?: number
  membershipId?: string
  lastMessage?: { id?: string; text: string; sentAt: string }
  messages?: readonly ChatMessage[]
}

export interface ChatMessage {
  id: string
  text: string
  sentAt: string
  sender: { id: string; name: string; avatarUrl?: string }
  attachments: Attachment[]
  editedAt?: string | null
  hasReply?: boolean
  reply?: { id: string; sender: string; content: string }
  forwarded?: boolean
  recalled?: boolean
  system?: boolean
  mentionLabels?: string[]
  mentioned?: boolean
  conversationId?: string
}

export interface Attachment {
  id: string
  uploader_id: string
  original_filename: string
  mime_type: string
  file_extension: string
  file_size: number
  deleted_at: string | null
}
