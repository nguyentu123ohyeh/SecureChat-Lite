import { useCallback, useEffect, useRef, useState } from 'react'
import type { KeyboardEvent, PointerEvent } from 'react'
import {
  Archive, ArrowLeft, Bookmark, ChevronsUpDown, Globe, LogOut, MessageSquare, PanelLeft, Plus, Search, Settings2, ShieldCheck, UsersRound, X,
} from 'lucide-react'
import { Avatar } from '../components/Avatar'
import { AppOptions, clearDeviceNotifications, syncBadge, useWaitingUpdate } from '../components/AppOptions'
import { Brand } from '../components/Brand'
import { ChatComposer } from '../components/ChatComposer'
import { ChatThread } from '../components/ChatThread'
import { ConversationInfo, presenceLabels } from '../components/ConversationInfo'
import { ConversationNotifications } from '../components/ConversationNotifications'
import { ConversationSection } from '../components/ConversationSection'
import { GroupEditor } from '../components/GroupEditor'
import { GroupInfoPanel } from '../components/GroupInfoPanel'
import { MessageTimeline } from '../components/MessageTimeline'
import { MessageSearch, foldSearch } from '../components/MessageSearch'
import { GroupDialog } from '../components/GroupDialog'
import { PasswordDialog } from '../components/PasswordDialog'
import { ThemeButton } from '../components/ThemeButton'
import type { ThemeControls } from '../components/ThemeButton'
import { useChat } from '../hooks/useChat'
import { useNotificationSound } from '../hooks/useNotificationSound'
import { logout } from '../services/auth'
import { getPreferences, getPresence, isMuted, savedConversation, setPreference } from '../services/chat'
import type { ConversationPreference, PreferenceChange } from '../services/chat'
import { groupConversation } from '../services/groups'
import { pruneDrafts } from '../services/drafts'
import type { Account, Conversation } from '../types/chat'
import '../styles/chat.css'
import '../styles/groups.css'
import '../styles/workspace.css'
import '../styles/messaging.css'

interface Props extends ThemeControls {
  account: Account
  onLogout: () => void
}

const smallScreen = '(max-width: 700px)'
const defaultSidebarWidth = 292
const conversationId = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i

function requestedId(key: 'chat' | 'message') {
  const id = new URL(location.href).searchParams.get(key)
  return id && conversationId.test(id) ? id : null
}

