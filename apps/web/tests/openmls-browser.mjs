import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import { join, resolve } from 'node:path'
import { chromium, webkit } from 'playwright-core'

const [artifactPath, mode] = process.argv.slice(2)
if (!artifactPath) throw new Error('Pass the directory emitted by wasm-bindgen --target web.')
const verifyDevices = mode === '--verified-devices'
const artifact = resolve(artifactPath)
const javascript = await readFile(join(artifact, 'openmls_wasm.js'))
const wasm = await readFile(join(artifact, 'openmls_wasm_bg.wasm'))
const assets = new Map([
  ['/', ['text/html', '<!doctype html><meta charset="utf-8"><title>OpenMLS browser qualification</title>']],
  ['/openmls_wasm.js', ['text/javascript', javascript]],
  ['/openmls_wasm_bg.wasm', ['application/wasm', wasm]],
])
const server = createServer((request, response) => {
  const asset = assets.get(request.url)
  if (!asset) { response.writeHead(404).end(); return }
  response.writeHead(200, { 'Content-Type': asset[0] }).end(asset[1])
})
await new Promise((ready, fail) => server.once('error', fail).listen(0, '127.0.0.1', ready))
try {
  for (const channel of ['chrome', 'msedge', 'webkit']) {
    const browser = channel === 'webkit' ? await webkit.launch() : await chromium.launch({ channel })
    try {
      const page = await browser.newPage()
      await page.goto('http://127.0.0.1:' + server.address().port)
      const result = await page.evaluate(async verify => {
        const { default: init, Group, Identity, KeyPackage, Provider, RatchetTree } = await import('/openmls_wasm.js')
        await init()
        const alice = new Provider()
        const bob = new Provider()
        const aliceId = new Identity(alice, 'synthetic-device-alice')
        const bobId = new Identity(bob, 'synthetic-device-bob')
        const packageBytes = bobId.key_package(bob).to_bytes()
        const bobPackage = verify
          ? KeyPackage.from_verified_device(packageBytes, 'synthetic-device-bob', bobId.signature_public_key())
          : KeyPackage.from_bytes(packageBytes)
        const origin = Group.create_new(alice, aliceId, 'securechat-synthetic-conversation')
        const addition = origin.propose_and_commit_add(alice, aliceId, bobPackage)
        origin.merge_pending_commit(alice)
        const tree = origin.export_ratchet_tree().to_bytes()
        const peer = Group.join(bob, addition.welcome, RatchetTree.from_bytes(tree))
        const encoder = new TextEncoder()
        const decoder = new TextDecoder()
        const first = 'Synthetic application message from Alice'
        const second = 'Synthetic application response from Bob'
        const ciphertext = origin.create_message(alice, aliceId, encoder.encode(first))
        const received = decoder.decode(peer.process_message(bob, ciphertext))
        const response = peer.create_message(bob, bobId, encoder.encode(second))
        const result = {
          received: received === first,
          replied: decoder.decode(origin.process_message(alice, response)) === second,
          hasPlaintext: decoder.decode(ciphertext).includes(first),
        }
        if (!verify) return result
        const charlie = new Provider()
        const charlieId = new Identity(charlie, 'synthetic-device-charlie')
        const charliePublicKey = charlieId.signature_public_key()
        try {
          KeyPackage.from_verified_device(packageBytes, 'synthetic-device-bob', charliePublicKey)
          throw new Error('Unexpected acceptance of an unverified device key')
        } catch (error) {
          if (!error.message.includes('does not match the verified device')) throw error
        }
        const charliePackage = KeyPackage.from_verified_device(charlieId.key_package(charlie).to_bytes(),
          'synthetic-device-charlie', charliePublicKey)
        const invite = origin.propose_and_commit_add(alice, aliceId, charliePackage)
        peer.process_message(bob, invite.proposal)
        peer.process_message(bob, invite.commit)
        origin.merge_pending_commit(alice)
        const third = Group.join(charlie, invite.welcome, origin.export_ratchet_tree())
        const removal = origin.begin_remove_device(alice, aliceId, 'synthetic-device-bob', bobId.signature_public_key())
        origin.merge_pending_commit(alice)
        peer.process_message(bob, removal)
        third.process_message(charlie, removal)
        const next = 'Synthetic application message after device removal'
        const nextCiphertext = origin.create_message(alice, aliceId, encoder.encode(next))
        if (peer.is_active() || decoder.decode(third.process_message(charlie, nextCiphertext)) !== next) {
          throw new Error('Group membership did not update after removal')
        }
        try {
          peer.process_message(bob, nextCiphertext)
        } catch {
          return result
        }
        throw new Error('Removed device unexpectedly opened a subsequent message')
      }, verifyDevices)
      assert.deepEqual(result, { received: true, replied: true, hasPlaintext: false })
      console.log(`PASS OpenMLS browser application messages${verifyDevices ? ', identity binding and device removal' : ''} · ${channel}`)
    } finally {
      await browser.close()
    }
  }
} finally {
  await new Promise(ready => server.close(ready))
}
