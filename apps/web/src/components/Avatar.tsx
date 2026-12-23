import { useState } from 'react'
import { Bookmark } from 'lucide-react'

interface Props {
  name: string
  src?: string
  group?: boolean
  saved?: boolean
}

const palette = ['blue', 'rose', 'green', 'gold', 'violet']

function localImage(src: string | undefined) {
  if (!src) return undefined
  try {
    const url = new URL(src, window.location.origin)
    if (url.origin !== window.location.origin || url.hash || url.username || url.password) return
    if (!url.search && /^\/assets\/[a-zA-Z0-9_-]+\.(?:png|jpe?g|webp)$/i.test(url.pathname)) return url.pathname
    if (/^\/api\/groups\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\/avatar$/i.test(url.pathname)
      && [...url.searchParams.keys()].every(key => key === 'v')
      && url.searchParams.getAll('v').length <= 1) return url.pathname + url.search
    if (/^\/api\/(?:profiles|organization\/departments)\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\/avatar$/i.test(url.pathname)
      && /^\?v=[0-9a-f]{32}$/.test(url.search)) return url.pathname + url.search
  } catch {
    return undefined
  }
  return undefined
}

export { localImage as avatarImage }

export function Avatar({ name, src, group, saved }: Props) {
  const [unavailable, setUnavailable] = useState<string>()
  const image = localImage(src)
  const words = name.trim().split(/\s+/)
  const initials = (group ? words.slice(-2) : words.slice(0, 2))
    .map(word => Array.from(word)[0]).join('').toLocaleUpperCase('vi')
  const tone = Array.from(name.normalize('NFC').toLocaleLowerCase('vi')).reduce(
    (hash, character) => (Math.imul(hash, 31) + (character.codePointAt(0) ?? 0)) >>> 0, 0)
  if (saved) return <span className="avatar avatar-saved" aria-hidden="true"><Bookmark size={20} /></span>
  return (
    <span className={group ? 'avatar avatar-group' : 'avatar'} data-tone={group ? 'green' : palette[tone % palette.length]} aria-hidden="true">
      {image && image !== unavailable
        ? <img src={image} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer"
          onError={() => setUnavailable(image)} />
        : initials}
    </span>
  )
}
