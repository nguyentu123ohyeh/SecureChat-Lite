import { useEffect, useId, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Smile } from 'lucide-react'

const emojis = [
  ['😀', 'cười vui smile'], ['😄', 'vui mừng happy'], ['😂', 'cười ra nước mắt laugh tears'],
  ['🤣', 'cười lăn rofl'], ['😊', 'mỉm cười blush'], ['🙂', 'mỉm cười smile'], ['😉', 'nháy mắt wink'],
  ['😍', 'yêu thích love eyes'], ['🥰', 'yêu love'], ['😘', 'hôn kiss'], ['😎', 'kính mát cool'],
  ['🤔', 'suy nghĩ think'], ['🤫', 'im lặng quiet'], ['😅', 'cười ngại relief'], ['😳', 'ngạc nhiên embarrassed'],
  ['😮', 'ngạc nhiên surprise'], ['😢', 'buồn khóc sad'], ['😭', 'khóc cry'], ['😤', 'bực tức angry'],
  ['😴', 'ngủ sleep'], ['🤝', 'bắt tay handshake'], ['👍', 'đồng ý thích thumbs up'], ['👎', 'không đồng ý thumbs down'],
  ['👏', 'vỗ tay clap'], ['🙌', 'giơ tay celebrate'], ['🙏', 'cảm ơn xin lỗi thanks'], ['👋', 'xin chào wave'],
  ['💪', 'cố lên strong'], ['👌', 'được ok'], ['👀', 'mắt xem eyes'], ['🎉', 'chúc mừng party'],
  ['🎂', 'sinh nhật bánh cake'], ['🎁', 'quà gift'], ['❤️', 'trái tim heart'], ['🧡', 'tim cam orange heart'],
  ['💛', 'tim vàng yellow heart'], ['💚', 'tim xanh green heart'], ['💙', 'tim xanh blue heart'],
  ['💜', 'tim tím purple heart'], ['💯', 'hoàn hảo perfect'], ['🔥', 'lửa fire'], ['⭐', 'sao star'],
  ['✨', 'lấp lánh sparkle'], ['✅', 'xong đúng check'], ['❌', 'sai xóa cross'], ['⚠️', 'cảnh báo warning'],
  ['🚀', 'tên lửa rocket'], ['📎', 'ghim kẹp giấy paperclip'], ['📄', 'tài liệu document'],
  ['📷', 'ảnh camera'], ['📅', 'lịch calendar'], ['☕', 'cà phê coffee'], ['☀️', 'mặt trời sun'], ['🌙', 'mặt trăng moon'],
  ['👍🏻', 'đồng ý da sáng thumbs up skin tone'], ['👍🏽', 'đồng ý da vừa thumbs up skin tone'],
  ['👍🏿', 'đồng ý da tối thumbs up skin tone'], ['👩🏽‍💻', 'lập trình viên technologist'],
  ['👨‍👩‍👧', 'gia đình family'], ['🏳️‍🌈', 'cờ cầu vồng rainbow flag'],
] as const

const searchable = (value: string) => value.toLocaleLowerCase('vi').normalize('NFD').replace(/\p{Diacritic}/gu, '').replace(/đ/g, 'd')
const categories = [
  { name: 'Tất cả', matches: () => true },
  { name: 'Cảm xúc', matches: (index: number) => index < 20 },
  { name: 'Cử chỉ', matches: (index: number) => (index >= 20 && index < 30) || index >= 54 },
  { name: 'Biểu tượng', matches: (index: number) => index >= 30 && index < 54 },
] as const

