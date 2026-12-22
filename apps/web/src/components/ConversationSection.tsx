import { BellOff, Pin } from 'lucide-react'
import { isMuted, type ConversationPreference } from '../services/chat'
import type { Conversation } from '../types/chat'
import { Avatar } from './Avatar'
import { MessageTime } from './MessageTime'

interface Props {
  conversations: readonly Conversation[]
  preferences: Record<string, ConversationPreference>
  selectedId?: string
  savedId?: string
  onSelect: (id: string, trigger: HTMLButtonElement) => void
}

export function ConversationSection({ conversations, preferences, selectedId, savedId, onSelect }: Props) {
  if (!conversations.length) return <p className="sidebar-empty">Không có hội thoại phù hợp.</p>

  return <ul className="directory-rows">
    {conversations.map(conversation => {
      const unread = conversation.unreadCount ?? 0
      const preference = preferences[conversation.id]
      return <li key={conversation.id}>
        <button className="conversation" type="button" aria-current={conversation.id === selectedId ? 'true' : undefined}
          onClick={event => onSelect(conversation.id, event.currentTarget)}>
          <Avatar name={conversation.name} src={conversation.avatarUrl} group={conversation.kind === 'group'}
            saved={conversation.id === savedId} />
          <span className="conversation-content">
            <span className="conversation-title"><strong>{conversation.name}</strong></span>
            <span className="conversation-preview"><span>{conversation.lastMessage?.text || 'Bắt đầu cuộc trò chuyện'}</span></span>
          </span>
          <span className="conversation-status">
            {conversation.lastMessage && <MessageTime sentAt={conversation.lastMessage.sentAt} compact />}
            <span className="conversation-indicators">
              {isMuted(preference) && <BellOff size={12} aria-label="Đã tắt thông báo" />}
              {preference?.pinned_at && <Pin size={12} aria-label="Đã ghim" />}
              {conversation.unreadMention && <span className="mention-badge" aria-label="Có tin nhắc đến bạn">@</span>}
              {unread > 0 && <>
                <span className="unread-count" aria-hidden="true">{unread > 99 ? '99+' : unread}</span>
                <span className="visually-hidden">{unread} tin nhắn chưa đọc</span>
              </>}
            </span>
          </span>
        </button>
      </li>
    })}
  </ul>
}
