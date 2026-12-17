import { request } from './auth'

type Draft = { text: string; send?: { key: string; reply?: string } }
type SealedDraft = { iv: number[]; data: number[] }

const drafts = new Map<string, Draft>()
const pendingComposers = new Set<string>()
const prefix = 'securechat-draft:v1:'
let key: Promise<CryptoKey> | undefined
let generation = 0
let writes = Promise.resolve()
const encoder = new TextEncoder()

function sessionKey() {
  key ??= request('auth/draft-key', { cache: 'no-store', signal: AbortSignal.timeout(3500) }).then(async response => {
    const { key: hex } = await response.json() as { key: string }
    if (!/^[0-9a-f]{64}$/.test(hex)) throw new Error('Draft key unavailable')
    const bytes = Uint8Array.from(hex.match(/../g)!, part => parseInt(part, 16))
    return crypto.subtle.importKey('raw', bytes, 'AES-GCM', false, ['encrypt', 'decrypt'])
  })
  const current = key
  void current.catch(() => { if (key === current) key = undefined })
  return current
}

function remove(id: string) {
  try { localStorage.removeItem(prefix + id) } catch { /* Storage can be disabled. */ }
}

function persist(id: string, draft: Draft | undefined) {
  const epoch = generation
  writes = writes.then(async () => {
    if (epoch !== generation || drafts.get(id) !== draft) return
    if (!draft) { remove(id); return }
    const session = await sessionKey()
    const iv = crypto.getRandomValues(new Uint8Array(12))
    const data = await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: encoder.encode(id) },
      session, encoder.encode(JSON.stringify(draft)))
    if (epoch !== generation || drafts.get(id) !== draft) return
    localStorage.setItem(prefix + id, JSON.stringify({ iv: Array.from(iv), data: Array.from(new Uint8Array(data)) }))
  }).catch(() => {})
  return writes
}

export function getDraft(id: string) {
  return drafts.get(id)?.text ?? ''
}

export function draftReplyId(id: string) {
  return drafts.get(id)?.send?.reply
}

export async function restoreDraft(id: string) {
  if (drafts.has(id)) return getDraft(id)
  const epoch = generation
  let session: CryptoKey
  try {
    if (!localStorage.getItem(prefix + id)) return ''
    session = await sessionKey()
  } catch { return '' }
  try {
    const saved = localStorage.getItem(prefix + id)
    if (!saved || epoch !== generation || drafts.has(id)) return getDraft(id)
    const sealed = JSON.parse(saved) as SealedDraft
    const bytes = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: Uint8Array.from(sealed.iv), additionalData: encoder.encode(id) },
      session, Uint8Array.from(sealed.data))
    const draft = JSON.parse(new TextDecoder().decode(bytes)) as Draft
    if (epoch === generation && !drafts.has(id) && localStorage.getItem(prefix + id) === saved && typeof draft.text === 'string') {
      drafts.set(id, draft)
    }
    return getDraft(id)
  } catch { return '' }
}

export function rememberDraft(id: string, text: string) {
  if (text.trim()) drafts.set(id, { text, send: drafts.get(id)?.text === text ? drafts.get(id)?.send : undefined })
  else { drafts.delete(id); remove(id) }
  void persist(id, drafts.get(id))
}

export async function rememberSend(id: string, text: string, reply?: string) {
  const previous = drafts.get(id)
  const send = previous?.text === text && previous.send?.reply === reply && previous.send
  const next = send || { key: crypto.randomUUID(), reply }
  const draft = { text, send: next }
  drafts.set(id, draft)
  await persist(id, draft)
  return next.key
}

export function pruneDrafts(allowed: Set<string>) {
  for (const id of drafts.keys()) if (!allowed.has(id)) drafts.delete(id)
  try {
    for (const name of Object.keys(localStorage)) {
      if (name.startsWith(prefix) && !allowed.has(name.slice(prefix.length))) localStorage.removeItem(name)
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
  pruneDrafts(new Set())
  drafts.clear()
  pendingComposers.clear()
}
