import { isMuted } from '../services/chat'
import type { ConversationPreference, PreferenceChange } from '../services/chat'

export function ConversationNotifications({ preference, onChange, direct }: {
  preference?: ConversationPreference
  onChange: (value: PreferenceChange) => void
  direct?: boolean
}) {
  const muted = isMuted(preference)
  return <div className="message-actions">
    <label>Thông báo hội thoại
      <select value={muted ? (preference?.muted_until ? 'timed' : 'off') : 'on'}
        onChange={event => {
          const value = event.currentTarget.value
          if (value === 'on' || value === 'off') onChange({ muted: value === 'off' })
          else onChange({ mute_hours: Number(value) as 1 | 8 | 24 })
        }}>
        <option value="on">Bật thông báo</option>
        {muted && preference?.muted_until && <option value="timed" disabled>
          Tắt đến {new Date(preference.muted_until).toLocaleString('vi-VN')}
        </option>}
        <option value="1">Tắt 1 giờ</option>
        <option value="8">Tắt 8 giờ</option>
        <option value="24">Tắt 24 giờ</option>
        <option value="off">Tắt đến khi bật lại</option>
      </select>
    </label>
    {direct && <label><input type="checkbox" checked={Boolean(preference?.share_presence)}
      onChange={event => onChange({ share_presence: event.currentTarget.checked })} />
      {' '}Chia sẻ trạng thái Online với người này</label>}
  </div>
}
