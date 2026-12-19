import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'
import { inspectProtectedFile, maxProtectedFileBytes } from '../e2ee-file-policy.mjs'

test('the same bytes can be checked before encryption and after decryption without opening them', async () => {
  const png = await readFile(new URL('../../apps/web/public/icons/icon-192.png', import.meta.url))
  const source = new File([png], 'Ảnh.kiểm thử.png', { type: 'image/png' })
  const restored = new File([await source.arrayBuffer()], source.name, { type: source.type })
  const result = { decision: 'format-accepted', mime: 'image/png', disposition: 'manual-download', malwareScan: 'required' }
  assert.deepEqual(await inspectProtectedFile(source), result)
  assert.deepEqual(await inspectProtectedFile(restored), result)
  assert.deepEqual(await inspectProtectedFile(new File(['%PDF-1.7\n'], 'fixture.pdf', { type: 'application/pdf' })),
    { ...result, mime: 'application/pdf' })
})

test('invalid, oversized, ambiguous and executable-looking files are blocked', async () => {
  const cases = [
    [new File(['plain text'], 'sample.exe.txt'), 'unsafe-name'],
    [new File(['plain text'], 'sample\u202etxt.png'), 'unsafe-name'],
    [new File(['plain text'], 'NUL.txt'), 'unsafe-name'],
    [new File(['plain text'], 'sample.docx'), 'unsupported-format'],
    [new File(['plain text'], 'sample.png', { type: 'text/plain' }), 'mime-mismatch'],
    [new File(['MZ'], 'sample.png', { type: 'image/png' }), 'invalid-signature'],
    [new File([new Uint8Array([0xff, 0xfe])], 'sample.txt'), 'invalid-signature'],
    [new File([], 'sample.txt'), 'invalid-size'],
    [new File([new Blob([new Uint8Array(maxProtectedFileBytes + 1)])], 'sample.txt'), 'invalid-size'],
  ]
  for (const [file, reason] of cases) {
    assert.deepEqual(await inspectProtectedFile(file), { decision: 'block', reason })
  }
})
