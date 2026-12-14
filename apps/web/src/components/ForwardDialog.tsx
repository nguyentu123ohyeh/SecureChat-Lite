import { useEffect, useRef, useState } from 'react'
import { forwardMessage, listConversations, openDirect, searchPeople } from '../services/chat'
import type { Person } from '../services/chat'
import type { ChatMessage, Conversation } from '../types/chat'
import { GroupDialog } from './GroupDialog'

export function ForwardDialog({ source, message, onClose, onDone, handleAuthError }: {
  source: string; message: ChatMessage; onClose: () => void; onDone: () => void;
  handleAuthError: (error: unknown) => boolean;
}) {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [people, setPeople] = useState<Person[]>([])
  const [query, setQuery] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)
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

  async function send(target: () => Promise<string>) {
    if (sending) return
    setSending(true)
    setError('')
    try {
      const id = await target()
      const key = keys.current.get(id) ?? crypto.randomUUID()
      keys.current.set(id, key)
      await forwardMessage(source, message.id, id, key)
      onDone()
    } catch (cause) {
      if (!handleAuthError(cause)) setError('Không thể chuyển tiếp. Kiểm tra quyền truy cập và thử lại.')
    } finally { setSending(false) }
  }

  return <GroupDialog title="Chuyển tiếp tin nhắn" pending={sending} onClose={onClose}>
    <fieldset disabled={sending}>
      <label htmlFor="forward-search">Tìm người dùng hoặc nhóm</label>
      <input id="forward-search" type="search" value={query} onChange={event => setQuery(event.target.value)} />
      <ul className="group-person-results">
        {conversations.filter(item => item.name.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())).map(item =>
          <li key={item.id}><button type="button" className="conversation" onClick={() => void send(async () => item.id)}>
            {item.name} · {item.kind === 'group' ? 'Nhóm' : 'Hội thoại'}
          </button></li>)}
        {people.map(person => <li key={person.id}><button type="button" className="conversation"
          onClick={() => void send(async () => (await openDirect(person.id)).id)}>{person.display_name} · @{person.username}</button></li>)}
      </ul>
      {error && <p role="alert" className="form-error">{error}</p>}
      {sending && <p role="status">Đang chuyển tiếp…</p>}
    </fieldset>
  </GroupDialog>
}
