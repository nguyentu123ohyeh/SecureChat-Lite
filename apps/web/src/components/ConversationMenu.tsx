import { Archive, ArchiveRestore, ArrowLeft, Bell, BellOff, Check, CheckCheck, ChevronRight, ExternalLink, FolderMinus, FolderPlus, ListChecks, LogOut, Mail, Pin, PinOff } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { isMuted, type ConversationPreference, type PreferenceChange } from '../services/chat'
import { getGroup, groupError, leaveGroup } from '../services/groups'
import { createFolder, updateFolderMemberships, type Folder } from '../services/organization'
import type { Conversation } from '../types/chat'
import type { ConversationAnchor } from './ConversationSection'
import { FolderIcon } from './FolderIcon'
import { GroupDialog } from './GroupDialog'

interface Props {
  chat?: Conversation
  ids: string[]
  preference?: ConversationPreference
  saved: boolean
  anchor?: ConversationAnchor
  folders: Folder[]
  available: boolean
  currentFolder?: Folder
  onClose: () => void
  onSelect: () => void
  onPreference: (id: string, change: PreferenceChange) => Promise<void>
  onRead: (id: string) => Promise<void>
  onFoldersChanged: () => void
  onLeft: () => void
  onAuthError: (error: unknown) => boolean
}

