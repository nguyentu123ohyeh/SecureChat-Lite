import assert from 'node:assert/strict'
import { chromium, webkit } from 'playwright-core'
import { readFixture } from './fixture-input.mjs'

const fixture = readFixture()
const browser = fixture.browser === 'webkit'
  ? await webkit.launch({ headless: true })
  : await chromium.launch({ channel: fixture.browser, headless: true })
const route = '/api/auth/encryption-devices'
const mobile = { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }
const newPage = () => browser.newPage(fixture.browser === 'webkit' ? mobile : undefined)
let phase = 'login'
function checkpoint(value) {
  phase = value
  if (fixture.browser === 'webkit') console.log(`WebKit MLS fixture: ${phase}`)
}

async function activate(locator) {
  await locator.click({ timeout: 12000 })
}

async function login(page, account) {
  page.on('pageerror', error => {
    if (fixture.browser === 'webkit') console.error(`WebKit runtime error (${error.name}).`)
  })
  await page.goto(fixture.url)
  await page.getByLabel('Tên đăng nhập').fill(account.username)
  await page.locator('#password').fill(account.password)
  await activate(page.getByRole('button', { name: 'Đăng nhập', exact: true }))
  await page.getByRole('heading', { name: 'Hội thoại', exact: true }).waitFor({ timeout: 12000 })
}

async function options(page) {
  // After reload the app renders its controls only after the session has been restored.
  const opener = page.locator('button[aria-label="Ứng dụng và thông báo"]:visible')
  await opener.waitFor({ timeout: 12000 })
  if (fixture.browser === 'webkit') {
    // Windows headless WebKit can stall native clicks in the settings control.
    await opener.evaluate(button => button.click())
  } else {
    await page.bringToFront()
    await activate(opener)
  }
  const dialog = page.locator('dialog[open]:has(.app-options)')
  await dialog.waitFor({ timeout: 12000 })
  await activate(dialog.locator('summary').filter({ hasText: 'Thiết bị mã hóa' }))
  return dialog
}

async function enroll(page, dialog) {
  if (fixture.browser === 'webkit') console.log('WebKit MLS fixture: submitting enrollment')
  await activate(dialog.getByRole('button', { name: 'Đăng ký thiết bị này' }))
  if (fixture.browser === 'webkit') console.log('WebKit MLS fixture: enrollment button activated')
  await dialog.getByText('Đã đăng ký khóa công khai của thiết bị.', { exact: true }).waitFor({ timeout: 12000 })
}

const list = page => page.evaluate(async route => {
  const response = await fetch(route, { cache: 'no-store' })
  if (!response.ok) throw new Error('Device list unavailable')
  return response.json()
}, route)

async function openMls(page, name) {
  return page.evaluate(async name => {
    window.fixtureMlsWorker?.terminate()
    const worker = new Worker('/securechat-test-mls/openMlsWorker.mjs', { type: 'module' })
    window.fixtureMlsWorker = worker
    let sequence = 0
    window.mlsCall = (operation, payload) => new Promise((resolve, reject) => {
      const call = ++sequence
      const fail = error => {
        worker.removeEventListener('error', onError)
        worker.removeEventListener('message', onMessage)
        clearTimeout(deadline)
        reject(error)
      }
      const onError = () => fail(new Error('OpenMLS worker could not start'))
      const onMessage = ({ data }) => {
        if (data.id !== call) return
        if (data.error) { fail(new Error(data.error)); return }
        worker.removeEventListener('error', onError)
        worker.removeEventListener('message', onMessage)
        clearTimeout(deadline)
        resolve(data.result)
      }
      const deadline = setTimeout(() => fail(new Error('OpenMLS worker timed out')), 10000)
      worker.addEventListener('error', onError)
      worker.addEventListener('message', onMessage)
      worker.postMessage({ id: call, operation, payload })
    })
    const result = await window.mlsCall('open', name)
    return { name, signingKey: Array.from(result.signingKey), keyPackage: Array.from(result.keyPackage) }
  }, name)
}

