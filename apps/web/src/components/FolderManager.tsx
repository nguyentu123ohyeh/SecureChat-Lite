import { ArrowDown, ArrowUp, Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import type { Conversation } from '../types/chat'
import { createFolder, deleteFolder, linkFolder, orderFolders, renameFolder, updateFolderMemberships, type Folder, type FolderIconName } from '../services/organization'
import { GroupDialog } from './GroupDialog'
import { FolderIcon, folderIconLabels } from './FolderIcon'

export function FolderManager({ folders, conversations, unread, onClose, onChange, onAuthError }: {
  folders: Folder[]; conversations: Conversation[]; onClose: () => void; onChange: () => void; onAuthError: (error: unknown) => boolean
  unread: ReadonlyMap<string, number>
}) {
  const [editing, setEditing] = useState('')
  const [name, setName] = useState('')
  const [icon, setIcon] = useState<FolderIconName>('folder')
  const [changes, setChanges] = useState<Map<string, boolean> | null>(null)
  const [onlyLinked, setOnlyLinked] = useState(false)
  const [query, setQuery] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const folder = folders.find(item => item.id === editing)
  const linked = new Set(folder?.conversation_ids)

  function selectFolder(item?: Folder) {
    setEditing(item?.id ?? '')
    setName(item?.name ?? '')
    setIcon(item?.icon ?? 'folder')
    setChanges(null)
    setOnlyLinked(false)
    setQuery('')
    setError('')
  }

  async function save(action: () => Promise<Response>, done?: () => void) {
    if (pending) return
    setPending(true)
    setError('')
    try { await action(); onChange(); done?.() }
    catch (failure) {
      if (!onAuthError(failure)) setError('Không thể cập nhật thư mục. Hãy tải lại danh sách và thử lại.')
      onChange()
    } finally { setPending(false) }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!name.trim()) return
    void save(() => folder ? renameFolder(folder.id, name.trim(), icon) : createFolder(name.trim(), icon), () => {
      if (!folder) selectFolder()
    })
  }

  function move(index: number, delta: number) {
    const ids = folders.map(item => item.id)
    const target = index + delta
    if (target < 0 || target >= ids.length) return
    const current = ids[index]
    ids[index] = ids[target]
    ids[target] = current
    void save(() => orderFolders(ids))
  }

  return <GroupDialog title="Thư mục cá nhân" pending={pending} onClose={onClose}>
    <div className="organization-form">
      {error && <p className="form-error" role="alert">{error}</p>}
      <ul className="organization-list">
        {folders.map((item, index) => <li key={item.id}>
          <button className="secondary-button organization-name" type="button" aria-pressed={item.id === editing}
            disabled={pending} onClick={() => selectFolder(item)}><FolderIcon name={item.icon} />{item.name}</button>
          <button className="icon-button" type="button" disabled={pending || index === 0}
            aria-label={`Đưa ${item.name} lên`} onClick={() => move(index, -1)}><ArrowUp size={16} /></button>
          <button className="icon-button" type="button" disabled={pending || index === folders.length - 1}
            aria-label={`Đưa ${item.name} xuống`} onClick={() => move(index, 1)}><ArrowDown size={16} /></button>
          <button className="icon-button" type="button" aria-label={`Xóa thư mục ${item.name}`} disabled={pending}
            onClick={() => {
              if (window.confirm(`Xóa thư mục “${item.name}”? Các hội thoại trong thư mục vẫn được giữ.`))
                void save(() => deleteFolder(item.id), () => { if (editing === item.id) selectFolder() })
            }}><Trash2 size={16} /></button>
          <small className="folder-totals">{item.conversation_ids.length} hội thoại · {unread.get(item.id) ?? 0} chưa đọc</small>
        </li>)}
      </ul>
      <form className="organization-form" onSubmit={submit}>
        <label>Tên thư mục<input maxLength={100} required value={name} onChange={event => setName(event.target.value)} /></label>
        <label>Biểu tượng<select value={icon} onChange={event => setIcon(event.target.value as FolderIconName)}>
          {Object.entries(folderIconLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></label>
        <div className="organization-actions">
          {folder && <button className="secondary-button" type="button" disabled={pending} onClick={() => selectFolder()}>Thư mục mới</button>}
          <button className="primary-button" disabled={pending || !name.trim()}>{folder ? 'Đổi tên' : 'Tạo thư mục'}</button>
        </div>
      </form>
      {folder && <>
        <label>Tìm hội thoại để phân loại<input type="search" value={query} onChange={event => setQuery(event.target.value)} /></label>
        <div className="organization-actions">
          <button type="button" className="secondary-button" aria-pressed={onlyLinked}
            onClick={() => setOnlyLinked(value => !value)}>Đang trong thư mục</button>
          {changes ? <>
            <button type="button" className="secondary-button" disabled={pending} onClick={() => setChanges(null)}>Hủy chọn</button>
            <button type="button" className="primary-button" disabled={pending || !changes.size} onClick={() => {
              const items = [...changes]
              void save(() => updateFolderMemberships(folder.id, items.filter(([, value]) => value).map(([id]) => id),
                items.filter(([, value]) => !value).map(([id]) => id)), () => setChanges(null))
            }}>Lưu thay đổi ({changes.size})</button>
          </> : <button type="button" className="secondary-button" onClick={() => setChanges(new Map())}>Chọn nhiều</button>}
        </div>
        <ul className="organization-list folder-conversations">
          {conversations.filter(item => (!onlyLinked || linked.has(item.id)) && item.name.toLocaleLowerCase('vi').includes(query.trim().toLocaleLowerCase('vi')))
            .map(item => <li key={item.id}>
              <label><input type="checkbox" checked={changes?.get(item.id) ?? linked.has(item.id)} disabled={pending}
                onChange={event => {
                  const checked = event.target.checked
                  if (!changes) { void save(() => linkFolder(folder.id, item.id, checked)); return }
                  const next = new Map(changes)
                  if (checked === linked.has(item.id)) next.delete(item.id)
                  else next.set(item.id, checked)
                  setChanges(next)
                }} />{item.name}</label>
            </li>)}
        </ul>
      </>}
    </div>
  </GroupDialog>
}
