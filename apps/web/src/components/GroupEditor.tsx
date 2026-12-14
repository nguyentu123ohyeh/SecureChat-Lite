import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Check, Plus, Search, X } from 'lucide-react'
import { searchPeople } from '../services/chat'
import type { Person } from '../services/chat'
import { addGroupMember, createGroup, groupError, updateGroup, uploadGroupAvatar } from '../services/groups'
import type { GroupDetails } from '../services/groups'
import { Avatar } from './Avatar'
import { GroupDialog } from './GroupDialog'

type Mode = { kind: 'create' } | { kind: 'edit' | 'add'; group: GroupDetails }
const title = { create: 'Tạo nhóm', edit: 'Chỉnh sửa nhóm', add: 'Thêm thành viên' }

interface Props {
  mode: Mode
  onClose: () => void
  onDone: (group: GroupDetails) => void
  handleAuthError: (error: unknown) => boolean
}

export function GroupEditor({ mode, onClose, onDone, handleAuthError }: Props) {
  const group = 'group' in mode ? mode.group : null
  const [name, setName] = useState(group?.name ?? '')
  const [description, setDescription] = useState(group?.description ?? '')
  const [avatar, setAvatar] = useState<File>()
  const [selection, setSelection] = useState<Person[]>([])
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<Person[]>([])
  const [searchError, setSearchError] = useState('')
  const [searching, setSearching] = useState(false)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const term = query.trim()

  useEffect(() => {
    setResults([])
    setSearchError('')
    setSearching(Boolean(term))
    if (!term) return
    const controller = new AbortController()
    const timer = window.setTimeout(async () => {
      try {
        const people = await searchPeople(term, controller.signal)
        if (!controller.signal.aborted) setResults(people)
      } catch (cause) {
        if (!controller.signal.aborted && !handleAuthError(cause)) setSearchError(groupError(cause))
      } finally {
        if (!controller.signal.aborted) setSearching(false)
      }
    }, 200)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [term, handleAuthError])

  const excluded = new Set(group?.members.map(member => member.user.id))
  const candidates = results.filter(person => !excluded.has(person.id))

  function pick(person: Person) {
    setSelection(current => {
      if (current.some(item => item.id === person.id)) return current.filter(item => item.id !== person.id)
      return mode.kind === 'add' ? [person] : [...current, person]
    })
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending || (mode.kind === 'add' ? !selection.length : !name.trim())) return
    setPending(true)
    setError('')
    try {
      const result = mode.kind === 'create'
        ? await createGroup(name.trim(), description.trim(), selection.map(person => person.id))
        : mode.kind === 'edit'
          ? await updateGroup(mode.group.id, name.trim(), description.trim())
          : await addGroupMember(mode.group.id, selection[0].id)
      onDone(avatar && mode.kind === 'edit' ? await uploadGroupAvatar(result.id, avatar) : result)
    } catch (cause) {
      if (!handleAuthError(cause)) setError(groupError(cause))
    } finally {
      setPending(false)
    }
  }

  return (
    <GroupDialog title={title[mode.kind]} pending={pending} onClose={onClose}>
      <form onSubmit={submit} aria-busy={pending}>
        <fieldset disabled={pending}>
          {mode.kind !== 'add' && <>
            <label htmlFor="group-name">Tên nhóm</label>
            <input id="group-name" value={name} onChange={event => setName(event.target.value)} maxLength={100} required />
            <label htmlFor="group-description">Mô tả</label>
            <textarea id="group-description" value={description} onChange={event => setDescription(event.target.value)}
              rows={3} maxLength={1000} />
          </>}
          {mode.kind === 'edit' && <>
            <label htmlFor="group-avatar">Thay ảnh đại diện nhóm</label>
            <input id="group-avatar" type="file" accept="image/png,image/jpeg,image/webp"
              onChange={event => setAvatar(event.target.files?.[0])} />
          </>}
          {mode.kind !== 'edit' && <>
            <label htmlFor="group-user-search">Tìm nhân viên</label>
            <div className="search-field">
              <Search size={16} aria-hidden="true" />
              <input type="search" id="group-user-search" value={query} maxLength={100}
                onChange={event => setQuery(event.target.value)}
                onKeyDown={event => { if (event.key === 'Enter') event.preventDefault() }} />
            </div>
            {!!selection.length && <ul className="group-selection" aria-label="Đã chọn">
              {selection.map(person => <li key={person.id}>
                <button type="button" onClick={() => pick(person)} aria-label={`Bỏ chọn @${person.username}`}>
                  {person.display_name}<X size={13} aria-hidden="true" />
                </button>
              </li>)}
            </ul>}
            {searching && <p className="group-dialog-note" role="status">Đang tìm nhân viên…</p>}
            {searchError && <p role="alert" className="form-error">{searchError}</p>}
            {term && !searching && !searchError && (!candidates.length
              ? <p className="group-dialog-note" role="status">Không tìm thấy nhân viên phù hợp.</p>
              : <ul className="group-person-results" aria-label="Kết quả tìm nhân viên">
                {candidates.map(person => {
                  const picked = selection.some(item => item.id === person.id)
                  return <li key={person.id}>
                    <button type="button" className="conversation" onClick={() => pick(person)} aria-pressed={picked}>
                      <Avatar name={person.display_name} />
                      <span className="conversation-content">
                        <span className="conversation-title"><strong>{person.display_name}</strong></span>
                        <span className="conversation-preview"><span>@{person.username}</span></span>
                      </span>
                      {picked ? <Check size={17} aria-hidden="true" /> : <Plus size={17} aria-hidden="true" />}
                    </button>
                  </li>
                })}
              </ul>)}
          </>}
        </fieldset>
        {error && <p className="form-error" role="alert">{error}</p>}
        <footer>
          <button type="button" className="secondary-button" onClick={onClose} disabled={pending}>Hủy</button>
          <button className="primary-button" disabled={pending || (mode.kind === 'add' ? !selection.length : !name.trim())}>
            {pending ? 'Đang lưu…' : mode.kind === 'edit' ? 'Lưu thay đổi' : title[mode.kind]}
          </button>
        </footer>
      </form>
    </GroupDialog>
  )
}
