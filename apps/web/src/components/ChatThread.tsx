import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError } from '../services/auth'
import { attachmentError, fileSize, getAttachmentLimits, supportedExtensions, uploadAttachments } from '../services/attachments'
import type { AttachmentLimits } from '../services/attachments'
import { editMessage, getHistory, getMessage, markRead, removeMessage, sendMessage, toMessage } from '../services/chat'
import type { ChatEvent } from '../services/chat'
import type { ChatMessage, Conversation } from '../types/chat'
import { ChatComposer } from './ChatComposer'
import { MessageTimeline } from './MessageTimeline'
import { ForwardDialog } from './ForwardDialog'
import { GroupDialog } from './GroupDialog'
import { MessageSearch } from './MessageSearch'

function mergeMessages(left: readonly ChatMessage[], right: readonly ChatMessage[]) {
  const items = new Map<string, ChatMessage>()
  for (const message of left) items.set(message.id, message)
  for (const message of right) {
    const previous = items.get(message.id)
    const removed = new Map(previous?.attachments.filter(file => file.deleted_at).map(file => [file.id, file]))
    items.set(message.id, removed.size ? {
      ...message, attachments: message.attachments.map(file => removed.get(file.id) ?? file),
    } : message)
  }
  return [...items.values()].sort((a, b) => {
    if (a.sentAt !== b.sentAt) return a.sentAt < b.sentAt ? -1 : 1
    return a.id.localeCompare(b.id)
  })
}

interface Props {
  conversation: Conversation
  accountId: string
  connected: boolean
  offline: boolean
  version: number
  subscribe: (listener: (event: ChatEvent) => void) => () => void
  sendTyping: (type: 'typing.start' | 'typing.stop', id: string) => void
  onRefresh: () => void
  handleAuthError: (error: unknown) => boolean
  searching: boolean
  onCloseSearch: () => void
}

