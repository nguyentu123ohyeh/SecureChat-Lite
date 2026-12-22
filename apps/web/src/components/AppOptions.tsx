import { useEffect, useState } from 'react'
import { request } from '../services/auth'
import { hasDrafts } from '../services/drafts'
import { GroupDialog } from './GroupDialog'
import { EncryptionDevices } from './EncryptionDevices'

interface InstallPrompt extends Event {
  prompt(): Promise<{ outcome: 'accepted' | 'dismissed' }>
}

let installPrompt: InstallPrompt | undefined
const installEvent = 'securechat-install-change'
if ('serviceWorker' in navigator) {
  window.addEventListener('beforeinstallprompt', event => {
    event.preventDefault()
    installPrompt = event as InstallPrompt
    window.dispatchEvent(new Event(installEvent))
  })
  window.addEventListener('appinstalled', () => {
    installPrompt = undefined
    window.dispatchEvent(new Event(installEvent))
  })
}

let registration: Promise<ServiceWorkerRegistration | undefined> | undefined
const readyUpdate = 'securechat-update-ready'
let checkedAt = 0
let reloadRequired = false

export function registerApp() {
  if (import.meta.env.PROD && 'serviceWorker' in navigator && window.isSecureContext) {
    registration ??= navigator.serviceWorker.register('/sw.js', { updateViaCache: 'none' }).then(current => {
      let controller = navigator.serviceWorker.controller
      function announce() {
        window.dispatchEvent(new CustomEvent(readyUpdate, { detail: reloadRequired || Boolean(current.waiting) }))
      }
      function controllerChanged() {
        const next = navigator.serviceWorker.controller
        if (controller && next && controller !== next) reloadRequired = true
        controller = next
        announce()
      }
      function watch() {
        current.installing?.addEventListener('statechange', announce)
        announce()
      }
      function check() {
        if (document.visibilityState !== 'visible' || !navigator.onLine || Date.now() - checkedAt < 60000) return
        checkedAt = Date.now()
        void current.update().then(announce, () => {})
      }
      current.addEventListener('updatefound', watch)
      navigator.serviceWorker.addEventListener('controllerchange', controllerChanged)
      document.addEventListener('visibilitychange', check)
      window.addEventListener('online', check)
      watch()
      check()
      return current
    }).catch(() => undefined)
  }
  return registration
}

export function useWaitingUpdate() {
  const [waiting, setWaiting] = useState(false)
  useEffect(() => {
    let open = true
    const update = (event: Event) => setWaiting((event as CustomEvent<boolean>).detail)
    window.addEventListener(readyUpdate, update)
    void registration?.then(current => { if (open) setWaiting(reloadRequired || Boolean(current?.waiting)) })
    return () => { open = false; window.removeEventListener(readyUpdate, update) }
  }, [])
  return waiting
}

export function syncBadge(count: number) {
  if (count) void navigator.setAppBadge?.(count).catch(() => {})
  else void navigator.clearAppBadge?.().catch(() => {})
}

export async function clearDeviceNotifications() {
  const worker = await registration
  await (await worker?.pushManager?.getSubscription())?.unsubscribe()
  for (const notification of await worker?.getNotifications() ?? []) notification.close()
  syncBadge(0)
}

function keyBytes(key: string) {
  const padded = key + '='.repeat((4 - key.length % 4) % 4)
  return Uint8Array.from(atob(padded.replaceAll('-', '+').replaceAll('_', '/')), char => char.charCodeAt(0))
}

type PushSettings = { public_key: string | null; enabled: boolean }
type PreviewMode = 'generic' | 'sender' | 'content'

