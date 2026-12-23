import { useEffect, useState } from 'react'
import { request } from '../services/auth'
import { GroupDialog } from './GroupDialog'

interface Device {
  id: string
  current: boolean
  label: string | null
  platform: string | null
  browser: string | null
  mode: 'web' | 'pwa' | null
  started_at: string
  active_at: string
  trusted: boolean
}

const dateTime = new Intl.DateTimeFormat('vi', { dateStyle: 'short', timeStyle: 'short' })

export function SessionDevices({ onClose }: { onClose: () => void }) {
  const [items, setItems] = useState<Device[]>([])
  const [revision, setRevision] = useState(0)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [loaded, setLoaded] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    request('auth/devices', { signal: controller.signal, cache: 'no-store' }).then(response => response.json()).then(list => {
      if (!controller.signal.aborted) { setItems(list); setLoaded(true) }
    }, () => { if (!controller.signal.aborted) setError('Không thể tải danh sách phiên.') })
    return () => controller.abort()
  }, [revision])

  async function save(path: string, options: RequestInit) {
    setPending(true)
    setError('')
    try { await request(path, options); setRevision(value => value + 1) }
    catch { setError('Không thể cập nhật phiên. Vui lòng thử lại.') }
    finally { setPending(false) }
  }

  return <GroupDialog title="Thiết bị đăng nhập" pending={pending} onClose={onClose}>
    <div className="organization-form">
      {error && <p className="form-error" role="alert">{error}</p>}
      {!loaded && !error && <p role="status">Đang tải phiên…</p>}
      <ul className="session-device-list">
        {items.map(item => <li key={item.id}>
          <strong>{item.label ?? item.browser ?? 'Phiên đăng nhập'}{item.current ? ' · Thiết bị hiện tại' : ''}</strong>
          <p>{[item.platform, item.browser, item.mode === 'pwa' ? 'PWA' : item.mode === 'web' ? 'Web' : null].filter(Boolean).join(' · ')}</p>
          <small>Đăng nhập {dateTime.format(new Date(item.started_at))} · Hoạt động {dateTime.format(new Date(item.active_at))}</small>
          {item.trusted && <button className="secondary-button" type="button" disabled={pending}
            onClick={() => {
              if (window.confirm('Thu hồi trạng thái tin cậy? Phiên vẫn đăng nhập.'))
                void save(`auth/devices/${item.id}/trust`, { method: 'DELETE' })
            }}>Thu hồi tin cậy</button>}
          <form onSubmit={event => {
            event.preventDefault()
            const label = new FormData(event.currentTarget).get('label')?.toString().trim()
            if (label) void save(`auth/devices/${item.id}`, { method: 'PATCH',
              headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ label }) })
          }}>
            <label>Tên phiên<input name="label" defaultValue={item.label ?? ''} maxLength={80} required disabled={pending} /></label>
            <button className="secondary-button" disabled={pending}>Đổi tên</button>
            {!item.current && <button className="secondary-button" type="button" disabled={pending}
              onClick={() => {
                if (window.confirm('Đăng xuất phiên này?')) void save(`auth/devices/${item.id}`, { method: 'DELETE' })
              }}>Đăng xuất phiên</button>}
          </form>
        </li>)}
      </ul>
      {items.some(item => !item.current) && <button className="secondary-button" disabled={pending} type="button"
        onClick={() => { if (window.confirm('Đăng xuất tất cả phiên khác?')) void save('auth/devices/others', { method: 'DELETE' }) }}>
        Đăng xuất tất cả phiên khác
      </button>}
    </div>
  </GroupDialog>
}
