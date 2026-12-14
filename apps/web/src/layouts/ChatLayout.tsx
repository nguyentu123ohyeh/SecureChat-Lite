import { useCallback, useEffect, useRef, useState } from 'react'
import {
  ArrowLeft, ChevronsUpDown, LogOut, MessageSquare, PanelLeft, Plus, Search, ShieldCheck, UsersRound,
} from 'lucide-react'
import { Avatar } from '../components/Avatar'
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

interface Props extends ThemeControls {
  account: Account
  onLogout: () => void
}

export function ChatLayout({ account, onLogout, theme, toggleTheme }: Props) {
  const [query, setQuery] = useState('')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [signingOut, setSigningOut] = useState(false)
  const [error, setError] = useState('')
  const [openingPerson, setOpeningPerson] = useState<string | null>(null)
  const [openError, setOpenError] = useState('')
  const [creatingGroup, setCreatingGroup] = useState(false)
  const [changingPassword, setChangingPassword] = useState(false)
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
  const accessLost = useCallback(() => {
    setSelectedId(null)
    refresh()
  }, [refresh])

  useEffect(() => {
    if (selectedId && !activeId && !chat.loading && !chat.loadError) setSelectedId(null)
  }, [selectedId, activeId, chat.loading, chat.loadError])

  useEffect(() => {
    if (!window.matchMedia('(max-width: 700px)').matches) return
    if (activeId) heading.current?.focus()
    else if (lastConversationButton.current?.isConnected) lastConversationButton.current.focus()
    else if (lastConversationButton.current) searchInput.current?.focus()
  }, [activeId])

  function selectConversation(id: string, trigger: HTMLButtonElement) {
    lastConversationButton.current = trigger
    setSelectedId(id)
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
      onLogout()
    } catch {
      setError('Không thể đăng xuất. Vui lòng thử lại.')
    } finally {
      setSigningOut(false)
    }
  }

  return (
    <main className={`workspace${selected ? ' workspace-selected' : ''}${sidebarCollapsed ? ' sidebar-collapsed' : ''}`}>
      <aside id="conversation-sidebar" className="sidebar" aria-label="Hội thoại và tài khoản">
        <header className="sidebar-header">
          <Brand />
          <ThemeButton theme={theme} toggleTheme={toggleTheme} />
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
      <section className="chat-panel" aria-labelledby="chat-title">
        <header className="chat-header">
          <button type="button" className="icon-button sidebar-toggle" aria-controls="conversation-sidebar"
            aria-expanded={!sidebarCollapsed} aria-label={sidebarCollapsed ? 'Mở thanh hội thoại' : 'Thu gọn thanh hội thoại'}
            onClick={() => setSidebarCollapsed(value => !value)}>
            <PanelLeft size={19} aria-hidden="true" />
          </button>
          {selected && (
            <button type="button" className="icon-button back-button"
              aria-label="Quay lại hội thoại" onClick={() => setSelectedId(null)}>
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
          {selected?.kind === 'group' ? <GroupInfoPanel key={selected.membershipId} conversation={selected}
            accountId={account.id} version={chat.socket.version} subscribe={chat.socket.subscribe}
            onChange={refresh} onAccessLost={accessLost} handleAuthError={chat.handleAuthError} />
            : <ConversationInfo key={selected?.id} conversation={selected} />}
        </header>
        {selected ? <ChatThread key={selected.membershipId ?? selected.id} conversation={selected} accountId={account.id} {...chat.socket}
          onRefresh={chat.refresh} handleAuthError={chat.handleAuthError} /> : (
          <>
            <MessageTimeline accountId={account.id} />
            <ChatComposer />
          </>
        )}
      </section>
      {changingPassword && <PasswordDialog onClose={() => setChangingPassword(false)} onLogout={onLogout} />}
      {creatingGroup && <GroupEditor mode={{ kind: 'create' }} onClose={() => setCreatingGroup(false)}
        handleAuthError={chat.handleAuthError} onDone={group => {
          setQuery('')
          setSelectedId(chat.rememberConversation(groupConversation(group, group.membership_id)))
          setCreatingGroup(false)
        }} />}
    </main>
  )
}
