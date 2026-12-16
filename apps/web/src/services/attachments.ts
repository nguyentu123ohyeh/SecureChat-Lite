import { ApiError, apiBase, request } from './auth'
import { toMessage } from './chat'
import type { ServerMessage } from './chat'
import type { Attachment, ChatMessage } from '../types/chat'

export const supportedExtensions = ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'txt', 'jpg', 'jpeg', 'png', 'webp', 'zip', 'mp4']

export interface AttachmentLimits {
  max_file_size: number
  max_files: number
  extensions: string[]
}

let limits: AttachmentLimits | undefined

export async function getAttachmentLimits(signal: AbortSignal) {
  if (limits) return limits
  const response = await request('attachments/limits', { signal })
  limits = await response.json() as AttachmentLimits
  return limits
}

async function digest(file: Blob) {
  const hash = await crypto.subtle.digest('SHA-256', await file.arrayBuffer())
  return Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, '0')).join('')
}

export async function uploadAttachments(
  conversationId: string, files: readonly File[], caption: string, clientId: string,
  onProgress: (progress: number) => void, signal: AbortSignal, reply?: string,
): Promise<ChatMessage> {
  const checksums: string[] = []
  for (const file of files) {
    signal.throwIfAborted()
    checksums.push(await digest(file))
  }
  signal.throwIfAborted()
  return new Promise((resolve, reject) => {
    const upload = new XMLHttpRequest()
    const body = new FormData()
    body.set('client_id', clientId)
    body.set('content', caption)
    body.set('sha256', JSON.stringify(checksums))
    if (reply) body.set('reply_to_id', reply)
    for (const file of files) body.append('files', file)

    upload.open('POST', `${apiBase}/api/conversations/${conversationId}/attachments`)
    upload.withCredentials = true
    upload.responseType = 'json'
    upload.upload.addEventListener('progress', event => {
      if (event.lengthComputable && event.total) onProgress(Math.floor(100 * event.loaded / event.total))
    })
    upload.addEventListener('load', () => {
      if (upload.status >= 200 && upload.status < 300 && upload.response?.id) {
        resolve(toMessage(upload.response as ServerMessage))
      } else {
        const detail = upload.response?.detail
        reject(new ApiError(upload.status, typeof detail === 'string' ? detail : undefined))
      }
    })
    upload.addEventListener('error', () => reject(new Error('Upload connection closed')))
    upload.addEventListener('abort', () => reject(new DOMException('Upload interrupted', 'AbortError')))
    const abort = () => upload.abort()
    upload.addEventListener('loadend', () => signal.removeEventListener('abort', abort))
    if (signal.aborted) {
      reject(new DOMException('Upload interrupted', 'AbortError'))
      return
    }
    signal.addEventListener('abort', abort, { once: true })
    upload.send(body)
  })
}

export function previewUrl(id: string) {
  return `${apiBase}/api/attachments/${id}/preview`
}

async function verifiedAttachment(file: Attachment, signal: AbortSignal, onProgress?: (value: number) => void) {
  const response = await request(`attachments/${file.id}/download`, { signal })
  const expected = response.headers.get('X-Content-SHA256')
  const reader = response.body?.getReader()
  const pieces: ArrayBuffer[] = []
  let received = 0
  try {
    if (!reader) throw new Error('Download stream unavailable')
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      received += value.byteLength
      if (received > file.file_size) throw new Error('Attachment size mismatch')
      pieces.push(new Uint8Array(value).buffer)
      onProgress?.(Math.floor(100 * received / file.file_size))
    }
  } finally {
    await reader?.cancel().catch(() => undefined)
  }
  const blob = new Blob(pieces, { type: file.mime_type })
  if (!expected || received !== file.file_size || await digest(blob) !== expected) throw new Error('Attachment integrity check failed')
  signal.throwIfAborted()
  return blob
}

export const textPreviewLimit = 256 * 1024
export const pdfPreviewLimit = 12 * 1024 * 1024

export async function previewText(file: Attachment, signal: AbortSignal) {
  if (file.mime_type !== 'text/plain' || file.file_size > textPreviewLimit) throw new Error('Text preview unavailable')
  return (await verifiedAttachment(file, signal)).text()
}

export async function previewPdf(file: Attachment, signal: AbortSignal) {
  if (file.mime_type !== 'application/pdf' || file.file_size > pdfPreviewLimit) throw new Error('PDF preview unavailable')
  return (await verifiedAttachment(file, signal)).arrayBuffer()
}

export async function downloadAttachment(file: Attachment, signal: AbortSignal, onProgress: (value: number) => void) {
  const blob = await verifiedAttachment(file, signal, onProgress)
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = file.original_filename
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export async function deleteAttachment(id: string) {
  await request(`attachments/${id}`, { method: 'DELETE' })
}

export function fileSize(bytes: number) {
  const precision = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 })
  if (bytes >= 1024 * 1024) return `${precision.format(bytes / (1024 * 1024))} MB`
  if (bytes >= 1024) return `${precision.format(bytes / 1024)} KB`
  return `${bytes} B`
}

export function attachmentError(error: unknown, fallback: string) {
  if (error instanceof ApiError) {
    if (error.status === 408) return 'Quá thời gian tải tệp. Vui lòng thử lại.'
    if (error.detail === 'Too many active uploads') return 'Máy chủ đang nhận nhiều tệp. Vui lòng thử lại sau.'
    if (error.detail === 'Too many attachments') return 'Bạn đã chọn quá nhiều tệp.'
    if (error.status === 413) return 'Tệp hoặc tổng dung lượng tải lên vượt giới hạn.'
    if (error.status === 415) return 'Định dạng tệp không được hỗ trợ hoặc nội dung không khớp.'
    if (error.detail === 'Invalid attachment filename') return 'Tên tệp chứa ký tự không hợp lệ.'
    if (error.detail === 'Empty attachment') return 'Tệp đã chọn không có nội dung.'
    if (error.detail === 'Attachment checksum mismatch') return 'Tệp truyền lên không khớp SHA-256. Vui lòng chọn lại tệp.'
    if (error.status === 410) return 'Tệp không còn tồn tại.'
    if (error.status === 404) return 'Không tìm thấy tệp hoặc bạn không có quyền truy cập.'
    if (error.status === 403 || error.status === 401) return 'Bạn không có quyền thực hiện thao tác này.'
  }
  return fallback
}
