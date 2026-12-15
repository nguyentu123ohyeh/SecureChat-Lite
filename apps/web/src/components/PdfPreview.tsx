import { useEffect, useRef, useState } from 'react'
import { getDocument, GlobalWorkerOptions } from 'pdfjs-dist/legacy/build/pdf.mjs'
import type { PDFDocumentProxy, PDFDocumentLoadingTask, RenderTask } from 'pdfjs-dist'
import workerUrl from 'pdfjs-dist/legacy/build/pdf.worker.min.mjs?worker&url'
import { previewPdf } from '../services/attachments'
import type { Attachment } from '../types/chat'

GlobalWorkerOptions.workerSrc = workerUrl

export default function PdfPreview({ file }: { file: Attachment }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const [pdf, setPdf] = useState<PDFDocumentProxy>()
  const [page, setPage] = useState(1)
  const [error, setError] = useState(false)
  const [rendering, setRendering] = useState(true)

  useEffect(() => {
    const controller = new AbortController()
    let loader: PDFDocumentLoadingTask | undefined
    void previewPdf(file, controller.signal).then(async data => {
      if (controller.signal.aborted) return
      loader = getDocument({
        data, disableFontFace: true, useWasm: false, useWorkerFetch: false, enableXfa: false,
        stopAtErrors: true, maxImageSize: 16_000_000,
      })
      const document = await loader.promise
      if (!controller.signal.aborted) setPdf(document)
    }).catch(() => { if (!controller.signal.aborted) setError(true) })
    return () => { controller.abort(); void loader?.destroy().catch(() => {}) }
  }, [file])

  useEffect(() => {
    const target = canvas.current
    if (!pdf || !target) return
    let canceled = false
    let job: RenderTask | undefined
    setRendering(true)
    void pdf.getPage(page).then(async source => {
      if (canceled) return
      const original = source.getViewport({ scale: 1 })
      const width = Math.min(1100, Math.max(260, (target.parentElement?.clientWidth ?? 450) - 12) * devicePixelRatio)
      const size = source.getViewport({ scale: width / Math.max(original.width, original.height / 1.5) })
      target.width = Math.ceil(size.width)
      target.height = Math.ceil(size.height)
      job = source.render({ canvas: target, viewport: size })
      await job.promise
      if (!canceled) setRendering(false)
    }).catch(() => { if (!canceled) setError(true) })
    return () => { canceled = true; job?.cancel() }
  }, [pdf, page])

  return <div className="pdf-preview">
    {error ? <p role="alert">Không thể xem trước PDF. Bạn có thể tải tệp gốc.</p> :
      <><canvas ref={canvas} aria-label={`Trang PDF ${page}`} hidden={rendering} />
        {rendering && <p role="status">Đang dựng trang PDF…</p>}
        {pdf && <div className="search-navigation">
          <button className="secondary-button" disabled={rendering || page === 1} onClick={() => setPage(page - 1)}>Trang trước</button>
          <span>{page} / {pdf.numPages}</span>
          <button className="secondary-button" disabled={rendering || page === pdf.numPages} onClick={() => setPage(page + 1)}>Trang sau</button>
        </div>}
      </>}
  </div>
}
