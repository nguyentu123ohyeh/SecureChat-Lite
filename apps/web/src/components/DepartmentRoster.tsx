import { useEffect, useState } from 'react'
import { getDepartmentMembers, type DepartmentMember } from '../services/organization'
import { GroupDialog } from './GroupDialog'
import { DepartmentAvatar } from './DepartmentAvatar'

export function DepartmentRoster({ id, name, src, onChange, onClose }: {
  id: string; name: string; src?: string | null; onChange: () => void; onClose: () => void
}) {
  const [members, setMembers] = useState<DepartmentMember[]>()
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    getDepartmentMembers(id, controller.signal).then(value => { if (!controller.signal.aborted) setMembers(value) },
      () => { if (!controller.signal.aborted) setFailed(true) })
    return () => controller.abort()
  }, [id])
  return <GroupDialog title={name} pending={false} onClose={onClose}>
    <DepartmentAvatar id={id} name={name} src={src} onChange={onChange} />
    {failed ? <p role="alert">Không thể mở danh sách thành viên.</p> : !members ? <p role="status">Đang tải thành viên…</p> :
      <ul className="organization-list">{members.map(member => <li key={member.id}>
        <span className="organization-name">{member.display_name}</span>
        <small>{member.role === 'manager' ? 'Quản lý phòng ban' : 'Thành viên'}</small>
      </li>)}</ul>}
  </GroupDialog>
}
