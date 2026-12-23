import { request } from './auth'
import { clearDraftKeys, loadDraftKey } from './draftKeys'

type Draft = { text: string; send?: { key: string; reply?: string } }
type SealedDraft = { iv: number[]; data: number[]; scope?: string }

const drafts = new Map<string, Draft>()
const listeners = new Set<() => void>()
const pendingComposers = new Set<string>()
const prefix = 'securechat-draft:v2:'
const legacyPrefix = 'securechat-draft:v1:'
let key: ReturnType<typeof loadDraftKey> | undefined
let generation = 0
let writes = Promise.resolve()
const encoder = new TextEncoder()

function sessionKey() {
  const epoch = generation
  key ??= loadDraftKey(() => epoch === generation)
  const current = key
  void current.catch(() => { if (key === current) key = undefined })
  return current
}

async function legacyKey() {
  const response = await request('auth/draft-key', { cache: 'no-store', signal: AbortSignal.timeout(3500) })
  const { key: hex } = await response.json() as { key: string }
  if (!/^[0-9a-f]{64}$/.test(hex)) throw new Error('Legacy draft key unavailable')
  const bytes = Uint8Array.from(hex.match(/../g)!, part => parseInt(part, 16))
  return crypto.subtle.importKey('raw', bytes, 'AES-GCM', false, ['decrypt'])
}

function remove(id: string) {
  try {
    localStorage.removeItem(prefix + id)
    localStorage.removeItem(legacyPrefix + id)
  } catch { /* Storage can be disabled. */ }
}

function persist(id: string, draft: Draft | undefined) {
  const epoch = generation
  writes = writes.then(async () => {
    if (epoch !== generation || drafts.get(id) !== draft) return
    if (!draft) { remove(id); return }
    const session = await sessionKey()
    const iv = crypto.getRandomValues(new Uint8Array(12))
    const data = await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: encoder.encode(session.scope + ':' + id) },
      session.key, encoder.encode(JSON.stringify(draft)))
    if (epoch !== generation || drafts.get(id) !== draft) return
    localStorage.setItem(prefix + id, JSON.stringify({
      scope: session.scope, iv: Array.from(iv), data: Array.from(new Uint8Array(data)),
    }))
    localStorage.removeItem(legacyPrefix + id)
  }).catch(() => {})
  return writes
}

export function getDraft(id: string) {
  return drafts.get(id)?.text ?? ''
}

export function subscribeDrafts(listener: () => void) {
  listeners.add(listener)
  return () => { listeners.delete(listener) }
}

function notifyDrafts() {
  for (const listener of listeners) listener()
}

export function draftReplyId(id: string) {
  return drafts.get(id)?.send?.reply
}

export async function restoreDraft(id: string) {
  if (drafts.has(id)) return getDraft(id)
  const epoch = generation
  try {
    const legacy = !localStorage.getItem(prefix + id)
    const name = (legacy ? legacyPrefix : prefix) + id
    const saved = localStorage.getItem(name)
    if (!saved) return ''
    const sealed = JSON.parse(saved) as SealedDraft
    const session = legacy ? { key: await legacyKey(), scope: undefined } : await sessionKey()
    if (sealed.scope !== session.scope || epoch !== generation || drafts.has(id)) return getDraft(id)
    const bytes = await crypto.subtle.decrypt({
      name: 'AES-GCM', iv: Uint8Array.from(sealed.iv), additionalData: encoder.encode(legacy ? id : session.scope + ':' + id),
    }, session.key, Uint8Array.from(sealed.data))
    const draft = JSON.parse(new TextDecoder().decode(bytes)) as Draft
    if (epoch === generation && !drafts.has(id) && localStorage.getItem(name) === saved &&
      (!legacy || !localStorage.getItem(prefix + id)) && typeof draft.text === 'string') {
      drafts.set(id, draft)
      notifyDrafts()
      if (legacy) void persist(id, draft)
    }
    return getDraft(id)
  } catch { return '' }
}

export function rememberDraft(id: string, text: string) {
  const hadDraft = drafts.has(id)
  if (text.trim()) drafts.set(id, { text, send: drafts.get(id)?.text === text ? drafts.get(id)?.send : undefined })
  else { drafts.delete(id); remove(id) }
  if (hadDraft !== drafts.has(id)) notifyDrafts()
  void persist(id, drafts.get(id))
}

export async function rememberSend(id: string, text: string, reply?: string) {
  const previous = drafts.get(id)
  const send = previous?.text === text && previous.send?.reply === reply && previous.send
  const next = send || { key: crypto.randomUUID(), reply }
  const draft = { text, send: next }
  drafts.set(id, draft)
  if (!previous) notifyDrafts()
  await persist(id, draft)
  return next.key
}

export function pruneDrafts(allowed: Set<string>) {
  const size = drafts.size
  for (const id of drafts.keys()) if (!allowed.has(id)) drafts.delete(id)
  if (size !== drafts.size) notifyDrafts()
  try {
    for (const name of Object.keys(localStorage)) {
      const version = name.startsWith(prefix) ? prefix : legacyPrefix
      if (name.startsWith(version) && !allowed.has(name.slice(version.length))) localStorage.removeItem(name)
    }
  } catch { /* Storage can be disabled. */ }
}

export function trackComposer(id: string, pending: boolean) {
  if (pending) pendingComposers.add(id)
  else pendingComposers.delete(id)
}

export function hasDrafts() {
  return drafts.size > 0 || pendingComposers.size > 0
}

export function clearDrafts() {
  generation++
  key = undefined
  void clearDraftKeys().catch(() => {})
  pruneDrafts(new Set())
  drafts.clear()
  pendingComposers.clear()
}