export function ConversationMenu(props: Props) {
  const { chat, ids, preference, saved, anchor, folders, available, currentFolder } = props
  const [view, setView] = useState<'actions' | 'folders' | 'new' | 'leave'>(chat ? 'actions' : 'folders')
  const [name, setName] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [canLeave, setCanLeave] = useState(false)
  const [sideAnchor, setSideAnchor] = useState<ConversationAnchor>()
  const first = useRef<HTMLButtonElement>(null)
  const input = useRef<HTMLInputElement>(null)
  const focusOnChange = useRef(false)
  const groupId = chat?.kind === 'group' && !saved ? chat.id : undefined

  useEffect(() => {
    if (!groupId) return
    const controller = new AbortController()
    void getGroup(groupId, controller.signal).then(group => setCanLeave(group.my_role !== 'owner'), () => {})
    return () => controller.abort()
  }, [groupId])

  useEffect(() => {
    if (focusOnChange.current) (view === 'new' ? input.current : first.current)?.focus({ preventScroll: true })
  }, [view])

  function show(next: typeof view) {
    focusOnChange.current = true
    if (next === 'actions') setSideAnchor(undefined)
    setError('')
    setView(next)
  }

  function showFolders(trigger: HTMLButtonElement) {
    if (anchor && matchMedia('(min-width: 681px)').matches) {
      const bounds = trigger.closest('dialog')?.getBoundingClientRect()
      if (bounds) {
        const x = window.innerWidth - bounds.right >= 252 ? bounds.right + 4 : Math.max(8, bounds.left - 248)
        setSideAnchor({ ...anchor, x, y: bounds.top })
      }
    }
    show('folders')
  }

  async function perform(action: () => Promise<unknown>, done: () => void, group = false) {
    if (pending) return
    setPending(true)
    setError('')
    try { await action(); done() }
    catch (failure) {
      if (!props.onAuthError(failure)) setError(group ? groupError(failure) : 'Không thể lưu thay đổi. Vui lòng thử lại.')
    } finally { setPending(false) }
  }

  function change(fields: PreferenceChange) {
    if (chat) void perform(() => props.onPreference(chat.id, fields), props.onClose)
  }

  function folderUpdate(folder: Folder, add: string[], remove: string[], close = false) {
    void perform(() => updateFolderMemberships(folder.id, add, remove), () => {
      props.onFoldersChanged()
      if (close) props.onClose()
    })
  }

  function create(event: FormEvent) {
    event.preventDefault()
    if (name.trim()) void perform(() => createFolder(name.trim(), undefined, ids), () => {
      props.onFoldersChanged()
      props.onClose()
    })
  }

  const unread = preference?.unread || Boolean(chat?.unreadCount)
  const title = view === 'new' ? 'Tạo thư mục mới' : view === 'folders' ? 'Thêm vào thư mục'
    : view === 'leave' ? 'Xác nhận rời nhóm' : 'Thao tác hội thoại'

  return <GroupDialog title={title} pending={pending} anchor={sideAnchor ?? anchor} onClose={props.onClose}>
    <div className="message-actions conversation-actions" onKeyDown={event => {
      if (event.key === 'ArrowLeft' && (view === 'folders' || view === 'leave') && chat) { event.preventDefault(); show('actions') }
    }}>
      {error && <p role="alert" className="form-error">{error}</p>}
      {view === 'actions' && chat && <>
        <button ref={first} type="button" disabled={pending} className="conversation-new-window"
          onClick={() => { window.open(`/?chat=${encodeURIComponent(chat.id)}`, '_blank', 'noopener'); props.onClose() }}>
          <ExternalLink />Mở trong cửa sổ mới
        </button>
        {!saved && <button type="button" disabled={pending} onClick={() => change({ archived: !preference?.archived })}>
          {preference?.archived ? <ArchiveRestore /> : <Archive />}{preference?.archived ? 'Bỏ lưu trữ' : 'Lưu trữ'}
        </button>}
        <button type="button" disabled={pending} onClick={() => change({ pinned: !preference?.pinned_at })}>
          {preference?.pinned_at ? <PinOff /> : <Pin />}{preference?.pinned_at ? 'Bỏ ghim hội thoại' : 'Ghim hội thoại'}
        </button>
        {!saved && <button type="button" disabled={pending} onClick={() => change({ muted: !isMuted(preference) })}>
          {isMuted(preference) ? <Bell /> : <BellOff />}{isMuted(preference) ? 'Bật thông báo' : 'Tắt thông báo'}
        </button>}
        <button type="button" disabled={pending} onClick={() => unread
          ? void perform(() => props.onRead(chat.id), props.onClose) : change({ unread: true })}>
          {unread ? <CheckCheck /> : <Mail />}{unread ? 'Đánh dấu đã đọc' : 'Đánh dấu chưa đọc'}
        </button>
        {available && <button type="button" disabled={pending} onClick={event => showFolders(event.currentTarget)}
          onKeyDown={event => { if (event.key === 'ArrowRight') { event.preventDefault(); showFolders(event.currentTarget) } }}>
          <FolderPlus />Thêm vào thư mục<ChevronRight className="conversation-submenu-arrow" />
        </button>}
        {currentFolder?.conversation_ids.includes(chat.id) && <button type="button" disabled={pending}
          onClick={() => folderUpdate(currentFolder, [], ids, true)}><FolderMinus />Bỏ khỏi thư mục hiện tại</button>}
        <button type="button" disabled={pending} onClick={props.onSelect}><ListChecks />Chọn nhiều hội thoại</button>
        {canLeave && <button type="button" disabled={pending} className="message-danger"
          onClick={() => show('leave')}><LogOut />Rời nhóm</button>}
      </>}
      {view === 'folders' && <>
        {chat && <button ref={first} type="button" disabled={pending} onClick={() => show('actions')}><ArrowLeft />Thao tác hội thoại</button>}
        {folders.map(folder => {
          const missing = ids.filter(id => !folder.conversation_ids.includes(id))
          return <button key={folder.id} type="button" disabled={pending} aria-pressed={!missing.length}
            title={folder.name} onClick={() => folderUpdate(folder, missing, missing.length ? [] : ids, !chat)}>
            <FolderIcon name={folder.icon} /><span className="conversation-menu-folder">{folder.name}</span>{!missing.length && <Check />}
          </button>
        })}
        <button type="button" disabled={pending} onClick={() => show('new')}><FolderPlus />Tạo thư mục mới</button>
      </>}
      {view === 'new' && <form className="organization-form" onSubmit={create}>
        <label>Tên thư mục<input ref={input} value={name} maxLength={100} required disabled={pending}
          onChange={event => setName(event.target.value)} /></label>
        <button type="submit" disabled={pending || !name.trim()}>Tạo và thêm ({ids.length})</button>
        <button type="button" disabled={pending} onClick={() => show('folders')}><ArrowLeft />Về danh sách thư mục</button>
      </form>}
      {view === 'leave' && chat && <>
        <p>Rời nhóm “{chat.name}”? Quyền truy cập nhóm sẽ kết thúc.</p>
        <button ref={first} type="button" disabled={pending} onClick={() => show('actions')}>Hủy</button>
        <button type="button" className="message-danger" disabled={pending}
          onClick={() => { void perform(() => leaveGroup(chat.id), props.onLeft, true) }}>Xác nhận rời nhóm</button>
      </>}
    </div>
  </GroupDialog>
}