export function EmojiPicker({ onPick, disabled }: { onPick: (emoji: string) => void; disabled?: boolean }) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState(0)
  const trigger = useRef<HTMLButtonElement>(null)
  const panel = useRef<HTMLElement>(null)
  const search = useRef<HTMLInputElement>(null)
  const keyboardOpen = useRef(false)
  const id = useId()
  const visible = open && !disabled
  const matches = emojis.filter(([symbol, name], index) => categories[category].matches(index)
    && searchable(symbol + ' ' + name).includes(searchable(query.trim())))

  useLayoutEffect(() => {
    const element = panel.current
    const button = trigger.current
    if (!visible || !element || !button) return
    const viewport = window.visualViewport
    const composer = button.closest('.composer')
    function place() {
      if (!element || !button) return
      const visual = window.visualViewport
      const left = (visual?.offsetLeft ?? 0) + 8
      const top = (visual?.offsetTop ?? 0) + 8
      const right = left + (visual?.width ?? document.documentElement.clientWidth) - 16
      const bottom = top + (visual?.height ?? document.documentElement.clientHeight) - 16
      const anchor = button.getBoundingClientRect()
      const form = composer?.getBoundingClientRect() ?? anchor
      const above = Math.max(0, form.top - 8 - top)
      const below = Math.max(0, bottom - form.bottom - 8)
      element.style.width = `${Math.min(328, Math.max(0, right - left))}px`
      element.style.maxHeight = `${Math.max(above, below)}px`
      const fitsAbove = above >= element.offsetHeight || above >= below
      element.style.maxHeight = `${fitsAbove ? above : below}px`
      element.style.left = `${Math.max(left, Math.min(anchor.right - element.offsetWidth, right - element.offsetWidth))}px`
      element.style.top = `${fitsAbove ? Math.max(top, form.top - 8 - element.offsetHeight) : form.bottom + 8}px`
    }
    place()
    const observer = new ResizeObserver(place)
    if (composer) observer.observe(composer)
    observer.observe(element)
    window.addEventListener('resize', place)
    window.addEventListener('scroll', place)
    viewport?.addEventListener('resize', place)
    viewport?.addEventListener('scroll', place)
    if (keyboardOpen.current || !matchMedia('(pointer: coarse)').matches) search.current?.focus({ preventScroll: true })
    return () => {
      observer.disconnect()
      window.removeEventListener('resize', place)
      window.removeEventListener('scroll', place)
      viewport?.removeEventListener('resize', place)
      viewport?.removeEventListener('scroll', place)
    }
  }, [visible])

  useEffect(() => {
    if (!visible) return
    function pointerDown(event: PointerEvent) {
      const target = event.target
      if (target instanceof Node && !trigger.current?.contains(target) && !panel.current?.contains(target)) setOpen(false)
    }
    function escape(event: KeyboardEvent) {
      if (event.key !== 'Escape' || event.isComposing) return
      event.preventDefault()
      event.stopPropagation()
      setOpen(false)
      trigger.current?.focus({ preventScroll: true })
    }
    document.addEventListener('pointerdown', pointerDown, true)
    document.addEventListener('keydown', escape, true)
    return () => {
      document.removeEventListener('pointerdown', pointerDown, true)
      document.removeEventListener('keydown', escape, true)
    }
  }, [visible])
  return <div className="emoji-picker">
    <button type="button" className="icon-button" aria-label="Chọn emoji" title="Chọn emoji"
      ref={trigger} disabled={disabled} aria-expanded={visible} aria-controls={visible ? id : undefined}
      onClick={event => { keyboardOpen.current = event.detail === 0; setOpen(!open); setQuery(''); setCategory(0) }}>
      <Smile size={19} aria-hidden="true" />
    </button>
    {visible && createPortal(<section ref={panel} id={id} className="emoji-picker-panel" aria-label="Bộ chọn emoji">
      <input ref={search} type="search" aria-label="Tìm emoji" placeholder="Tìm emoji…" value={query}
        onChange={event => setQuery(event.target.value)} onKeyDown={event => {
          if (event.key === 'Enter') event.preventDefault()
        }} />
      <div className="emoji-picker-categories" role="group" aria-label="Danh mục emoji">
        {categories.map(({ name }, index) => <button type="button" key={name}
          aria-pressed={index === category} onClick={() => setCategory(index)}>{name}</button>)}
      </div>
      <div className="emoji-picker-grid">
        {matches.map(([symbol, name]) => <button type="button" key={symbol} title={name} aria-label={name}
          onClick={() => onPick(symbol)}>{symbol}</button>)}
        {!matches.length && <p className="muted">Không tìm thấy emoji.</p>}
      </div>
    </section>, document.body)}
  </div>
}