async function makeInvite(page, operation, member, conversationId) {
  return page.evaluate(async ({ operation, member, conversationId }) => {
    const verified = { name: member.name, keyPackage: Uint8Array.from(member.keyPackage),
      signingKey: Uint8Array.from(member.signingKey) }
    const invite = await window.mlsCall(operation, conversationId ? { conversationId, member: verified } : verified)
    return Object.fromEntries(Object.entries(invite).map(([key, bytes]) => [key, Array.from(bytes)]))
  }, { operation, member, conversationId })
}

function join(page, invite) {
  return page.evaluate(({ welcome, tree }) => window.mlsCall('join', {
    welcome: Uint8Array.from(welcome), tree: Uint8Array.from(tree),
  }), invite)
}

function control(page, packet) {
  return page.evaluate(packet => window.mlsCall('control', Uint8Array.from(packet)), packet)
}

function decrypt(page, feed) {
  return page.evaluate(events => Promise.all(events.map(event => window.mlsCall('decrypt',
    Uint8Array.from(event.ciphertext.match(/../g), byte => parseInt(byte, 16))))), feed)
}

async function relayRequest(page, accountId, conversationId, action, body) {
  return page.evaluate(async ({ accountId, conversationId, action, body }) => {
    const device = await new Promise((resolve, reject) => {
      const query = indexedDB.open('securechat-encryption-devices', 1)
      query.onerror = () => reject(query.error)
      query.onsuccess = () => {
        const database = query.result
        const get = database.transaction('identities').objectStore('identities').get(accountId)
        get.onsuccess = () => { database.close(); resolve(get.result) }
        get.onerror = () => { database.close(); reject(get.error) }
      }
    })
    const scopeResponse = await fetch('/api/auth/encryption-devices/scope', { cache: 'no-store' })
    const { scope } = await scopeResponse.json()
    const hex = bytes => Array.from(new Uint8Array(bytes), value => value.toString(16).padStart(2, '0')).join('')
    const data = action === 'write'
      ? body.client_id + '\n' + hex(await crypto.subtle.digest('SHA-256', Uint8Array.from(body.ciphertext)))
      : String(body.after)
    const canonical = `securechat:relay-${action}:v1\n${accountId}\n${conversationId}\n${device.id}\n${data}\n${scope}`
    const proof = hex(await crypto.subtle.sign('Ed25519', device.signingKey.privateKey, new TextEncoder().encode(canonical)))
    const parameters = action === 'write' ? { ...body, ciphertext: hex(body.ciphertext) } : body
    const url = '/api/conversations/' + conversationId + '/encrypted-events' + (action === 'read' ? '/read' : '')
    const response = await fetch(url, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...parameters, device_id: device.id, proof }),
    })
    return { status: response.status, data: await response.json() }
  }, { accountId, conversationId, action, body })
}

