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
    if (url.origin !== window.location.origin || url.hash || url.username || url.password) return
    if (!url.search && /^\/assets\/[a-zA-Z0-9_-]+\.(?:png|jpe?g|webp)$/i.test(url.pathname)) return url.pathname
    if (/^\/api\/groups\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\/avatar$/i.test(url.pathname)
      && [...url.searchParams.keys()].every(key => key === 'v')
      && url.searchParams.getAll('v').length <= 1) return url.pathname + url.search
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
        ? <img src={image} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer"
          onError={() => setUnavailable(image)} />
        : group ? <UsersRound size={18} aria-hidden="true" /> : initials}
    </span>
  )
}
