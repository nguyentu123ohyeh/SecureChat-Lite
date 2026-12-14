import { useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowRight, Eye, EyeOff, LockKeyhole, UserRound } from 'lucide-react'
import { Brand } from '../components/Brand'
import { ThemeButton } from '../components/ThemeButton'
import type { ThemeControls } from '../components/ThemeButton'
import { ApiError, login } from '../services/auth'
import type { Account } from '../types/chat'

interface Props extends ThemeControls {
  onLogin: (account: Account) => void
}

export function LoginPage({ onLogin, theme, toggleTheme }: Props) {
  const [pending, setPending] = useState(false)
  const [visible, setVisible] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    const fields = new FormData(event.currentTarget)
    setPending(true)
    setError('')
    try {
      const account = await login(String(fields.get('username')).trim(), String(fields.get('password')))
      onLogin(account)
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 401) {
        setError('Tên đăng nhập hoặc mật khẩu không đúng, hoặc tài khoản đã bị khóa.')
      } else if (cause instanceof ApiError && cause.status === 429) {
        setError('Bạn đã thử đăng nhập quá nhiều lần. Vui lòng chờ rồi thử lại.')
      } else if (cause instanceof ApiError && cause.status === 422) {
        setError('Kiểm tra tên đăng nhập và mật khẩu rồi thử lại.')
      } else {
        setError('Không thể đăng nhập lúc này. Vui lòng thử lại.')
      }
    } finally {
      setPending(false)
    }
  }

  return (
    <main className="login-page">
      <header className="login-header">
        <Brand />
        <ThemeButton theme={theme} toggleTheme={toggleTheme} />
      </header>
      <div className="login-body">
        <section className="login-content" aria-labelledby="login-title">
          <div className="login-mark" aria-hidden="true"><LockKeyhole size={23} strokeWidth={1.65} /></div>
          <h1 id="login-title">Đăng nhập</h1>
          <p className="muted">Sử dụng tài khoản nội bộ của bạn.</p>
          <form className="login-form" onSubmit={submit} aria-busy={pending}>
            <label htmlFor="username">Tên đăng nhập</label>
            <div className="field">
              <UserRound size={19} aria-hidden="true" />
              <input id="username" name="username" autoComplete="username"
                autoCapitalize="none" spellCheck={false} maxLength={64} required />
            </div>
            <label htmlFor="password">Mật khẩu</label>
            <div className="field">
              <LockKeyhole size={19} aria-hidden="true" />
              <input id="password" name="password" type={visible ? 'text' : 'password'}
                autoComplete="current-password" maxLength={1024} required />
              <button type="button" className="icon-button password-button"
                aria-label={visible ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
                onClick={() => setVisible(value => !value)}>
                {visible ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
              </button>
            </div>
            {error && <p className="form-error" role="alert">{error}</p>}
            <button className="primary-button login-submit" disabled={pending}>
              {pending ? 'Đang đăng nhập…' : 'Đăng nhập'}
              <ArrowRight size={18} aria-hidden="true" />
            </button>
          </form>
        </section>
      </div>
    </main>
  )
}
