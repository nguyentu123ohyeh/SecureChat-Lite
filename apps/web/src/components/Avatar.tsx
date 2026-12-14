import { UsersRound } from 'lucide-react'
import { useState } from 'react'

interface Props {
  name: string
  src?: string
  group?: boolean
}

function localImage(src: string | undefined) {
  if (!src) return undefined
  try {
    const url = new URL(src, window.location.origin)
    if (url.origin === window.location.origin && !url.search && !url.hash && !url.username && !url.password
      && /^\/assets\/[a-zA-Z0-9_-]+\.(?:png|jpe?g|webp)$/i.test(url.pathname)) return url.pathname
  } catch {
    return undefined
  }
  return undefined
}

export function Avatar({ name, src, group }: Props) {
  const [unavailable, setUnavailable] = useState<string>()
  const image = localImage(src)
  const initials = name.trim().split(/\s+/).slice(0, 2)
    .map(word => Array.from(word)[0]).join('').toLocaleUpperCase('vi')
  return (
    <span className={group ? 'avatar avatar-group' : 'avatar'} aria-hidden="true">
      {image && image !== unavailable
        ? <img src={image} alt="" referrerPolicy="no-referrer" onError={() => setUnavailable(image)} />
        : group ? <UsersRound size={18} aria-hidden="true" /> : initials}
    </span>
  )
}
