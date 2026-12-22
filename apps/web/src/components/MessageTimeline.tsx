import { ArrowDown, Check, CheckCheck, Copy, Ellipsis, Eye, Forward, MessagesSquare, Pencil, Pin, Reply, SquareCheck, Trash2 } from 'lucide-react'
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import type { DragEvent, ReactNode } from 'react'
import type { ChatMessage, Conversation } from '../types/chat'
import { Avatar } from './Avatar'
import { MessageTime } from './MessageTime'
import { MessageAttachment } from './MessageAttachment'
import { GroupDialog } from './GroupDialog'
import '../styles/attachments.css'

interface Props {
  conversation?: Conversation
  accountId: string
  messages?: readonly ChatMessage[]
  loading?: boolean
  error?: string
  onRetry?: () => void
  onOlder?: () => void
  loadingOlder?: boolean
  onRead?: (messageId: string) => void
  onRemoveAttachment?: (messageId: string, attachmentId: string) => void
  onAction?: (action: 'copy' | 'reply' | 'forward' | 'edit' | 'hide' | 'recall' | 'pin' | 'readers' | 'select', message: ChatMessage) => void
  onLocate?: (id: string) => void
  unreadId?: string
  focus?: { id: string }
  pinnedMessages?: readonly ChatMessage[]
  onLatest?: () => void
  saved?: boolean
  toolbar?: ReactNode
  canPin?: boolean
  selected?: ReadonlySet<string>
  onFiles?: (files: File[]) => void
  receipt?: { id: string; count: number }
}

const empty: readonly ChatMessage[] = []
const dateLabel = new Intl.DateTimeFormat('vi-VN', { dateStyle: 'long' })