async function verifyRelay(alice, bob) {
  const { conversationId, accountIds } = fixture.relay
  await enroll(bob, await options(bob))
  const [alicePublic, bobPublic] = await Promise.all([openMls(alice, 'synthetic-alice'), openMls(bob, 'synthetic-bob')])
  await assert.rejects(makeInvite(alice, 'create', { ...bobPublic, signingKey: alicePublic.signingKey }, conversationId),
    /OpenMLS operation failed/)
  await join(bob, await makeInvite(alice, 'create', bobPublic, conversationId))
  const items = await alice.evaluate(() => Promise.all([1, 2].map(async index => ({
      client_id: crypto.randomUUID(),
      ciphertext: Array.from(await window.mlsCall('encrypt', 'Day22 synthetic ciphertext only ' + index)),
    }))))
  const write = payload => relayRequest(alice, accountIds[0], conversationId, 'write', payload)
  const read = after => relayRequest(bob, accountIds[1], conversationId, 'read', { after })
  const first = await write(items[0])
  assert.equal(first.status, 201)
  assert.deepEqual(await write(items[0]), first)
  assert.equal((await write({ ...items[0], client_id: items[1].client_id })).status, 409)
  assert.equal((await write({ ...items[0], ciphertext: Array.from(Buffer.from('Synthetic cleartext attempt')) })).status, 422)
  assert.equal((await write(items[1])).status, 201)
  const feed = await read(0)
  assert.equal(feed.status, 200)
  assert.equal(feed.data.length, 2)
  assert.equal((await read(feed.data[0].sequence)).data.length, 1)
  const damaged = { ...feed.data[0] }
  const tagByte = parseInt(damaged.ciphertext.slice(-2), 16)
  damaged.ciphertext = damaged.ciphertext.slice(0, -2) + (tagByte ^ 1).toString(16).padStart(2, '0')
  await assert.rejects(decrypt(bob, [damaged]), /OpenMLS operation failed/)
  const contents = await decrypt(bob, feed.data)
  assert.deepEqual(contents, ['Day22 synthetic ciphertext only 1', 'Day22 synthetic ciphertext only 2'])
  const file = await alice.evaluate(async () => {
    const bytes = new TextEncoder().encode('Phase52 synthetic sealed file')
    const packets = []
    for (let index = 0; index < 3; index++) {
      const packet = await window.mlsCall('sealFile', bytes)
      packets.push({ envelope: Array.from(packet.envelope), ciphertext: Array.from(packet.ciphertext) })
    }
    return packets
  })
  assert.notDeepEqual(file[0].ciphertext, file[1].ciphertext)
  assert.equal(Buffer.from(file[0].ciphertext).includes('Phase52 synthetic sealed file'), false)
  const receiveFile = packet => bob.evaluate(({ envelope, ciphertext }) => window.mlsCall('openFile', {
    envelope: Uint8Array.from(envelope), ciphertext: Uint8Array.from(ciphertext),
  }).then(bytes => new TextDecoder().decode(bytes)), packet)
  assert.equal(await receiveFile(file[0]), 'Phase52 synthetic sealed file')
  file[1].ciphertext[file[1].ciphertext.length - 1] ^= 1
  await assert.rejects(receiveFile(file[1]), /OpenMLS operation failed/)
  await assert.rejects(bob.evaluate(envelope => window.mlsCall('decrypt', Uint8Array.from(envelope)), file[2].envelope),
    /OpenMLS operation failed/)
  console.log('PASS device-side file encryption, MLS envelope and rejection of corrupted synthetic file.')
  const [bobDevice] = await list(bob)
  assert.equal(await bob.evaluate(async url => (await fetch(url, { method: 'POST' })).status,
    route + '/' + bobDevice.id + '/revoke'), 204)
  assert.equal((await read(0)).status, 404)
  console.log(`PASS authenticated MLS ciphertext relay, ordered cursor, retry and revoked device denial · ${fixture.browser}`)
}

