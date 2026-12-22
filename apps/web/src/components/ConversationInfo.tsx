import { ArrowLeft, Info } from 'lucide-react'
import { useRef } from 'react'
import type { ReactNode } from 'react'
import type { Conversation } from '../types/chat'
import { Avatar } from './Avatar'

export const presenceLabels = { online: 'Đang hoạt động', away: 'Vắng mặt', offline: 'Ngoại tuyến' }

export function ConversationInfo({ conversation, options }: { conversation?: Conversation; options?: ReactNode }) {
  const label = 'Thông tin hội thoại'
  const disclosure = useRef<HTMLDetailsElement>(null)

  function closePanel() {
    if (!disclosure.current) return
    disclosure.current.open = false
    disclosure.current.querySelector('summary')?.focus()
  }

  if (!conversation) {
    return (
      <button className="icon-button chat-info-disabled" type="button" aria-label={label} disabled>
        <Info size={20} aria-hidden="true" />
      </button>
    )
  }

  const group = conversation.kind === 'group'
  return (
    <details ref={disclosure} className="chat-info" onKeyDown={event => {
      if (event.key === 'Escape' && event.currentTarget.open) { event.preventDefault(); closePanel() }
    }}>
      <summary className="icon-button" aria-label={label} title={label}><Info size={20} aria-hidden="true" /></summary>
      <section className="chat-info-card" aria-label={label}>
        <header className="group-info-header">
          <button type="button" className="icon-button" aria-label="Đóng thông tin hội thoại" onClick={closePanel}><ArrowLeft size={18} /></button>
          <h3>Thông tin</h3>
        </header>
        <div className="chat-info-profile">
          <Avatar name={conversation.name} src={conversation.avatarUrl} group={group} />
          <div>
            <strong>{conversation.name}</strong>
            <p>{group ? 'Chat nhóm' : 'Chat cá nhân'}</p>
            {!group && conversation.presence && <p>{presenceLabels[conversation.presence]}</p>}
          </div>
        </div>
        {options}
      </section>
    </details>
  )
}
