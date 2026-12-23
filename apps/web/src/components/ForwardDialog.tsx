import { useEffect, useRef, useState } from 'react'
import { Search, Send } from 'lucide-react'
import { forwardMessage, listConversations, openDirect, searchPeople } from '../services/chat'
import type { Person } from '../services/chat'
import type { ChatMessage, Conversation } from '../types/chat'
import { GroupDialog } from './GroupDialog'
import { SelectionRow } from './SelectionRow'
import { foldSearch } from './MessageSearch'

type Target = { id: string; person?: boolean }

export function ForwardDialog({ source, messages, onClose, onDone, handleAuthError }: {
  source: string; messages: ChatMessage[]; onClose: () => void; onDone: () => void;
  handleAuthError: (error: unknown) => boolean;
}) {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [people, setPeople] = useState<Person[]>([])
  const [query, setQuery] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)
  const [targets, setTargets] = useState<Target[]>([])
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

  function toggle(target: Target) {
    setTargets(current => current.some(item => item.id === target.id && item.person === target.person)
      ? current.filter(item => item.id !== target.id || item.person !== target.person)
      : current.length < 10 ? [...current, target] : current)
  }

  async function send() {
    if (sending || !targets.length) return
    setSending(true)
    setError('')
    try {
      const resolved = new Set<string>()
      for (const target of targets) resolved.add(target.person ? (await openDirect(target.id)).id : target.id)
      for (const id of resolved) {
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

  const term = foldSearch(query.trim())
  const candidates = conversations.filter(item => foldSearch(`${item.name} ${item.username ?? ''}`).includes(term))
  const directoryPeople = people.filter(person => !conversations.some(item => item.peerId === person.id))
  return <GroupDialog title="Chuyển tiếp tin nhắn" pending={sending} onClose={onClose} className="forward-dialog">
    <fieldset disabled={sending} className="forward-fields">
      <label className="search-field forward-search">
        <Search size={18} aria-hidden="true" />
        <input aria-label="Tìm người dùng hoặc nhóm" type="search" placeholder="Tìm tên người hoặc nhóm"
          value={query} onChange={event => setQuery(event.target.value)} />
      </label>
      <ul className="group-person-results forward-results">
        {candidates.map(item => {
          const selected = targets.some(target => !target.person && target.id === item.id)
          return <li key={item.id}><SelectionRow name={item.name} avatar={item.avatarUrl} group={item.kind === 'group'}
            detail={item.kind === 'group' ? 'Nhóm' : item.username ? `@${item.username}` : 'Hội thoại'}
            selected={selected} disabled={!selected && targets.length >= 10} onToggle={() => toggle({ id: item.id })} /></li>
        })}
        {directoryPeople.map(person => {
          const selected = targets.some(target => target.person && target.id === person.id)
          return <li key={person.id}><SelectionRow name={person.display_name} detail={`@${person.username}`} avatar={person.avatar_url}
            selected={selected} disabled={!selected && targets.length >= 10} onToggle={() => toggle({ id: person.id, person: true })} /></li>
        })}
        {!candidates.length && !directoryPeople.length && <li className="group-dialog-note">Không có hội thoại phù hợp.</li>}
      </ul>
      {error && <p role="alert" className="form-error">{error}</p>}
      {sending && <p role="status">Đang chuyển tiếp…</p>}
      <footer className="forward-footer"><button type="button" className="secondary-button" onClick={onClose}>Hủy</button>
        <button type="button" className="primary-button" disabled={!targets.length} onClick={() => void send()}>
          <Send size={16} aria-hidden="true" />{targets.length ? `Chuyển tiếp (${targets.length})` : 'Chuyển tiếp'}
        </button>
      </footer>
    </fieldset>
  </GroupDialog>
}
