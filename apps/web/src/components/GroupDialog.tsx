import { useEffect, useId, useLayoutEffect, useRef } from 'react'
import type { ReactNode } from 'react'
import { X } from 'lucide-react'

interface Props {
  title: string
  pending: boolean
  onClose: () => void
  children: ReactNode
  className?: string
  anchor?: { x: number; y: number; element?: HTMLElement; ignoreClickUntil?: number }
}

export function GroupDialog({ title, pending, onClose, children, anchor, className }: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  useLayoutEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    return () => dialog?.close()
  }, [])
  useEffect(() => {
    const dialog = ref.current
    if (!anchor || !dialog) return
    function place() {
      if (!dialog || !anchor) return
      const viewport = window.visualViewport
      const width = viewport?.width ?? window.innerWidth
      const height = viewport?.height ?? window.innerHeight
      const left = viewport?.offsetLeft ?? 0
      const top = viewport?.offsetTop ?? 0
      const bubble = matchMedia('(max-width: 680px)').matches && anchor.element?.getBoundingClientRect()
      if (bubble) {
        const above = Math.max(0, bubble.top - top - 16)
        const below = Math.max(0, top + height - bubble.bottom - 16)
        const useBelow = below >= dialog.scrollHeight || below >= above
        dialog.style.maxHeight = `${useBelow ? below : above}px`
        dialog.style.left = `${Math.max(left + 8, Math.min(bubble.left, left + width - dialog.offsetWidth - 8))}px`
        dialog.style.top = `${useBelow ? bubble.bottom + 8 : Math.max(top + 8, bubble.top - 8 - dialog.offsetHeight)}px`
        return
      }
      dialog.style.removeProperty('max-height')
      dialog.style.left = `${left + Math.max(8, Math.min(anchor.x - left, width - dialog.offsetWidth - 8))}px`
      dialog.style.top = `${top + Math.max(8, Math.min(anchor.y - top, height - dialog.offsetHeight - 8))}px`
    }
    place()
    const observer = new ResizeObserver(place)
    observer.observe(dialog)
    addEventListener('resize', place)
    window.visualViewport?.addEventListener('resize', place)
    return () => {
      observer.disconnect()
      removeEventListener('resize', place)
      window.visualViewport?.removeEventListener('resize', place)
      dialog.style.removeProperty('left')
      dialog.style.removeProperty('top')
      dialog.style.removeProperty('max-height')
    }
  }, [anchor])
  useEffect(() => {
    const dialog = ref.current
    const viewport = window.visualViewport
    if (className !== 'forward-dialog' || !dialog || !viewport) return
    function fit() {
      if (!dialog || !viewport) return
      dialog.style.setProperty('--overlay-height', `${viewport.height}px`)
      dialog.style.setProperty('--overlay-bottom',
        `${Math.max(0, document.documentElement.clientHeight - viewport.offsetTop - viewport.height)}px`)
    }
    fit()
    viewport.addEventListener('resize', fit)
    viewport.addEventListener('scroll', fit)
    return () => {
      viewport.removeEventListener('resize', fit)
      viewport.removeEventListener('scroll', fit)
    }
  }, [className])

  return (
    <dialog ref={ref} className={['account-dialog', 'group-dialog', anchor && 'message-context-menu', className].filter(Boolean).join(' ')} aria-labelledby={titleId}
      onClick={event => {
        if (anchor && event.target === event.currentTarget && !pending
          && (event.detail === 0 || performance.now() >= (anchor.ignoreClickUntil ?? 0))) onClose()
      }}
      onKeyDown={event => {
        if (!anchor || !['ArrowUp', 'ArrowDown', 'Home', 'End'].includes(event.key)) return
        if ((event.target as HTMLElement).matches('input, select, textarea')) return
        const actions = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>('.message-actions button:not(:disabled)'))
        if (!actions.length) return
        event.preventDefault()
        const current = actions.findIndex(action => action === document.activeElement)
        const next = event.key === 'Home' ? 0 : event.key === 'End' ? actions.length - 1
          : current < 0 ? (event.key === 'ArrowUp' ? actions.length - 1 : 0)
            : (current + (event.key === 'ArrowUp' ? -1 : 1) + actions.length) % actions.length
        actions[next].focus({ preventScroll: true })
      }}
      onCancel={event => { event.preventDefault(); if (!pending) onClose() }}>
      <header className={anchor ? 'visually-hidden' : undefined}>
        <h2 id={titleId}>{title}</h2>
        {!anchor && <button type="button" className="icon-button" aria-label="Đóng" onClick={onClose} disabled={pending}>
          <X size={19} aria-hidden="true" />
        </button>}
      </header>
      {children}
    </dialog>
  )
}
