const time = new Intl.DateTimeFormat('vi-VN', { hour: '2-digit', minute: '2-digit' })
const day = new Intl.DateTimeFormat('vi-VN', { day: '2-digit', month: '2-digit' })
const full = new Intl.DateTimeFormat('vi-VN', { dateStyle: 'medium', timeStyle: 'short' })

export function MessageTime({ sentAt, compact = false }: { sentAt: string; compact?: boolean }) {
  const date = new Date(sentAt)
  if (Number.isNaN(date.getTime())) return null
  const today = date.toDateString() === new Date().toDateString()

  return (
    <time dateTime={sentAt} title={full.format(date)}>
      {(compact && !today ? day : time).format(date)}
    </time>
  )
}
