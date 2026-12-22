import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Search } from 'lucide-react'
import { searchMessages, searchPeople } from '../services/chat'
import type { Person, SearchFilters } from '../services/chat'
import type { ChatMessage, Conversation } from '../types/chat'
import { GroupDialog } from './GroupDialog'
import { MessageTime } from './MessageTime'
import { MessageAttachment } from './MessageAttachment'
import type { Attachment } from '../types/chat'

export const foldSearch = (text: string) => text.toLowerCase().replaceAll('đ', 'd').normalize('NFKD').replace(/\p{M}/gu, '')
const libraryTabs = [['image', 'Hình ảnh'], ['video', 'Video'], ['document', 'Tài liệu'],
  ['link', 'Đường dẫn'], ['pins', 'Tin nhắn đã ghim']] as const
type LibraryTab = typeof libraryTabs[number][0]

function fileType(file: Attachment) {
  if (file.mime_type.startsWith('image/')) return 'image'
  if (file.mime_type.startsWith('video/')) return 'video'
  return 'document'
}

function Highlight({ value, term }: { value: string; term: string }) {
  const wanted = foldSearch(term)
  if (!wanted) return value
  const characters = [...value]
  const normalized = characters.map(foldSearch)
  const match = normalized.join('').indexOf(wanted)
  if (match < 0) return value
  let start = 0, end = 0, offset = 0
  while (start < characters.length && offset + normalized[start].length <= match) offset += normalized[start++].length
  end = start
  while (end < characters.length && offset < match + wanted.length) offset += normalized[end++].length
  return <>{characters.slice(0, start).join('')}<mark>{characters.slice(start, end).join('')}</mark>{characters.slice(end).join('')}</>
}

