import { lazy, StrictMode, Suspense, useCallback, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Brand } from './components/Brand'
import { LockedApp } from './components/AppLockView'
import { registerApp, syncBadge } from './components/AppOptions'
import { useTheme } from './hooks/useTheme'
import { useAppLock, type AppLock } from './hooks/useAppLock'
import { ChatLayout } from './layouts/ChatLayout'
import { AdminPage } from './pages/AdminPage'
import { LoginPage } from './pages/LoginPage'
import { ApiError, getAccount, logout, request } from './services/auth'
import { clearDrafts } from './services/drafts'
import type { Account } from './types/chat'
import './styles/app.css'
import './styles/redesign.css'
import './styles/mobile-chat.css'

const root = document.documentElement
document.addEventListener('pointerdown', () => { root.dataset.input = 'pointer' }, true)
document.addEventListener('keydown', event => {
  if (['Tab', 'ArrowDown', 'ArrowUp', 'ArrowLeft', 'ArrowRight', 'Home', 'End', 'ContextMenu', 'F10', 'Escape'].includes(event.key)) {
    delete root.dataset.input
  }
}, true)
// Assistive technology can activate a control without a preceding pointer event.
document.addEventListener('click', event => {
  if (event.isTrusted && event.detail === 0) delete root.dataset.input
}, true)

type SessionState = { status: 'loading' | 'unavailable' } | { status: 'ready'; account: Account | null }
const DepartmentsPage = lazy(() => import('./pages/DepartmentsPage').then(module => ({ default: module.DepartmentsPage })))

function ProtectedView({ accountId, onLogout, children }: {
  accountId: string; onLogout: () => void; children: (lock: AppLock) => React.ReactNode
}) {
  const lock = useAppLock(accountId)
  return lock.locked ? <LockedApp appLock={lock} onLogout={() => { void logout().then(onLogout, () => {}) }} /> : children(lock)
}

function App() {
  const theme = useTheme()
  const [session, setSession] = useState<SessionState>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)
  const [route, setRoute] = useState(() => window.location.hash)
  const authenticated = session.status === 'ready' && Boolean(session.account)
  const onLogout = useCallback(() => { clearDrafts(); syncBadge(0); setSession({ status: 'ready', account: null }) }, [])

  useEffect(() => {
    if (!authenticated) return
    let lastActivity = 0
    const controller = new AbortController()
    function record(event: Event) {
      if (!event.isTrusted || document.visibilityState !== 'visible' || Date.now() - lastActivity < 60000) return
      lastActivity = Date.now()
      void request('auth/activity', { method: 'POST', signal: controller.signal }).catch(error => {
        if (!controller.signal.aborted && error instanceof ApiError && error.status === 401) onLogout()
      })
    }
    function revalidate() {
      if (document.visibilityState !== 'visible') return
      void getAccount().then(account => { if (!controller.signal.aborted && !account) onLogout() }, () => {})
    }
    document.addEventListener('pointerdown', record)
    document.addEventListener('keydown', record)
    document.addEventListener('visibilitychange', revalidate)
    window.addEventListener('pageshow', revalidate)
    const interval = window.setInterval(revalidate, 60000)
    return () => {
      controller.abort()
      window.clearInterval(interval)
      document.removeEventListener('pointerdown', record)
      document.removeEventListener('keydown', record)
      document.removeEventListener('visibilitychange', revalidate)
      window.removeEventListener('pageshow', revalidate)
    }
  }, [authenticated, onLogout])

  useEffect(() => {
    const updateRoute = () => setRoute(window.location.hash)
    window.addEventListener('hashchange', updateRoute)
    return () => window.removeEventListener('hashchange', updateRoute)
  }, [])

  const refreshSession = useCallback(() => {
    getAccount().then(
      account => { if (account) setSession({ status: 'ready', account }); else onLogout() },
      () => setSession({ status: 'unavailable' }),
    )
  }, [onLogout])

  useEffect(() => {
    let current = true
    getAccount().then(
      account => {
        if (!current) return
        if (account) setSession({ status: 'ready', account })
        else onLogout()
      },
      () => { if (current) setSession({ status: 'unavailable' }) },
    )
    return () => { current = false }
  }, [attempt, onLogout])

  if (session.status !== 'ready') {
    return (
      <main className="session-status">
        <Brand />
        {session.status === 'loading'
          ? <p role="status">Đang tải phiên đăng nhập…</p>
          : <>
              <p role="alert">Không thể kết nối đến máy chủ.</p>
              <button className="primary-button" onClick={() => {
                setSession({ status: 'loading' })
                setAttempt(value => value + 1)
              }}>Thử lại</button>
            </>}
      </main>
    )
  }

  const departmentsRoute = route === '#/admin/departments' || window.location.pathname === '/admin/departments'
  if (departmentsRoute || route === '#/admin/users' || window.location.pathname === '/admin/users') {
    if (session.account?.role === 'admin') {
      const account = session.account
      return <ProtectedView key={account.id} accountId={account.id} onLogout={onLogout}>
        {() => departmentsRoute ? <Suspense fallback={<main className="session-status" role="status">Đang tải phòng ban…</main>}>
          <DepartmentsPage {...theme} refreshSession={refreshSession} />
        </Suspense> : <AdminPage {...theme} account={account} refreshSession={refreshSession} />}
      </ProtectedView>
    }
    if (session.account) return <main className="session-status">
      <Brand />
      <p role="alert">Bạn không có quyền truy cập trang quản trị.</p>
      <a className="primary-button" href="/">Về hội thoại</a>
    </main>
  }

  const account = session.account
  return account
    ? <ProtectedView key={account.id} accountId={account.id} onLogout={onLogout}>
        {lock => <ChatLayout {...theme} account={account} appLock={lock} onLogout={onLogout} onProfileChange={refreshSession} />}
      </ProtectedView>
    : <LoginPage {...theme} onLogin={account => setSession({ status: 'ready', account })} />
}

void registerApp()
createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)
