import { useCallback, useEffect, useRef, useState } from 'react'
import { ChevronDown, ChevronRight, Pin } from 'lucide-react'
import { ApiError } from '../services/auth'
import { attachmentError, fileSize, getAttachmentLimits, supportedExtensions, uploadAttachments } from '../services/attachments'
import type { AttachmentLimits } from '../services/attachments'
import { editMessage, getHistory, getMessage, getPins, getReaders, markRead, removeMessage, sendMessage, toMessage, updatePin } from '../services/chat'
import type { ChatEvent, Person } from '../services/chat'
import { getGroup } from '../services/groups'
import { draftReplyId, getDraft, rememberDraft, rememberSend, restoreDraft, trackComposer } from '../services/drafts'
import type { GroupDetails } from '../services/groups'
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
  library?: 'document' | 'pins'
  onCloseLibrary: () => void
  saved?: boolean
  requestedMessage?: string | null
  onLocated?: () => void
  viewer: Person
  muted?: boolean
}

export function ChatThread({
  conversation, accountId, connected, offline, version, subscribe, sendTyping, onRefresh, handleAuthError,
  searching, onCloseSearch, library, onCloseLibrary, saved, requestedMessage, onLocated, viewer, muted,
}: Props) {
  const id = conversation.id
  const draftKey = `${accountId}:${conversation.membershipId ?? id}`
  const readAtOpen = useRef(conversation.unreadCount ? conversation.lastReadAt ?? '' : null)
  const [history, setHistory] = useState<{
    messages: ChatMessage[]; before: string | null; loaded: boolean
  }>({
    messages: [], before: null, loaded: false,
  })
  const [historyError, setHistoryError] = useState('')
  const [revision, setRevision] = useState(0)
  const [loadingOlder, setLoadingOlder] = useState(false)
  const [draft, setDraft] = useState(() => getDraft(draftKey))
  const draftChanged = useRef(false)
  const draftRevision = useRef(0)
  const recoveredReply = useRef<string>(undefined)
  useEffect(() => {
    let open = true
    const controller = new AbortController()
    void restoreDraft(draftKey).then(text => {
      if (!open || draftChanged.current) return
      setDraft(text)
      recoveredReply.current = draftReplyId(draftKey)
      if (recoveredReply.current) void getMessage(id, recoveredReply.current, controller.signal).then(message => {
        if (open && !draftChanged.current && recoveredReply.current === message.id) setReply(message)
      }, () => {})
    })
    return () => { open = false; controller.abort() }
  }, [draftKey, id])
  const [sending, setSending] = useState(false)
  const [sendError, setSendError] = useState('')
  const [retrySend, setRetrySend] = useState(false)
  const [files, setFiles] = useState<File[]>([])
  const [limits, setLimits] = useState<AttachmentLimits>()
  const [progress, setProgress] = useState<number>()
  const [notice, setNotice] = useState('')
  const [reply, setReply] = useState<ChatMessage>()
  const [editing, setEditing] = useState<ChatMessage>()
  const [forwarding, setForwarding] = useState<ChatMessage[]>()
  const [group, setGroup] = useState<GroupDetails>()
  const [pins, setPins] = useState<ChatMessage[]>([])
  const [previewPinId, setPreviewPinId] = useState<string>()
  const previewPin = pins.find(item => item.id === previewPinId) ?? pins[0]
  const [pinRevision, setPinRevision] = useState(0)
  const [membersRevision, setMembersRevision] = useState(0)
  const [pinDialog, setPinDialog] = useState(false)
  const [pinTarget, setPinTarget] = useState<ChatMessage>()
  const [receipts, setReceipts] = useState<Person[]>()
  const [receiptRevision, setReceiptRevision] = useState(0)
  const [receipt, setReceipt] = useState<{ id: string; count: number }>()
  const [focus, setFocus] = useState<{ id: string }>()
  const [contextual, setContextual] = useState(false)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [bulk, setBulk] = useState(false)
  const [mentionAlert, setMentionAlert] = useState<string>()
  const [pinAlert, setPinAlert] = useState(false)
  const [groupActivity, setGroupActivity] = useState<string>()
  const canPin = conversation.kind === 'direct' || saved || (group && group.my_role !== 'member')
  const savedDraft = useRef('')
  const [typists, setTypists] = useState<Record<string, string | undefined>>({})
  const outgoing = useRef<{ text: string; files: File[]; key: string; reply?: string }>(null)
  const pendingText = useRef<{ text: string; original: string; revision: number; key: string; reply?: string }>(null)
  const inFlight = useRef(false)
  const uploadRequest = useRef<AbortController>(null)
  const olderRequest = useRef<AbortController>(null)
  const lastRead = useRef<string>(null)
  const peerTypingTimers = useRef(new Map<string, number>())
  const typingTimer = useRef<number>(undefined)
  const lastTyping = useRef(0)
  const activity = useRef(0)
  const revisions = useRef(new Map<string, number>())
  const contextRequest = useRef<AbortController>(null)

  const historyAt = useCallback((messages: ChatMessage[], started: number) => messages
    .filter(message => (revisions.current.get(message.id) ?? 0) <= started)
    .map(message => message.reply && (revisions.current.get(message.reply.id) ?? 0) > started
      ? { ...message, reply: undefined } : message), [])

  useEffect(() => {
    const timers = peerTypingTimers.current
    const refreshing = new Map<string, AbortController>()
    function refreshMessage(identifier: string, announceMention = false) {
      refreshing.get(identifier)?.abort()
      const controller = new AbortController()
      refreshing.set(identifier, controller)
      void getMessage(id, identifier, controller.signal, true).then(message => {
        if (controller.signal.aborted) return
        if (announceMention && !muted && message.mentioned) setMentionAlert(message.id)
        setHistory(current => ({ ...current, messages: mergeMessages(current.messages.map(item =>
          item.reply?.id === identifier ? { ...item, reply: message.recalled ? undefined
            : { ...item.reply, content: message.text.slice(0, 240) } } : item,
        ), [message]) }))
      }, error => {
        if (controller.signal.aborted || handleAuthError(error)) return
        if (error instanceof ApiError && error.status === 404) {
          setHistory(current => ({ ...current, messages: current.messages.filter(item => item.id !== identifier)
            .map(item => item.reply?.id === identifier ? { ...item, reply: undefined } : item) }))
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
      if (event.type === 'profile.updated') {
        const profile = event.profile
        setHistory(current => ({ ...current, messages: current.messages.map(message => message.sender.id === profile.id
          ? { ...message, sender: { id: profile.id, name: profile.display_name, avatarUrl: profile.avatar_url ?? undefined } } : message) }))
        setMembersRevision(value => value + 1)
      } else if (event.type === 'message.new') {
        if (revisions.current.has(event.message.id)) { refreshMessage(event.message.id); return }
        setHistory(current => ({ ...current, messages: mergeMessages(current.messages, [toMessage(event.message)]) }))
        if (event.message.has_reply || event.message.mention_labels?.length) {
          refreshMessage(event.message.id, event.message.sender.id !== accountId)
        }
      } else if (event.type === 'message.updated') {
        revisions.current.set(event.message.id, ++activity.current)
        refreshMessage(event.message.id)
      } else if (event.type === 'message.changed') {
        revisions.current.set(event.message_id, ++activity.current)
        refreshMessage(event.message_id)
        onRefresh()
        setPinRevision(value => value + 1)
      } else if (event.type.startsWith('group.') || event.type === 'pins.changed') {
        setPinRevision(value => value + 1)
        if (event.type.startsWith('group.')) setMembersRevision(value => value + 1)
        const controller = new AbortController()
        refreshing.get('history')?.abort()
        refreshing.set('history', controller)
        const started = activity.current
        void getHistory(id, controller.signal).then(page => {
          if (controller.signal.aborted) return
          const latest = page.messages.filter(message => message.system).at(-1)
          if (latest && latest.sender.id !== accountId && !document.getElementById(`message-${latest.id}`)) {
            setGroupActivity(latest.id)
          }
          setHistory(current => ({ ...current, messages: mergeMessages(historyAt(page.messages, started), current.messages) }))
        }, error => { if (!controller.signal.aborted) handleAuthError(error) })
      } else if (event.type === 'pin.notification') {
        setPinAlert(true)
      } else if (event.type === 'receipts.changed') {
        setReceiptRevision(value => value + 1)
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
  }, [id, subscribe, handleAuthError, onRefresh, historyAt, accountId, muted])

  // Give the first timeline request a connection slot before secondary chat metadata.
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
    if (conversation.kind === 'group' && !saved) void getGroup(id, controller.signal).then(setGroup, error => {
      if (!controller.signal.aborted) handleAuthError(error)
    })
    return () => controller.abort()
  }, [id, version, membersRevision, saved, conversation.kind, handleAuthError])

  useEffect(() => {
    const controller = new AbortController()
    void getPins(id, controller.signal).then(items => {
      if (!controller.signal.aborted) setPins(items)
    }, error => {
      if (controller.signal.aborted || handleAuthError(error)) return
      if (error instanceof ApiError && error.status === 404) setPins([])
    })
    return () => controller.abort()
  }, [id, version, pinRevision, handleAuthError])

  const lastOwn = history.messages.filter(message => message.sender.id === accountId && !message.recalled && !message.system).at(-1)?.id
  useEffect(() => {
    if (!lastOwn || saved) return
    const controller = new AbortController()
    void getReaders(id, lastOwn, controller.signal).then(people => {
      if (!controller.signal.aborted) setReceipt({ id: lastOwn, count: people.length })
    }, error => { if (!controller.signal.aborted) handleAuthError(error) })
    return () => controller.abort()
  }, [id, lastOwn, receiptRevision, version, saved, handleAuthError])

  useEffect(() => {
    const controller = new AbortController()
    getAttachmentLimits(controller.signal).then(
      result => { if (!controller.signal.aborted) setLimits(result) },
      error => { if (!controller.signal.aborted) handleAuthError(error) },
    )
    return () => controller.abort()
  }, [handleAuthError])

  useEffect(() => () => { uploadRequest.current?.abort(); contextRequest.current?.abort() }, [])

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

  useEffect(() => {
    trackComposer(draftKey, Boolean(files.length || editing || sending || reply))
    return () => trackComposer(draftKey, false)
  }, [draftKey, files.length, editing, sending, reply])

  function changeDraft(value: string) {
    draftChanged.current = true
    draftRevision.current++
    setDraft(value)
    if (!editing) rememberDraft(draftKey, value)
    setNotice('')
    if (retrySend && !pendingText.current) { setRetrySend(false); setSendError('') }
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

  async function send(retrying = false) {
    const retry = retrying ? pendingText.current : null
    const text = retry?.text ?? draft.trim()
    if (inFlight.current || (!retrying && pendingText.current)
      || (!text && !(editing ? editing.attachments.some(file => !file.deleted_at) : files.length))) return
    if (offline) {
      setSendError('Mất kết nối. Bản nháp được giữ để bạn gửi lại.')
      setRetrySend(true)
      return
    }
    if (outgoing.current?.text !== text || outgoing.current.files !== files || outgoing.current.reply !== reply?.id) {
      outgoing.current = { text, files, key: crypto.randomUUID(), reply: reply?.id }
    }
    inFlight.current = true
    const backgroundText = Boolean(retry) || (!editing && !files.length)
    const submittedRevision = draftRevision.current
    const replyId = retry ? retry.reply : reply?.id ?? recoveredReply.current
    const wasVisibleDraft = !retry || (retry.revision === submittedRevision && draft === retry.original)
    if (backgroundText && wasVisibleDraft) {
      draftChanged.current = true
      setDraft('')
      recoveredReply.current = undefined
      setReply(undefined)
    }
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
      const key = retry?.key ?? (backgroundText
        ? await rememberSend(draftKey, draft, replyId)
        : outgoing.current!.key)
      if (backgroundText && !retry) pendingText.current = { text, original: draft, revision: submittedRevision, key, reply: replyId }
      const message = retry ? await sendMessage(id, text, key, replyId)
        : editing ? await editMessage(id, editing.id, text) : files.length
        ? await uploadAttachments(id, files, text, key, setProgress, controller.signal, replyId)
        : await sendMessage(id, text, key, replyId)
      setHistory(current => ({ ...current, messages: mergeMessages(current.messages, [message]) }))
      if (backgroundText) {
        if (wasVisibleDraft && submittedRevision === draftRevision.current && getDraft(draftKey) === draft) rememberDraft(draftKey, '')
        pendingText.current = null
        setNotice('Đã gửi tin nhắn.')
      } else if (!editing) {
        setDraft('')
        recoveredReply.current = undefined
        if (getDraft(draftKey) === draft) rememberDraft(draftKey, '')
        setFiles([])
        setReply(undefined)
        setNotice(files.length ? 'Đã gửi tệp.' : 'Đã gửi tin nhắn.')
      } else {
        setDraft(savedDraft.current)
        setNotice('Đã lưu chỉnh sửa.')
      }
      setEditing(undefined)
      outgoing.current = null
      onRefresh()
    } catch (error) {
      if (controller.signal.aborted) setNotice('Đã hủy tải lên. Có thể gửi lại tệp đã chọn.')
      else if (!handleAuthError(error)) {
        const rejected = error instanceof ApiError && error.status >= 400 && error.status < 500 && error.status !== 408
        if (rejected) pendingText.current = null
        if (backgroundText && wasVisibleDraft && submittedRevision === draftRevision.current) {
          setDraft(draft)
          recoveredReply.current = replyId
          setReply(reply)
        }
        setRetrySend(!rejected || error.status === 429)
        setSendError(error instanceof ApiError && error.status === 429 && error.detail !== 'Too many active uploads'
          ? 'Bạn gửi tin quá nhanh. Vui lòng chờ rồi thử lại.'
          : files.length ? attachmentError(error, 'Chưa xác nhận được tệp. Vui lòng thử gửi lại.')
            : rejected ? 'Tin nhắn bị từ chối. Hãy kiểm tra nội dung và quyền gửi.'
              : 'Chưa xác nhận được tin nhắn. Vui lòng thử gửi lại.')
      }
    } finally {
      inFlight.current = false
      setSending(false)
      setProgress(undefined)
      if (uploadRequest.current === controller) uploadRequest.current = null
    }
  }

  function clearContext() {
    recoveredReply.current = undefined
    if (editing) setDraft(savedDraft.current)
    setEditing(undefined)
    setReply(undefined)
  }

  async function action(kind: 'copy' | 'reply' | 'forward' | 'edit' | 'hide' | 'recall' | 'pin' | 'readers' | 'select', message: ChatMessage) {
    if (kind === 'copy') {
      try {
        await navigator.clipboard.writeText(message.text)
        setNotice('Đã sao chép tin nhắn.')
      } catch { setNotice('Không thể sao chép tin nhắn.') }
      return
    }
    if (sending || (pendingText.current && (kind === 'reply' || kind === 'edit'))) return
    setSendError('')
    setRetrySend(false)
    if (kind === 'reply') { clearContext(); setReply(message); return }
    if (kind === 'forward') { setForwarding([message]); return }
    if (kind === 'pin') { setPinTarget(message); return }
    if (kind === 'select') {
      setSelected(current => {
        const result = new Set(current)
        if (result.has(message.id)) result.delete(message.id)
        else if (result.size < 10) result.add(message.id)
        return result
      })
      return
    }
    if (kind === 'readers') {
      try { setReceipts(await getReaders(id, message.id, new AbortController().signal)) }
      catch (error) { if (!handleAuthError(error)) setSendError('Không thể xem xác nhận đã đọc.') }
      return
    }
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
      setPinRevision(value => value + 1)
      onRefresh()
    } catch (error) {
      if (!handleAuthError(error)) setSendError('Không thể xóa hoặc thu hồi tin nhắn.')
    }
  }

  const locate = useCallback(async function locate(identifier: string) {
    contextRequest.current?.abort()
    const controller = new AbortController()
    contextRequest.current = controller
    try {
      const message = await getMessage(id, identifier, controller.signal, true)
      if (controller.signal.aborted) return
      const node = document.getElementById(`message-${identifier}`)
      if (!node) {
        const page = await getHistory(id, controller.signal, identifier)
        if (controller.signal.aborted) return
        setContextual(true)
        setHistory({ messages: mergeMessages(page.messages, [message]), before: page.before, loaded: true })
      }
      setFocus({ id: identifier })
    } catch (error) {
      if (!controller.signal.aborted && !handleAuthError(error)) setSendError('Tin nhắn gốc không còn khả dụng.')
    }
  }, [id, handleAuthError])

  useEffect(() => {
    if (!requestedMessage || !history.loaded) return
    void locate(requestedMessage).finally(() => onLocated?.())
  }, [requestedMessage, history.loaded, locate, onLocated])

  async function changePin(message: string | undefined, pin: boolean, notify = false) {
    try {
      await updatePin(id, message, pin, notify)
      setPinTarget(undefined)
      setPinRevision(value => value + 1)
    } catch (error) {
      if (!handleAuthError(error)) setSendError('Không thể thay đổi tin nhắn ghim.')
    }
  }

  function resumeLatest() {
    setFocus(undefined)
    if (!contextual) return
    setContextual(false)
    setRevision(value => value + 1)
  }

  async function deleteSelected() {
    setBulk(true)
    try {
      for (const message of history.messages.filter(item => selected.has(item.id))) await action('hide', message)
      setSelected(new Set())
    } finally { setBulk(false) }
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
      <MessageTimeline key={contextual ? 'context' : 'latest'} conversation={conversation} messages={history.messages} saved={saved}
        accountId={accountId} focus={focus} pinnedMessages={pins} onLatest={contextual ? resumeLatest : undefined}
        canPin={canPin} selected={selected} onFiles={sending || editing ? undefined : selectFiles}
        receipt={receipt?.id === lastOwn ? receipt : undefined}
        toolbar={(pins.length > 0 || mentionAlert || pinAlert || groupActivity || contextual || selected.size > 0) && <div className="thread-toolbar">
          {previewPin && <div className="pinned-strip">
            <button className="pinned-preview" aria-label={`Ghim · ${previewPin.text || previewPin.attachments[0]?.original_filename || 'Tin nhắn'}`}
              onClick={() => { void locate(previewPin.id) }}>
              <Pin size={15} aria-hidden="true" />
              <span><strong>Tin nhắn đã ghim</strong><small>{previewPin.text || previewPin.attachments[0]?.original_filename}</small></span>
            </button>
            {pins.length > 1 && <button className="pinned-expand" type="button" aria-label="Tin ghim tiếp theo"
              onClick={() => setPreviewPinId(pins[(pins.indexOf(previewPin) + 1) % pins.length].id)}><ChevronRight size={15} /></button>}
            <button className="pinned-expand" aria-label={`${pins.length} tin đã ghim`} title={`${pins.length} tin đã ghim`}
              onClick={() => setPinDialog(true)}><ChevronDown size={15} aria-hidden="true" /></button>
          </div>}
          {mentionAlert && <button onClick={() => { void locate(mentionAlert); setMentionAlert(undefined) }}>@ Có tin nhắc đến bạn</button>}
          {pinAlert && <button onClick={() => { setPinAlert(false); setPinDialog(true) }}>Có tin mới được ghim</button>}
          {groupActivity && <button onClick={() => { void locate(groupActivity); setGroupActivity(undefined) }}>
            Hoạt động nhóm mới
          </button>}
          {!!selected.size && <><button disabled={bulk} onClick={() => { void deleteSelected() }}>Xóa ở phía tôi ({selected.size})</button>
            <button disabled={bulk} onClick={() => setForwarding(history.messages.filter(item => selected.has(item.id)))}>Chuyển tiếp</button>
            <button onClick={() => setSelected(new Set())}>Bỏ chọn</button></>}
        </div>}
        unreadId={readAtOpen.current === null ? undefined : history.messages.find(message =>
          !message.recalled && !message.system && message.sender.id !== accountId && (!readAtOpen.current
            || Date.parse(message.sentAt) > Date.parse(readAtOpen.current)))?.id}
        onAction={(kind, message) => {
          if (kind === 'pin' && pins.some(item => item.id === message.id)) void changePin(message.id, false)
          else void action(kind, message)
        }} onLocate={message => { void locate(message) }}
        loading={!history.loaded && !historyError} error={historyError}
        onRetry={() => { setHistoryError(''); setRevision(value => value + 1) }}
        onOlder={history.before ? loadOlder : undefined} loadingOlder={loadingOlder} onRead={contextual ? undefined : read}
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
        mentionOptions={group && [...(group.my_role === 'member' ? [] : [{ username: 'all', display_name: 'Tất cả thành viên' }]),
          ...group.members.filter(member => member.user.id !== accountId && member.user.username !== 'all').map(member => member.user)]}
        typing={Object.values(typists).map(name => name ?? conversation.name).join(', ')}
        sending={sending} lockInput={Boolean(editing || files.length)} retrySend={retrySend}
        pendingRetry={Boolean(pendingText.current)} onRetry={() => { void send(true) }}
        error={sendError} progress={progress} notice={notice} files={editing ? [] : files}
        context={editing ? { title: 'Chỉnh sửa tin nhắn', text: editing.text } : reply
          ? { title: `Trả lời ${reply.sender.name}`, text: reply.text || 'Tệp đính kèm' } : undefined}
        onCancelContext={clearContext} onCancelUpload={() => uploadRequest.current?.abort()}
        canSendEmpty={editing?.attachments.some(file => !file.deleted_at)}
        onFiles={editing || pendingText.current ? undefined : selectFiles} onRemoveFile={index => {
          setFiles(current => current.filter((_, position) => index !== position))
          setSendError('')
          setRetrySend(false)
        }} onChange={changeDraft} onBlur={stopTyping} onSend={() => { void send() }} />
      {forwarding && <ForwardDialog source={id} messages={forwarding} handleAuthError={handleAuthError}
        onClose={() => setForwarding(undefined)} onDone={() => {
          setForwarding(undefined); setSelected(new Set()); setNotice('Đã chuyển tiếp tin nhắn.'); onRefresh()
        }} />}
      {(searching || library) && <MessageSearch id={id} onClose={library ? onCloseLibrary : onCloseSearch}
        library={Boolean(library)} initialLibraryTab={library} accountId={accountId} participants={group?.members.map(item => item.user) ?? (conversation.peerId
          ? [viewer, { id: conversation.peerId, display_name: conversation.name, username: conversation.username ?? '' }] : [viewer])}
        administrators={group?.members.filter(item => item.role !== 'member').map(item => item.user.display_name)}
        description={group?.description ?? conversation.name} pins={pins} revision={pinRevision} onAuthError={handleAuthError}
        onLocate={identifier => { void locate(identifier) }} />}
      {pinTarget && <GroupDialog title="Ghim tin nhắn" pending={false} onClose={() => setPinTarget(undefined)}>
        <div className="message-actions">
          <p>Ghim im lặng vẫn cập nhật danh sách ghim. Thông báo chỉ gửi đến thành viên có quyền và đang bật thông báo hội thoại.</p>
          <button className="primary-button" onClick={() => { void changePin(pinTarget.id, true, true) }}>Ghim và thông báo</button>
          <button className="secondary-button" onClick={() => { void changePin(pinTarget.id, true) }}>Ghim không thông báo</button>
        </div>
      </GroupDialog>}
      {pinDialog && <GroupDialog title="Tin nhắn đã ghim" pending={false} onClose={() => setPinDialog(false)}>
        <ul className="message-search-results">{pins.map(item => <li key={item.id}>
          <button className="secondary-button" onClick={() => { setPinDialog(false); void locate(item.id) }}>
            {item.text || item.attachments[0]?.original_filename || 'Tin nhắn'}
          </button>
          {canPin && <button className="secondary-button" onClick={() => { void changePin(item.id, false) }}>Bỏ ghim</button>}
        </li>)}</ul>
        {canPin && !!pins.length && <button className="secondary-button" onClick={() => { void changePin(undefined, false) }}>Bỏ ghim tất cả</button>}
      </GroupDialog>}
      {receipts && <GroupDialog title="Đã đọc tin nhắn" pending={false} onClose={() => setReceipts(undefined)}>
        {receipts.length ? <ul>{receipts.map(person => <li key={person.id}>{person.display_name}</li>)}</ul> : <p>Chưa có xác nhận đã đọc.</p>}
      </GroupDialog>}
    </>
  )
}
