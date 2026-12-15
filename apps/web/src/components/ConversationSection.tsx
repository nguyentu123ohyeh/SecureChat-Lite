import { Plus, UserRound, UsersRound } from 'lucide-react'
import type { Conversation } from '../types/chat'
import { Avatar } from './Avatar'
import { MessageTime } from './MessageTime'

interface Props {
  kind: Conversation['kind']
  conversations: readonly Conversation[]
  selectedId?: string
  onSelect: (id: string, trigger: HTMLButtonElement) => void
  onCreateGroup?: (trigger: HTMLButtonElement) => void
  label?: string
}

export function ConversationSection({ kind, conversations, selectedId, onSelect, onCreateGroup, label }: Props) {
  const group = kind === 'group'
  const Icon = group ? UsersRound : UserRound
  const headingId = label ? 'conversations-pinned' : `conversations-${kind}`

  return (
    <section className="conversation-section" aria-labelledby={headingId}>
      <div className="conversation-section-heading">
        <h2 id={headingId}><Icon size={16} aria-hidden="true" /> {label ?? (group ? 'Nhóm' : 'Chat cá nhân')}</h2>
        {group && onCreateGroup && <button type="button" className="icon-button group-create-button"
          aria-label="Tạo nhóm" title="Tạo nhóm" onClick={event => onCreateGroup(event.currentTarget)}>
          <Plus size={18} aria-hidden="true" />
        </button>}
      </div>
      {conversations.length ? (
        <ul>
          {conversations.map(conversation => {
            const unread = conversation.unreadCount ?? 0
            return (
              <li key={conversation.id}>
                <button className="conversation" type="button"
                  aria-current={conversation.id === selectedId ? 'true' : undefined}
                  onClick={event => onSelect(conversation.id, event.currentTarget)}>
                  <Avatar name={conversation.name} src={conversation.avatarUrl} group={conversation.kind === 'group'} />
                  <span className="conversation-content">
                    <span className="conversation-title">
                      <strong>{conversation.name}</strong>
                      {conversation.lastMessage && <MessageTime sentAt={conversation.lastMessage.sentAt} compact />}
                    </span>
                    {(conversation.lastMessage || unread > 0) && (
                      <span className="conversation-preview">
                        <span>{conversation.lastMessage?.text}</span>
                        {conversation.unreadMention && <span className="mention-badge" aria-label="Có tin nhắc đến bạn">@</span>}
                        {unread > 0 && (
                          <>
                            <span className="unread-count" aria-hidden="true">{unread > 99 ? '99+' : unread}</span>
                            <span className="visually-hidden">{unread} tin nhắn chưa đọc</span>
                          </>
                        )}
                      </span>
                    )}
                  </span>
                </button>
              </li>
            )
          })}
        </ul>
      ) : <p className="sidebar-empty">{group ? 'Chưa có nhóm.' : 'Chưa có chat cá nhân.'}</p>}
    </section>
  )
}
