import { ArrowDown, ArrowLeft, ArrowUp, Plus, Trash2 } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Brand } from '../components/Brand'
import { DepartmentAvatar } from '../components/DepartmentAvatar'
import { ThemeButton, type ThemeControls } from '../components/ThemeButton'
import { listUsers, type ManagedUser } from '../services/admin'
import { ApiError } from '../services/auth'
import { findDepartmentGroups, getDepartment, getDepartments, linkDepartmentGroup, linkDepartmentUser,
  orderDepartments, saveDepartment, type Department, type DepartmentDetail, type DepartmentGroup } from '../services/organization'
import '../styles/organization.css'

export function DepartmentsPage({ theme, toggleTheme, refreshSession }: ThemeControls & { refreshSession: () => void }) {
  const [departments, setDepartments] = useState<Department[]>([])
  const [detail, setDetail] = useState<DepartmentDetail>()
  const [selected, setSelected] = useState('')
  const [fields, setFields] = useState({ name: '', description: '', archived: false })
  const [employeeQuery, setEmployeeQuery] = useState('')
  const [groupQuery, setGroupQuery] = useState('')
  const [employees, setEmployees] = useState<ManagedUser[]>([])
  const [groups, setGroups] = useState<DepartmentGroup[]>([])
  const [revision, setRevision] = useState(0)
  const [pending, setPending] = useState(false)
  const [problem, setProblem] = useState('')
  const [loadProblem, setLoadProblem] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    const report = (error: unknown) => {
      if (controller.signal.aborted) return
      if (error instanceof ApiError && [401, 403].includes(error.status)) refreshSession()
      else setLoadProblem('Không thể tải phòng ban.')
    }
    getDepartments(controller.signal).then(value => {
      if (controller.signal.aborted) return
      setDepartments(value)
      setLoadProblem('')
    }, report)
    if (selected) getDepartment(selected, controller.signal).then(value => {
      if (controller.signal.aborted) return
      setDetail(value)
      setFields({ name: value.name, description: value.description, archived: value.archived })
    }, report)
    return () => controller.abort()
  }, [selected, revision, refreshSession])

  useEffect(() => {
    setEmployees([])
    setGroups([])
    if (!selected || (!employeeQuery.trim() && !groupQuery.trim())) return
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      const failure = (cause: unknown) => {
        if (controller.signal.aborted) return
        if (cause instanceof ApiError && [401, 403].includes(cause.status)) refreshSession()
        else setProblem('Không thể tìm nhân viên hoặc nhóm.')
      }
      if (employeeQuery.trim()) void listUsers(employeeQuery.trim(), 0, 30, controller.signal).then(value => {
        if (!controller.signal.aborted) setEmployees(value.items.filter(item => item.is_active))
      }, failure)
      if (groupQuery.trim()) void findDepartmentGroups(groupQuery.trim(), controller.signal).then(value => {
        if (!controller.signal.aborted) setGroups(value)
      }, failure)
    }, 200)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [selected, employeeQuery, groupQuery, refreshSession])

  function select(id = '') {
    setSelected(id)
    setDetail(undefined)
    setFields({ name: '', description: '', archived: false })
    setProblem('')
    setEmployeeQuery('')
    setGroupQuery('')
  }

  async function run(action: () => Promise<Response>, done?: (response: Response) => Promise<void>) {
    if (pending) return
    setPending(true)
    setProblem('')
    try {
      const response = await action()
      await done?.(response)
    } catch (error) {
      if (error instanceof ApiError && [401, 403].includes(error.status)) refreshSession()
      else setProblem('Không thể lưu thay đổi. Hãy thử lại.')
    } finally {
      setRevision(value => value + 1)
      setPending(false)
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!fields.name.trim()) return
    if (detail && fields.archived !== detail.archived && !window.confirm(fields.archived
      ? 'Lưu trữ phòng ban này? Các nhóm chat và lịch sử vẫn được giữ.' : 'Khôi phục phòng ban này?')) return
    void run(() => saveDepartment(fields, selected || undefined), async response => {
      if (!selected) select((await response.json() as Department).id)
    })
  }

  function move(index: number, delta: number) {
    const target = index + delta
    const ids = departments.map(item => item.id)
    if (target < 0 || target >= ids.length) return
    const id = ids[index]
    ids[index] = ids[target]
    ids[target] = id
    void run(() => orderDepartments(ids))
  }

  return <main className="admin-page">
    <header className="admin-topbar">
      <div className="admin-topbar-brand"><a className="admin-back" href="/#/admin/users" aria-label="Về quản trị tài khoản"><ArrowLeft size={17} /></a><Brand /></div>
      <div className="admin-topbar-actions"><ThemeButton theme={theme} toggleTheme={toggleTheme} /></div>
    </header>
    <div className="admin-content department-admin">
      <h1>Phòng ban</h1>
      {loadProblem && <p role="alert">{loadProblem} <button className="secondary-button" onClick={() => setRevision(value => value + 1)}>Thử lại</button></p>}
      {problem && <p className="form-error" role="alert">{problem}</p>}
      <div className="department-columns">
        <section className="organization-card" aria-label="Danh sách phòng ban">
          <button className="secondary-button" type="button" disabled={pending} onClick={() => select()}><Plus size={17} /> Phòng ban mới</button>
          <ul className="organization-list">{departments.map((item, index) => <li key={item.id}>
            <button className="secondary-button organization-name" type="button" disabled={pending} aria-pressed={selected === item.id}
              onClick={() => select(item.id)}>{item.name}{item.archived && ' · Lưu trữ'}</button>
            <button className="icon-button" type="button" disabled={pending || index === 0} aria-label={`Đưa ${item.name} lên`} onClick={() => move(index, -1)}><ArrowUp size={16} /></button>
            <button className="icon-button" type="button" disabled={pending || index === departments.length - 1} aria-label={`Đưa ${item.name} xuống`} onClick={() => move(index, 1)}><ArrowDown size={16} /></button>
          </li>)}</ul>
        </section>
        <section className="organization-card organization-form" aria-label="Chi tiết phòng ban">
          {selected && !detail ? <p role="status">Đang tải phòng ban…</p> : <>
            <form className="organization-form" onSubmit={submit}>
              <label>Tên phòng ban<input value={fields.name} maxLength={100} required onChange={event => setFields({ ...fields, name: event.target.value })} /></label>
              <label>Mô tả<textarea value={fields.description} maxLength={500} onChange={event => setFields({ ...fields, description: event.target.value })} /></label>
              {detail && <label className="organization-check"><input type="checkbox" checked={fields.archived}
                onChange={event => setFields({ ...fields, archived: event.target.checked })} />Lưu trữ phòng ban</label>}
              <button className="primary-button" disabled={pending || !fields.name.trim()}>{detail ? 'Lưu phòng ban' : 'Tạo phòng ban'}</button>
            </form>
            {detail && <>
              <DepartmentAvatar key={detail.id} id={detail.id} name={detail.name} src={detail.avatar_url}
                onChange={() => setRevision(value => value + 1)} />
              <h2>Thành viên</h2>
              <label>Tìm nhân viên<input type="search" value={employeeQuery} onChange={event => setEmployeeQuery(event.target.value)} /></label>
              <ul className="organization-list">{employees.filter(item => !detail.members.some(member => member.id === item.id)).map(item => <li key={item.id}>
                <span className="organization-name">{item.display_name} · @{item.username}</span>
                <button className="secondary-button" type="button" disabled={pending} onClick={() => void run(() => linkDepartmentUser(detail.id, item.id, 'member'))}>Thêm</button>
              </li>)}</ul>
              <ul className="organization-list">{detail.members.map(item => <li key={item.id}>
                <span className="organization-name">{item.display_name} · @{item.username}</span>
                <select aria-label={`Vai trò phòng ban @${item.username}`} value={item.role} disabled={pending || !item.is_active}
                  onChange={event => {
                    const role = event.target.value as 'member' | 'manager'
                    if (window.confirm(`Đổi vai trò phòng ban của ${item.display_name}?`)) void run(() => linkDepartmentUser(detail.id, item.id, role))
                  }}><option value="member">Thành viên</option><option value="manager">Quản lý</option></select>
                <button className="icon-button" type="button" aria-label={`Bỏ @${item.username} khỏi phòng ban`} disabled={pending}
                  onClick={() => { if (window.confirm(`Bỏ ${item.display_name} khỏi phòng ban?`)) void run(() => linkDepartmentUser(detail.id, item.id)) }}><Trash2 size={16} /></button>
              </li>)}</ul>
              <h2>Nhóm chat</h2>
              <label>Tìm nhóm chat<input type="search" value={groupQuery} onChange={event => setGroupQuery(event.target.value)} /></label>
              <ul className="organization-list">{groups.filter(item => !detail.groups.some(group => group.id === item.id)).map(item => <li key={item.id}>
                <span className="organization-name">{item.name}</span><button className="secondary-button" type="button" disabled={pending}
                  onClick={() => void run(() => linkDepartmentGroup(detail.id, item.id, true))}>Gán nhóm</button>
              </li>)}</ul>
              <ul className="organization-list">{detail.groups.map(item => <li key={item.id}>
                <span className="organization-name">{item.name}</span><button className="icon-button" type="button" aria-label={`Bỏ nhóm ${item.name} khỏi phòng ban`} disabled={pending}
                  onClick={() => { if (window.confirm(`Gỡ liên kết phòng ban với “${item.name}”? Nhóm chat vẫn được giữ.`)) void run(() => linkDepartmentGroup(detail.id, item.id, false)) }}><Trash2 size={16} /></button>
              </li>)}</ul>
            </>}
          </>}
        </section>
      </div>
    </div>
  </main>
}
