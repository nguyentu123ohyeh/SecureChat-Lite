import { useCallback, useEffect, useRef, useState } from 'react'
import type { KeyboardEvent, PointerEvent } from 'react'
import {
  ArrowLeft, ChevronsUpDown, LogOut, MessageSquare, PanelLeft, Plus, Search, Settings2, ShieldCheck, UsersRound,
} from 'lucide-react'
import { Avatar } from '../components/Avatar'
import { AppOptions, clearDeviceNotifications, syncBadge } from '../components/AppOptions'
import { Brand } from '../components/Brand'
import { ChatComposer } from '../components/ChatComposer'
import { ChatThread } from '../components/ChatThread'
import { ConversationInfo, presenceLabels } from '../components/ConversationInfo'
import { ConversationSection } from '../components/ConversationSection'
import { GroupEditor } from '../components/GroupEditor'
import { GroupInfoPanel } from '../components/GroupInfoPanel'
import { MessageTimeline } from '../components/MessageTimeline'
import { PasswordDialog } from '../components/PasswordDialog'
import { ThemeButton } from '../components/ThemeButton'
import type { ThemeControls } from '../components/ThemeButton'
import { useChat } from '../hooks/useChat'
import { logout } from '../services/auth'
import { groupConversation } from '../services/groups'
import type { Account } from '../types/chat'
import '../styles/chat.css'
import '../styles/groups.css'
import '../styles/workspace.css'

interface Props extends ThemeControls {
  account: Account
  onLogout: () => void
}

const smallScreen = '(max-width: 700px)'
const conversationId = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i

function requestedChat() {
  const id = new URL(location.href).searchParams.get('chat')
  return id && conversationId.test(id) ? id : null
}

