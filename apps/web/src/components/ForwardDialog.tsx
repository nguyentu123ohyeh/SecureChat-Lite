import { useEffect, useRef, useState } from 'react'
import { forwardMessage, listConversations, openDirect, searchPeople } from '../services/chat'
import type { Person } from '../services/chat'
import type { ChatMessage, Conversation } from '../types/chat'
import { GroupDialog } from './GroupDialog'
import { Avatar } from './Avatar'

export function ForwardDialog({ source, messages, onClose, onDone, handleAuthError }: {
  source: string; messages: ChatMessage[]; onClose: () => void; onDone: () => void;
  handleAuthError: (error: unknown) => boolean;
}) {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [people, setPeople] = useState<Person[]>([])
  const [query, setQuery] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)
  const [targets, setTargets] = useState<string[]>([])
  const keys = useRef(new Map<string, string>())

  useEffect(() => {
    const controller = new AbortController()
    void listConversations(controller.signal).then(setConversations, cause => {
      if (!controller.signal.aborted && !handleAuthError(cause)) setError('Không thể tải hội thoại.')
    })
    return () => controller.abort()
  }, [handleAuthError])

  useEffect(() => {
    setPeople([])
    if (!query.trim()) return
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      void searchPeople(query.trim(), controller.signal).then(setPeople, cause => {
        if (!controller.signal.aborted && !handleAuthError(cause)) setError('Không thể tìm người dùng.')
      })
    }, 200)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [query, handleAuthError])

  async function send(target: () => Promise<string[]>) {
    if (sending) return
    setSending(true)
    setError('')
    try {
      for (const id of await target()) {
        for (const message of messages) {
          const pair = `${id}:${message.id}`
          const key = keys.current.get(pair) ?? crypto.randomUUID()
          keys.current.set(pair, key)
          await forwardMessage(source, message.id, id, key)
        }
      }
      onDone()
    } catch (cause) {
      if (!handleAuthError(cause)) setError('Không thể chuyển tiếp. Kiểm tra quyền truy cập và thử lại.')
    } finally { setSending(false) }
  }

  return <GroupDialog title="Chuyển tiếp tin nhắn" pending={sending} onClose={onClose}>
    <fieldset disabled={sending}>
      <label htmlFor="forward-search">Tìm người dùng hoặc nhóm</label>
      <input id="forward-search" type="search" placeholder="Tìm tên người hoặc nhóm" value={query} onChange={event => setQuery(event.target.value)} />
      <ul className="group-person-results forward-results">
        {conversations.filter(item => item.name.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())).map(item =>
          <li key={item.id}><label className="forward-option"><input type="checkbox" checked={targets.includes(item.id)}
            aria-label={`Chọn ${item.name}`} onChange={event => setTargets(current => event.target.checked
              ? [...current, item.id].slice(0, 10) : current.filter(id => id !== item.id))} />
          <button type="button" className="conversation" onClick={() => void send(async () => [item.id])}>
            <Avatar name={item.name} src={item.avatarUrl} group={item.kind === 'group'} />
            <span>{item.name} · {item.kind === 'group' ? 'Nhóm' : 'Hội thoại'}</span>
          </button></label></li>)}
        {people.map(person => <li key={person.id}><button type="button" className="conversation"
          onClick={() => void send(async () => [(await openDirect(person.id)).id])}>
          <Avatar name={person.display_name} /><span>{person.display_name} · @{person.username}</span>
        </button></li>)}
      </ul>
      <footer><button type="button" className="secondary-button" onClick={onClose}>Hủy</button>
        <button type="button" className="primary-button" disabled={!targets.length} onClick={() => void send(async () => targets)}>
          {targets.length ? `Chuyển tiếp đến ${targets.length} hội thoại` : 'Xác nhận chuyển tiếp'}
        </button>
      </footer>
      {error && <p role="alert" className="form-error">{error}</p>}
      {sending && <p role="status">Đang chuyển tiếp…</p>}
    </fieldset>
  </GroupDialog>
}
