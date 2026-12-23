import { useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowRight, Eye, EyeOff, LockKeyhole, UserRound } from 'lucide-react'
import { Brand } from '../components/Brand'
import { ThemeButton } from '../components/ThemeButton'
import type { ThemeControls } from '../components/ThemeButton'
import { ApiError, completeDeviceChallenge, login, type DeviceChallenge } from '../services/auth'
import type { Account } from '../types/chat'

interface Props extends ThemeControls {
  onLogin: (account: Account) => void
}

export function LoginPage({ onLogin, theme, toggleTheme }: Props) {
  const [pending, setPending] = useState(false)
  const [visible, setVisible] = useState(false)
  const [error, setError] = useState('')
  const [challenge, setChallenge] = useState<DeviceChallenge>()

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    const fields = new FormData(event.currentTarget)
    setPending(true)
    setError('')
    try {
      if (challenge) onLogin(await completeDeviceChallenge(String(fields.get('code') ?? '').trim()))
      else {
        const account = await login(String(fields.get('username')).trim(), String(fields.get('password')), fields.has('remember'))
        if ('challenge' in account) setChallenge(account)
        else onLogin(account)
      }
    } catch (cause) {
      if (challenge && cause instanceof ApiError && cause.status === 409) {
        setError('Yêu cầu đang chờ phê duyệt trên thiết bị tin cậy.')
      } else if (challenge && cause instanceof ApiError && [401, 410].includes(cause.status)) {
        setError('Yêu cầu đã hết hạn hoặc bị từ chối. Hãy đăng nhập lại.')
      } else if (challenge && cause instanceof ApiError && cause.status === 403) {
        setError('Mã xác thực không hợp lệ hoặc đã được dùng.')
      } else if (cause instanceof ApiError && cause.status === 401) {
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
          <h1 id="login-title">{challenge ? 'Xác thực thiết bị' : 'Đăng nhập'}</h1>
          <p className="muted">{challenge ? `Nhập mã Authenticator, mã khôi phục hoặc phê duyệt trên thiết bị tin cậy trong ${challenge.expires_in} giây.`
            : 'Sử dụng tài khoản nội bộ của bạn.'}</p>
          <form key={String(Boolean(challenge))} className="login-form" onSubmit={submit} aria-busy={pending}>
            {challenge ? <>
              <label htmlFor="verification-code">Mã xác thực hoặc mã khôi phục</label>
              <div className="field"><input id="verification-code" name="code" autoComplete="one-time-code"
                maxLength={64} autoCapitalize="none" spellCheck={false} /></div>
              <button type="button" className="secondary-button" disabled={pending}
                onClick={() => { setChallenge(undefined); setError('') }}>Quay lại đăng nhập</button>
            </> : <>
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
            <label className="remember-session">
              <input type="checkbox" name="remember" /> Giữ đăng nhập trên thiết bị này
            </label>
            </>}
            {error && <p className="form-error" role="alert">{error}</p>}
            <button className="primary-button login-submit" disabled={pending}>
              {pending ? 'Đang xác thực…' : challenge ? 'Xác thực hoặc kiểm tra phê duyệt' : 'Đăng nhập'}
              <ArrowRight size={18} aria-hidden="true" />
            </button>
          </form>
        </section>
      </div>
    </main>
  )
}
