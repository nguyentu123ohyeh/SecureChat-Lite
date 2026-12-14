import { useState } from 'react'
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
] as const

const searchable = (value: string) => value.toLocaleLowerCase('vi').normalize('NFD').replace(/\p{Diacritic}/gu, '').replace(/đ/g, 'd')

export function EmojiPicker({ onPick, disabled }: { onPick: (emoji: string) => void; disabled?: boolean }) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const matches = emojis.filter(([symbol, name]) => searchable(symbol + ' ' + name).includes(searchable(query.trim())))
  return <div className="emoji-picker" onKeyDown={event => {
    if (event.key === 'Escape' && open) { event.stopPropagation(); setOpen(false) }
  }}>
    <button type="button" className="icon-button" aria-label="Chọn emoji" title="Chọn emoji"
      disabled={disabled} aria-expanded={open} onClick={() => { setOpen(!open); setQuery('') }}>
      <Smile size={19} aria-hidden="true" />
    </button>
    {open && <section className="emoji-picker-panel" aria-label="Bộ chọn emoji">
      <input autoFocus type="search" aria-label="Tìm emoji" placeholder="Tìm emoji…" value={query}
        onChange={event => setQuery(event.target.value)} onKeyDown={event => {
          if (event.key === 'Enter') event.preventDefault()
        }} />
      <div className="emoji-picker-grid">
        {matches.map(([symbol, name]) => <button type="button" key={symbol} title={name} aria-label={name}
          onClick={() => { onPick(symbol); setOpen(false) }}>{symbol}</button>)}
      </div>
      {!matches.length && <p className="muted">Không tìm thấy emoji.</p>}
    </section>}
  </div>
}
