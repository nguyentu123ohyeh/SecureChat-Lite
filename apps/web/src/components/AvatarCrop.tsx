import { useEffect, useRef, useState } from 'react'

export function AvatarCrop({ file, onReady }: { file: File; onReady: (file?: File) => void }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const [bitmap, setBitmap] = useState<ImageBitmap>()
  const [view, setView] = useState({ zoom: 1, x: 50, y: 50 })
  const [error, setError] = useState(false)

  useEffect(() => {
    let active = true
    let image: ImageBitmap | undefined
    setBitmap(undefined)
    setError(false)
    setView({ zoom: 1, x: 50, y: 50 })
    createImageBitmap(file).then(value => {
      if (!active) { value.close(); return }
      if (value.width * value.height > 16_000_000) {
        value.close()
        setError(true)
        return
      }
      image = value
      setBitmap(value)
    }, () => { if (active) setError(true) })
    return () => { active = false; image?.close() }
  }, [file])

  useEffect(() => {
    const element = canvas.current
    const context = element?.getContext('2d')
    if (!element || !context || !bitmap) return
    let active = true
    const edge = Math.min(bitmap.width, bitmap.height) / view.zoom
    const x = (bitmap.width - edge) * view.x / 100
    const y = (bitmap.height - edge) * view.y / 100
    context.fillStyle = '#fff'
    context.fillRect(0, 0, element.width, element.height)
    context.drawImage(bitmap, x, y, edge, edge, 0, 0, element.width, element.height)
    element.toBlob(blob => {
      if (active && blob) onReady(new File([blob], 'avatar.jpg', { type: 'image/jpeg' }))
    }, 'image/jpeg', .88)
    return () => { active = false }
  }, [bitmap, view, onReady])

  if (error) return <p role="alert" className="form-error">Ảnh không hợp lệ hoặc vượt giới hạn 16 triệu pixel.</p>
  return <div className="avatar-crop">
    <canvas ref={canvas} width={384} height={384} aria-label="Xem trước ảnh đại diện đã cắt" />
    {bitmap && <>
      <label>Thu phóng <input type="range" min="1" max="3" step=".05" value={view.zoom}
        onChange={event => { onReady(undefined); setView({ ...view, zoom: Number(event.target.value) }) }} /></label>
      <label>Căn ngang <input type="range" min="0" max="100" value={view.x}
        onChange={event => { onReady(undefined); setView({ ...view, x: Number(event.target.value) }) }} /></label>
      <label>Căn dọc <input type="range" min="0" max="100" value={view.y}
        onChange={event => { onReady(undefined); setView({ ...view, y: Number(event.target.value) }) }} /></label>
    </>}
  </div>
}
