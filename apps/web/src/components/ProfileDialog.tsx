import { useEffect, useState, type FormEvent } from 'react'
import { request } from '../services/auth'
import { Avatar, avatarImage } from './Avatar'
import { AvatarCrop } from './AvatarCrop'
import { GroupDialog } from './GroupDialog'

interface Profile {
  display_name: string
  bio: string
  avatar_url: string | null
}

export function ProfileDialog({ onClose, onChange, onPassword }: {
  onClose: () => void; onChange: () => void; onPassword: () => void
}) {
  const [profile, setProfile] = useState<Profile>()
  const [file, setFile] = useState<File>()
  const [cropped, setCropped] = useState<File>()
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const [notice, setNotice] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    request('profiles/me', { signal: controller.signal }).then(response => response.json()).then(value => {
      if (!controller.signal.aborted) setProfile(value)
    }, () => { if (!controller.signal.aborted) setError('Không thể tải hồ sơ.') })
    return () => controller.abort()
  }, [])

  async function save(path: string, options: RequestInit) {
    setPending(true)
    setError('')
    setNotice('')
    try {
      const next = await request(path, options).then(response => response.json()) as Profile
      setProfile(current => path.endsWith('/avatar') && current ? { ...current, avatar_url: next.avatar_url } : next)
      setFile(undefined)
      setCropped(undefined)
      setNotice('Đã lưu.')
      onChange()
    } catch { setError('Không thể lưu hồ sơ hoặc ảnh đại diện. Vui lòng thử lại.') }
    finally { setPending(false) }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    if (profile && !pending) void save('profiles/me', { method: 'PATCH', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ display_name: profile.display_name, bio: profile.bio }) })
  }

  const image = avatarImage(profile?.avatar_url ?? undefined)
  return <GroupDialog title="Hồ sơ cá nhân" pending={pending} onClose={onClose}>
    <div className="organization-form">
      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      {profile && <>
        {image ? <img className="profile-avatar-preview" src={image} alt="Ảnh đại diện cá nhân" /> :
          <Avatar name={profile.display_name} />}
        <label>Ảnh đại diện<input type="file" accept="image/jpeg,image/png,image/webp" disabled={pending}
          onChange={event => { setFile(event.target.files?.[0]); setCropped(undefined) }} /></label>
        <label>Chụp ảnh<input type="file" accept="image/*" capture="user" disabled={pending}
          onChange={event => { setFile(event.target.files?.[0]); setCropped(undefined) }} /></label>
        {file && <AvatarCrop file={file} onReady={setCropped} />}
        <div className="organization-actions">
          {cropped && <button type="button" className="secondary-button" disabled={pending}
            onClick={() => void save('profiles/me/avatar', { method: 'POST', body: cropped })}>Lưu ảnh</button>}
          {image && <button type="button" className="secondary-button" disabled={pending} onClick={() => {
            if (window.confirm('Xóa ảnh đại diện?')) void save('profiles/me/avatar', { method: 'DELETE' })
          }}>Xóa ảnh</button>}
        </div>
        <form className="organization-form" onSubmit={submit}>
          <label>Tên hiển thị<input value={profile.display_name} maxLength={100} required disabled={pending}
            onChange={event => setProfile({ ...profile, display_name: event.target.value })} /></label>
          <label>Giới thiệu<textarea value={profile.bio} maxLength={500} disabled={pending}
            onChange={event => setProfile({ ...profile, bio: event.target.value })} /></label>
          <button className="primary-button" disabled={pending}>Lưu hồ sơ</button>
        </form>
        <button type="button" className="secondary-button" disabled={pending} onClick={onPassword}>Đổi mật khẩu</button>
      </>}
    </div>
  </GroupDialog>
}
