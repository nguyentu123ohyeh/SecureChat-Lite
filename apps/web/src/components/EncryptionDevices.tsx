import { useEffect, useState } from 'react'
import {
  enrollEncryptionDevice, listEncryptionDevices, localEncryptionDevice, removeRevokedLocalDevice, revokeEncryptionDevice,
  type EncryptionDevice,
} from '../services/encryptionDevices'

export function EncryptionDevices({ accountId }: { accountId: string }) {
  const [devices, setDevices] = useState<EncryptionDevice[]>()
  const [localId, setLocalId] = useState<string>()
  const [pending, setPending] = useState(false)
  const [status, setStatus] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    void listEncryptionDevices(controller.signal).then(async rows => {
      if (controller.signal.aborted) return
      setDevices(rows)
      try {
        const local = await localEncryptionDevice(accountId)
        const revoked = local && rows.find(row => row.id === local.id && row.revoked_at)
        if (revoked) await removeRevokedLocalDevice(accountId, revoked.id)
        if (!controller.signal.aborted) setLocalId(revoked ? undefined : local?.id)
      } catch {
        if (!controller.signal.aborted) setStatus('Không truy cập được bộ nhớ khóa trên thiết bị.')
      }
    }).catch(() => {})
    return () => controller.abort()
  }, [accountId])

  async function enroll() {
    setPending(true)
    setStatus('')
    try {
      const device = await enrollEncryptionDevice(accountId)
      setLocalId(device.id)
      setDevices(await listEncryptionDevices())
      setStatus('Đã đăng ký khóa công khai của thiết bị.')
    } catch { setStatus('Không thể đăng ký thiết bị. Kiểm tra kết nối và khả năng hỗ trợ Ed25519.') }
    finally { setPending(false) }
  }

  async function revoke(id: string) {
    if (!window.confirm('Thu hồi khóa đăng ký của thiết bị này?')) return
    setPending(true)
    setStatus('')
    try {
      await revokeEncryptionDevice(id)
      if (localId === id) {
        await removeRevokedLocalDevice(accountId, id)
        setLocalId(undefined)
      }
      setDevices(await listEncryptionDevices())
      setStatus('Đã thu hồi đăng ký thiết bị.')
    } catch { setStatus('Không thể cập nhật danh sách thiết bị. Vui lòng tải lại.') }
    finally { setPending(false) }
  }

  if (!devices) return null
  const active = devices.filter(device => !device.revoked_at)
  return <details>
    <summary>Thiết bị mã hóa</summary>
    <p>Khóa đăng ký thiết bị. Tin nhắn và tài liệu hiện vẫn dùng chế độ mã hóa hiện hành.</p>
    {!active.some(device => device.id === localId) &&
      <button type="button" className="secondary-button" disabled={pending} onClick={() => { void enroll() }}>
        Đăng ký thiết bị này
      </button>}
    <ul>
      {active.map(device => <li key={device.id}>
        <p>{device.id === localId ? 'Thiết bị này' : 'Thiết bị đã đăng ký'}</p>
        <code>{device.signing_key.match(/.{1,8}/g)?.join(' ')}</code>
        <button type="button" className="secondary-button" disabled={pending} onClick={() => { void revoke(device.id) }}>
          Thu hồi thiết bị
        </button>
      </li>)}
    </ul>
    {status && <p role="status">{status}</p>}
  </details>
}
