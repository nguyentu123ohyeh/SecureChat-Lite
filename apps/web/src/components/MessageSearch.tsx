import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Search } from 'lucide-react'
import { searchMessages } from '../services/chat'
import type { ChatMessage } from '../types/chat'
import { GroupDialog } from './GroupDialog'
import { MessageTime } from './MessageTime'

export function MessageSearch({ id, onClose, onLocate, onAuthError }: {
  id: string
  onClose: () => void
  onLocate: (id: string) => void
  onAuthError: (error: unknown) => boolean
}) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<ChatMessage[]>([])
  const [cursor, setCursor] = useState<string | null>(null)
  const [submitted, setSubmitted] = useState('')
  const [status, setStatus] = useState<'idle' | 'pending' | 'done' | 'error'>('idle')
  const active = useRef<AbortController>(null)
  useEffect(() => () => active.current?.abort(), [])

  async function find(term: string, before?: string) {
    active.current?.abort()
    const controller = new AbortController()
    active.current = controller
    setSubmitted(term)
    if (!before) { setCursor(null); setResults([]) }
    setStatus('pending')
    try {
      const page = await searchMessages(id, term, controller.signal, before)
      if (controller.signal.aborted) return
      setResults(current => before ? [...current, ...page.messages] : page.messages)
      setCursor(page.before)
      setStatus('done')
    } catch (error) {
      if (!controller.signal.aborted && !onAuthError(error)) setStatus('error')
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (query.trim()) void find(query.trim())
  }

  return <GroupDialog title="Tìm trong hội thoại" pending={false} onClose={onClose}>
    <form className="message-search-form" onSubmit={submit}>
      <label className="search-field">
        <Search size={17} aria-hidden="true" />
        <input type="search" autoFocus value={query} onChange={event => setQuery(event.target.value)}
          maxLength={100} aria-label="Nội dung tìm kiếm" placeholder="Nhập từ khóa" />
      </label>
      <button className="primary-button" disabled={!query.trim()}>Tìm</button>
    </form>
    {status === 'pending' && <p role="status">Đang tìm…</p>}
    {status === 'error' && <p role="alert">Không thể tìm tin nhắn. Vui lòng thử lại.</p>}
    {status === 'done' && !results.length && <p role="status">Chưa tìm thấy kết quả trong phần lịch sử đã quét.</p>}
    <ul className="message-search-results">
      {results.map(message => <li key={message.id}>
        <button className="secondary-button" onClick={() => { onClose(); onLocate(message.id) }}>
          <strong>{message.sender.name}</strong> <MessageTime sentAt={message.sentAt} />
          <span>{message.text}</span>
        </button>
      </li>)}
    </ul>
    {cursor && <button className="secondary-button" disabled={status === 'pending'}
      onClick={() => { void find(submitted, cursor) }}>Tìm trong tin cũ hơn</button>}
  </GroupDialog>
}
