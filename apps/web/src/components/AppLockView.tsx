import { useState, type FormEvent } from 'react'
import { lockMinutes, type AppLock } from '../hooks/useAppLock'
import { ApiError } from '../services/auth'
import { Brand } from './Brand'
import { GroupDialog } from './GroupDialog'

function feedback(cause: unknown) {
  if (cause instanceof ApiError) {
    if (cause.status === 429) return 'Đã thử xác thực quá nhiều lần. Vui lòng chờ.'
    if (cause.status === 401 || cause.status === 403) return 'Mật khẩu không đúng hoặc phiên đã hết hạn.'
  }
  return cause instanceof Error ? cause.message : 'Không thể cập nhật khóa ứng dụng.'
}

export function LockedApp({ appLock, onLogout }: { appLock: AppLock; onLogout: () => void }) {
  const [recovery, setRecovery] = useState(false)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const field = String(new FormData(event.currentTarget).get('credential') ?? '')
    setPending(true)
    setError('')
    try { if (recovery) await appLock.configure(field); else await appLock.unlock(field) }
    catch (cause) { setError(feedback(cause)) }
    finally { setPending(false) }
  }
  return <main className="session-status">
    <Brand />
    <form className="organization-form" onSubmit={submit}>
      <h1>Ứng dụng đã khóa</h1>
      <label>{recovery ? 'Mật khẩu tài khoản' : 'Mã khóa ứng dụng'}
        <input key={String(recovery)} type="password" name="credential" required
          inputMode={recovery ? 'text' : 'numeric'} maxLength={recovery ? 1024 : 6}
          pattern={recovery ? undefined : '[0-9]{6}'} autoComplete={recovery ? 'current-password' : 'off'} />
      </label>
      {error && <p className="form-error" role="alert">{error}</p>}
      <button className="primary-button" disabled={pending}>{recovery ? 'Xác thực và tắt khóa' : 'Mở khóa'}</button>
      <button className="secondary-button" type="button" disabled={pending}
        onClick={() => { setRecovery(value => !value); setError('') }}>{recovery ? 'Dùng mã khóa' : 'Quên mã khóa'}</button>
      <button className="secondary-button" type="button" disabled={pending} onClick={onLogout}>Đăng xuất</button>
    </form>
  </main>
}

export function AppLockSettings({ appLock, onClose }: { appLock: AppLock; onClose: () => void }) {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const password = String(fields.get('password') ?? '')
    const disable = (event.nativeEvent as SubmitEvent).submitter?.getAttribute('value') === 'disable'
    setPending(true)
    setError('')
    setNotice('')
    try {
      const pin = String(fields.get('pin') ?? '')
      const minutes = lockMinutes.find(value => value === Number(fields.get('minutes'))) ?? 5
      if (!disable && pin !== fields.get('confirmation')) throw new Error('Hai mã khóa không khớp.')
      await appLock.configure(password, disable ? undefined : { pin, minutes, background: fields.has('background') })
      setNotice(disable ? 'Đã tắt khóa ứng dụng.' : 'Đã lưu khóa ứng dụng.')
    } catch (cause) { setError(feedback(cause)) }
    finally { setPending(false) }
  }
  return <GroupDialog title="Khóa ứng dụng" pending={pending} onClose={onClose}>
    <form key={String(Boolean(appLock.policy))} className="organization-form" onSubmit={submit}>
      <p className="muted">Khóa giao diện trong trình duyệt này. Thông báo chỉ hiện nội dung chung khi bật khóa.</p>
      <label>Mật khẩu tài khoản<input name="password" type="password" autoComplete="current-password" maxLength={1024} required /></label>
      <label>Mã khóa mới<input name="pin" type="password" inputMode="numeric" maxLength={6} pattern="[0-9]{6}" autoComplete="off" /></label>
      <label>Nhập lại mã khóa<input name="confirmation" type="password" inputMode="numeric" maxLength={6} autoComplete="off" /></label>
      <label>Tự khóa sau<select name="minutes" defaultValue={appLock.policy?.minutes ?? 5}>
        {lockMinutes.map(minutes => <option key={minutes} value={minutes}>{minutes === 60 ? '1 giờ' : `${minutes} phút`}</option>)}
      </select></label>
      <label className="organization-check"><input name="background" type="checkbox" defaultChecked={appLock.policy?.background ?? true} />Khóa khi chuyển nền</label>
      {notice && <p role="status">{notice}</p>}
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="organization-actions">
        {appLock.policy && <>
          <button className="secondary-button" type="button" disabled={pending} onClick={appLock.lock}>Khóa ngay</button>
          <button className="secondary-button" value="disable" disabled={pending}>Tắt khóa</button>
        </>}
        <button className="primary-button" disabled={pending}>Lưu khóa</button>
      </div>
    </form>
  </GroupDialog>
}
