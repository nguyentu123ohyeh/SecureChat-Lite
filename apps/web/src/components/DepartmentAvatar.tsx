import { useState } from 'react'
import { updateDepartmentAvatar } from '../services/organization'
import { Avatar } from './Avatar'
import { AvatarCrop } from './AvatarCrop'

export function DepartmentAvatar({ id, name, src, onChange }: {
  id: string; name: string; src?: string | null; onChange: () => void
}) {
  const [file, setFile] = useState<File>()
  const [cropped, setCropped] = useState<File>()
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  async function save(image?: File) {
    setPending(true)
    setError('')
    try { await updateDepartmentAvatar(id, image); setFile(undefined); setCropped(undefined); onChange() }
    catch { setError('Không thể cập nhật ảnh phòng ban.') }
    finally { setPending(false) }
  }
  return <div className="organization-form">
    <Avatar name={name} src={src ?? undefined} group />
    <label>Ảnh phòng ban<input type="file" accept="image/jpeg,image/png,image/webp" disabled={pending}
      onChange={event => { setFile(event.target.files?.[0]); setCropped(undefined) }} /></label>
    {file && <AvatarCrop file={file} onReady={setCropped} />}
    {cropped && <button type="button" className="secondary-button" disabled={pending} onClick={() => void save(cropped)}>Lưu ảnh phòng ban</button>}
    {src && <button type="button" className="secondary-button" disabled={pending}
      onClick={() => { if (window.confirm('Xóa ảnh phòng ban?')) void save() }}>Xóa ảnh phòng ban</button>}
    {error && <p className="form-error" role="alert">{error}</p>}
  </div>
}
