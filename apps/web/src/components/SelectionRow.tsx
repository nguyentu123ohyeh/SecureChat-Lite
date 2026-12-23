import { Check } from 'lucide-react'
import { Avatar } from './Avatar'

export function SelectionRow({ name, detail, avatar, group, selected, disabled, onToggle }: {
  name: string; detail: string; avatar?: string | null; group?: boolean; selected: boolean;
  disabled?: boolean; onToggle: () => void
}) {
  return <button type="button" role="checkbox" aria-checked={selected} disabled={disabled}
    className="conversation selection-row" onClick={onToggle}>
    <span className="selection-row-check" aria-hidden="true">{selected && <Check size={14} />}</span>
    <Avatar name={name} src={avatar ?? undefined} group={group} />
    <span className="conversation-content">
      <span className="conversation-title"><strong>{name}</strong></span>
      <span className="conversation-preview"><span>{detail}</span></span>
    </span>
  </button>
}