export function ChatLayout({ account, onLogout, theme, toggleTheme }: Props) {
  const [query, setQuery] = useState('')
  const [selectedId, setSelectedId] = useState(requestedChat)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [signingOut, setSigningOut] = useState(false)
  const [error, setError] = useState('')
  const [openingPerson, setOpeningPerson] = useState<string | null>(null)
  const [openError, setOpenError] = useState('')
  const [creatingGroup, setCreatingGroup] = useState(false)
  const [changingPassword, setChangingPassword] = useState(false)
  const [searchingMessages, setSearchingMessages] = useState(false)
  const [appOptions, setAppOptions] = useState(false)
  const [sidebarWidth, setSidebarWidth] = useState<number>()
  const workspace = useRef<HTMLElement>(null)
  const drag = useRef<{ x: number; width: number }>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const lastConversationButton = useRef<HTMLButtonElement>(null)
  const searchInput = useRef<HTMLInputElement>(null)
  const chat = useChat(query.trim(), onLogout)
  const { conversations, refresh } = chat
  const selected = conversations.find(item => item.id === selectedId)
  const activeId = selected?.id
  const search = query.trim().toLocaleLowerCase('vi')
  const visible = conversations.filter(item =>
    item.name.toLocaleLowerCase('vi').includes(search) || item.username?.includes(search))
  const presence = selected?.kind === 'direct' ? selected.presence : undefined
  const navigate = useCallback((id: string | null, replace = false) => {
    const url = new URL(location.href)
    if (id) url.searchParams.set('chat', id)
    else url.searchParams.delete('chat')
    if (url.href !== location.href) {
      if (replace) history.replaceState(null, '', url)
      else history.pushState(null, '', url)
    }
    setSearchingMessages(false)
    setSelectedId(id)
  }, [])
  const accessLost = useCallback(() => {
    navigate(null, true)
    refresh()
  }, [navigate, refresh])

  useEffect(() => {
    if (selectedId && !activeId && !chat.loading && !chat.loadError) navigate(null, true)
  }, [selectedId, activeId, chat.loading, chat.loadError, navigate])

  useEffect(() => {
    function restoreChat() { setSelectedId(requestedChat()); setSearchingMessages(false) }
    window.addEventListener('popstate', restoreChat)
    return () => window.removeEventListener('popstate', restoreChat)
  }, [])

  useEffect(() => {
    syncBadge(conversations.reduce((total, item) => total + (item.unreadCount ?? 0), 0))
  }, [conversations])

  useEffect(() => {
    const viewport = window.visualViewport
    const element = workspace.current
    if (!viewport || !element) return
    const resize = () => {
      if (matchMedia(smallScreen).matches && viewport.scale === 1 && element.contains(document.activeElement)
        && document.activeElement?.matches('input, textarea')) {
        element.style.setProperty('--workspace-height', `${viewport.height}px`)
      } else element.style.removeProperty('--workspace-height')
    }
    viewport.addEventListener('resize', resize)
    element.addEventListener('focusin', resize)
    element.addEventListener('focusout', resize)
    return () => {
      viewport.removeEventListener('resize', resize)
      element.removeEventListener('focusin', resize)
      element.removeEventListener('focusout', resize)
    }
  }, [])

  useEffect(() => {
    if (!window.matchMedia(smallScreen).matches) return
    if (activeId) heading.current?.focus()
    else if (lastConversationButton.current?.isConnected) lastConversationButton.current.focus()
    else if (lastConversationButton.current) searchInput.current?.focus()
  }, [activeId])

  function selectConversation(id: string, trigger: HTMLButtonElement) {
    lastConversationButton.current = trigger
    navigate(id)
  }

  function resizeSidebar(width: number) {
    const next = Math.min(Math.max(250, Math.round(width)), 440)
    workspace.current?.style.setProperty('--sidebar-width', `${next}px`)
    setSidebarWidth(next)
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
        <header className="sidebar-header">
          <Brand />
          <div className="sidebar-header-actions">
            <button className="icon-button app-settings-button" aria-label="Ứng dụng và thông báo"
              title="Ứng dụng và thông báo" onClick={() => setAppOptions(true)}><Settings2 size={19} aria-hidden="true" /></button>
            <ThemeButton theme={theme} toggleTheme={toggleTheme} />
          </div>
        </header>
        <div className="sidebar-tools">
          <div className="sidebar-title">
            <h1 id="conversations-title">Hội thoại</h1>
            <span className="new-conversation">
              <button type="button" className="icon-button" aria-label="Tạo cuộc trò chuyện mới"
                title="Tạo cuộc trò chuyện mới" onClick={() => searchInput.current?.focus()}>
                <Plus size={21} aria-hidden="true" />
              </button>
            </span>
          </div>
          <label className="search-field sidebar-search">
            <Search size={17} aria-hidden="true" />
            <input ref={searchInput} type="search" placeholder="Tìm hội thoại hoặc nhân viên"
              aria-label="Tìm hội thoại hoặc nhân viên" maxLength={100}
              value={query} onChange={event => { setQuery(event.target.value); setOpenError('') }} />
          </label>
        </div>
        <nav className="conversation-list" aria-labelledby="conversations-title">
          {chat.loadError ? <div className="sidebar-feedback">
            <p role="alert">{chat.loadError}</p>
            <button type="button" className="secondary-button" onClick={chat.refresh}>Thử lại</button>
          </div> : chat.loading ? <p className="sidebar-empty search-empty" role="status">Đang tải hội thoại…</p>
            : search && !visible.length ? <p className="sidebar-empty search-empty">Không tìm thấy hội thoại.</p> : (
            <>
              <ConversationSection kind="direct" conversations={visible.filter(item => item.kind === 'direct')}
                selectedId={selected?.id} onSelect={selectConversation} />
              <ConversationSection kind="group" conversations={visible.filter(item => item.kind === 'group')}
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
          <details className="account-menu">
            <summary className="account-profile" aria-label="Menu tài khoản" title="Menu tài khoản">
              <Avatar name={account.display_name} />
              <span className="account-names">
                <strong>{account.display_name}</strong>
                <span>@{account.username}</span>
              </span>
              <ChevronsUpDown size={16} className="account-chevron" aria-hidden="true" />
            </summary>
            <div className="account-popover">
              {account.role === 'admin' && (
                <a href="#/admin/users">
                  <ShieldCheck size={18} aria-hidden="true" /> Quản trị tài khoản
                </a>
              )}
              <button type="button" onClick={() => setChangingPassword(true)}>Đổi mật khẩu</button>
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
        aria-valuenow={sidebarWidth ?? 320} onKeyDown={resizeWithKey} onPointerDown={startResize}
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
            <h2 ref={heading} id="chat-title" tabIndex={-1}>{selected?.name ?? 'Tin nhắn'}</h2>
            {selected && <p className="chat-subtitle">
              {presence && <span className={`presence presence-${presence}`} aria-hidden="true" />}
              {presence ? presenceLabels[presence] : selected.kind === 'group'
                ? `${selected.memberCount} thành viên` : 'Chat cá nhân'}
            </p>}
          </div>
          {selected && <button type="button" className="icon-button" aria-label="Tìm trong hội thoại"
            title="Tìm trong hội thoại" onClick={() => setSearchingMessages(true)}><Search size={20} aria-hidden="true" /></button>}
          {selected?.kind === 'group' ? <GroupInfoPanel key={selected.membershipId} conversation={selected}
            accountId={account.id} version={chat.socket.version} subscribe={chat.socket.subscribe}
            onChange={refresh} onAccessLost={accessLost} handleAuthError={chat.handleAuthError} />
            : <ConversationInfo key={selected?.id} conversation={selected} />}
        </header>
        {selected ? <ChatThread key={selected.membershipId ?? selected.id} conversation={selected} accountId={account.id} {...chat.socket}
          onRefresh={chat.refresh} handleAuthError={chat.handleAuthError} searching={searchingMessages}
          onCloseSearch={() => setSearchingMessages(false)} /> : (
          <>
            <MessageTimeline accountId={account.id} />
            <ChatComposer />
          </>
        )}
      </section>
      {changingPassword && <PasswordDialog onClose={() => setChangingPassword(false)} onLogout={onLogout} />}
      {appOptions && <AppOptions onClose={() => setAppOptions(false)} />}
      {creatingGroup && <GroupEditor mode={{ kind: 'create' }} onClose={() => setCreatingGroup(false)}
        handleAuthError={chat.handleAuthError} onDone={group => {
          setQuery('')
          navigate(chat.rememberConversation(groupConversation(group, group.membership_id)))
          setCreatingGroup(false)
        }} />}
    </main>
  )
}
