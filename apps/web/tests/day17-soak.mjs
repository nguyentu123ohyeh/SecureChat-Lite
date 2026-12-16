import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { chromium } from 'playwright-core'

const fixture = JSON.parse(readFileSync(0, 'utf8'))
const browser = await chromium.launch({ channel: fixture.browser, headless: true })
const cycles = 30
const duration = 60 * 60 * 1000

async function login(page, account) {
  await page.goto(fixture.url)
  await page.getByLabel('Tên đăng nhập').fill(account.username)
  await page.locator('#password').fill(account.password)
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click()
  await page.getByRole('heading', { name: 'Hội thoại', exact: true }).waitFor()
  await page.goto(new URL(`?chat=${fixture.conversation}`, fixture.url).href)
  await page.getByRole('region', { name: 'Dòng tin nhắn' }).waitFor()
}

try {
  const sender = await browser.newPage()
  const receiving = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })
  await receiving.addInitScript(() => {
    const sockets = new Set()
    window.testActiveSocketCount = () => {
      for (const socket of sockets) {
        if (socket.readyState >= WebSocket.CLOSING) sockets.delete(socket)
      }
      return sockets.size
    }
    window.WebSocket = class extends WebSocket {
      constructor(...args) {
        super(...args)
        sockets.add(this)
        this.addEventListener('close', () => sockets.delete(this), { once: true })
      }
    }
  })
  const receiver = await receiving.newPage()
  const nextSocketCount = size => receiver.waitForFunction(
    expected => window.testActiveSocketCount() === expected, size, { timeout: 12000 },
  )
  await Promise.all([login(sender, fixture.accounts[0]), login(receiver, fixture.accounts[1])])
  const editor = receiver.getByRole('textbox', { name: 'Tin nhắn', exact: true })
  await editor.fill('Bản nháp thử nghiệm 60 phút')
  const devtools = await receiving.newCDPSession(receiver)
  async function heap() {
    await devtools.send('HeapProfiler.collectGarbage')
    return (await devtools.send('Runtime.getHeapUsage')).usedSize
  }
  const samples = [await heap()]
  const started = Date.now()
  console.log('Day 17 soak started, 1200 synthetic messages')
  for (let cycle = 1; cycle <= cycles; cycle++) {
    const timing = started + (cycle - 1) * duration / cycles
    if (timing > Date.now()) await new Promise(resolve => setTimeout(resolve, timing - Date.now()))
    await receiving.setOffline(true)
    await receiver.evaluate(() => window.dispatchEvent(new Event('offline')))
    await nextSocketCount(0)
    const text = `Day 17 kiểm thử chu kỳ ${cycle}`
    const pair = await sender.evaluate(async input => {
      const body = JSON.stringify({ content: input.text, client_id: crypto.randomUUID() })
      const path = `/api/conversations/${input.id}/messages`
      const headers = { 'Content-Type': 'application/json' }
      const first = await fetch(path, { method: 'POST', headers, body })
      const second = await fetch(path, { method: 'POST', headers, body })
      return [first.status, second.status, (await first.json()).id, (await second.json()).id]
    }, { id: fixture.conversation, text })
    assert.equal(pair[0], 201)
    assert.equal(pair[1], 201)
    assert.equal(pair[2], pair[3])
    await receiving.setOffline(false)
    await receiver.evaluate(() => window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })))
    await nextSocketCount(1)
    const delivered = receiver.getByRole('region', { name: 'Dòng tin nhắn' }).getByText(text, { exact: true })
    await delivered.waitFor({ timeout: 15000 })
    assert.equal(await delivered.count(), 1)
    assert.equal(await editor.inputValue(), 'Bản nháp thử nghiệm 60 phút')
    if (cycle % 5 === 0) {
      samples.push(await heap())
      console.log(`PASS ${cycle}/${cycles} reconnect cycles, JS heap ${samples.at(-1)} bytes`)
    }
  }
  const remaining = duration - (Date.now() - started)
  if (remaining > 0) await new Promise(resolve => setTimeout(resolve, remaining))
  console.log(JSON.stringify({ elapsed_ms: Date.now() - started, cycles, heap_bytes: samples, result: 'PASS' }))
} catch (error) {
  const detail = fixture.accounts.reduce((value, account) => value.replaceAll(account.password, '[redacted]'), error.message)
  console.error(`FAIL Day 17 soak: ${error.name}: ${detail.slice(0, 300)}`)
  process.exitCode = 1
} finally {
  await browser.close()
}
