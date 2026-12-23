import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { KeyboardEvent, PointerEvent } from 'react'
import {
  Archive, ArrowLeft, Bell, Bookmark, Building2, ChevronDown, FileText, FolderPlus, FolderSearch, LogOut, Menu, MessageSquare, MoreHorizontal, PanelLeft, Pin, Plus, Search, Settings, ShieldCheck, UserRound, UsersRound, X,
} from 'lucide-react'
import { Avatar } from '../components/Avatar'
import { AppOptions, clearDeviceNotifications, syncBadge, useWaitingUpdate } from '../components/AppOptions'
import { Brand } from '../components/Brand'
import { ChatComposer } from '../components/ChatComposer'
import { ChatThread } from '../components/ChatThread'
import { ConversationInfo, presenceLabels } from '../components/ConversationInfo'
import { ConversationNotifications } from '../components/ConversationNotifications'
import { ConversationSection, type ConversationAnchor } from '../components/ConversationSection'
import { ConversationMenu } from '../components/ConversationMenu'
import { FolderIcon } from '../components/FolderIcon'
import { DepartmentRoster } from '../components/DepartmentRoster'
import { FolderManager } from '../components/FolderManager'
import { GroupEditor } from '../components/GroupEditor'
import { GroupInfoPanel } from '../components/GroupInfoPanel'
import { MessageTimeline } from '../components/MessageTimeline'
import { MessageSearch, foldSearch } from '../components/MessageSearch'
import { GroupDialog } from '../components/GroupDialog'
import { PasswordDialog } from '../components/PasswordDialog'
import { SessionDevices } from '../components/SessionDevices'
import { DeviceVerification } from '../components/DeviceVerification'
import { ProfileDialog } from '../components/ProfileDialog'
import { AppLockSettings } from '../components/AppLockView'
import { ThemeButton } from '../components/ThemeButton'
import type { ThemeControls } from '../components/ThemeButton'
import { useChat } from '../hooks/useChat'
import type { AppLock } from '../hooks/useAppLock'
import { useNotificationSound } from '../hooks/useNotificationSound'
import { useOrganization } from '../hooks/useOrganization'
import { logout } from '../services/auth'
import { getPreferences, getPresence, isMuted, markRead, savedConversation, setPreference } from '../services/chat'
import type { ConversationPreference, PreferenceChange } from '../services/chat'
import { groupConversation } from '../services/groups'
import { pruneDrafts } from '../services/drafts'
import type { Account, Conversation } from '../types/chat'
import '../styles/chat.css'
import '../styles/groups.css'
import '../styles/workspace.css'
import '../styles/messaging.css'
import '../styles/organization.css'

interface Props extends ThemeControls {
  account: Account
  onLogout: () => void
  onProfileChange: () => void
  appLock: AppLock
}

const smallScreen = '(max-width: 680px)'
const defaultSidebarWidth = 324
const directoryFilters = { all: 'Tất cả', direct: 'Cá nhân', group: 'Nhóm', archive: 'Lưu trữ' } as const
const conversationId = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i

function requestedId(key: 'chat' | 'message') {
  const id = new URL(location.href).searchParams.get(key)
  return id && conversationId.test(id) ? id : null
}