async function verifyGroup(alice, bob) {
  const { groupId, accountIds } = fixture.relay
  await bob.reload()
  await enroll(bob, await options(bob))
  const charlie = await newPage()
  await login(charlie, fixture.accounts[2])
  await enroll(charlie, await options(charlie))
  const [, bobPublic, charliePublic] = await Promise.all([
    openMls(alice, 'synthetic-alice-group'), openMls(bob, 'synthetic-bob-group'), openMls(charlie, 'synthetic-charlie-group'),
  ])
  await join(bob, await makeInvite(alice, 'create', bobPublic, groupId))
  const third = await makeInvite(alice, 'invite', charliePublic)
  assert.equal(await control(bob, third.proposal), true)
  assert.equal(await control(bob, third.commit), true)
  await join(charlie, third)

  const sendGroup = async index => {
    const event = await alice.evaluate(async index => ({
      client_id: crypto.randomUUID(),
      ciphertext: Array.from(await window.mlsCall('encrypt', 'Day22 synthetic ciphertext only group ' + index)),
    }), index)
    const result = await relayRequest(alice, accountIds[0], groupId, 'write', event)
    assert.equal(result.status, 201)
    return result.data
  }
  const first = await sendGroup(1)
  const delivered = await relayRequest(charlie, accountIds[2], groupId, 'read', { after: 0 })
  assert.equal(delivered.status, 200)
  assert.deepEqual(await decrypt(charlie, delivered.data), ['Day22 synthetic ciphertext only group 1'])
  assert.equal(await alice.evaluate(async url => (await fetch(url, { method: 'DELETE' })).status,
    '/api/groups/' + groupId + '/members/' + accountIds[2]), 204)
  const commit = await alice.evaluate(async member => Array.from(await window.mlsCall('remove', {
    name: member.name, signingKey: Uint8Array.from(member.signingKey),
  })), charliePublic)
  assert.equal(await control(bob, commit), true)
  assert.equal(await control(charlie, commit), false)
  const second = await sendGroup(2)
  const retained = await relayRequest(bob, accountIds[1], groupId, 'read', { after: first.sequence })
  assert.equal(retained.status, 200)
  assert.deepEqual(await decrypt(bob, retained.data), ['Day22 synthetic ciphertext only group 2'])
  assert.equal((await relayRequest(charlie, accountIds[2], groupId, 'read', { after: first.sequence })).status, 404)
  await assert.rejects(decrypt(charlie, [second]), /OpenMLS operation failed/)
  console.log(`PASS three-device MLS group and removal from both relay ACL and next epoch · ${fixture.browser}`)
}

try {
  const alice = await newPage()
  await login(alice, fixture.accounts[0])
  checkpoint('first device registration')
  await enroll(alice, await options(alice))
  const [first] = await list(alice)
  await alice.reload()
  checkpoint('reload device registration')
  const aliceDialog = await options(alice)
  await aliceDialog.getByText('Thiết bị này', { exact: true }).waitFor()
  assert.deepEqual(await list(alice), [first])
  const bob = await newPage()
  await login(bob, fixture.accounts[1])
  checkpoint('direct ciphertext relay')
  if (fixture.relay) await verifyRelay(alice, bob)
  checkpoint('second device registration')
  const second = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })
  await login(second, fixture.accounts[0])
  await enroll(second, await options(second))
  const both = await list(second)
  assert.equal(both.length, 2)
  assert.equal(new Set(both.map(device => device.signing_key)).size, 2)
  assert.ok((await list(bob)).every(device => device.revoked_at !== null))
  assert.equal(await bob.evaluate(async url => (await fetch(url, { method: 'POST' })).status,
    route + '/' + first.id + '/revoke'), 404)
  checkpoint('group ciphertext relay')
  if (fixture.relay) await verifyGroup(alice, bob)
  checkpoint('device revocation')
  await second.reload()
  const secondDialog = await options(second)
  const firstRow = secondDialog.getByRole('listitem').filter({ hasText: first.signing_key.match(/.{1,8}/g).join(' ') })
  second.once('dialog', dialog => dialog.accept())
  await activate(firstRow.getByRole('button', { name: 'Thu hồi thiết bị' }))
  await secondDialog.getByText('Đã thu hồi đăng ký thiết bị.', { exact: true }).waitFor()
  assert.ok((await list(second)).find(device => device.id === first.id).revoked_at)
  await alice.reload()
  await (await options(alice)).getByRole('button', { name: 'Đăng ký thiết bị này' }).waitFor()
  console.log(`PASS authenticated device enrollment, persistence, account isolation and revocation · ${fixture.browser}`)
} catch (error) {
  console.error(`FAIL ${phase} · ${fixture.browser} (${error.name})`)
  process.exitCode = 1
} finally {
  await browser.close()
}
