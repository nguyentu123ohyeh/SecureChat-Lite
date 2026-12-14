import { MessageSquareText } from 'lucide-react'

export function Brand() {
  return (
    <div className="brand">
      <span className="brand-mark"><MessageSquareText size={19} aria-hidden="true" /></span>
      <span>SecureChat <span className="brand-edition">Lite</span></span>
    </div>
  )
}