export function ChatLayout({ account, onLogout, theme, toggleTheme }: Props) {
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
  const [searchingMessages, setSearchingMessages] = useState(false)
  const [appOptions, setAppOptions] = useState(false)
  const waitingUpdate = useWaitingUpdate()
  const [globalSearch, setGlobalSearch] = useState(false)
  const [library, setLibrary] = useState(false)
  const [conversationOptions, setConversationOptions] = useState(false)
  const [archived, setArchived] = useState(false)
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
  useNotificationSound(account.id, chat.socket.subscribe, preferencesReady ? preferences : null)
  const { conversations, refresh } = chat
  const selected = conversations.find(item => item.id === selectedId)
  const activeId = selected?.id
  const search = foldSearch(query.trim())
  const visible = conversations.filter(item =>
    Boolean(preferences[item.id]?.archived) === archived
    && (foldSearch(item.name).includes(search) || item.username?.includes(search)))
    .map(item => preferences[item.id]?.unread ? { ...item, unreadCount: Math.max(item.unreadCount ?? 0, 1) } : item)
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
    setLibrary(false)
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
      const result = await setPreference(activeId, fields)
      setPreferences(current => ({ ...current, [activeId]: result }))
      if (fields.archived || fields.unread) navigate(null, true)
    } catch (error) {
      if (!chat.handleAuthError(error)) setSettingsError('Không thể cập nhật hội thoại.')
    }
  }

  const notificationOptions = selected && selected.id !== saved
    ? <ConversationNotifications preference={preferences[selected.id]} direct={direct}
        onChange={fields => { void updatePreference(fields) }} /> : undefined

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
      <aside id="conversation-sidebar" className="sidebar" aria-label="Hội thoại và tài khoản">
        <header className="sidebar-header directory-header">
          <h1 id="conversations-title" className="visually-hidden">Hội thoại</h1>
          <label className="search-field sidebar-search">
            <Search size={17} aria-hidden="true" />
            <input ref={searchInput} type="search" placeholder="Tìm hội thoại hoặc nhân viên"
              aria-label="Tìm hội thoại hoặc nhân viên" maxLength={100}
              value={query} onChange={event => { setQuery(event.target.value); setOpenError('') }} />
          </label>
          <button type="button" className="icon-button" aria-label="Tạo cuộc trò chuyện mới"
            title="Tạo cuộc trò chuyện mới" onClick={() => searchInput.current?.focus()}>
            <Plus size={19} aria-hidden="true" />
          </button>
        </header>
        <div className="sidebar-tools directory-tools">
          <div className="sidebar-utilities">
            <button type="button" className="icon-button" title="Tìm kiếm toàn hệ thống" aria-label="Tìm kiếm toàn hệ thống"
              onClick={() => setGlobalSearch(true)}><Globe size={18} /></button>
            <button type="button" className="icon-button" title="Tin nhắn đã lưu" aria-label="Tin nhắn đã lưu"
              onClick={() => { void showSaved() }}><Bookmark size={18} /></button>
            <button type="button" className="icon-button" title="Hội thoại lưu trữ" aria-label="Hội thoại lưu trữ"
              aria-pressed={archived} onClick={() => setArchived(value => !value)}><Archive size={18} /></button>
          </div>
          {waitingUpdate && <button className="secondary-button directory-update" type="button" onClick={() => setAppOptions(true)}>
            Có bản cập nhật
          </button>}
          {settingsError && <p className="form-error" role="alert">{settingsError}</p>}
        </div>
        <nav className="conversation-list" aria-labelledby="conversations-title">
          {chat.loadError ? <div className="sidebar-feedback">
            <p role="alert">{chat.loadError}</p>
            <button type="button" className="secondary-button" onClick={chat.refresh}>Thử lại</button>
          </div> : chat.loading ? <p className="sidebar-empty search-empty" role="status">Đang tải hội thoại…</p>
            : search && !visible.length ? <p className="sidebar-empty search-empty">Không tìm thấy hội thoại.</p> : (
            <>
              {!!pinned.length && <ConversationSection label="Đã ghim" kind="direct" conversations={pinned}
                selectedId={selected?.id} onSelect={selectConversation} />}
              <ConversationSection kind="direct" conversations={regular.filter(item => item.kind === 'direct')}
                selectedId={selected?.id} onSelect={selectConversation} />
              <ConversationSection kind="group" conversations={regular.filter(item => item.kind === 'group')}
                selectedId={selected?.id} onSelect={selectConversation} onCreateGroup={showGroupEditor} />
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
                  <Avatar name={person.display_name} />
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
            <button className="icon-button app-settings-button" aria-label="Ứng dụng và thông báo"
              title="Ứng dụng và thông báo" onClick={() => setAppOptions(true)}><Settings2 size={18} aria-hidden="true" /></button>
            <ThemeButton theme={theme} toggleTheme={toggleTheme} />
          </div>
          <details ref={accountMenu} className="account-menu" onKeyDown={event => {
            if (event.key === 'Escape' && event.currentTarget.open) { event.preventDefault(); closeAccountMenu() }
          }}>
            <summary className="account-profile" aria-label="Menu tài khoản" title="Menu tài khoản">
              <Avatar name={account.display_name} />
              <span className="account-names">
                <strong>{account.display_name}</strong>
                <span>@{account.username}</span>
              </span>
              <ChevronsUpDown size={16} className="account-chevron" aria-hidden="true" />
            </summary>
            <button className="account-drawer-dismiss" tabIndex={-1} type="button" aria-label="Đóng menu tài khoản" onClick={closeAccountMenu} />
            <div className="account-popover">
              <div className="account-drawer-header">
                <Brand />
                <button className="icon-button" type="button" aria-label="Đóng tài khoản" onClick={closeAccountMenu}><X size={18} /></button>
              </div>
              <div className="account-drawer-identity"><Avatar name={account.display_name} /><span><strong>{account.display_name}</strong><small>@{account.username}</small></span></div>
              {account.role === 'admin' && (
                <a href="#/admin/users">
                  <ShieldCheck size={18} aria-hidden="true" /> Quản trị tài khoản
                </a>
              )}
              <button type="button" onClick={() => { closeAccountMenu(); setChangingPassword(true) }}>Đổi mật khẩu</button>
              <button type="button" onClick={signOut} disabled={signingOut}>
                <LogOut size={18} aria-hidden="true" />
                {signingOut ? 'Đang đăng xuất…' : 'Đăng xuất'}
              </button>
              {error && <p className="form-error" role="alert">{error}</p>}
            </div>
          </details>
        </footer>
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
            ? <Avatar name={selected.name} src={selected.avatarUrl} group={selected.kind === 'group'} />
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
            onChange={refresh} onAccessLost={accessLost} handleAuthError={chat.handleAuthError} options={notificationOptions} />
            : <ConversationInfo key={selected?.id} conversation={selected} options={notificationOptions} />}
        </header>
        {selected ? <ChatThread key={selected.membershipId ?? selected.id} conversation={selected} accountId={account.id} {...chat.socket}
          onRefresh={chat.refresh} handleAuthError={chat.handleAuthError} searching={searchingMessages}
          onCloseSearch={() => setSearchingMessages(false)} library={library} onCloseLibrary={() => setLibrary(false)}
          saved={selected.id === saved} requestedMessage={requestedMessage} onLocated={located} viewer={account}
          muted={isMuted(preferences[selected.id])} /> : (
          <>
            <MessageTimeline accountId={account.id} />
            <ChatComposer />
          </>
        )}
      </section>
      {changingPassword && <PasswordDialog onClose={() => setChangingPassword(false)} onLogout={onLogout} />}
      {appOptions && <AppOptions accountId={account.id} onClose={() => setAppOptions(false)} />}
      {globalSearch && <MessageSearch conversations={conversations.filter(item => item.id !== saved)}
        onClose={() => setGlobalSearch(false)} onAuthError={chat.handleAuthError}
        onConversation={id => { setGlobalSearch(false); navigate(id) }}
        onPerson={person => { setGlobalSearch(false); void chat.startConversation(person.id).then(id => navigate(id), chat.handleAuthError) }}
        onLocate={(message, id) => { if (id) navigate(id, false, message) }} />}
      {conversationOptions && selected && <GroupDialog title={selected.name} pending={false} onClose={() => setConversationOptions(false)}>
        <div className="message-actions">
          <button className="secondary-button" onClick={() => { setConversationOptions(false); setLibrary(true) }}>Kho thông tin hội thoại</button>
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
