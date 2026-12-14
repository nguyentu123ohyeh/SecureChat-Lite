import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { X } from 'lucide-react'
import { createUser, runUserAction, updateUser } from '../services/admin'
import type { ManagedUser, UserAction, UserFields } from '../services/admin'
import { ApiError } from '../services/auth'

export type AccountOperation =
  | { kind: 'create' }
  | { kind: 'edit' | UserAction; user: ManagedUser }

const labels = {
  create: 'Tạo tài khoản',
  edit: 'Cập nhật tài khoản',
  lock: 'Khóa tài khoản',
  unlock: 'Mở khóa tài khoản',
  'reset-password': 'Đặt lại mật khẩu',
  'revoke-sessions': 'Thu hồi phiên',
}

const descriptions = {
  lock: 'Tài khoản sẽ bị khóa và tất cả phiên đăng nhập sẽ bị thu hồi.',
  unlock: 'Tài khoản có thể đăng nhập lại bằng mật khẩu hiện tại.',
  'revoke-sessions': 'Tất cả thiết bị sẽ phải đăng nhập lại.',
  'reset-password': 'Mật khẩu cũ và tất cả phiên đăng nhập hiện tại sẽ mất hiệu lực.',
}

function errorMessage(error: unknown) {
  if (error instanceof ApiError) {
    if (error.detail === 'Last active admin') return 'Cần giữ ít nhất một Admin đang hoạt động.'
    if (error.detail === 'Username already exists') return 'Tên đăng nhập đã được sử dụng.'
    if (error.status === 422) return 'Thông tin chưa hợp lệ. Vui lòng kiểm tra lại.'
    if (error.status === 404) return 'Không tìm thấy tài khoản này.'
    if (error.status === 401 || error.status === 403) return 'Bạn không còn quyền thực hiện thao tác này.'
  }
  return 'Không thể thực hiện thao tác. Vui lòng thử lại.'
}

interface Props {
  operation: AccountOperation
  onClose: () => void
  onDone: (message: string, userId: string) => void
  onPermissionError: () => void
}

export function AccountDialog({ operation, onClose, onDone, onPermissionError }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const { kind } = operation
  const user = 'user' in operation ? operation.user : null
  const showAccountFields = kind === 'create' || kind === 'edit'
  const showPassword = kind === 'create' || kind === 'reset-password'
  const danger = kind === 'lock' || kind === 'reset-password' || kind === 'revoke-sessions'

  useEffect(() => {
    const element = dialog.current
    element?.showModal()
    return () => element?.close()
  }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    const data = new FormData(event.currentTarget)
    const password = String(data.get('password') ?? '')
    if (showPassword && (!password.trim() || password !== data.get('confirmation'))) {
      setError('Mật khẩu và xác nhận phải khớp và có ít nhất 12 ký tự.')
      return
    }

    setPending(true)
    setError('')
    try {
      if (kind === 'create' || kind === 'edit') {
        const fields: UserFields = {
          username: String(data.get('username')).trim().toLowerCase(),
          display_name: String(data.get('displayName')).trim(),
          role: data.get('role') === 'admin' ? 'admin' : 'member',
        }
        if (kind === 'create') {
          const created = await createUser({ ...fields, password })
          onDone('Đã tạo tài khoản.', created.id)
        } else {
          const changes: Partial<UserFields> = {}
          if (fields.username !== operation.user.username) changes.username = fields.username
          if (fields.display_name !== operation.user.display_name) changes.display_name = fields.display_name
          if (fields.role !== operation.user.role) changes.role = fields.role
          if (Object.keys(changes).length === 0) {
            onClose()
            return
          }
          await updateUser(operation.user.id, changes)
          onDone('Đã cập nhật tài khoản.', operation.user.id)
        }
      } else {
        await runUserAction(operation.user.id, kind, password)
        const messages = {
          lock: 'Đã khóa tài khoản và thu hồi phiên.',
          unlock: 'Đã mở khóa tài khoản.',
          'revoke-sessions': 'Đã thu hồi toàn bộ phiên.',
          'reset-password': 'Đã đặt lại mật khẩu và thu hồi phiên.',
        }
        onDone(messages[kind], operation.user.id)
      }
    } catch (cause) {
      setError(errorMessage(cause))
      if (cause instanceof ApiError && (cause.status === 401 || cause.status === 403)) onPermissionError()
    } finally {
      setPending(false)
    }
  }

  return (
    <dialog ref={dialog} className="account-dialog" aria-labelledby="account-dialog-title" onCancel={event => {
      event.preventDefault()
      if (!pending) onClose()
    }}>
      <header>
        <h2 id="account-dialog-title">{labels[kind]}</h2>
        <button type="button" className="icon-button" aria-label="Đóng" onClick={onClose} disabled={pending}>
          <X size={20} aria-hidden="true" />
        </button>
      </header>
      {user && <p className="dialog-account">{user.display_name} <span className="muted">@{user.username}</span></p>}
      {kind in descriptions && (
        <p className="muted dialog-description">{descriptions[kind as UserAction]}</p>
      )}
      <form onSubmit={submit} aria-busy={pending}>
        <fieldset disabled={pending}>
          {showAccountFields && (
            <>
              <label htmlFor="admin-display-name">Tên hiển thị</label>
              <input id="admin-display-name" name="displayName" defaultValue={user?.display_name}
                maxLength={100} required />
              <label htmlFor="admin-username">Tên đăng nhập</label>
              <input id="admin-username" name="username" defaultValue={user?.username}
                autoComplete="off" minLength={3} maxLength={64} required />
              <label htmlFor="admin-role">Vai trò</label>
              <select id="admin-role" name="role" defaultValue={user?.role ?? 'member'}>
                <option value="member">Member</option>
                <option value="admin">Admin</option>
              </select>
              {kind === 'edit' && <p className="muted dialog-hint">Đổi vai trò sẽ thu hồi toàn bộ phiên của tài khoản.</p>}
            </>
          )}
          {showPassword && (
            <>
              <label htmlFor="admin-password">Mật khẩu mới</label>
              <input id="admin-password" name="password" type="password" autoComplete="new-password"
                minLength={12} maxLength={1024} required />
              <label htmlFor="admin-confirmation">Nhập lại mật khẩu</label>
              <input id="admin-confirmation" name="confirmation" type="password" autoComplete="new-password"
                minLength={12} maxLength={1024} required />
              <p className="muted dialog-hint">Mật khẩu cần ít nhất 12 ký tự.</p>
            </>
          )}
        </fieldset>
        {error && <p className="form-error" role="alert">{error}</p>}
        <footer>
          <button type="button" className="secondary-button" onClick={onClose} disabled={pending}>Hủy</button>
          <button className={danger ? 'primary-button danger-button' : 'primary-button'} disabled={pending}>
            {pending ? 'Đang xử lý…' : showAccountFields ? labels[kind] : 'Xác nhận'}
          </button>
        </footer>
      </form>
    </dialog>
  )
}
