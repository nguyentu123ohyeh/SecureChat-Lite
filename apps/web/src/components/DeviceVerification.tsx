import { useEffect, useState, type FormEvent } from 'react'
import { ApiError, request } from '../services/auth'
import { GroupDialog } from './GroupDialog'

type Pending = { id: string; mode: string | null; expires_at: string }
type State = { enabled: boolean; trusted: boolean }

export function DeviceVerification({ revision, onClose }: { revision: number; onClose: () => void }) {
  const [state, setState] = useState<State>()
  const [items, setItems] = useState<Pending[]>([])
  const [secret, setSecret] = useState('')
  const [codes, setCodes] = useState<string[]>([])
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    Promise.all([
      request('auth/verification', { signal: controller.signal }).then(response => response.json()),
      request('auth/verification/requests', { signal: controller.signal }).then(response => response.json()),
    ]).then(([verification, requests]) => {
      if (!controller.signal.aborted) { setState(verification); setItems(requests) }
    }, () => { if (!controller.signal.aborted) setError('Không thể tải cài đặt xác thực.') })
    return () => controller.abort()
  }, [revision, reload])

  async function post(path: string, fields: object, done?: (response: Response) => Promise<void>) {
    setPending(true)
    setError('')
    try {
      const response = await request(`auth/verification/${path}`, { method: 'POST',
        headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(fields) })
      await done?.(response)
      setReload(value => value + 1)
    } catch (cause) {
      setError(cause instanceof ApiError && cause.status === 429
        ? 'Đã thử quá nhiều lần. Vui lòng chờ.' : 'Không thể xác thực yêu cầu. Kiểm tra mật khẩu, mã và thời hạn.')
    } finally { setPending(false) }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const inputs = new FormData(event.currentTarget)
    const password = String(inputs.get('password') ?? '')
    const code = String(inputs.get('code') ?? '').trim()
    if (state?.enabled) void post('disable', { password, code }, async () => { setCodes([]); setSecret('') })
    else if (secret) void post('enable', { code }, async response => {
      const result = await response.json() as { recovery_codes: string[] }
      setSecret('')
      setCodes(result.recovery_codes)
    })
    else void post('setup', { password }, async response => { setSecret((await response.json()).secret) })
  }

  return <GroupDialog title="Xác thực thiết bị mới" pending={pending} onClose={onClose}>
    <div className="organization-form">
      {error && <p role="alert" className="form-error">{error}</p>}
      {codes.length > 0 && <section aria-label="Mã khôi phục">
        <p>Lưu các mã khôi phục ở nơi an toàn. Mỗi mã dùng một lần và chỉ hiện ở đây.</p>
        <ul className="recovery-codes">{codes.map(code => <li key={code}><code>{code}</code></li>)}</ul>
        <button type="button" className="secondary-button" onClick={() => setCodes([])}>Đã lưu mã</button>
      </section>}
      {state?.enabled && <p>{state.trusted ? 'Phiên hiện tại được phép phê duyệt.' : 'Phiên hiện tại chưa được tin cậy.'}</p>}
      {items.map(item => <section key={item.id} className="organization-card">
        <p>Yêu cầu đăng nhập {item.mode === 'pwa' ? 'PWA' : 'Web'}. Hết hạn lúc {new Date(item.expires_at).toLocaleTimeString('vi')}.</p>
        <div className="organization-actions">
          <button type="button" className="secondary-button" disabled={pending}
            onClick={() => void post(`requests/${item.id}`, { approve: false })}>Từ chối</button>
          <button type="button" className="primary-button" disabled={pending}
            onClick={() => void post(`requests/${item.id}`, { approve: true })}>Phê duyệt</button>
        </div>
      </section>)}
      {state && !codes.length && <form key={secret ? 'confirm' : state.enabled ? 'disable' : 'start'} className="organization-form" onSubmit={submit}>
        {secret && <p>Thêm khóa này vào ứng dụng Authenticator theo thiết lập dựa trên thời gian. <code>{secret}</code></p>}
        {(!secret || state.enabled) && <label>Mật khẩu tài khoản<input name="password" type="password" autoComplete="current-password"
          maxLength={1024} required /></label>}
        {(secret || state.enabled) && <label>{state.enabled ? 'Mã xác thực hoặc mã khôi phục' : 'Mã Authenticator'}
          <input name="code" autoComplete="one-time-code" inputMode={state.enabled ? 'text' : 'numeric'} maxLength={64} required /></label>}
        <button className={state.enabled ? 'secondary-button' : 'primary-button'} disabled={pending}>
          {state.enabled ? 'Tắt xác thực thiết bị mới' : secret ? 'Xác nhận bật xác thực' : 'Thiết lập Authenticator'}
        </button>
      </form>}
    </div>
  </GroupDialog>
}
