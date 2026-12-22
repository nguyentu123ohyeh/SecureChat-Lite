import { lazy, memo, Suspense, useEffect, useRef, useState } from 'react'
import { Download, FileArchive, FileSpreadsheet, FileText, Image, Play, Trash2, X } from 'lucide-react'
import type { Attachment } from '../types/chat'
import { attachmentError, deleteAttachment, downloadAttachment, fileSize, pdfPreviewLimit,
  previewText, previewUrl, textPreviewLimit } from '../services/attachments'
const PdfPreview = lazy(() => import('./PdfPreview').catch(() => ({
  default: () => <p role="alert">Trình xem PDF chưa tải được. Thử lại khi có mạng.</p>,
})))

interface Props {
  file: Attachment
  own: boolean
  onRemoved?: (id: string) => void
}

export const MessageAttachment = memo(function MessageAttachment({ file, own, onRemoved }: Props) {
  const [dialog, setDialog] = useState<'preview' | 'remove' | null>(null)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [progress, setProgress] = useState<number>()
  const [imageUnavailable, setImageUnavailable] = useState(false)
  const [text, setText] = useState<string>()
  const modal = useRef<HTMLDialogElement>(null)
  const download = useRef<AbortController>(null)
  const isImage = file.mime_type.startsWith('image/')
  const isVideo = file.mime_type === 'video/mp4'
  const isText = file.mime_type === 'text/plain' && file.file_size <= textPreviewLimit
  const isPdf = file.mime_type === 'application/pdf' && file.file_size <= pdfPreviewLimit
  const Icon = isImage ? Image : file.file_extension === 'zip' ? FileArchive
    : ['xls', 'xlsx'].includes(file.file_extension) ? FileSpreadsheet : FileText
  const url = (isImage || isVideo) && !file.deleted_at ? previewUrl(file.id) : undefined
  const title = dialog === 'preview' ? file.original_filename : 'Gỡ tệp đính kèm'

  useEffect(() => {
    const element = modal.current
    element?.showModal()
    return () => element?.close()
  }, [dialog, file.deleted_at])
  useEffect(() => () => download.current?.abort(), [])
  useEffect(() => { if (file.deleted_at) download.current?.abort() }, [file.deleted_at])
  useEffect(() => {
    if (dialog !== 'preview' || !isText || file.deleted_at) return
    const controller = new AbortController()
    void previewText(file, controller.signal).then(value => {
      if (!controller.signal.aborted) setText(value)
    }, () => { if (!controller.signal.aborted) setError('Không thể xem trước văn bản.') })
    return () => { controller.abort(); setText(undefined) }
  }, [dialog, file, isText])

  async function act(operation: 'download' | 'remove') {
    if (pending) return
    setPending(true)
    setError('')
    setNotice('')
    try {
      if (operation === 'download') {
        const controller = new AbortController()
        download.current = controller
        setProgress(0)
        await downloadAttachment(file, controller.signal, setProgress)
        setNotice('Đã kiểm tra SHA-256 và lưu tệp.')
      } else {
        await deleteAttachment(file.id)
        onRemoved?.(file.id)
        setDialog(null)
      }
    } catch (cause) {
      if (download.current?.signal.aborted) setNotice('Đã hủy tải xuống.')
      else setError(attachmentError(cause, 'Không thể tải tệp hoàn chỉnh hoặc SHA-256 không khớp. Vui lòng thử lại.'))
    } finally {
      setPending(false)
      download.current = null
      setProgress(undefined)
    }
  }

  return (
    <div className="message-attachment">
      {url && !isText && !isPdf && !imageUnavailable && (
        <button type="button" className="attachment-thumbnail"
          aria-label={`Xem trước ${file.original_filename}`} onClick={() => { setError(''); setDialog('preview') }}>
          {isVideo ? <span className="video-thumbnail"><Play size={24} aria-hidden="true" /> Xem video</span>
            : <img src={url} loading="lazy" decoding="async" alt={file.original_filename} onError={() => setImageUnavailable(true)} />}
        </button>
      )}
      <div className="attachment-file-row">
        {(isText || isPdf) && !file.deleted_at && !imageUnavailable
          ? <button type="button" className="attachment-icon attachment-preview-button" aria-label={`Xem trước ${file.original_filename}`}
              title={`Xem trước ${file.original_filename}`} onClick={() => { setError(''); setDialog('preview') }}>
              <Icon size={18} aria-hidden="true" />
            </button>
          : <span className="attachment-icon"><Icon size={18} aria-hidden="true" /></span>}
        <div className="attachment-description">
          <strong className="attachment-name">{file.original_filename}</strong>
          <span className="muted">{file.file_extension.toUpperCase()} · {fileSize(file.file_size)}</span>
        </div>
        {!file.deleted_at && <>
          <button type="button" className="icon-button" aria-label={`Tải xuống ${file.original_filename}`}
            title="Tải xuống" disabled={pending} onClick={() => { void act('download') }}>
            <Download size={18} aria-hidden="true" />
          </button>
          {own && <button type="button" className="icon-button" aria-label={`Gỡ ${file.original_filename}`}
            title="Gỡ tệp" disabled={pending} onClick={() => { setError(''); setDialog('remove') }}>
            <Trash2 size={17} aria-hidden="true" />
          </button>}
        </>}
      </div>
      {file.deleted_at && <p className="attachment-status">Tệp đã được gỡ.</p>}
      {!file.deleted_at && imageUnavailable && !error && <p className="attachment-status">Không thể xem trước ảnh.</p>}
      {!dialog && error && <p className="attachment-status attachment-error" role="alert">{error}</p>}
      {notice && <p className="attachment-status" role="status">{notice}</p>}
      {!dialog && progress !== undefined && <div className="upload-progress" role="status">
        <progress aria-label="Tiến trình tải xuống" max={100} value={progress} />
        <button type="button" className="secondary-button" onClick={() => download.current?.abort()}>Hủy tải xuống</button>
      </div>}
      {dialog && !file.deleted_at && (
        <dialog ref={modal} className={dialog === 'preview' ? 'account-dialog attachment-dialog image-dialog' : 'account-dialog attachment-dialog'}
          aria-label={title} onCancel={event => { if (pending) event.preventDefault(); else setDialog(null) }}>
          <header>
            <h2>{title}</h2>
            <button type="button" className="icon-button" aria-label="Đóng" disabled={pending}
              onClick={() => setDialog(null)}><X size={20} aria-hidden="true" /></button>
          </header>
          {dialog === 'preview'
            ? isPdf ? <Suspense fallback={<p role="status">Đang mở trình xem PDF…</p>}><PdfPreview file={file} /></Suspense>
              : isText ? (text === undefined && !error ? <p role="status">Đang tải văn bản…</p>
              : <pre className="attachment-text-preview">{text}</pre>)
              : url && (isVideo ? <video className="attachment-preview" src={url} controls playsInline preload="metadata"
              aria-label={file.original_filename} onError={() => setError('Không thể phát video.')} />
              : <img className="attachment-preview" src={url} alt={file.original_filename}
                onError={() => setError('Không thể tải ảnh xem trước.')} />)
            : <p className="dialog-description">Tệp sẽ không còn tải được trong hội thoại.</p>}
          {error && <p className="form-error" role="alert">{error}</p>}
          {dialog === 'preview' && notice && <p className="dialog-description muted" role="status">{notice}</p>}
          {dialog === 'preview' && progress !== undefined && <div className="upload-progress" role="status">
            <progress aria-label="Tiến trình tải xuống" max={100} value={progress} />
            <button type="button" className="secondary-button" onClick={() => download.current?.abort()}>Hủy tải xuống</button>
          </div>}
          <footer>
            {dialog === 'preview' ? <button type="button" className="secondary-button" disabled={pending}
              onClick={() => { void act('download') }}><Download size={17} aria-hidden="true" /> Tải xuống</button>
              : <>
                  <button type="button" className="secondary-button" disabled={pending} onClick={() => setDialog(null)}>Hủy</button>
                  <button type="button" className="primary-button danger-button" disabled={pending}
                    onClick={() => { void act('remove') }}>Gỡ tệp</button>
                </>}
          </footer>
        </dialog>
      )}
    </div>
  )
})
