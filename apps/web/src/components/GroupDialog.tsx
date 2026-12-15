import { useEffect, useId, useRef } from 'react'
import type { ReactNode } from 'react'
import { X } from 'lucide-react'

interface Props {
  title: string
  pending: boolean
  onClose: () => void
  children: ReactNode
}

export function GroupDialog({ title, pending, onClose, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  useEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    return () => dialog?.close()
  }, [])

  return (
    <dialog ref={ref} className="account-dialog group-dialog" aria-labelledby={titleId}
      onCancel={event => { event.preventDefault(); if (!pending) onClose() }}>
      <header>
        <h2 id={titleId}>{title}</h2>
        <button type="button" className="icon-button" aria-label="Đóng" onClick={onClose} disabled={pending}>
          <X size={19} aria-hidden="true" />
        </button>
      </header>
      {children}
    </dialog>
  )
}
