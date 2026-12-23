import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Info, LogOut, Pencil, UserMinus, UserPlus, X } from 'lucide-react'
import { ApiError } from '../services/auth'
import type { ChatEvent } from '../services/chat'
import { changeGroupRole, getGroup, groupAvatarUrl, groupError, groupRoleLabel, leaveGroup, removeGroupMember } from '../services/groups'
import type { GroupDetails, GroupMember, GroupRole } from '../services/groups'
import type { Conversation } from '../types/chat'
import { Avatar, avatarImage } from './Avatar'
import { GroupDialog } from './GroupDialog'
import { GroupEditor } from './GroupEditor'

type Action =
  | { kind: 'leave' }
  | { kind: 'remove'; member: GroupMember }
  | { kind: 'role'; member: GroupMember; role: GroupRole }

const joinedFormat = new Intl.DateTimeFormat('vi-VN', { dateStyle: 'short', timeStyle: 'short' })

interface Props {
  conversation: Conversation
  accountId: string
  version: number
  subscribe: (listener: (event: ChatEvent) => void) => () => void
  onChange: () => void
  onAccessLost: () => void
  handleAuthError: (error: unknown) => boolean
  options?: ReactNode
}

export function GroupInfoPanel({
  conversation, accountId, version, subscribe, onChange, onAccessLost, handleAuthError, options,
}: Props) {
  const id = conversation.id
  const disclosure = useRef<HTMLDetailsElement>(null)
  const [open, setOpen] = useState(false)
  const [group, setGroup] = useState<GroupDetails | null>(null)
  const [revision, setRevision] = useState(0)
  const [editor, setEditor] = useState<'add' | 'edit' | null>(null)
  const [action, setAction] = useState<Action | null>(null)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [preview, setPreview] = useState(false)
  const image = group ? avatarImage(groupAvatarUrl(group)) : undefined
  const canManageMembers = group?.my_role === 'owner' || group?.my_role === 'admin'

  useEffect(() => subscribe(event => {
    if (event.type === 'conversations.invalidated'
      || ('conversation_id' in event && event.conversation_id === id && (event.type.startsWith('group.') || event.type === 'profile.updated'))) {
      setRevision(value => value + 1)
    }
  }), [subscribe, id])

  useEffect(() => {
    if (!open) return
    const controller = new AbortController()
    getGroup(id, controller.signal).then(
      result => {
        if (controller.signal.aborted) return
        setGroup(result)
        setError('')
      },
      cause => {
        if (controller.signal.aborted || handleAuthError(cause)) return
        setGroup(null)
        setError(groupError(cause))
        if (cause instanceof ApiError && cause.status === 404) onAccessLost()
      },
    )
    return () => controller.abort()
  }, [open, id, version, revision, handleAuthError, onAccessLost])

  function startAction(next: Action) {
    setActionError('')
    setAction(next)
  }

  async function perform() {
    if (!action || pending) return
    setPending(true)
    setActionError('')
    try {
      if (action.kind === 'leave') {
        await leaveGroup(id)
        onAccessLost()
      } else if (action.kind === 'remove') {
        await removeGroupMember(id, action.member.user.id)
        setRevision(value => value + 1)
      } else {
        setGroup(await changeGroupRole(id, action.member.user.id, action.role))
      }
      onChange()
      setAction(null)
    } catch (cause) {
      if (!handleAuthError(cause)) setActionError(groupError(cause))
    } finally {
      setPending(false)
    }
  }

  function closePanel() {
    if (!disclosure.current) return
    disclosure.current.open = false
    disclosure.current.querySelector('summary')?.focus()
  }

  const actionTitle = action?.kind === 'leave' ? 'Rời nhóm'
    : action?.kind === 'remove' ? 'Xóa thành viên'
    : action?.kind === 'role' && action.role === 'owner' ? 'Chuyển quyền sở hữu' : 'Đổi vai trò'

  return (
    <details ref={disclosure} className="chat-info group-info" onToggle={event => setOpen(event.currentTarget.open)}>
      <summary className="icon-button" aria-label="Thông tin nhóm" title="Thông tin nhóm"><Info size={20} aria-hidden="true" /></summary>
      <section className="chat-info-card group-info-card" aria-labelledby="group-info-title">
        <header className="group-info-header">
          <h3 id="group-info-title">Thông tin nhóm</h3>
          <button className="icon-button" type="button" aria-label="Đóng thông tin nhóm" onClick={closePanel}>
            <X size={18} aria-hidden="true" />
          </button>
        </header>
        {error && <p className="form-error" role="alert">{error}</p>}
        {!group && !error && <p className="muted" role="status">Đang tải thông tin nhóm…</p>}
        {group && <>
          <div className="chat-info-profile">
            {image ? <button className="group-avatar-button" type="button" aria-label="Xem ảnh nhóm"
              onClick={() => setPreview(true)}><Avatar name={group.name} src={image} group /></button>
              : <Avatar name={group.name} group />}
            <div>
              <strong>{group.name}</strong>
              {group.description && <p className="group-description">{group.description}</p>}
              <p>Người tạo · {group.creator.display_name}</p>
            </div>
          </div>
          {options}
          {group.my_role === 'owner' && <button type="button" className="secondary-button group-info-action"
            onClick={() => setEditor('edit')}><Pencil size={16} aria-hidden="true" /> Chỉnh sửa nhóm</button>}
          <div className="group-roster-heading">
            <h4>Thành viên ({group.member_count})</h4>
            {canManageMembers && <button type="button" className="icon-button" aria-label="Thêm thành viên"
              title="Thêm thành viên" onClick={() => setEditor('add')}><UserPlus size={18} aria-hidden="true" /></button>}
          </div>
          <ul className="group-roster">
            {group.members.map(member => <li key={member.user.id}>
              <Avatar name={member.user.display_name} src={member.user.avatar_url ?? undefined} />
              <div className="group-member-name">
                <strong>{member.user.display_name}{member.user.id === accountId && ' · Bạn'}</strong>
                <span>{groupRoleLabel[member.role]}</span>
                <span>Tham gia <time dateTime={member.joined_at}>{joinedFormat.format(new Date(member.joined_at))}</time></span>
              </div>
              {group.my_role === 'owner' && member.role !== 'owner' && (
                <select aria-label={`Đổi vai trò @${member.user.username}`} value={member.role}
                  onChange={event => startAction({ kind: 'role', member, role: event.target.value as GroupRole })}>
                  <option value="member">Thành viên</option>
                  <option value="admin">Quản trị</option>
                  <option value="owner">Chuyển quyền sở hữu</option>
                </select>
              )}
              {member.user.id !== accountId && member.role !== 'owner' &&
                (group.my_role === 'owner' || (group.my_role === 'admin' && member.role === 'member')) && (
                  <button type="button" className="icon-button" aria-label={`Xóa @${member.user.username} khỏi nhóm`}
                    title="Xóa khỏi nhóm" onClick={() => startAction({ kind: 'remove', member })}>
                    <UserMinus size={16} aria-hidden="true" />
                  </button>
              )}
            </li>)}
          </ul>
          <button type="button" className="secondary-button group-info-action" disabled={group.my_role === 'owner'}
            onClick={() => startAction({ kind: 'leave' })}><LogOut size={16} aria-hidden="true" /> Rời nhóm</button>
          {group.my_role === 'owner' && <p className="group-dialog-note">Chuyển quyền sở hữu để rời nhóm.</p>}
        </>}
      </section>
      {editor && group && <GroupEditor mode={{ kind: editor, group }} onClose={() => setEditor(null)}
        handleAuthError={handleAuthError} onDone={value => {
          setGroup(value)
          setEditor(null)
          onChange()
        }} />}
      {preview && image && <GroupDialog title="Ảnh đại diện nhóm" pending={false} onClose={() => setPreview(false)}>
        <img className="group-avatar-preview" src={image} alt={group?.name ?? 'Ảnh đại diện nhóm'} />
      </GroupDialog>}
      {action && <GroupDialog title={actionTitle} pending={pending} onClose={() => setAction(null)}>
        <p className="dialog-description">
          {action.kind === 'leave' ? `Bạn sẽ mất quyền truy cập hội thoại ${conversation.name}.`
            : action.kind === 'remove' ? `${action.member.user.display_name} sẽ mất quyền truy cập hội thoại.`
              : `Đổi vai trò của ${action.member.user.display_name} thành ${groupRoleLabel[action.role]}.`}
        </p>
        {actionError && <p className="form-error" role="alert">{actionError}</p>}
        <footer>
          <button type="button" className="secondary-button" onClick={() => setAction(null)} disabled={pending}>Hủy</button>
          <button type="button" className="primary-button" onClick={perform} disabled={pending}>
            {pending ? 'Đang xử lý…' : 'Xác nhận'}
          </button>
        </footer>
      </GroupDialog>}
    </details>
  )
}
