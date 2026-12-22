import { useEffect, useState } from 'react'
import {
  ArrowLeft, ChevronLeft, ChevronRight, KeyRound, LockKeyhole, LockKeyholeOpen,
  LogOut, Pencil, Search, UserPlus,
} from 'lucide-react'
import { AccountDialog } from '../components/AccountDialog'
import type { AccountOperation } from '../components/AccountDialog'
import { Avatar } from '../components/Avatar'
import { Brand } from '../components/Brand'
import { ThemeButton } from '../components/ThemeButton'
import type { ThemeControls } from '../components/ThemeButton'
import { listUsers } from '../services/admin'
import type { ManagedUser } from '../services/admin'
import { ApiError } from '../services/auth'
import type { Account } from '../types/chat'
import '../styles/admin.css'

const pageSize = 30

interface Props extends ThemeControls {
  account: Account
  refreshSession: () => void
}

export function AdminPage({ account, theme, toggleTheme, refreshSession }: Props) {
  const [query, setQuery] = useState('')
  const [offset, setOffset] = useState(0)
  const [revision, setRevision] = useState(0)
  const [users, setUsers] = useState<ManagedUser[]>([])
  const [hasMore, setHasMore] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [operation, setOperation] = useState<AccountOperation | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    const timer = window.setTimeout(async () => {
      try {
        const result = await listUsers(query.trim(), offset, pageSize, controller.signal)
        if (controller.signal.aborted) return
        setUsers(result.items)
        setHasMore(result.has_more)
      } catch (cause) {
        if (controller.signal.aborted) return
        setError('Không thể tải danh sách tài khoản.')
        if (cause instanceof ApiError && (cause.status === 401 || cause.status === 403)) refreshSession()
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    }, 180)
    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [query, offset, revision, refreshSession])

  function prepareReload() {
    setLoading(true)
    setError('')
  }

  function reload() {
    prepareReload()
    setRevision(value => value + 1)
  }

  function open(operation: AccountOperation) {
    setMessage('')
    setOperation(operation)
  }

  function goTo(newOffset: number) {
    prepareReload()
    setOffset(newOffset)
  }

  return (
    <main className="admin-page">
      <header className="admin-topbar">
        <div className="admin-topbar-brand">
          <a className="admin-back" href="/" aria-label="Về hội thoại" title="Về hội thoại"><ArrowLeft size={17} aria-hidden="true" /></a>
          <Brand />
        </div>
        <div className="admin-topbar-actions">
          <a className="admin-back" href="#/admin/departments">Phòng ban</a>
          <ThemeButton theme={theme} toggleTheme={toggleTheme} />
          <Avatar name={account.display_name} />
        </div>
      </header>
      <div className="admin-content">
        <header className="admin-title">
          <h1>Quản trị tài khoản</h1>
        </header>
        <section className="admin-directory" aria-labelledby="directory-title">
          <h2 id="directory-title">Danh sách nhân viên</h2>
          <header className="admin-directory-header">
            <label className="search-field admin-search">
              <Search size={18} aria-hidden="true" />
              <input type="search" aria-label="Tìm theo username hoặc tên hiển thị"
                placeholder="Tìm tài khoản" value={query} maxLength={100}
                onChange={event => {
                  prepareReload()
                  setQuery(event.target.value)
                  setOffset(0)
                }} />
            </label>
            <button type="button" className="primary-button" onClick={() => open({ kind: 'create' })}>
              <UserPlus size={17} aria-hidden="true" /> Tạo tài khoản
            </button>
          </header>
          {message && <p className="admin-feedback" role="status">{message}</p>}
          <div className="admin-results" aria-busy={loading} tabIndex={users.length ? 0 : undefined}>
            {loading ? <p className="admin-placeholder" role="status">Đang tải danh sách…</p>
              : error ? <div className="admin-placeholder">
                <p role="alert">{error}</p>
                <button type="button" className="secondary-button" onClick={reload}>Thử lại</button>
              </div>
              : users.length ? (
                <table className="admin-table">
                  <thead><tr>
                    <th scope="col">Tài khoản</th>
                    <th scope="col">Vai trò</th>
                    <th scope="col">Trạng thái</th>
                    <th scope="col">Thao tác</th>
                  </tr></thead>
                  <tbody>
                    {users.map(user => (
                      <tr key={user.id}>
                        <td>
                          <div className="admin-person">
                            <Avatar name={user.display_name} />
                            <div>
                              <strong>{user.display_name}</strong>
                              <span className="muted">@{user.username}{user.id === account.id && ' · Bạn'}</span>
                            </div>
                          </div>
                        </td>
                        <td><span className={user.role === 'admin' ? 'admin-pill admin-role' : 'admin-pill'}>
                          {user.role === 'admin' ? 'Admin' : 'Member'}
                        </span></td>
                        <td><span className={user.is_active ? 'admin-pill admin-active' : 'admin-pill admin-locked'}>
                          {user.is_active ? 'Hoạt động' : 'Đã khóa'}
                        </span></td>
                        <td>
                          <div className="admin-row-actions">
                            <button type="button" className="icon-button" title="Chỉnh sửa"
                              aria-label={`Chỉnh sửa @${user.username}`} onClick={() => open({ kind: 'edit', user })}>
                              <Pencil size={17} aria-hidden="true" />
                            </button>
                            <button type="button" className="icon-button" title={user.is_active ? 'Khóa' : 'Mở khóa'}
                              aria-label={`${user.is_active ? 'Khóa' : 'Mở khóa'} @${user.username}`}
                              onClick={() => open({ kind: user.is_active ? 'lock' : 'unlock', user })}>
                              {user.is_active
                                ? <LockKeyhole size={17} aria-hidden="true" />
                                : <LockKeyholeOpen size={17} aria-hidden="true" />}
                            </button>
                            <button type="button" className="icon-button" title="Đặt lại mật khẩu"
                              aria-label={`Đặt lại mật khẩu @${user.username}`}
                              onClick={() => open({ kind: 'reset-password', user })}>
                              <KeyRound size={17} aria-hidden="true" />
                            </button>
                            <button type="button" className="icon-button" title="Thu hồi phiên"
                              aria-label={`Thu hồi phiên @${user.username}`}
                              onClick={() => open({ kind: 'revoke-sessions', user })}>
                              <LogOut size={17} aria-hidden="true" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : <p className="admin-placeholder">{query.trim() ? 'Không tìm thấy tài khoản.' : 'Chưa có tài khoản.'}</p>}
          </div>
          {!loading && !error && (
            <nav className="admin-pagination" aria-label="Phân trang tài khoản">
              <button type="button" className="icon-button" aria-label="Trang trước" disabled={!offset}
                onClick={() => goTo(Math.max(0, offset - pageSize))}><ChevronLeft size={20} aria-hidden="true" /></button>
              <span>Trang {Math.floor(offset / pageSize) + 1}</span>
              <button type="button" className="icon-button" aria-label="Trang sau" disabled={!hasMore}
                onClick={() => goTo(offset + pageSize)}><ChevronRight size={20} aria-hidden="true" /></button>
            </nav>
          )}
        </section>
      </div>
      {operation && <AccountDialog operation={operation} onClose={() => setOperation(null)}
        onPermissionError={refreshSession} onDone={(feedback, userId) => {
          setOperation(null)
          setMessage(feedback)
          if (userId === account.id) refreshSession()
          reload()
        }} />}
    </main>
  )
}
