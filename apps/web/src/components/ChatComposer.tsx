import { useRef } from 'react'
import type { FormEvent } from 'react'
import { ArrowUp, Paperclip, X } from 'lucide-react'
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
}

export function ChatComposer({
  draft = '', sending, connected, typing, error, files = [], progress, notice,
  context, onCancelContext, onCancelUpload, offline, canSendEmpty,
  onFiles, onRemoveFile, onChange, onBlur, onSend, retrySend,
}: Props) {
  const picker = useRef<HTMLInputElement>(null)
  const input = useRef<HTMLInputElement>(null)
  const canSend = Boolean(draft.trim() || files.length || canSendEmpty)
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!sending && canSend) onSend?.()
  }

  return (
    <footer className="composer-area">
      {typing && <p className="composer-note" role="status">{typing} đang nhập…</p>}
      {error && <p className="form-error" role="alert">{error}</p>}
      {retrySend && !sending && canSend && <button type="button" className="secondary-button"
        disabled={offline} onClick={onSend}>Gửi lại</button>}
      {sending && progress === undefined && <p className="composer-note" role="status">Đang gửi…</p>}
      {notice && <p className="composer-note" role="status">{notice}</p>}
      {context && <div className="composer-context">
        <div><strong>{context.title}</strong><p>{context.text}</p></div>
        <button type="button" className="icon-button" aria-label="Bỏ thao tác tin nhắn" disabled={sending}
          onClick={onCancelContext}><X size={16} aria-hidden="true" /></button>
      </div>}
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
        <EmojiPicker disabled={!onSend || sending} onPick={emoji => {
          const start = input.current?.selectionStart ?? draft.length
          const end = input.current?.selectionEnd ?? start
          const next = draft.slice(0, start) + emoji + draft.slice(end)
          if (next.length <= 4000) onChange?.(next)
          requestAnimationFrame(() => { input.current?.focus(); input.current?.setSelectionRange(start + emoji.length, start + emoji.length) })
        }} />
        <input ref={input} aria-label="Tin nhắn" placeholder="Nhập tin nhắn…" disabled={!onSend} readOnly={sending}
          maxLength={4000} value={draft} onChange={event => onChange?.(event.target.value)} onBlur={onBlur} />
        <button className="send-button" disabled={!onSend || sending || !canSend} aria-label="Gửi tin nhắn">
          <ArrowUp size={19} aria-hidden="true" />
        </button>
      </form>
      {!onSend && <p className="composer-note">Chọn một hội thoại để gửi tin nhắn.</p>}
      {onSend && connected === false && <p className="composer-note" role="status">
        {offline ? 'Mất kết nối mạng. Bản nháp vẫn được giữ.' : 'Đang kết nối lại realtime…'}</p>}
    </footer>
  )
}