export function ChatThread({
  conversation, accountId, connected, offline, version, subscribe, sendTyping, onRefresh, handleAuthError,
  searching, onCloseSearch,
}: Props) {
  const id = conversation.id
  const readAtOpen = useRef(conversation.unreadCount ? conversation.lastReadAt ?? '' : null)
  const [history, setHistory] = useState<{
    messages: ChatMessage[]; before: string | null; loaded: boolean
  }>({
    messages: [], before: null, loaded: false,
  })
  const [historyError, setHistoryError] = useState('')
  const [revision, setRevision] = useState(0)
  const [loadingOlder, setLoadingOlder] = useState(false)
  const [draft, setDraft] = useState('')
  const [sending, setSending] = useState(false)
  const [sendError, setSendError] = useState('')
  const [retrySend, setRetrySend] = useState(false)
  const [files, setFiles] = useState<File[]>([])
  const [limits, setLimits] = useState<AttachmentLimits>()
  const [progress, setProgress] = useState<number>()
  const [notice, setNotice] = useState('')
  const [reply, setReply] = useState<ChatMessage>()
  const [editing, setEditing] = useState<ChatMessage>()
  const [forwarding, setForwarding] = useState<ChatMessage>()
  const [original, setOriginal] = useState<ChatMessage>()
  const savedDraft = useRef('')
  const [typists, setTypists] = useState<Record<string, string | undefined>>({})
  const outgoing = useRef<{ text: string; files: File[]; key: string; reply?: string }>(null)
  const uploadRequest = useRef<AbortController>(null)
  const olderRequest = useRef<AbortController>(null)
  const lastRead = useRef<string>(null)
  const peerTypingTimers = useRef(new Map<string, number>())
  const typingTimer = useRef<number>(undefined)
  const lastTyping = useRef(0)
  const activity = useRef(0)
  const revisions = useRef(new Map<string, number>())

  const historyAt = useCallback((messages: ChatMessage[], started: number) => messages
    .filter(message => (revisions.current.get(message.id) ?? 0) <= started)
    .map(message => message.reply && (revisions.current.get(message.reply.id) ?? 0) > started
      ? { ...message, reply: undefined } : message), [])

  useEffect(() => {
    const timers = peerTypingTimers.current
    const refreshing = new Map<string, AbortController>()
    function refreshMessage(identifier: string) {
      refreshing.get(identifier)?.abort()
      const controller = new AbortController()
      refreshing.set(identifier, controller)
      void getMessage(id, identifier, controller.signal, true).then(message => {
        if (controller.signal.aborted) return
        if (message.recalled) setOriginal(current => current?.id === identifier ? undefined : current)
        setHistory(current => ({ ...current, messages: mergeMessages(current.messages.map(item =>
          item.reply?.id === identifier ? { ...item, reply: message.recalled ? undefined
            : { ...item.reply, content: message.text.slice(0, 240) } } : item,
        ), [message]) }))
      }, error => {
        if (controller.signal.aborted || handleAuthError(error)) return
        if (error instanceof ApiError && error.status === 404) {
          setHistory(current => ({ ...current, messages: current.messages.filter(item => item.id !== identifier)
            .map(item => item.reply?.id === identifier ? { ...item, reply: undefined } : item) }))
          setOriginal(current => current?.id === identifier ? undefined : current)
        }
      }).finally(() => { if (refreshing.get(identifier) === controller) refreshing.delete(identifier) })
    }
    function stopRemoteTyping(userId: string) {
      window.clearTimeout(timers.get(userId))
      timers.delete(userId)
      setTypists(current => {
        const next = { ...current }
        delete next[userId]
        return next
      })
    }
    const unsubscribe = subscribe(event => {
      if (!('conversation_id' in event) || event.conversation_id !== id) return
      if (event.type === 'message.new') {
        if (revisions.current.has(event.message.id)) { refreshMessage(event.message.id); return }
        setHistory(current => ({ ...current, messages: mergeMessages(current.messages, [toMessage(event.message)]) }))
        if (event.message.has_reply) refreshMessage(event.message.id)
      } else if (event.type === 'message.updated') {
        revisions.current.set(event.message.id, ++activity.current)
        refreshMessage(event.message.id)
      } else if (event.type === 'message.changed') {
        revisions.current.set(event.message_id, ++activity.current)
        refreshMessage(event.message_id)
        onRefresh()
      } else if (event.type === 'typing.start' || event.type === 'typing.stop') {
        if (event.type === 'typing.stop') {
          stopRemoteTyping(event.user_id)
        } else {
          window.clearTimeout(timers.get(event.user_id))
          setTypists(current => ({ ...current, [event.user_id]: event.display_name }))
          timers.set(event.user_id, window.setTimeout(() => stopRemoteTyping(event.user_id), 3000))
        }
      }
    })
    return () => {
      unsubscribe()
      for (const controller of refreshing.values()) controller.abort()
      for (const timer of timers.values()) window.clearTimeout(timer)
      timers.clear()
    }
  }, [id, subscribe, handleAuthError, onRefresh])

  useEffect(() => {
    const controller = new AbortController()
    const started = activity.current
    setHistory({ messages: [], before: null, loaded: false })
    getHistory(id, controller.signal).then(
      page => {
        if (controller.signal.aborted) return
        setHistory(current => {
          return {
            messages: mergeMessages(historyAt(page.messages, started), current.messages),
            before: page.before,
            loaded: true,
          }
        })
        setHistoryError('')
      },
      error => {
        if (!controller.signal.aborted && !handleAuthError(error)) setHistoryError('Không thể tải tin nhắn.')
      },
    )
    return () => {
      controller.abort()
      olderRequest.current?.abort()
      olderRequest.current = null
    }
  }, [id, version, revision, handleAuthError, historyAt])

  useEffect(() => {
    const controller = new AbortController()
    getAttachmentLimits(controller.signal).then(
      result => { if (!controller.signal.aborted) setLimits(result) },
      error => { if (!controller.signal.aborted) handleAuthError(error) },
    )
    return () => controller.abort()
  }, [handleAuthError])

  useEffect(() => () => uploadRequest.current?.abort(), [])

  async function loadOlder() {
    if (!history.before || olderRequest.current) return
    const controller = new AbortController()
    olderRequest.current = controller
    setLoadingOlder(true)
    setHistoryError('')
    try {
      const started = activity.current
      const page = await getHistory(id, controller.signal, history.before)
      if (controller.signal.aborted) return
      setHistory(current => ({
        ...current, messages: mergeMessages(current.messages, historyAt(page.messages, started)), before: page.before,
      }))
    } catch (error) {
      if (!controller.signal.aborted && !handleAuthError(error)) setHistoryError('Không thể tải tin nhắn cũ.')
    } finally {
      if (olderRequest.current === controller) olderRequest.current = null
      setLoadingOlder(false)
    }
  }

  const stopTyping = useCallback(() => {
    window.clearTimeout(typingTimer.current)
    if (lastTyping.current) sendTyping('typing.stop', id)
    lastTyping.current = 0
  }, [id, sendTyping])

  useEffect(() => stopTyping, [stopTyping])

  function changeDraft(value: string) {
    setDraft(value)
    setNotice('')
    if (retrySend) { setRetrySend(false); setSendError('') }
    if (!value.trim()) {
      stopTyping()
      return
    }
    const now = Date.now()
    if (connected && now - lastTyping.current >= 1100) {
      sendTyping('typing.start', id)
      lastTyping.current = now
    }
    window.clearTimeout(typingTimer.current)
    typingTimer.current = window.setTimeout(stopTyping, 1700)
  }

  function selectFiles(selected: File[]) {
    setNotice('')
    setSendError('')
    setRetrySend(false)
    if (limits && selected.length + files.length > limits.max_files) {
      setSendError(`Chỉ có thể gửi tối đa ${limits.max_files} tệp mỗi lần.`)
      return
    }
    for (const file of selected) {
      const extension = file.name.split('.').at(-1)?.toLowerCase() ?? ''
      if (!(limits?.extensions ?? supportedExtensions).includes(extension)) {
        setSendError('Định dạng tệp không được hỗ trợ.')
        return
      }
      if (limits && file.size > limits.max_file_size) {
        setSendError(`Mỗi tệp chỉ được tối đa ${fileSize(limits.max_file_size)}.`)
        return
      }
    }
    setFiles(current => [...current, ...selected])
  }

  async function send() {
    const text = draft.trim()
    if ((!text && !(editing ? editing.attachments.some(file => !file.deleted_at) : files.length)) || sending) return
    if (offline) {
      setSendError('Mất kết nối. Bản nháp được giữ để bạn gửi lại.')
      setRetrySend(true)
      return
    }
    if (outgoing.current?.text !== text || outgoing.current.files !== files || outgoing.current.reply !== reply?.id) {
      outgoing.current = { text, files, key: crypto.randomUUID(), reply: reply?.id }
    }
    const { key } = outgoing.current
    setSending(true)
    setSendError('')
    setRetrySend(false)
    setNotice('')
    stopTyping()
    const controller = new AbortController()
    if (files.length && !editing) {
      uploadRequest.current = controller
      setProgress(0)
    }
    try {
      const message = editing ? await editMessage(id, editing.id, text) : files.length
        ? await uploadAttachments(id, files, text, key, setProgress, controller.signal, reply?.id)
        : await sendMessage(id, text, key, reply?.id)
      setHistory(current => ({ ...current, messages: mergeMessages(current.messages, [message]) }))
      setDraft(editing ? savedDraft.current : '')
      if (!editing) {
        setFiles([])
        setReply(undefined)
        setNotice(files.length ? 'Đã gửi tệp.' : 'Đã gửi tin nhắn.')
      } else {
        setNotice('Đã lưu chỉnh sửa.')
      }
      setEditing(undefined)
      outgoing.current = null
      onRefresh()
    } catch (error) {
      if (controller.signal.aborted) setNotice('Đã hủy tải lên. Có thể gửi lại tệp đã chọn.')
      else if (!handleAuthError(error)) {
        setRetrySend(true)
        setSendError(error instanceof ApiError && error.status === 429 && error.detail !== 'Too many active uploads'
          ? 'Bạn gửi tin quá nhanh. Vui lòng chờ rồi thử lại.'
          : files.length ? attachmentError(error, 'Chưa xác nhận được tệp. Vui lòng thử gửi lại.')
            : 'Chưa xác nhận được tin nhắn. Vui lòng thử gửi lại.')
      }
    } finally {
      setSending(false)
      setProgress(undefined)
      if (uploadRequest.current === controller) uploadRequest.current = null
    }
  }

  function clearContext() {
    if (editing) setDraft(savedDraft.current)
    setEditing(undefined)
    setReply(undefined)
  }

  async function action(kind: 'copy' | 'reply' | 'forward' | 'edit' | 'hide' | 'recall', message: ChatMessage) {
    if (kind === 'copy') {
      try {
        await navigator.clipboard.writeText(message.text)
        setNotice('Đã sao chép tin nhắn.')
      } catch { setNotice('Không thể sao chép tin nhắn.') }
      return
    }
    if (sending) return
    setSendError('')
    setRetrySend(false)
    if (kind === 'reply') { clearContext(); setReply(message); return }
    if (kind === 'forward') { setForwarding(message); return }
    if (kind === 'edit') {
      if (!editing) savedDraft.current = draft
      setReply(undefined)
      setEditing(message)
      setDraft(message.text)
      return
    }
    try {
      await removeMessage(id, message.id, kind === 'recall')
      setHistory(current => ({
        ...current, messages: current.messages.flatMap(item => {
          if (item.id === message.id) return kind === 'hide' ? [] : [{
            ...item, recalled: true, text: '', attachments: [], editedAt: null, forwarded: false,
            hasReply: false, reply: undefined,
          }]
          return [item.reply?.id === message.id ? { ...item, reply: undefined } : item]
        }),
      }))
      if (reply?.id === message.id || editing?.id === message.id) clearContext()
      onRefresh()
    } catch (error) {
      if (!handleAuthError(error)) setSendError('Không thể xóa hoặc thu hồi tin nhắn.')
    }
  }

  async function locate(identifier: string) {
    try {
      const message = await getMessage(id, identifier)
      const node = document.getElementById(`message-${identifier}`)
      if (node) node.scrollIntoView({ block: 'center', behavior: 'smooth' })
      else setOriginal(message)
    } catch (error) {
      if (!handleAuthError(error)) setSendError('Tin nhắn gốc không còn khả dụng.')
    }
  }

  const read = useCallback((messageId: string) => {
    if (lastRead.current === messageId) return
    lastRead.current = messageId
    markRead(id, messageId).then(onRefresh, error => {
      if (lastRead.current === messageId) lastRead.current = null
      handleAuthError(error)
    })
  }, [id, onRefresh, handleAuthError])

  return (
    <>
      <MessageTimeline conversation={conversation} messages={history.messages} accountId={accountId}
        unreadId={readAtOpen.current === null ? undefined : history.messages.find(message =>
          !message.recalled && message.sender.id !== accountId && (!readAtOpen.current
            || Date.parse(message.sentAt) > Date.parse(readAtOpen.current)))?.id}
        onAction={(kind, message) => { void action(kind, message) }} onLocate={message => { void locate(message) }}
        loading={!history.loaded && !historyError} error={historyError}
        onRetry={() => { setHistoryError(''); setRevision(value => value + 1) }}
        onOlder={history.before ? loadOlder : undefined} loadingOlder={loadingOlder} onRead={read}
        onRemoveAttachment={(messageId, attachmentId) => {
          setHistory(current => ({
            ...current, messages: current.messages.map(message => message.id !== messageId ? message : {
              ...message, attachments: message.attachments.map(file => file.id === attachmentId
                ? { ...file, deleted_at: file.deleted_at ?? new Date().toISOString() } : file),
            }),
          }))
          onRefresh()
        }} />
      <ChatComposer draft={draft} connected={connected} offline={offline}
        typing={Object.values(typists).map(name => name ?? conversation.name).join(', ')}
        sending={sending} retrySend={retrySend} error={sendError} progress={progress} notice={notice} files={editing ? [] : files}
        context={editing ? { title: 'Chỉnh sửa tin nhắn', text: editing.text } : reply
          ? { title: `Trả lời ${reply.sender.name}`, text: reply.text || 'Tệp đính kèm' } : undefined}
        onCancelContext={clearContext} onCancelUpload={() => uploadRequest.current?.abort()}
        canSendEmpty={editing?.attachments.some(file => !file.deleted_at)}
        onFiles={editing ? undefined : selectFiles} onRemoveFile={index => {
          setFiles(current => current.filter((_, position) => index !== position))
          setSendError('')
          setRetrySend(false)
        }} onChange={changeDraft} onBlur={stopTyping} onSend={send} />
      {forwarding && <ForwardDialog source={id} message={forwarding} handleAuthError={handleAuthError}
        onClose={() => setForwarding(undefined)} onDone={() => { setForwarding(undefined); setNotice('Đã chuyển tiếp tin nhắn.'); onRefresh() }} />}
      {original && <GroupDialog title="Tin nhắn gốc" pending={false} onClose={() => setOriginal(undefined)}>
        <p><strong>{original.sender.name}</strong></p><p>{original.text || 'Tệp đính kèm'}</p>
      </GroupDialog>}
      {searching && <MessageSearch id={id} onClose={onCloseSearch} onAuthError={handleAuthError}
        onLocate={identifier => { void locate(identifier) }} />}
    </>
  )
}