export function ChatLayout({ account, onLogout, onProfileChange, appLock, theme, toggleTheme }: Props) {
  const [query, setQuery] = useState('')
  const [selectedId, setSelectedId] = useState(() => requestedId('chat'))
  const [requestedMessage, setRequestedMessage] = useState(() => requestedId('message'))
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [signingOut, setSigningOut] = useState(false)
  const [error, setError] = useState('')
  const [openingPerson, setOpeningPerson] = useState<string | null>(null)
  const [openError, setOpenError] = useState('')
  const [creatingGroup, setCreatingGroup] = useState(false)
  const [changingPassword, setChangingPassword] = useState(false)
  const [deviceSettings, setDeviceSettings] = useState(false)
  const [verificationOpen, setVerificationOpen] = useState(false)
  const [loginRevision, setLoginRevision] = useState(0)
  const [loginNotice, setLoginNotice] = useState(false)
  const [profileSettings, setProfileSettings] = useState(false)
  const [lockSettings, setLockSettings] = useState(false)
  const [searchingMessages, setSearchingMessages] = useState(false)
  const [appOptions, setAppOptions] = useState(false)
  const waitingUpdate = useWaitingUpdate()
  const [globalSearch, setGlobalSearch] = useState(false)
  const [library, setLibrary] = useState<'document' | 'pins'>()
  const [conversationOptions, setConversationOptions] = useState(false)
  const directoryKey = `securechat-directory:${account.id}`
  const [directoryFilter, setDirectoryFilter] = useState(() => {
    try { return localStorage.getItem(directoryKey) ?? 'all' } catch { return 'all' }
  })
  const [manageFolders, setManageFolders] = useState(false)
  const [rowMenu, setRowMenu] = useState<{ id: string; anchor: ConversationAnchor }>()
  const [selection, setSelection] = useState<Set<string> | null>(null)
  const [selectionFolders, setSelectionFolders] = useState(false)
  const [bulkPending, setBulkPending] = useState(false)
  const [compactFolders, setCompactFolders] = useState(false)
  const filterBar = useRef<HTMLDivElement>(null)
  const [roster, setRoster] = useState<string>()
  const [saved, setSaved] = useState<string>()
  const [preferences, setPreferences] = useState<Record<string, ConversationPreference>>({})
  const [preferencesReady, setPreferencesReady] = useState(false)
  const [preferencesVersion, setPreferencesVersion] = useState(0)
  const [settingsError, setSettingsError] = useState('')
  const [online, setOnline] = useState<{ id: string; value: Conversation['presence'] }>()
  const [sidebarWidth, setSidebarWidth] = useState<number>()
  const workspace = useRef<HTMLElement>(null)
  const drag = useRef<{ x: number; width: number }>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const lastConversationButton = useRef<HTMLButtonElement>(null)
  const searchInput = useRef<HTMLInputElement>(null)
  const accountMenu = useRef<HTMLDetailsElement>(null)
  const chat = useChat(query.trim(), onLogout)
  useEffect(() => chat.socket.subscribe(event => {
    if (event.type === 'login.notice') {
      setLoginRevision(value => value + 1)
      setLoginNotice(true)
    }
  }), [chat.socket.subscribe])
  const organization = useOrganization(chat.socket.version, chat.socket.subscribe, chat.handleAuthError)
  useNotificationSound(account.id, chat.socket.subscribe, preferencesReady ? preferences : null)
  const { conversations, refresh } = chat
  const menuChat = conversations.find(item => item.id === rowMenu?.id)
  const selectedChats = conversations.filter(item => selection?.has(item.id))
  const activeFolder = organization.catalog.folders.find(item => `folder:${item.id}` === directoryFilter)
  const activeDepartment = organization.catalog.departments.find(item => `department:${item.id}` === directoryFilter)
  const activeOrganization = activeFolder ?? activeDepartment
  const filteredIds = activeOrganization ? new Set(activeOrganization.conversation_ids) : null
  const builtinFilter = Object.hasOwn(directoryFilters, directoryFilter) ? directoryFilter : 'all'
  const folderBadges = useMemo(() => {
    const unread = new Map(conversations.map(item => [item.id, preferences[item.id]?.archived ? 0 : preferences[item.id]?.unread
      ? Math.max(item.unreadCount ?? 0, 1) : item.unreadCount ?? 0]))
    return new Map([...organization.catalog.departments, ...organization.catalog.folders].map(item => [item.id,
      [...new Set(item.conversation_ids)].reduce((total, id) => total + (unread.get(id) ?? 0), 0)]))
  }, [conversations, preferences, organization.catalog])
  const activeRoster = organization.catalog.departments.find(item => item.id === roster && item.role === 'manager')

  function chooseDirectory(filter: string) {
    setDirectoryFilter(filter)
    try { localStorage.setItem(directoryKey, filter) } catch { /* Storage may be unavailable in private mode. */ }
  }

  useEffect(() => {
    const rail = filterBar.current
    const tab = rail?.querySelector<HTMLButtonElement>('[aria-pressed="true"]')
    if (!rail || !tab) return
    if (matchMedia(smallScreen).matches) {
      const start = tab.getBoundingClientRect().left - rail.getBoundingClientRect().left + rail.scrollLeft
      if (start < rail.scrollLeft) rail.scrollLeft = start
      else if (start + tab.offsetWidth > rail.scrollLeft + rail.clientWidth) rail.scrollLeft = start + tab.offsetWidth - rail.clientWidth
    }
  }, [directoryFilter, organization.catalog])

  useEffect(() => {
    if (organization.available && !activeOrganization && !Object.hasOwn(directoryFilters, directoryFilter)) {
      chooseDirectory('all')
    }
  }, [activeOrganization, directoryFilter, organization.available])
  const selected = conversations.find(item => item.id === selectedId)
  const activeId = selected?.id
  const search = foldSearch(query.trim())
  const visible = conversations.filter(item =>
    (search ? foldSearch(`${item.name} ${item.lastMessage?.text ?? ''}`).includes(search) || item.username?.includes(search)
      : filteredIds ? filteredIds.has(item.id) && !preferences[item.id]?.archived
        : Boolean(preferences[item.id]?.archived) === (builtinFilter === 'archive')
          && (builtinFilter === 'all' || builtinFilter === 'archive' || item.kind === builtinFilter)))
  const pinned = visible.filter(item => preferences[item.id]?.pinned_at)
    .sort((left, right) => (preferences[right.id].pinned_at ?? '').localeCompare(preferences[left.id].pinned_at ?? ''))
  const regular = visible.filter(item => !preferences[item.id]?.pinned_at)
  const presence = online?.id === activeId ? online?.value : undefined
  const navigate = useCallback((id: string | null, replace = false, message?: string | null) => {
    const url = new URL(location.href)
    if (id) url.searchParams.set('chat', id)
    else url.searchParams.delete('chat')
    if (id && message) url.searchParams.set('message', message)
    else url.searchParams.delete('message')
    if (url.href !== location.href) {
      if (replace) history.replaceState(null, '', url)
      else history.pushState(null, '', url)
    }
    setSearchingMessages(false)
    setLibrary(undefined)
    setConversationOptions(false)
    setSelectedId(id)
    setRequestedMessage(message ?? null)
  }, [])
  useEffect(() => {
    function openNotification(event: MessageEvent) {
      const payload = event.data
      if (payload?.type !== 'open-chat' || typeof payload.id !== 'string' || !conversationId.test(payload.id)) return
      const message = typeof payload.message === 'string' && conversationId.test(payload.message) ? payload.message : null
      navigate(payload.id, false, message)
      event.ports[0]?.postMessage(true)
    }
    navigator.serviceWorker?.addEventListener('message', openNotification)
    return () => navigator.serviceWorker?.removeEventListener('message', openNotification)
  }, [navigate])
  const located = useCallback(() => {
    const url = new URL(location.href)
    url.searchParams.delete('message')
    history.replaceState(null, '', url)
    setRequestedMessage(null)
  }, [])
  const accessLost = useCallback(() => {
    navigate(null, true)
    refresh()
  }, [navigate, refresh])

  useEffect(() => {
    if (selectedId && !activeId && !chat.loading && !chat.loadError) navigate(null, true)
  }, [selectedId, activeId, chat.loading, chat.loadError, navigate])

  useEffect(() => {
    function restoreChat() { navigate(requestedId('chat'), true, requestedId('message')) }
    window.addEventListener('popstate', restoreChat)
    return () => window.removeEventListener('popstate', restoreChat)
  }, [navigate])

  useEffect(() => {
    const controller = new AbortController()
    void getPreferences(controller.signal).then(items => {
      if (!controller.signal.aborted) { setPreferences(items); setPreferencesReady(true) }
    }, error => {
      if (!controller.signal.aborted) chat.handleAuthError(error)
    })
    return () => controller.abort()
  }, [preferencesVersion, chat.socket.version, chat.handleAuthError])

  useEffect(() => {
    const controller = new AbortController()
    void savedConversation(false, controller.signal).then(result => { if (result.id) setSaved(result.id) }, () => {})
    return () => controller.abort()
  }, [])

  useEffect(() => chat.socket.subscribe(event => {
    if (event.type === 'preferences.changed') setPreferencesVersion(version => version + 1)
  }), [chat.socket.subscribe])

  const direct = selected?.kind === 'direct'
  useEffect(() => {
    if (!direct || !activeId) return
    const controller = new AbortController()
    const poll = () => { void getPresence(activeId, controller.signal).then(value => {
      if (!controller.signal.aborted) setOnline({ id: activeId, value })
    }, () => {}) }
    poll()
    const unsubscribe = chat.socket.subscribe(event => {
      if (event.type === 'presence.changed' && event.conversation_id === activeId) {
        setOnline(undefined)
        poll()
      }
    })
    const timer = window.setInterval(poll, 12000)
    return () => { window.clearInterval(timer); controller.abort(); unsubscribe() }
  }, [activeId, direct, chat.socket.subscribe])

  useEffect(() => {
    const resume = () => {
      if (document.visibilityState === 'visible') refresh()
    }
    document.addEventListener('visibilitychange', resume)
    window.addEventListener('pageshow', resume)
    return () => {
      document.removeEventListener('visibilitychange', resume)
      window.removeEventListener('pageshow', resume)
    }
  }, [refresh])

  useEffect(() => {
    if (!chat.loading && !chat.loadError) {
      syncBadge(conversations.reduce((total, item) => total + (item.unreadCount ?? 0), 0))
    }
  }, [conversations, chat.loading, chat.loadError])

  useEffect(() => {
    if (!chat.loading && !chat.loadError) {
      pruneDrafts(new Set(conversations.map(item => `${account.id}:${item.membershipId ?? item.id}`)))
    }
  }, [account.id, chat.loading, chat.loadError, conversations])

  useEffect(() => {
    const viewport = window.visualViewport
    const element = workspace.current
    if (!viewport || !element) return
    let frame = 0
    let keyboardOpen = false
    let viewportWidth = viewport.width
    const update = () => {
      const editing = element.contains(document.activeElement) && document.activeElement?.matches('input, textarea')
      if (Math.abs(viewport.width - viewportWidth) > 40) keyboardOpen = false
      viewportWidth = viewport.width
      const reduced = document.documentElement.clientHeight - viewport.height > 100
      keyboardOpen = reduced && (Boolean(editing) || keyboardOpen)
      const usesVisualViewport = matchMedia(smallScreen).matches && Math.abs(viewport.scale - 1) < 0.02 && (editing || keyboardOpen)
      if (usesVisualViewport) {
        element.style.setProperty('--workspace-height', `${Math.round(viewport.height)}px`)
        element.style.setProperty('--viewport-offset', `${Math.max(0, Math.round(viewport.offsetTop))}px`)
        element.toggleAttribute('data-keyboard', keyboardOpen)
      } else {
        element.style.removeProperty('--workspace-height')
        element.style.removeProperty('--viewport-offset')
        element.removeAttribute('data-keyboard')
      }
    }
    const resize = () => { cancelAnimationFrame(frame); frame = requestAnimationFrame(update) }
    viewport.addEventListener('resize', resize)
    viewport.addEventListener('scroll', resize)
    window.addEventListener('resize', resize)
    element.addEventListener('focusin', resize)
    element.addEventListener('focusout', resize)
    resize()
    return () => {
      cancelAnimationFrame(frame)
      viewport.removeEventListener('resize', resize)
      viewport.removeEventListener('scroll', resize)
      window.removeEventListener('resize', resize)
      element.removeEventListener('focusin', resize)
      element.removeEventListener('focusout', resize)
    }
  }, [])

  useEffect(() => {
    if (!window.matchMedia(smallScreen).matches) return
    if (activeId) heading.current?.focus({ preventScroll: true })
    else if (lastConversationButton.current?.isConnected) lastConversationButton.current.focus()
    else if (lastConversationButton.current) searchInput.current?.focus()
  }, [activeId])

  function selectConversation(id: string, trigger: HTMLButtonElement) {
    lastConversationButton.current = trigger
    navigate(id, false, conversations.find(item => item.id === id)?.unreadMention)
  }

  async function showSaved() {
    try {
      const { id, membership_id: membershipId } = await savedConversation(true)
      if (!id) return
      setSaved(id)
      navigate(chat.rememberConversation({ id, kind: 'group', membershipId, memberCount: 1, name: 'Tin nhắn đã lưu' }))
    } catch (error) {
      if (!chat.handleAuthError(error)) setSettingsError('Không thể mở Tin nhắn đã lưu.')
    }
  }

  async function setting(key: 'pinned' | 'muted' | 'archived' | 'unread' | 'share_presence', value: boolean) {
    await updatePreference({ [key]: value })
  }

  async function updatePreference(fields: PreferenceChange) {
    if (!activeId) return
    try {
      await changePreference(activeId, fields)
      if (fields.archived || fields.unread) navigate(null, true)
    } catch (error) {
      if (!chat.handleAuthError(error)) setSettingsError('Không thể cập nhật hội thoại.')
    }
  }

  async function changePreference(id: string, fields: PreferenceChange) {
    const result = await setPreference(id, fields)
    setPreferences(current => ({ ...current, [id]: result }))
  }

  async function markConversationRead(id: string) {
    const last = conversations.find(item => item.id === id)?.lastMessage?.id
    if (last) {
      await markRead(id, last)
      setPreferencesVersion(value => value + 1)
      refresh()
    } else await changePreference(id, { unread: false })
  }

  function closeRowMenu() {
    const trigger = rowMenu?.anchor.element
    setRowMenu(undefined)
    if (trigger?.isConnected) requestAnimationFrame(() => { if (trigger.isConnected) trigger.focus({ preventScroll: true }) })
  }

  function activateRow(id: string, trigger: HTMLButtonElement) {
    if (!selection) { selectConversation(id, trigger); return }
    if (bulkPending) return
    const next = new Set(selection)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setSelection(next)
  }

  async function runBulk(action: (item: Conversation) => Promise<void>) {
    if (bulkPending) return
    setBulkPending(true)
    setSettingsError('')
    const failed = new Set<string>()
    for (const item of selectedChats) {
      try { await action(item) }
      catch (failure) {
        if (chat.handleAuthError(failure)) break
        failed.add(item.id)
      }
    }
    if (failed.size) setSettingsError(`Chưa cập nhật được ${failed.size} hội thoại. Hãy thử lại.`)
    setSelection(failed.size ? failed : null)
    setBulkPending(false)
  }

  const notificationOptions = selected && selected.id !== saved
    ? <ConversationNotifications preference={preferences[selected.id]} direct={direct}
        onChange={fields => { void updatePreference(fields) }} /> : undefined
  const infoOptions = selected && <div className="conversation-info-options">
    {notificationOptions && <div className="conversation-info-notifications"><Bell size={17} aria-hidden="true" />{notificationOptions}</div>}
    <button type="button" onClick={() => setLibrary('document')}><FileText size={17} aria-hidden="true" /><span>Tệp chia sẻ</span><ChevronDown size={14} aria-hidden="true" /></button>
    <button type="button" onClick={() => setLibrary('pins')}><Pin size={17} aria-hidden="true" /><span>Tin nhắn đã ghim</span><ChevronDown size={14} aria-hidden="true" /></button>
  </div>

  function resizeSidebar(width: number) {
    const next = Math.min(Math.max(250, Math.round(width)), 440)
    workspace.current?.style.setProperty('--sidebar-width', `${next}px`)
    setSidebarWidth(next)
  }

  function closeAccountMenu() {
    if (!accountMenu.current) return
    accountMenu.current.open = false
    accountMenu.current.querySelector('summary')?.focus()
  }

  function startResize(event: PointerEvent<HTMLDivElement>) {
    if (event.button !== 0) return
    event.currentTarget.setPointerCapture(event.pointerId)
    drag.current = { x: event.clientX, width: event.currentTarget.previousElementSibling!.getBoundingClientRect().width }
  }

  function resizeWithKey(event: KeyboardEvent<HTMLDivElement>) {
    const width = event.currentTarget.previousElementSibling!.getBoundingClientRect().width
    if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      event.preventDefault()
      resizeSidebar(width + (event.key === 'ArrowLeft' ? -16 : 16))
    }
  }

  function showGroupEditor(trigger: HTMLButtonElement) {
    lastConversationButton.current = trigger
    setCreatingGroup(true)
  }

  async function openPerson(personId: string, trigger: HTMLButtonElement) {
    if (openingPerson) return
    setOpeningPerson(personId)
    setOpenError('')
    try {
      const id = await chat.startConversation(personId)
      setQuery('')
      selectConversation(id, trigger)
    } catch (error) {
      if (!chat.handleAuthError(error)) setOpenError('Không thể bắt đầu hội thoại với tài khoản này.')
    } finally {
      setOpeningPerson(null)
    }
  }

  async function signOut() {
    if (signingOut) return
    setSigningOut(true)
    setError('')
    try {
      await logout()
      void clearDeviceNotifications().catch(() => {})
      onLogout()
    } catch {
      setError('Không thể đăng xuất. Vui lòng thử lại.')
    } finally {
      setSigningOut(false)
    }
  }

  return (
    <main ref={workspace} className={`workspace${selected ? ' workspace-selected' : ''}${sidebarCollapsed ? ' sidebar-collapsed' : ''}`}>
      <aside id="conversation-sidebar" className={`sidebar folder-sidebar${compactFolders ? ' folder-sidebar-compact' : ''}`} aria-label="Hội thoại và tài khoản">
        <header className="sidebar-header directory-header">
          <h1 id="conversations-title" className="visually-hidden">Hội thoại</h1>
          <details ref={accountMenu} className="account-menu" onKeyDown={event => {
            if (event.key === 'Escape' && event.currentTarget.open) { event.preventDefault(); closeAccountMenu() }
          }}>
            <summary className="icon-button account-summary" aria-label="Menu tài khoản" title="Menu tài khoản"><Menu size={17} /></summary>
            <button className="account-drawer-dismiss" tabIndex={-1} type="button" aria-label="Đóng menu tài khoản" onClick={closeAccountMenu} />
            <div className="account-popover">
              <div className="account-drawer-header">
                <Brand />
                <button className="icon-button" type="button" aria-label="Đóng tài khoản" onClick={closeAccountMenu}><X size={18} /></button>
              </div>
              <div className="account-drawer-identity"><Avatar name={account.display_name} src={account.avatar_url ?? undefined} /><span><strong>{account.display_name}</strong><small>@{account.username}</small></span></div>
              <button type="button" onClick={() => { closeAccountMenu(); setProfileSettings(true) }}>Hồ sơ cá nhân</button>
              {account.role === 'admin' && <a href="#/admin/users"><ShieldCheck size={17} aria-hidden="true" /> Quản trị tài khoản</a>}
              {account.role === 'admin' && <a href="#/admin/departments"><Building2 size={17} aria-hidden="true" /> Quản trị phòng ban</a>}
              <button className="drawer-search" type="button" onClick={() => { closeAccountMenu(); setGlobalSearch(true) }}><FolderSearch size={17} />Tìm kiếm toàn hệ thống</button>
              <button className="drawer-collapse" type="button" onClick={() => { closeAccountMenu(); setSidebarCollapsed(true) }}><PanelLeft size={17} />Thu gọn thanh hội thoại</button>
              <div className="drawer-theme"><ThemeButton theme={theme} toggleTheme={toggleTheme} /></div>
              <button type="button" onClick={() => { closeAccountMenu(); setChangingPassword(true) }}>Đổi mật khẩu</button>
              <button type="button" onClick={() => { closeAccountMenu(); setDeviceSettings(true) }}>Thiết bị đăng nhập</button>
              <button type="button" onClick={() => { closeAccountMenu(); setVerificationOpen(true); setLoginNotice(false) }}>Xác thực thiết bị mới (Authenticator)</button>
              <button type="button" onClick={() => { closeAccountMenu(); setLockSettings(true) }}>Khóa ứng dụng</button>
              <button type="button" onClick={signOut} disabled={signingOut}><LogOut size={17} />{signingOut ? 'Đang đăng xuất…' : 'Đăng xuất'}</button>
              {error && <p className="form-error" role="alert">{error}</p>}
            </div>
          </details>
          <div className="directory-search-tools">
          <label className="search-field sidebar-search">
            <Search size={15} aria-hidden="true" />
            <input ref={searchInput} type="search" placeholder="Tìm hội thoại hoặc người"
              aria-label="Tìm hội thoại hoặc nhân viên" maxLength={100}
              value={query} onChange={event => { setQuery(event.target.value); setOpenError('') }} />
          </label>
          <button type="button" className="icon-button" aria-label="Tạo nhóm"
            title="Tạo nhóm" onClick={event => showGroupEditor(event.currentTarget)}>
            <Plus size={17} aria-hidden="true" />
          </button>
          </div>
        </header>
        <div ref={filterBar} className="directory-filter" aria-label="Lọc hội thoại">
          {(['all', 'direct', 'group'] as const).map(filter =>
            <button key={filter} type="button" title={directoryFilters[filter]} aria-pressed={!activeOrganization && builtinFilter === filter} onClick={() => chooseDirectory(filter)}>
              {filter === 'all' && <MessageSquare size={16} aria-hidden="true" className="directory-all-icon" />}
              {filter === 'direct' && <UserRound size={16} aria-hidden="true" />}
              {filter === 'group' && <UsersRound size={16} aria-hidden="true" />}
              <span className="directory-label">{directoryFilters[filter]}</span>
            </button>)}
          {organization.catalog.departments.map(item => <button key={item.id} type="button" title={item.name} aria-pressed={activeDepartment?.id === item.id}
            onClick={() => chooseDirectory(`department:${item.id}`)}>
            {item.avatar_url ? <span className="directory-department-avatar"><Avatar name={item.name} src={item.avatar_url} group /></span>
              : <Building2 size={16} aria-hidden="true" />}<span className="directory-label">{item.name}</span>
            {!!folderBadges.get(item.id) && <span className="unread-count">{folderBadges.get(item.id)}</span>}
          </button>)}
          {organization.catalog.folders.map(item => <button key={item.id} type="button" title={item.name} aria-pressed={activeFolder?.id === item.id}
            onClick={() => chooseDirectory(`folder:${item.id}`)}><FolderIcon name={item.icon} size={16} /><span className="directory-label">{item.name}</span>
            {!!folderBadges.get(item.id) && <span className="unread-count">{folderBadges.get(item.id)}</span>}
          </button>)}
          <button type="button" title="Hội thoại lưu trữ" aria-label="Hội thoại lưu trữ"
            aria-pressed={!activeOrganization && builtinFilter === 'archive'} onClick={() => chooseDirectory('archive')}>
            <Archive size={16} aria-hidden="true" /><span className="directory-label">{directoryFilters.archive}</span>
          </button>
          {organization.available && <button type="button" aria-label="Quản lý thư mục cá nhân" title="Quản lý thư mục cá nhân"
            onClick={() => setManageFolders(true)}><FolderPlus size={16} /><span className="directory-label desktop-folder-label">Quản lý</span></button>}
          <button type="button" className="folder-compact-toggle" aria-label="Thu gọn thanh thư mục" title="Thu gọn thanh thư mục"
            aria-pressed={compactFolders} onClick={() => setCompactFolders(value => !value)}><PanelLeft size={16} /></button>
        </div>
        <nav className="conversation-list" aria-labelledby="conversations-title">
          {loginNotice && <button type="button" className="secondary-button directory-update"
            onClick={() => { setLoginNotice(false); setVerificationOpen(true) }}>Có yêu cầu đăng nhập mới</button>}
          {selection && <div className="conversation-selection">
            <strong>{selectedChats.length} hội thoại đã chọn</strong>
            <button type="button" disabled={bulkPending} onClick={() => setSelection(null)}>Hủy</button>
            {organization.available && <button type="button" disabled={!selectedChats.length || bulkPending}
              onClick={() => setSelectionFolders(true)}>Thêm vào thư mục</button>}
            {selectedChats.some(item => item.id !== saved) && <>
              <button type="button" disabled={bulkPending} onClick={() => void runBulk(item => item.id === saved
                ? Promise.resolve() : changePreference(item.id, { archived: true }))}>Lưu trữ</button>
              <button type="button" disabled={bulkPending} onClick={() => void runBulk(item => item.id === saved
                ? Promise.resolve() : changePreference(item.id, { muted: true }))}>Tắt thông báo</button>
            </>}
            <button type="button" disabled={!selectedChats.length || bulkPending}
              onClick={() => void runBulk(item => markConversationRead(item.id))}>Đánh dấu đã đọc</button>
            <button type="button" disabled={!selectedChats.length || bulkPending}
              onClick={() => void runBulk(item => changePreference(item.id, { unread: true }))}>Đánh dấu chưa đọc</button>
          </div>}
          {organization.error && <button type="button" className="secondary-button" onClick={organization.refresh}>Tải lại thư mục</button>}
          {activeDepartment?.role === 'manager' && <button type="button" className="secondary-button"
            onClick={() => setRoster(activeDepartment.id)}>Thành viên phòng ban</button>}
          {waitingUpdate && <button className="secondary-button directory-update" type="button" onClick={() => setAppOptions(true)}>Có bản cập nhật</button>}
          {settingsError && <p className="form-error" role="alert">{settingsError}</p>}
          {chat.loadError ? <div className="sidebar-feedback">
            <p role="alert">{chat.loadError}</p>
            <button type="button" className="secondary-button" onClick={chat.refresh}>Thử lại</button>
          </div> : chat.loading ? <p className="sidebar-empty search-empty" role="status">Đang tải hội thoại…</p>
            : search && !visible.length ? <p className="sidebar-empty search-empty">Không tìm thấy hội thoại.</p> : (
            <>
              {!!pinned.length && <h2 className="visually-hidden">Đã ghim</h2>}
              <ConversationSection accountId={account.id} conversations={[...pinned, ...regular]} preferences={preferences}
                selectedId={selected?.id} savedId={saved} onSelect={activateRow} selection={selection}
                onMenu={(id, anchor) => { if (accountMenu.current) accountMenu.current.open = false; setRowMenu({ id, anchor }) }} />
              {!conversations.length && (
                <p className="sidebar-notice">Tìm nhân viên để bắt đầu chat cá nhân.</p>
              )}
            </>
          )}
          {search && <section className="conversation-section people-results" aria-labelledby="employee-results">
            <h2 id="employee-results"><UsersRound size={16} aria-hidden="true" /> Nhân viên</h2>
            {chat.searching && <p className="sidebar-empty" role="status">Đang tìm nhân viên…</p>}
            {chat.searchError && <p className="sidebar-empty" role="alert">{chat.searchError}</p>}
            {openError && <p className="sidebar-empty" role="alert">{openError}</p>}
            {!chat.searching && !chat.searchError && (chat.people.length ? <ul>
              {chat.people.map(person => <li key={person.id}>
                <button type="button" className="conversation" disabled={openingPerson !== null}
                  onClick={event => { void openPerson(person.id, event.currentTarget) }}>
                  <Avatar name={person.display_name} src={person.avatar_url ?? undefined} />
                  <span className="conversation-content">
                    <span className="conversation-title"><strong>{person.display_name}</strong></span>
                    <span className="conversation-preview"><span>@{person.username}</span></span>
                  </span>
                </button>
              </li>)}
            </ul> : <p className="sidebar-empty" role="status">Không tìm thấy nhân viên.</p>)}
          </section>}
        </nav>
        <footer className="account-footer">
          <div className="directory-footer-brand">
            <Brand />
            <button type="button" className="icon-button" title="Tin nhắn đã lưu" aria-label="Tin nhắn đã lưu"
              onClick={() => { void showSaved() }}><Bookmark size={15} /></button>
            <button type="button" className="icon-button" title="Tìm kiếm toàn hệ thống" aria-label="Tìm kiếm toàn hệ thống"
              onClick={() => setGlobalSearch(true)}><FolderSearch size={15} /></button>
            <button className="icon-button app-settings-button" aria-label="Ứng dụng và thông báo"
              title="Ứng dụng và thông báo" onClick={() => setAppOptions(true)}><Settings size={15} aria-hidden="true" /></button>
            <ThemeButton theme={theme} toggleTheme={toggleTheme} />
          </div>
        </footer>
        <nav className="mobile-nav" aria-label="Điều hướng trên điện thoại">
          <button type="button" aria-current={!appOptions && (!saved || selected?.id !== saved) ? 'page' : undefined}
            onClick={() => { setQuery(''); chooseDirectory('all') }}>
            <span className="mobile-nav-icon">
              <MessageSquare size={22} aria-hidden="true" />
              {conversations.some(item => item.unreadCount) && <span className="unread-count">
                {conversations.reduce((sum, item) => sum + (item.unreadCount ?? 0), 0)}
              </span>}
            </span>
            Hội thoại
          </button>
          <button type="button" aria-label="Tin nhắn đã lưu" aria-current={saved && selected?.id === saved ? 'page' : undefined}
            onClick={() => { void showSaved() }}><Bookmark size={22} aria-hidden="true" />Đã lưu</button>
          <button type="button" aria-label="Ứng dụng và thông báo" aria-current={appOptions ? 'page' : undefined}
            onClick={() => setAppOptions(true)}><Settings size={22} aria-hidden="true" />Cài đặt</button>
        </nav>
      </aside>
      <div className="sidebar-resizer" role="separator" tabIndex={0} aria-label="Độ rộng danh sách hội thoại"
        aria-orientation="vertical" aria-controls="conversation-sidebar" aria-valuemin={250} aria-valuemax={440}
        aria-valuenow={sidebarWidth ?? defaultSidebarWidth} onKeyDown={resizeWithKey} onPointerDown={startResize}
        onPointerMove={event => { if (drag.current) resizeSidebar(drag.current.width + event.clientX - drag.current.x) }}
        onLostPointerCapture={() => { drag.current = null }} />
      <section className="chat-panel" aria-labelledby="chat-title">
        <header className="chat-header">
          <button type="button" className="icon-button sidebar-toggle" aria-controls="conversation-sidebar"
            aria-expanded={!sidebarCollapsed} aria-label={sidebarCollapsed ? 'Mở thanh hội thoại' : 'Thu gọn thanh hội thoại'}
            onClick={() => setSidebarCollapsed(value => !value)}>
            <PanelLeft size={19} aria-hidden="true" />
          </button>
          {selected && (
            <button type="button" className="icon-button back-button"
              aria-label="Quay lại hội thoại" onClick={() => navigate(null, true)}>
              <ArrowLeft size={20} aria-hidden="true" />
            </button>
          )}
          {selected
            ? <Avatar name={selected.name} src={selected.avatarUrl} group={selected.kind === 'group'} saved={selected.id === saved} />
            : <span className="chat-header-icon"><MessageSquare size={18} aria-hidden="true" /></span>}
          <div className="chat-heading">
            <h2 ref={heading} id="chat-title" tabIndex={-1}>{selected
              ? <button className="chat-title-button" onClick={() => setConversationOptions(true)}>{selected.name}</button>
              : 'Tin nhắn'}</h2>
            {selected && <p className="chat-subtitle">
              {presence && <span className={`presence presence-${presence}`} aria-hidden="true" />}
              {presence ? presenceLabels[presence] : selected.kind === 'group'
                ? `${selected.memberCount} thành viên` : 'Chat cá nhân'}
            </p>}
          </div>
          {selected && <button type="button" className="icon-button" aria-label="Tìm trong hội thoại"
            title="Tìm trong hội thoại" onClick={() => setSearchingMessages(true)}><Search size={20} aria-hidden="true" /></button>}
          {selected?.kind === 'group' && selected.id !== saved ? <GroupInfoPanel key={selected.membershipId} conversation={selected}
            accountId={account.id} version={chat.socket.version} subscribe={chat.socket.subscribe}
            onChange={refresh} onAccessLost={accessLost} handleAuthError={chat.handleAuthError} options={infoOptions} />
            : <ConversationInfo key={selected?.id} conversation={selected} options={infoOptions} />}
          {selected && <button type="button" className="icon-button conversation-more" aria-label="Tùy chọn hội thoại"
            onClick={() => setConversationOptions(true)}><MoreHorizontal size={18} /></button>}
        </header>
        {selected ? <ChatThread key={selected.membershipId ?? selected.id} conversation={selected} accountId={account.id} {...chat.socket}
          onRefresh={chat.refresh} handleAuthError={chat.handleAuthError} searching={searchingMessages}
          onCloseSearch={() => setSearchingMessages(false)} library={library} onCloseLibrary={() => setLibrary(undefined)}
          saved={selected.id === saved} requestedMessage={requestedMessage} onLocated={located} viewer={account}
          muted={isMuted(preferences[selected.id])} /> : (
          <>
            <MessageTimeline accountId={account.id} />
            <ChatComposer />
          </>
        )}
      </section>
      {changingPassword && <PasswordDialog onClose={() => setChangingPassword(false)} onLogout={onLogout} />}
      {deviceSettings && <SessionDevices onClose={() => setDeviceSettings(false)} />}
      {verificationOpen && <DeviceVerification revision={loginRevision} onClose={() => setVerificationOpen(false)} />}
      {lockSettings && <AppLockSettings appLock={appLock} onClose={() => setLockSettings(false)} />}
      {profileSettings && <ProfileDialog onChange={onProfileChange}
        onClose={() => setProfileSettings(false)}
        onPassword={() => { setProfileSettings(false); setChangingPassword(true) }} />}
      {appOptions && <AppOptions accountId={account.id} theme={theme} toggleTheme={toggleTheme} onClose={() => setAppOptions(false)} />}
      {manageFolders && <FolderManager folders={organization.catalog.folders} conversations={conversations} unread={folderBadges}
        onClose={() => setManageFolders(false)} onChange={organization.refresh} onAuthError={chat.handleAuthError} />}
      {rowMenu && menuChat && <ConversationMenu key={menuChat.id} chat={menuChat} ids={[menuChat.id]}
        anchor={rowMenu.anchor} preference={preferences[menuChat.id]} saved={menuChat.id === saved}
        folders={organization.catalog.folders} available={organization.available} currentFolder={activeFolder}
        onAuthError={chat.handleAuthError} onClose={closeRowMenu} onFoldersChanged={organization.refresh}
        onPreference={changePreference} onRead={markConversationRead}
        onSelect={() => { closeRowMenu(); setSelection(new Set([menuChat.id])) }}
        onLeft={() => { closeRowMenu(); if (activeId === menuChat.id) navigate(null, true); refresh() }} />}
      {selectionFolders && <ConversationMenu ids={selectedChats.map(item => item.id)} saved={false}
        folders={organization.catalog.folders} available={organization.available}
        onAuthError={chat.handleAuthError} onClose={() => setSelectionFolders(false)}
        onFoldersChanged={() => { organization.refresh(); setSelection(null) }}
        onPreference={changePreference} onRead={markConversationRead} onLeft={refresh} onSelect={() => setSelectionFolders(false)} />}
      {activeRoster && <DepartmentRoster key={activeRoster.id} id={activeRoster.id} name={activeRoster.name}
        src={activeRoster.avatar_url} onChange={organization.refresh} onClose={() => setRoster(undefined)} />}
      {globalSearch && <MessageSearch conversations={conversations.filter(item => item.id !== saved)}
        onClose={() => setGlobalSearch(false)} onAuthError={chat.handleAuthError}
        onConversation={id => { setGlobalSearch(false); navigate(id) }}
        onPerson={person => { setGlobalSearch(false); void chat.startConversation(person.id).then(id => navigate(id), chat.handleAuthError) }}
        onLocate={(message, id) => { if (id) navigate(id, false, message) }} />}
      {conversationOptions && selected && <GroupDialog title={selected.name} pending={false} onClose={() => setConversationOptions(false)}>
        <div className="message-actions">
          <button className="secondary-button" onClick={() => { setConversationOptions(false); setLibrary('document') }}>Kho thông tin hội thoại</button>
          <button className="secondary-button" onClick={() => { void setting('pinned', !preferences[selected.id]?.pinned_at) }}>
            {preferences[selected.id]?.pinned_at ? 'Bỏ ghim hội thoại' : 'Ghim hội thoại'}
          </button>
          {notificationOptions}
          <button className="secondary-button" onClick={() => { void setting('archived', !preferences[selected.id]?.archived) }}>
            {preferences[selected.id]?.archived ? 'Đưa ra khỏi lưu trữ' : 'Lưu trữ hội thoại'}
          </button>
          <button className="secondary-button" onClick={() => { void setting('unread', true) }}>Đánh dấu chưa đọc</button>
        </div>
      </GroupDialog>}
      {creatingGroup && <GroupEditor mode={{ kind: 'create' }} onClose={() => setCreatingGroup(false)}
        handleAuthError={chat.handleAuthError} onDone={group => {
          setQuery('')
          navigate(chat.rememberConversation(groupConversation(group, group.membership_id)))
          setCreatingGroup(false)
        }} />}
    </main>
  )
}