export function MessageSearch({ id, onClose, onLocate, onAuthError, participants = [], conversations = [],
  onPerson, onConversation, library = false, initialLibraryTab = 'document', accountId, administrators, description, pins = [], revision }: {
  id?: string
  onClose: () => void
  onLocate: (id: string, conversation?: string) => void
  onAuthError: (error: unknown) => boolean
  participants?: Person[]
  conversations?: Conversation[]
  onPerson?: (person: Person) => void
  onConversation?: (id: string) => void
  library?: boolean
  initialLibraryTab?: 'document' | 'pins'
  accountId?: string
  administrators?: string[]
  description?: string
  pins?: ChatMessage[]
  revision?: number
}) {
  const [query, setQuery] = useState('')
  const [sender, setSender] = useState('')
  const [since, setSince] = useState('')
  const [until, setUntil] = useState('')
  const [kind, setKind] = useState<SearchFilters['kind']>(library ? 'document' : undefined)
  const [tab, setTab] = useState<LibraryTab>(initialLibraryTab)
  const [mentioned, setMentioned] = useState(false)
  const [results, setResults] = useState<ChatMessage[]>([])
  const [people, setPeople] = useState<Person[]>([])
  const [cursor, setCursor] = useState<string | null>(null)
  const [submitted, setSubmitted] = useState<SearchFilters>({ query: '' })
  const [index, setIndex] = useState(0)
  const [status, setStatus] = useState<'idle' | 'pending' | 'done' | 'error'>('idle')
  const active = useRef<AbortController>(null)
  const loadedFilters = useRef<SearchFilters>({ query: '', kind: 'document' })
  const resultNodes = useRef(new Map<string, HTMLLIElement>())
  useEffect(() => () => active.current?.abort(), [])

  async function find(filters: SearchFilters, before?: string) {
    active.current?.abort()
    const controller = new AbortController()
    active.current = controller
    loadedFilters.current = filters
    setSubmitted(filters)
    if (!before) { setCursor(null); setResults([]); setPeople([]); setIndex(0) }
    setStatus('pending')
    try {
      const [page, users] = await Promise.all([searchMessages(id, filters, controller.signal, before),
        !id && !before ? searchPeople(filters.query, controller.signal) : Promise.resolve(undefined)])
      if (controller.signal.aborted) return
      setResults(current => before ? [...current, ...page.messages] : page.messages)
      if (users) setPeople(users)
      setCursor(page.before)
      setStatus('done')
    } catch (error) {
      if (!controller.signal.aborted && !onAuthError(error)) setStatus('error')
    }
  }

  useEffect(() => {
    if (library && tab !== 'pins') void find(loadedFilters.current)
    else if (!library) {
      active.current?.abort()
      setResults([])
      setCursor(null)
      setStatus('idle')
    }
  }, [revision, id])

  function date(value: string, end = false) {
    if (!value) return undefined
    const day = new Date(`${value}T00:00:00`)
    if (end) day.setDate(day.getDate() + 1)
    return day.toISOString()
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (id || query.trim()) void find({ query: query.trim(), sender: sender || undefined,
      since: date(since), until: date(until, true), kind, mentioned, filename_only: library && kind !== 'link' })
  }

  function showTab(next: LibraryTab) {
    setTab(next)
    if (next === 'pins') {
      active.current?.abort()
      setStatus('idle')
      return
    }
    setKind(next)
    setQuery('')
    void find({ query: '', kind: next, sender: sender || undefined, since: date(since), until: date(until, true) })
  }

  function step(direction: number) {
    const next = (index + direction + results.length) % results.length
    setIndex(next)
    const row = resultNodes.current.get(results[next].id)
    row?.scrollIntoView({ block: 'nearest' })
    row?.querySelector('button')?.focus({ preventScroll: true })
  }

  const groups = !id && submitted.query ? conversations.filter(item => item.kind === 'group'
    && foldSearch(item.name).includes(foldSearch(submitted.query))) : []
  const documents = !id ? results.filter(item => item.attachments.some(file =>
    !file.deleted_at && foldSearch(file.original_filename).includes(foldSearch(submitted.query)))) : []

  function result(item: ChatMessage) {
    return <li key={item.id} ref={node => { if (node) resultNodes.current.set(item.id, node); else resultNodes.current.delete(item.id) }}>
      <button className="secondary-button" onClick={() => { onClose(); onLocate(item.id, item.conversationId) }}>
        <strong>{item.sender.name}</strong> <MessageTime sentAt={item.sentAt} />
        <span><Highlight value={item.text || item.attachments.filter(file => !file.deleted_at).map(file => file.original_filename).join(', ')}
          term={submitted.query} /></span>
      </button>
      {library && item.attachments.filter(file => !file.deleted_at && (tab === 'pins' || fileType(file) === submitted.kind) && (!submitted.query ||
        foldSearch(file.original_filename).includes(foldSearch(submitted.query)))).map(file =>
        <MessageAttachment key={file.id} file={file} own={file.uploader_id === accountId} />)}
      {library && submitted.kind === 'link' && (item.text.match(/https?:\/\/[^\s<>]+/gi) ?? []).map((link, index) =>
        <a key={index} className="shared-link" href={link} target="_blank" rel="noopener noreferrer">{link}</a>)}
    </li>
  }

  return <GroupDialog title={library ? 'Kho thông tin hội thoại' : id ? 'Tìm trong hội thoại' : 'Tìm kiếm toàn hệ thống'}
    pending={false} onClose={onClose}>
    {library && <div className="conversation-library-info">
      {description && <p>{description}</p>}
      {participants.length > 0 && <details><summary>Thành viên ({participants.length})</summary>
        <ul>{participants.map(person => <li key={person.id}>{person.display_name} · @{person.username}</li>)}</ul>
      </details>}
      {!!administrators?.length && <details><summary>Quản trị viên ({administrators.length})</summary>
        <ul>{administrators.map((name, index) => <li key={index}>{name}</li>)}</ul></details>}
      <nav className="library-tabs" aria-label="Chuyên mục kho thông tin">
        {libraryTabs.map(([key, label]) => <button key={key} className="secondary-button" type="button"
          aria-pressed={key === tab} onClick={() => showTab(key)}>{label}{key === 'pins' ? ` (${pins.length})` : ''}</button>)}
      </nav>
    </div>}
    {library && tab === 'pins' ? <ul className="message-search-results">{pins.map(result)}</ul> : <>
    <form className="advanced-search" onSubmit={submit}>
      <div className="message-search-form">
        <label className="search-field">
          <Search size={17} aria-hidden="true" />
          <input type="search" autoFocus={!library} value={query} onChange={event => setQuery(event.target.value)}
            maxLength={100} aria-label="Nội dung tìm kiếm" placeholder={library ? 'Tên tài liệu' : 'Nhập từ khóa'} />
        </label>
        <button className="primary-button" disabled={!id && !query.trim()}>Tìm</button>
      </div>
      {id && <fieldset>
        {participants.length > 0 && <label>Người gửi<select value={sender} onChange={event => setSender(event.target.value)}>
          <option value="">Tất cả</option>{participants.map(person => <option key={person.id} value={person.id}>{person.display_name}</option>)}
        </select></label>}
        <label>Từ ngày<input type="date" value={since} onChange={event => setSince(event.target.value)} /></label>
        <label>Đến ngày<input type="date" value={until} onChange={event => setUntil(event.target.value)} /></label>
        {!library && <label>Loại nội dung<select value={kind ?? ''} onChange={event => setKind((event.target.value || undefined) as SearchFilters['kind'])}>
          <option value="">Tất cả</option><option value="text">Văn bản</option><option value="image">Ảnh</option>
          <option value="video">Video</option><option value="document">Tài liệu</option><option value="link">Đường dẫn</option>
        </select></label>}
        {!library && <label><input type="checkbox" checked={mentioned} onChange={event => setMentioned(event.target.checked)} /> Nhắc đến tôi</label>}
      </fieldset>}
    </form>
    {status === 'pending' && <p role="status">Đang tìm…</p>}
    {status === 'error' && <p role="alert">Không thể tìm tin nhắn. Vui lòng thử lại.</p>}
    {status === 'done' && <div className="search-navigation" role="status">
      <span>{results.length} tin khớp{cursor ? ' trong phần đã quét' : ''}</span>
      {results.length > 1 && <><button className="secondary-button" onClick={() => step(-1)}>Trước</button>
        <button className="secondary-button" onClick={() => step(1)}>Sau</button></>}
    </div>}
    {!id && <>
      {!!people.length && <><h3>Người dùng</h3><ul className="message-search-results">{people.map(person => <li key={person.id}>
        <button className="secondary-button" onClick={() => onPerson?.(person)}>{person.display_name} · @{person.username}</button>
      </li>)}</ul></>}
      {!!groups.length && <><h3>Nhóm</h3><ul className="message-search-results">{groups.map(group => <li key={group.id}>
        <button className="secondary-button" onClick={() => onConversation?.(group.id)}>{group.name}</button>
      </li>)}</ul></>}
      {!!documents.length && <><h3>Tài liệu</h3><ul className="message-search-results">{documents.map(item =>
        <li key={item.id}><button className="secondary-button" onClick={() => { onClose(); onLocate(item.id, item.conversationId) }}>
          {item.attachments.filter(file => !file.deleted_at && foldSearch(file.original_filename).includes(foldSearch(submitted.query)))
            .map(file => <span key={file.id}><Highlight value={file.original_filename} term={submitted.query} /></span>)}
        </button></li>)}</ul></>}
      {!!results.length && <h3>Tin nhắn</h3>}
    </>}
    <ul className="message-search-results">{results.map(result)}</ul>
    {cursor && <button className="secondary-button" disabled={status === 'pending'}
      onClick={() => { void find(submitted, cursor) }}>Tìm trong tin cũ hơn</button>}
    </>}
  </GroupDialog>
}
