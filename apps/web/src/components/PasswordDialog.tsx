import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, changePassword } from '../services/auth'
import { GroupDialog } from './GroupDialog'

export function PasswordDialog({ onClose, onLogout }: { onClose: () => void; onLogout: () => void }) {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const replacement = String(data.get('replacement'))
    if (replacement !== data.get('confirm')) { setError('Mật khẩu xác nhận chưa khớp.'); return }
    setPending(true)
    setError('')
    try {
      await changePassword(String(data.get('current')), replacement)
      onLogout()
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 401) onLogout()
      else setError(cause instanceof ApiError && cause.status === 429 ? 'Quá nhiều lần thử. Vui lòng chờ rồi thử lại.'
        : cause instanceof ApiError && cause.status === 403 ? 'Mật khẩu hiện tại không đúng.'
          : 'Không thể đổi mật khẩu. Dùng mật khẩu mới khác mật khẩu hiện tại.')
    } finally { setPending(false) }
  }
  return <GroupDialog title="Đổi mật khẩu" pending={pending} onClose={onClose}>
    <form onSubmit={event => void submit(event)}>
      <fieldset disabled={pending}>
        <label htmlFor="current-password">Mật khẩu hiện tại</label>
        <input id="current-password" name="current" type="password" autoComplete="current-password" required maxLength={1024} />
        <label htmlFor="replacement-password">Mật khẩu mới</label>
        <input id="replacement-password" name="replacement" type="password" autoComplete="new-password" required minLength={12} maxLength={1024} />
        <label htmlFor="confirm-password">Nhập lại mật khẩu mới</label>
        <input id="confirm-password" name="confirm" type="password" autoComplete="new-password" required minLength={12} maxLength={1024} />
      </fieldset>
      {error && <p role="alert" className="form-error">{error}</p>}
      <footer><button className="primary-button" disabled={pending}>Đổi mật khẩu</button></footer>
    </form>
  </GroupDialog>
}
