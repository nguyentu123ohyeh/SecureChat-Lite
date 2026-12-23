import { useId, useLayoutEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Paperclip, Send, X } from 'lucide-react'
import { fileSize, supportedExtensions } from '../services/attachments'
import { EmojiPicker } from './EmojiPicker'

interface Props {
  draft?: string
  sending?: boolean
  connected?: boolean
  typing?: string
  error?: string
  files?: readonly File[]
  progress?: number
  notice?: string
  context?: { title: string; text: string }
  onCancelContext?: () => void
  onCancelUpload?: () => void
  offline?: boolean
  canSendEmpty?: boolean
  onFiles?: (files: File[]) => void
  onRemoveFile?: (index: number) => void
  onChange?: (value: string) => void
  onBlur?: () => void
  onSend?: () => void
  retrySend?: boolean
  lockInput?: boolean
  pendingRetry?: boolean
  onRetry?: () => void
  mentionOptions?: { username: string; display_name: string }[]
}

export function ChatComposer({
  draft = '', sending, connected, typing, error, files = [], progress, notice,
  context, onCancelContext, onCancelUpload, offline, canSendEmpty,
  onFiles, onRemoveFile, onChange, onBlur, onSend, retrySend, mentionOptions, lockInput, pendingRetry, onRetry,
}: Props) {
  const picker = useRef<HTMLInputElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  const listId = useId()
  const [caret, setCaret] = useState(0)
  const [active, setActive] = useState(0)
  const [dismissed, setDismissed] = useState(false)
  const composing = useRef(false)
  const pendingSelection = useRef<{ text: string; caret: number }>(null)
  const touch = useRef<{ id: number; x: number; y: number }>(null)
  const mention = !dismissed && mentionOptions && draft.slice(0, caret).match(/(?:^|\s)@([^\s@]{0,64})$/u)
  function fold(text: string) { return text.toLowerCase().replaceAll('đ', 'd').normalize('NFKD').replace(/\p{M}/gu, '') }
  const choices = mention ? mentionOptions?.filter(item => fold(item.username).includes(fold(mention[1]))
    || fold(item.display_name).includes(fold(mention[1]))).slice(0, 8) ?? [] : []
  const selected = Math.min(active, choices.length - 1)

  function useMention(username: string) {
    if (!mention) return
    const start = caret - mention[1].length - 1
    const end = caret + (draft.slice(caret).match(/^[a-z0-9_.-]*/i)?.[0].length ?? 0)
    const text = draft.slice(0, start) + `@${username} ` + draft.slice(end)
    if (text.length > 4000) return
    pendingSelection.current = { text, caret: start + username.length + 2 }
    onChange?.(text)
    setDismissed(true)
    input.current?.focus({ preventScroll: true })
  }
  useLayoutEffect(() => {
    const field = input.current
    if (!field) return
    field.style.height = '0px'
    field.style.height = `${Math.min(112, Math.max(38, field.scrollHeight))}px`
    const selection = pendingSelection.current
    pendingSelection.current = null
    if (selection?.text === draft) {
      field.setSelectionRange(selection.caret, selection.caret)
    }
  }, [draft])
  const canSend = Boolean(draft.trim() || files.length || canSendEmpty)
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!composing.current && !sending && !pendingRetry && canSend) onSend?.()
  }

  return (
    <footer className="composer-area">
      {typing && <p className="composer-note" role="status">{typing} đang nhập…</p>}
      {error && <p className="form-error" role="alert">{error}</p>}
      {!sending && (pendingRetry || (retrySend && canSend)) && <button type="button" className="secondary-button"
        disabled={offline} onClick={pendingRetry ? onRetry : onSend}>Gửi lại</button>}
      {sending && progress === undefined && <p className="composer-note" role="status">Đang gửi…</p>}
      {notice && <p className="composer-note" role="status">{notice}</p>}
      {!!files.length && <ul className="composer-files" aria-label="Tệp đang chuẩn bị gửi">
        {files.map((file, index) => <li key={`${index}:${file.name}`}>
          <Paperclip size={16} aria-hidden="true" />
          <span className="composer-file-name">{file.name}</span>
          <span className="muted">{fileSize(file.size)}</span>
          <button type="button" className="icon-button" aria-label={`Bỏ tệp ${file.name}`}
            disabled={sending} onClick={() => onRemoveFile?.(index)}><X size={16} aria-hidden="true" /></button>
        </li>)}
      </ul>}
      {sending && progress !== undefined && <div className="upload-progress" role="status">
        <span>{progress === 100 ? 'Đang xác nhận tệp…' : `Đang tải lên ${progress}%`}</span>
        <progress aria-label="Tiến trình tải tệp" max={100} value={progress} />
        <button type="button" className="secondary-button" onClick={onCancelUpload}>Hủy tải lên</button>
      </div>}
      <form className="composer" onSubmit={submit} aria-busy={sending}>
        {!!choices.length && <ul className="mention-options" id={listId} role="listbox" aria-label="Thành viên có thể nhắc đến">
          {choices.map((person, index) => <li key={person.username} id={`${listId}-${index}`} role="option"
            aria-selected={index === selected} onPointerDown={event => {
              event.preventDefault()
              if (event.pointerType !== 'mouse') touch.current = { id: event.pointerId, x: event.clientX, y: event.clientY }
            }} onPointerCancel={() => { touch.current = null }}
            onPointerUp={event => {
              const start = touch.current
              touch.current = null
              if (start?.id === event.pointerId && Math.hypot(event.clientX - start.x, event.clientY - start.y) < 12) {
                useMention(person.username)
              }
            }}
            onClick={event => { if (!(event.nativeEvent as PointerEvent).pointerType || (event.nativeEvent as PointerEvent).pointerType === 'mouse') useMention(person.username) }}>
            <strong>{person.display_name}</strong> <span>@{person.username}</span>
          </li>)}
        </ul>}
        <input type="file" ref={picker} hidden multiple aria-label="Chọn tệp đính kèm"
          accept={supportedExtensions.map(extension => `.${extension}`).join(',')}
          onChange={event => {
            onFiles?.(Array.from(event.target.files ?? []))
            event.target.value = ''
          }} />
        <button type="button" className="icon-button" disabled={!onFiles || sending} aria-label="Đính kèm tệp"
          title="Đính kèm tệp" onClick={() => picker.current?.click()}>
          <Paperclip size={20} aria-hidden="true" />
        </button>
        <div className="composer-field">
        {context && <div className="composer-context">
          <div><strong>{context.title}</strong><p>{context.text}</p></div>
          <button type="button" className="icon-button" aria-label="Bỏ thao tác tin nhắn" disabled={sending}
            onClick={onCancelContext}><X size={16} aria-hidden="true" /></button>
        </div>}
        <div className="composer-input">
        <EmojiPicker disabled={!onSend || sending} onPick={emoji => {
          if (composing.current) return
          const start = input.current?.selectionStart ?? draft.length
          const end = input.current?.selectionEnd ?? start
          const next = draft.slice(0, start) + emoji + draft.slice(end)
          if (next.length > 4000) return
          pendingSelection.current = { text: next, caret: start + emoji.length }
          onChange?.(next)
        }} />
        <textarea ref={input} rows={1} aria-label="Tin nhắn" placeholder="Nhập tin nhắn…" disabled={!onSend} readOnly={sending && lockInput}
          aria-autocomplete={mentionOptions ? 'list' : undefined} aria-controls={choices.length ? listId : undefined}
          aria-activedescendant={choices.length ? `${listId}-${selected}` : undefined}
          maxLength={4000} value={draft} onChange={event => {
            setCaret(event.target.selectionStart ?? 0); setDismissed(false); setActive(0); onChange?.(event.target.value)
          }} onSelect={event => setCaret(event.currentTarget.selectionStart ?? 0)}
          onBlur={() => { setDismissed(true); onBlur?.() }}
          onCompositionStart={() => { composing.current = true }}
          onCompositionEnd={event => {
            composing.current = false
            setCaret(event.currentTarget.selectionStart)
          }}
          onKeyDown={event => {
            if (event.key === 'Enter' && event.shiftKey) return
            if (event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229 || composing.current) return
            if (choices.length && (event.key === 'Enter' || event.key === 'Tab')) {
              event.preventDefault(); useMention(choices[selected].username); return
            }
            if (event.key === 'Enter' && !matchMedia('(pointer: coarse)').matches) {
              event.preventDefault()
              event.currentTarget.form?.requestSubmit()
              return
            }
            if (!choices.length) return
            if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
              event.preventDefault()
              setActive((selected + (event.key === 'ArrowDown' ? 1 : choices.length - 1)) % choices.length)
            }
            if (event.key === 'Escape') { event.preventDefault(); setDismissed(true) }
          }}
          onPaste={event => {
            const images = Array.from(event.clipboardData.files).filter(file => file.type.startsWith('image/'))
            if (onFiles && !sending && images.length) { event.preventDefault(); onFiles(images) }
          }} />
        </div>
        </div>
        <button className="send-button" disabled={!onSend || sending || pendingRetry || !canSend} aria-label="Gửi tin nhắn">
          <Send size={17} aria-hidden="true" />
        </button>
      </form>
      {!onSend && <p className="composer-note">Chọn một hội thoại để gửi tin nhắn.</p>}
      {onSend && connected === false && <p className="composer-note" role="status">
        {offline ? 'Mất kết nối mạng. Bản nháp vẫn được giữ.' : 'Đang kết nối lại realtime…'}</p>}
    </footer>
  )
}