export function AppOptions({ accountId, onClose, theme, toggleTheme }: {
  accountId: string; onClose: () => void; theme: 'light' | 'dark'; toggleTheme: () => void
}) {
  const [worker, setWorker] = useState<ServiceWorkerRegistration>()
  const [active, setActive] = useState(false)
  const [deviceSubscription, setDeviceSubscription] = useState<PushSubscription | null>(null)
  const [waiting, setWaiting] = useState<ServiceWorker>()
  const updateAvailable = useWaitingUpdate()
  const [settings, setSettings] = useState<PushSettings>()
  const [preview, setPreview] = useState<PreviewMode>()
  const [status, setStatus] = useState('')
  const [backend, setBackend] = useState<{ revision: string; schema: string }>()
  const [publishedFrontend, setPublishedFrontend] = useState<string>()
  const [pending, setPending] = useState(false)
  const [canInstall, setCanInstall] = useState(Boolean(installPrompt))
  const [sound, setSound] = useState(() => localStorage.getItem('securechat-notification-sound') === 'on')
  const standalone = matchMedia('(display-mode: standalone)').matches
    || Boolean((navigator as Navigator & { standalone?: boolean }).standalone)
  const pushSupported = 'PushManager' in window && 'Notification' in window && active

  useEffect(() => {
    const controller = new AbortController()
    const updateInstall = () => setCanInstall(Boolean(installPrompt))
    window.addEventListener(installEvent, updateInstall)
    let cleanup: (() => void) | undefined
    void registration?.then(current => {
      if (controller.signal.aborted || !current) return
      setWorker(current)
      const update = () => {
        setWaiting(current.waiting ?? undefined)
        setActive(Boolean(current.active))
      }
      let installing: ServiceWorker | null = current.installing
      function track() {
        installing?.removeEventListener('statechange', update)
        installing = current!.installing
        installing?.addEventListener('statechange', update)
      }
      current.addEventListener('updatefound', track)
      navigator.serviceWorker.addEventListener('controllerchange', update)
      track()
      update()
      void current.pushManager?.getSubscription().then(value => {
        if (!controller.signal.aborted) setDeviceSubscription(value)
      }).catch(() => {})
      void current.update().catch(() => {})
      const sync = window.setInterval(update, 1000)
      cleanup = () => {
        window.clearInterval(sync)
        installing?.removeEventListener('statechange', update)
        current.removeEventListener('updatefound', track)
        navigator.serviceWorker.removeEventListener('controllerchange', update)
      }
    })
    void request('push/settings', { signal: controller.signal }).then(async response => {
      const value = await response.json() as PushSettings
      if (!controller.signal.aborted) setSettings(value)
    }).catch(() => {
      if (!controller.signal.aborted) setStatus('Không thể tải cài đặt thông báo.')
    })
    void request('release', { signal: controller.signal, cache: 'no-store' }).then(async response => {
      const release = await response.json()
      if (!controller.signal.aborted) setBackend(release)
    }).catch(() => {})
    void fetch('/release.json', { signal: controller.signal, cache: 'no-store' }).then(async response => {
      if (!response.ok) return
      const release = await response.json() as { revision?: string }
      if (!controller.signal.aborted && typeof release.revision === 'string') setPublishedFrontend(release.revision)
    }).catch(() => {})
    void request('push/preview', { signal: controller.signal }).then(async response => {
      const value = await response.json() as { mode: PreviewMode }
      if (!controller.signal.aborted) setPreview(value.mode)
    }).catch(() => {})
    return () => { controller.abort(); cleanup?.(); window.removeEventListener(installEvent, updateInstall) }
  }, [])

  useEffect(() => {
    worker?.active?.postMessage({ type: 'notification-sound', enabled: sound })
  }, [worker, active, sound])

  async function install() {
    const prompt = installPrompt
    if (!prompt) return
    installPrompt = undefined
    window.dispatchEvent(new Event(installEvent))
    try { await prompt.prompt() } catch { setStatus('Không thể mở hộp thoại cài đặt.') }
  }

  async function changePreview(mode: PreviewMode) {
    setPending(true)
    try {
      await request('push/preview', { method: 'PATCH', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode }) })
      setPreview(mode)
      setStatus('')
    } catch { setStatus('Không thể lưu nội dung thông báo.') }
    finally { setPending(false) }
  }

  async function togglePush() {
    if (!settings?.public_key || !worker?.active || pending) return
    setStatus('')
    setPending(true)
    try {
      if (settings.enabled) {
        await request('push/subscription', { method: 'DELETE' })
        setSettings({ ...settings, enabled: false })
        await clearDeviceNotifications()
        setDeviceSubscription(null)
      } else {
        if (Notification.permission === 'denied') {
          setStatus('Hãy cấp quyền thông báo trong phần cài đặt của trình duyệt hoặc thiết bị.')
          return
        }
        const existing = deviceSubscription
        const subscription = existing ?? await worker.pushManager.subscribe({
          userVisibleOnly: true, applicationServerKey: keyBytes(settings.public_key),
        })
        const { endpoint, keys } = subscription.toJSON()
        try {
          await request('push/subscription', {
            method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ endpoint, keys }),
          })
        } catch (error) {
          if (!existing) await subscription.unsubscribe().catch(() => {})
          throw error
        }
        setDeviceSubscription(subscription)
        setSettings({ ...settings, enabled: true })
      }
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') {
        setStatus('Trình duyệt chưa kết nối được dịch vụ push. Kiểm tra mạng và thử lại từ ứng dụng đã cài.')
      } else if (error instanceof DOMException && error.name === 'NotAllowedError') {
        setStatus('Quyền thông báo chưa được cấp. Kiểm tra cài đặt của trình duyệt hoặc thiết bị.')
      } else setStatus('Không thể cập nhật thông báo. Vui lòng thử lại.')
    }
    finally { setPending(false) }
  }

  function updateApp() {
    if (hasDrafts()) {
      setStatus('Bản cập nhật đang chờ. Gửi hoặc xóa bản nháp trước khi tải lại.')
      return
    }
    if (!worker) return
    const update = worker.waiting
    if (!update) {
      location.reload()
      return
    }
    const reload = () => {
      window.clearTimeout(timer)
      if (!hasDrafts()) location.reload()
      else setStatus('Đã cài bản cập nhật. Gửi hoặc xóa bản nháp trước khi tải lại.')
    }
    const timer = window.setTimeout(() => {
      navigator.serviceWorker.removeEventListener('controllerchange', reload)
      setStatus('Chưa cập nhật được ứng dụng. Vui lòng thử lại.')
    }, 5000)
    navigator.serviceWorker.addEventListener('controllerchange', reload, { once: true })
    update.postMessage('UPDATE')
  }

  const releaseChanged = publishedFrontend && publishedFrontend !== 'development'
    && import.meta.env.VITE_RELEASE_ID && publishedFrontend !== import.meta.env.VITE_RELEASE_ID

  async function checkUpdate() {
    if (!worker) return
    try {
      await worker.update()
      setWaiting(worker.waiting ?? undefined)
      setStatus(worker.waiting || worker.installing ? 'Đã tìm thấy bản cập nhật.' : 'Bạn đang dùng phiên bản mới nhất.')
    } catch { setStatus('Không kiểm tra được bản cập nhật. Vui lòng thử lại khi có mạng.') }
  }

  return <GroupDialog title="Ứng dụng và thông báo" pending={pending} onClose={onClose}>
    <div className="app-options">
      <label>Giao diện<select value={theme} onChange={toggleTheme}><option value="light">Sáng</option><option value="dark">Tối</option></select></label>
      {(waiting || updateAvailable || releaseChanged) && <button className="secondary-button" onClick={updateApp}>Cập nhật và tải lại</button>}
      {settings?.public_key && pushSupported
        ? <button className="secondary-button" disabled={pending} aria-pressed={settings.enabled}
          onClick={() => { void togglePush() }}>{settings.enabled ? 'Tắt thông báo tin nhắn' : 'Bật thông báo tin nhắn'}</button>
        : <p>Thông báo cần trình duyệt hỗ trợ. Trên iOS/iPadOS 16.4 trở lên, hãy mở từ màn hình chính.</p>}
      {preview && <label>Nội dung thông báo
        <select value={preview} disabled={pending} onChange={event => { void changePreview(event.currentTarget.value as PreviewMode) }}>
          <option value="generic">Chỉ thông báo chung</option>
          <option value="sender">Hiện tên người gửi</option>
          <option value="content">Hiện tên người gửi và nội dung</option>
        </select>
      </label>}
      {preview && preview !== 'generic' && <p>Màn hình khóa có thể hiển thị thông tin đã chọn.</p>}
      <p>Để chia sẻ trạng thái Online, mở Thông tin hội thoại trong chat cá nhân.</p>
      <label className="app-option-check"><input type="checkbox" checked={sound} onChange={event => {
        setSound(event.target.checked)
        localStorage.setItem('securechat-notification-sound', event.target.checked ? 'on' : 'off')
      }} /> Âm thanh thông báo</label>
      {status && <p role="status">{status}</p>}
      <EncryptionDevices accountId={accountId} />
      <details>
        <summary>Cài đặt, cập nhật và chẩn đoán</summary>
        {standalone ? <p>SecureChat Lite đang chạy ở chế độ ứng dụng.</p> : <>
          {canInstall && <button className="primary-button" onClick={() => { void install() }}>Cài đặt ứng dụng</button>}
          <p>iPhone hoặc iPad · Mở bằng Safari, chọn Chia sẻ rồi Thêm vào MH chính.</p>
          <p>Android · Mở bằng Chrome, chọn Cài đặt ứng dụng hoặc Thêm vào màn hình chính.</p>
        </>}
        {!waiting && worker && <button className="secondary-button" onClick={() => { void checkUpdate() }}>Kiểm tra bản cập nhật</button>}
        <p>Frontend · {import.meta.env.VITE_RELEASE_ID || 'development'}</p>
        <p>Backend · {backend?.revision ?? 'Chưa xác minh'}</p>
        {backend?.schema && <p>Schema · {backend.schema}</p>}
        <p>Service Worker · {worker?.waiting ? 'waiting' : worker?.installing ? 'installing' : active ? 'active' : 'chưa hoạt động'}</p>
        <p>HTTPS bảo mật · {window.isSecureContext ? 'Có' : 'Không'}</p>
        <p>Quyền thông báo · {'Notification' in window ? Notification.permission : 'không hỗ trợ'}</p>
        <p>Đăng ký push trên thiết bị · {deviceSubscription ? 'Có' : 'Không'}</p>
      </details>
    </div>
  </GroupDialog>
}
