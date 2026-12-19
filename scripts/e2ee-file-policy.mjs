// Isolated E2EE file policy. Accepting a format here isn't an antivirus verdict.
export const maxProtectedFileBytes = 25 * 1024 * 1024

const unsafeSuffix = /\.(apk|app|bat|cmd|com|dll|exe|hta|jar|js|jse|lnk|msi|ps1|scr|sh|url|vbe|vbs|wsf)(\.|$)/i
const unsafeName = /[\\/:<>|"\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]|[. ]$/u
const reservedName = /^(aux|con|nul|prn|com[1-9]|lpt[1-9])(?:\.|$)/i

function marker(bytes, offset, value) {
  return [...value].every((letter, index) => bytes[offset + index] === letter.charCodeAt(0))
}

const formats = {
  png: ['image/png', bytes => bytes.length >= 24 && bytes[0] === 0x89 && marker(bytes, 1, 'PNG\r\n\x1a\n')
    && marker(bytes, 12, 'IHDR')],
  jpg: ['image/jpeg', bytes => bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff],
  webp: ['image/webp', bytes => marker(bytes, 0, 'RIFF') && marker(bytes, 8, 'WEBP')
    && ['VP8 ', 'VP8L', 'VP8X'].some(tag => marker(bytes, 12, tag))],
  mp4: ['video/mp4', bytes => bytes.length >= 16 && marker(bytes, 4, 'ftyp')],
  pdf: ['application/pdf', bytes => marker(bytes, 0, '%PDF-')],
  txt: ['text/plain', (bytes, hasMore) => {
    try {
      const content = new TextDecoder('utf-8', { fatal: true }).decode(bytes, { stream: hasMore })
      return !/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/u.test(content)
    } catch {
      return false
    }
  }],
}

export async function inspectProtectedFile(file) {
  const name = file.name.normalize('NFC')
  if (!name || name !== name.trim() || unsafeName.test(name) || reservedName.test(name) || unsafeSuffix.test(name)) {
    return { decision: 'block', reason: 'unsafe-name' }
  }
  if (!Number.isSafeInteger(file.size) || file.size < 1 || file.size > maxProtectedFileBytes) {
    return { decision: 'block', reason: 'invalid-size' }
  }
  const suffix = name.split('.').at(-1).toLowerCase()
  const format = name.includes('.') ? formats[suffix === 'jpeg' ? 'jpg' : suffix] : undefined
  if (!Array.isArray(format)) return { decision: 'block', reason: 'unsupported-format' }

  const [mime, matches] = format
  const claimed = file.type.split(';', 1)[0].toLowerCase().trim()
  if (claimed && claimed !== 'application/octet-stream' && claimed !== mime) {
    return { decision: 'block', reason: 'mime-mismatch' }
  }
  const prefix = new Uint8Array(await file.slice(0, 4096).arrayBuffer())
  if (!matches(prefix, file.size > prefix.length)) {
    return { decision: 'block', reason: 'invalid-signature' }
  }
  return { decision: 'format-accepted', mime, disposition: 'manual-download', malwareScan: 'required' }
}
