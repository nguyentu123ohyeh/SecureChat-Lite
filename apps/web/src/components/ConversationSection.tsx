import { BellOff, Pin } from 'lucide-react'
import { useEffect, useRef, useSyncExternalStore } from 'react'
import { isMuted, type ConversationPreference } from '../services/chat'
import { getDraft, restoreDraft, subscribeDrafts } from '../services/drafts'
import type { Conversation } from '../types/chat'
import { Avatar } from './Avatar'
import { MessageTime } from './MessageTime'

interface Props {
  accountId: string
  conversations: readonly Conversation[]
  preferences: Record<string, ConversationPreference>
  selectedId?: string
  savedId?: string
  onSelect: (id: string, trigger: HTMLButtonElement) => void
  onMenu: (id: string, anchor: ConversationAnchor) => void
  selection: Set<string> | null
}

export type ConversationAnchor = { x: number; y: number; element: HTMLButtonElement; ignoreClickUntil?: number }

function ConversationPreview({ conversation, accountId }: { conversation: Conversation; accountId: string }) {
  const key = `${accountId}:${conversation.membershipId ?? conversation.id}`
  const hasDraft = useSyncExternalStore(subscribeDrafts, () => Boolean(getDraft(key).trim()))
  useEffect(() => { void restoreDraft(key) }, [key])
  return <span className="conversation-preview">{hasDraft
    ? <strong>Bản nháp</strong>
    : <span>{conversation.lastMessage?.text || 'Bắt đầu cuộc trò chuyện'}</span>}</span>
}

export function ConversationSection({ accountId, conversations, preferences, selectedId, savedId, onSelect, onMenu, selection }: Props) {
  const hold = useRef<{ timer: number; x: number; y: number } | null>(null)
  const held = useRef(0)
  function cancelHold() {
    if (hold.current) window.clearTimeout(hold.current.timer)
    hold.current = null
  }
  useEffect(() => {
    window.addEventListener('scroll', cancelHold, true)
    return () => { window.removeEventListener('scroll', cancelHold, true); cancelHold() }
  }, [])
  if (!conversations.length) return <p className="sidebar-empty">Không có hội thoại phù hợp.</p>

  return <ul className="directory-rows">
    {conversations.map(conversation => {
      const preference = preferences[conversation.id]
      const unread = conversation.unreadCount ?? 0
      return <li key={conversation.id}>
        <button className="conversation" type="button" aria-current={selection ? undefined : conversation.id === selectedId ? 'true' : undefined}
          role={selection ? 'checkbox' : undefined} aria-checked={selection ? selection.has(conversation.id) : undefined}
          aria-haspopup={selection ? undefined : 'dialog'}
          onContextMenu={event => {
            event.preventDefault()
            const native = event.nativeEvent as PointerEvent & { sourceCapabilities?: { firesTouchEvents?: boolean } }
            if (selection || hold.current || performance.now() < held.current || native.pointerType === 'touch'
              || native.sourceCapabilities?.firesTouchEvents) return
            onMenu(conversation.id, { x: event.clientX, y: event.clientY, element: event.currentTarget })
          }}
          onKeyDown={event => {
            if (selection || (event.key !== 'ContextMenu' && !(event.shiftKey && event.key === 'F10'))) return
            event.preventDefault()
            const { left, bottom } = event.currentTarget.getBoundingClientRect()
            onMenu(conversation.id, { x: left, y: bottom, element: event.currentTarget })
          }}
          onPointerDown={event => {
            cancelHold()
            if (selection || event.pointerType !== 'touch' || !event.isPrimary) return
            const { clientX: x, clientY: y, currentTarget: element } = event
            hold.current = { x, y, timer: window.setTimeout(() => {
              hold.current = null
              held.current = performance.now() + 600
              onMenu(conversation.id, { x, y, element, ignoreClickUntil: held.current })
            }, 520) }
          }}
          onPointerMove={event => {
            if (hold.current && Math.hypot(event.clientX - hold.current.x, event.clientY - hold.current.y) > 9) cancelHold()
          }}
          onPointerCancel={cancelHold} onPointerUp={cancelHold} onPointerLeave={cancelHold}
          onClick={event => {
            if (event.detail === 0 || performance.now() >= held.current) onSelect(conversation.id, event.currentTarget)
          }}>
          <Avatar name={conversation.name} src={conversation.avatarUrl} group={conversation.kind === 'group'}
            saved={conversation.id === savedId} />
          <span className="conversation-content">
            <span className="conversation-title"><strong>{conversation.name}</strong></span>
            <ConversationPreview conversation={conversation} accountId={accountId} />
          </span>
          <span className="conversation-status">
            {selection && <span className="conversation-check" aria-hidden="true">{selection.has(conversation.id) ? '✓' : ''}</span>}
            {conversation.lastMessage && <MessageTime sentAt={conversation.lastMessage.sentAt} compact />}
            <span className="conversation-indicators">
              {isMuted(preference) && <BellOff size={12} aria-label="Đã tắt thông báo" />}
              {preference?.pinned_at && <Pin size={12} aria-label="Đã ghim" />}
              {conversation.unreadMention && <span className="mention-badge" aria-label="Có tin nhắc đến bạn">@</span>}
              {unread > 0 && <>
                <span className="unread-count" aria-hidden="true">{unread > 99 ? '99+' : unread}</span>
                <span className="visually-hidden">{unread} tin nhắn chưa đọc</span>
              </>}
              {!unread && preference?.unread && <span className="conversation-unread-dot" aria-label="Chưa đọc" />}
            </span>
          </span>
        </button>
      </li>
    })}
  </ul>
}
