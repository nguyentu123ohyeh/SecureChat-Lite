const drafts = new Map<string, string>()
const pendingComposers = new Set<string>()

export function getDraft(id: string) {
  return drafts.get(id) ?? ''
}

export function rememberDraft(id: string, text: string) {
  if (text.trim()) drafts.set(id, text)
  else drafts.delete(id)
}

export function trackComposer(id: string, pending: boolean) {
  if (pending) pendingComposers.add(id)
  else pendingComposers.delete(id)
}

export function hasDrafts() {
  return drafts.size > 0 || pendingComposers.size > 0
}

export function clearDrafts() {
  drafts.clear()
  pendingComposers.clear()
}