export function MessageTimeline({
  conversation, accountId, messages = conversation?.messages ?? empty,
  loading, error, onRetry, onOlder, loadingOlder, onRead, onRemoveAttachment, onAction, onLocate, unreadId,
  focus, pinnedMessages, onLatest, saved, toolbar, canPin, selected, onFiles, receipt,
}: Props) {
  const body = useRef<HTMLDivElement>(null)
  const list = useRef<HTMLOListElement>(null)
  const pinned = useRef(true)
  const previousLast = useRef<string>(null)
  const previousScroll = useRef(0)
  const anchor = useRef<{ item: Element; top: number; first: string }>(null)
  const last = messages.at(-1)
  const lastAvailable = useMemo(() => {
    for (let index = messages.length - 1; index >= 0; index--) {
      if (!messages[index].recalled && !messages[index].system) return messages[index].id
    }
    return undefined
  }, [messages])
  const [atEnd, setAtEnd] = useState(true)
  const [newMessages, setNewMessages] = useState(0)
  const [menuId, setMenuId] = useState<string>()
  const [menuAnchor, setMenuAnchor] = useState<{ x: number; y: number; element?: HTMLElement; ignoreClickUntil?: number }>()
  const [recalling, setRecalling] = useState(false)
  const hold = useRef<{ id: number; pointer: number; x: number; y: number }>(null)
  const recentTouch = useRef<{ message: string; at: number }>(null)
  const menu = messages.find(message => message.id === menuId)
  const pinIds = useMemo(() => new Set(pinnedMessages?.map(message => message.id)), [pinnedMessages])

  function cancelHold() {
    window.clearTimeout(hold.current?.id)
    hold.current = null
  }

  useEffect(() => () => window.clearTimeout(hold.current?.id), [])

  function openMenu(id: string, x: number, y: number, touch = false) {
    if (menuId === id) return
    if (document.activeElement instanceof HTMLElement && document.activeElement.matches('input, textarea')) {
      document.activeElement.blur()
    }
    setRecalling(false)
    const element = document.getElementById(`message-${id}`)?.querySelector<HTMLElement>('.message-content')
    setMenuAnchor({ x, y, element: element ?? undefined, ignoreClickUntil: touch ? performance.now() + 350 : undefined })
    setMenuId(id)
  }

  function act(action: Parameters<NonNullable<Props['onAction']>>[0]) {
    if (menu) onAction?.(action, menu)
    setMenuId(undefined)
  }

  const checkRead = useCallback(() => {
    const panel = body.current
    if (!panel) return
    pinned.current = panel.scrollHeight - panel.scrollTop - panel.clientHeight < 72
    setAtEnd(pinned.current)
    if (pinned.current) {
      setNewMessages(0)
      if (lastAvailable && document.visibilityState === 'visible') onRead?.(lastAvailable)
    }
  }, [lastAvailable, onRead])

  useLayoutEffect(() => {
    const panel = body.current
    if (!panel || !last) return
    const previousAnchor = anchor.current
    if (previousAnchor && previousAnchor.first !== messages[0].id && panel.contains(previousAnchor.item)) {
      const currentTop = previousAnchor.item.getBoundingClientRect().top - panel.getBoundingClientRect().top
      panel.scrollTop += currentTop - previousAnchor.top
      anchor.current = null
    } else if (!previousLast.current && unreadId) {
      document.getElementById(`message-${unreadId}`)?.scrollIntoView({ block: 'start' })
    } else if (pinned.current) {
      panel.scrollTop = panel.scrollHeight
    }
    if (!pinned.current && previousLast.current && previousLast.current !== last.id) {
      const previous = messages.findIndex(message => message.id === previousLast.current)
      if (previous !== -1) {
        const count = messages.slice(previous + 1).filter(message => message.sender.id !== accountId && !message.system && !message.recalled).length
        if (count) setNewMessages(total => total + count)
      }
    }
    if (!loadingOlder) anchor.current = null
    previousLast.current = last.id
    checkRead()
  }, [messages, last, accountId, loadingOlder, checkRead, unreadId])

  useEffect(() => {
    document.addEventListener('visibilitychange', checkRead)
    return () => document.removeEventListener('visibilitychange', checkRead)
  }, [checkRead])

  useLayoutEffect(() => {
    if (!focus) return
    const row = document.getElementById(`message-${focus.id}`)
    if (!row) return
    row.scrollIntoView({ block: 'center' })
    const bubble = row.querySelector('.message-content, .system-activity')
    bubble?.classList.add('message-located')
    const timer = window.setTimeout(() => bubble?.classList.remove('message-located'), 1600)
    return () => { window.clearTimeout(timer); bubble?.classList.remove('message-located') }
  }, [focus])

  function older() {
    const panel = body.current
    if (panel && list.current) {
      const top = panel.getBoundingClientRect().top
      const item = Array.from(list.current.children).find(child => child.getBoundingClientRect().bottom > top)
      if (item) anchor.current = { item, top: item.getBoundingClientRect().top - top, first: messages[0].id }
    }
    onOlder?.()
  }

  function scroll() {
    const top = body.current?.scrollTop ?? 0
    if (top < 96 && top < previousScroll.current && !loadingOlder && !anchor.current && onOlder) older()
    previousScroll.current = top
    checkRead()
  }

  function dragOver(event: DragEvent) {
    if (onFiles && event.dataTransfer.types.includes('Files')) event.preventDefault()
  }

  function drop(event: DragEvent) {
    if (onFiles && event.dataTransfer.files.length) { event.preventDefault(); onFiles(Array.from(event.dataTransfer.files)) }
  }

  if (!messages.length) {
    return (
      <div className="chat-body chat-body-empty" onDragOver={dragOver} onDrop={drop}>
        <div className="chat-empty">
          <div className="empty-mark" aria-hidden="true"><MessagesSquare size={36} strokeWidth={1.5} /></div>
          {loading ? <p role="status">Đang tải tin nhắn…</p> : error ? (
            <>
              <p role="alert">{error}</p>
              <button type="button" className="secondary-button" onClick={onRetry}>Thử lại</button>
            </>
          ) : (
            <>
              <h3>{conversation ? 'Chưa có tin nhắn' : 'Chưa chọn hội thoại'}</h3>
              <p>{saved ? 'Gửi ghi chú, ảnh hoặc tệp vào đây để tìm lại trên các thiết bị của bạn.'
                : conversation ? 'Nhập tin nhắn để bắt đầu trò chuyện.' : 'Chọn một hội thoại để xem tin nhắn.'}</p>
            </>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="timeline-frame" onDragOver={dragOver} onDrop={drop}>
    {toolbar}
    <div ref={body} className="chat-body chat-history" role="region" aria-label="Dòng tin nhắn" tabIndex={0}
      onScroll={scroll}>
      {(onOlder || error) && <div className="history-toolbar">
        {error && <p role="alert">{error}</p>}
        {onOlder ? (
          <button type="button" className="secondary-button" onClick={older} disabled={loadingOlder}>
            {loadingOlder ? 'Đang tải…' : 'Tải tin nhắn cũ'}
          </button>
        ) : <button type="button" className="secondary-button" onClick={onRetry}>Thử lại</button>}
      </div>}
      <ol className="message-list" ref={list}>
        {messages.map((message, index) => {
          const own = message.sender.id === accountId
          const date = new Date(message.sentAt)
          const previous = messages[index - 1]
          const newDay = !previous || new Date(previous.sentAt).toDateString() !== date.toDateString()
          const continuesGroup = !newDay && !previous.system && !previous.recalled && !message.recalled
            && previous.sender.id === message.sender.id && message.id !== unreadId
          return (
            <li className={`message-entry${continuesGroup ? ' message-entry-continuation' : ''}`} key={message.id} id={`message-${message.id}`}>
              {newDay && <div className="message-day"><time dateTime={message.sentAt}>{dateLabel.format(date)}</time></div>}
              {message.id === unreadId && <div className="unread-divider">Tin nhắn chưa đọc</div>}
              {message.system ? <div className="system-activity">{message.text} <MessageTime sentAt={message.sentAt} /></div> :
              <div className={own ? 'message message-own' : 'message'}
                onContextMenu={event => {
                  if (!onAction || message.recalled) return
                  event.preventDefault()
                  const touch = recentTouch.current
                  const native = event.nativeEvent as PointerEvent & { sourceCapabilities?: { firesTouchEvents?: boolean } }
                  if (native.pointerType === 'touch' || native.sourceCapabilities?.firesTouchEvents
                    || (touch?.message === message.id && performance.now() - touch.at < 1500
                      && (!native.pointerType || matchMedia('(hover: none)').matches))) return
                  cancelHold()
                  openMenu(message.id, event.clientX, event.clientY)
                }}
                onPointerDown={event => {
                  if (!onAction || message.recalled || event.pointerType !== 'touch' || !event.isPrimary
                    || (event.target as Element).closest('button, a, input, video, audio')) return
                  cancelHold()
                  recentTouch.current = { message: message.id, at: performance.now() }
                  const { clientX, clientY } = event
                  hold.current = {
                    id: window.setTimeout(() => { hold.current = null; openMenu(message.id, clientX, clientY, true) }, 520),
                    pointer: event.pointerId, x: event.clientX, y: event.clientY,
                  }
                }} onPointerUp={cancelHold} onPointerCancel={cancelHold} onPointerLeave={cancelHold}
                onKeyDown={event => {
                  if (!onAction || message.recalled || (event.key !== 'ContextMenu' && !(event.shiftKey && event.key === 'F10'))) return
                  event.preventDefault()
                  const rect = event.currentTarget.getBoundingClientRect()
                  openMenu(message.id, rect.left, rect.bottom)
                }}
                onDragStart={cancelHold}
                onPointerMove={event => {
                  const touch = hold.current
                  if (touch?.pointer === event.pointerId && Math.hypot(touch.x - event.clientX, touch.y - event.clientY) > 9) cancelHold()
                }}>
              <Avatar name={message.sender.name} src={message.sender.avatarUrl} />
              <div className="message-content">
                {!own && !continuesGroup && conversation?.kind === 'group' && <strong className="message-author">{message.sender.name}</strong>}
                {message.recalled && <p className="message-recalled">Tin nhắn đã được thu hồi</p>}
                {message.forwarded && <span className="muted">Đã chuyển tiếp</span>}
                {message.reply ? <button type="button" className="message-quote" onClick={() => onLocate?.(message.reply!.id)}>
                  <strong>{message.reply.sender}</strong><span>{message.reply.content || 'Tệp đính kèm'}</span>
                </button> : message.hasReply && <span className="muted">Trả lời tin nhắn</span>}
                {message.text && <p>{message.text.split(/(@[a-z0-9_.-]+)/gi).map((part, index) =>
                  message.mentionLabels?.includes(part.slice(1).replace(/\.+$/, '').toLowerCase()) && part.startsWith('@')
                    ? <strong className="message-mention" key={index}>{part}</strong> : part)}</p>}
                {!!message.attachments?.length && <div className="message-attachments">
                  {message.attachments.map(file => <MessageAttachment key={file.id} file={file}
                    own={file.uploader_id === accountId}
                    onRemoved={attachmentId => onRemoveAttachment?.(message.id, attachmentId)} />)}
                </div>}
                <span className="message-meta">
                  {message.editedAt && <span className="message-edited">Đã chỉnh sửa</span>}
                  <MessageTime sentAt={message.sentAt} />
                  {pinIds.has(message.id) && <Pin size={12} aria-label="Tin nhắn đã ghim" />}
                  {receipt?.id === message.id && (receipt.count > 0
                    ? <CheckCheck size={13} aria-label={conversation?.kind === 'group' ? `Đã đọc · ${receipt.count}` : 'Đã đọc'} />
                    : <Check size={13} aria-label="Đã gửi" />)}
                </span>
              </div>
              {onAction && !message.recalled && <button type="button" className="icon-button message-more" aria-label="Thao tác tin nhắn"
                onClick={event => { const rect = event.currentTarget.getBoundingClientRect(); openMenu(message.id, rect.left, rect.bottom) }}>
                <Ellipsis size={16} aria-hidden="true" />
              </button>}
              </div>}
              {!!selected?.size && !message.system && !message.recalled && <label className="message-selection">
                <input type="checkbox" checked={selected.has(message.id)} onChange={() => onAction?.('select', message)} /> Chọn tin
              </label>}
            </li>
          )
        })}
      </ol>
      {menu && <GroupDialog title={recalling ? 'Thu hồi tin nhắn?' : 'Thao tác tin nhắn'} pending={false}
        anchor={recalling ? undefined : menuAnchor}
        onClose={() => setMenuId(undefined)}>
        {recalling ? <>
          <p className="dialog-description">Tin nhắn sẽ biến mất trong ứng dụng. Các bản sao đã lưu hoặc tải xuống vẫn có thể tồn tại.</p>
          <footer><button type="button" className="secondary-button" onClick={() => setRecalling(false)}>Quay lại</button>
            <button type="button" className="primary-button danger-button" onClick={() => act('recall')}>Thu hồi</button></footer>
        </> : <div className="message-actions">
          {!menu.recalled && <>
            <button type="button" className="secondary-button" onClick={() => act('reply')}><Reply size={16} />Trả lời</button>
            {menu.text && <button type="button" className="secondary-button" onClick={() => act('copy')}><Copy size={16} />Sao chép</button>}
            {canPin && <button type="button" className="secondary-button" onClick={() => act('pin')}>
              <Pin size={16} />{pinIds.has(menu.id) ? 'Bỏ ghim tin nhắn' : 'Ghim tin nhắn'}
            </button>}
            <button type="button" className="secondary-button" onClick={() => act('forward')}><Forward size={16} />Chuyển tiếp</button>
            {menu.sender.id === accountId && <button type="button" className="secondary-button" onClick={() => act('edit')}><Pencil size={16} />Chỉnh sửa</button>}
            {menu.sender.id === accountId && <button type="button" className="secondary-button" onClick={() => act('readers')}><Eye size={16} />Đã đọc</button>}
            {menu.sender.id === accountId && <button type="button" className="secondary-button message-danger" onClick={() => setRecalling(true)}><Trash2 size={16} />Thu hồi với mọi người</button>}
            <button type="button" className="secondary-button message-danger" onClick={() => act('hide')}><Trash2 size={16} />Xóa ở phía tôi</button>
            <button type="button" className="secondary-button message-select-action" onClick={() => act('select')}><SquareCheck size={16} />Chọn tin nhắn</button>
          </>}
        </div>}
      </GroupDialog>}
    </div>
    {(!atEnd || onLatest) && <button className="secondary-button jump-latest" aria-label="Tin mới nhất" onClick={() => {
      if (onLatest) onLatest()
      else body.current?.scrollTo({ top: body.current.scrollHeight,
        behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' })
    }}>
      <ArrowDown size={17} aria-hidden="true" />
      {(newMessages > 0 || (onLatest && Boolean(conversation?.unreadCount))) &&
        <span className="unread-count">{newMessages || conversation?.unreadCount}</span>}
    </button>}
    </div>
  )
}
