import { readFileSync } from 'node:fs'
import { performance } from 'node:perf_hooks'
import { chromium } from 'playwright-core'

const fixture = JSON.parse(readFileSync(0, 'utf8'))
const browser = await chromium.launch({ channel: fixture.browser, headless: true })
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
await page.addInitScript(() => {
  window.testReactCommits = 0
  window.__REACT_DEVTOOLS_GLOBAL_HOOK__ = {
    supportsFiber: true,
    inject: () => 1,
    onCommitFiberRoot: () => { window.testReactCommits++ },
    onCommitFiberUnmount: () => {},
  }
})
const client = await page.context().newCDPSession(page)
const samples = {
  directories: [], history: [], search: [], open_list: [], open_chat: [], renderer_cpu: [], layouts: [], react_commits: [],
  api_requests: [], realtime: [], menu: [], mention: [], scroll_frames: [], heap_bytes: [],
}
const count = 20
let requests = 0
let phase = 'login'
page.on('request', request => { if (new URL(request.url()).pathname.startsWith('/api/')) requests++ })

function summary(values) {
  const sorted = [...values].sort((a, b) => a - b)
  const percentile = p => Math.round(sorted[Math.ceil(p * sorted.length) - 1] * 100) / 100
  return { n: sorted.length, p50: percentile(0.5), p95: percentile(0.95) }
}

async function login(target, account) {
  await target.goto(fixture.url)
  await target.getByLabel('Tên đăng nhập').fill(account.username)
  await target.locator('#password').fill(account.password)
  await target.getByRole('button', { name: 'Đăng nhập', exact: true }).click()
  await target.getByRole('heading', { name: 'Hội thoại', exact: true }).waitFor()
}

const historyRegion = target => target.getByRole('region', { name: 'Dòng tin nhắn' })
const seedText = 'Day 17 synthetic history 1199'
const seedMessage = target => historyRegion(target).getByText(seedText, { exact: true })

try {
  await login(page, fixture.accounts[0])
  await page.getByRole('heading', { name: 'Hội thoại', exact: true }).waitFor()
  phase = 'CPU setup'
  await client.send('Performance.enable')
  async function renderer() {
    const { metrics } = await client.send('Performance.getMetrics')
    return Object.fromEntries(metrics.map(({ name, value }) => [name, value]))
  }
  for (let i = -3; i < count; i++) {
    phase = `open chat iteration ${i + 4}`
    const listStart = performance.now()
    await page.goto(fixture.url)
    const thread = page.getByRole('navigation', { name: 'Hội thoại' }).getByRole('button')
      .filter({ hasText: fixture.accounts[1].label }).first()
    await thread.waitFor()
    const listElapsed = performance.now() - listStart
    const requestStart = requests
    const initial = await renderer()
    const render = await thread.evaluate((button, text) => new Promise((resolve, reject) => {
      const start = performance.now()
      const commits = window.testReactCommits
      const watch = new MutationObserver(() => {
        const ready = [...document.querySelectorAll('.message-content > p')].some(node => node.textContent === text)
        if (!ready) return
        watch.disconnect()
        clearTimeout(deadline)
        requestAnimationFrame(() => resolve({ elapsed: performance.now() - start, commits: window.testReactCommits - commits }))
      })
      const deadline = setTimeout(() => {
        watch.disconnect()
        reject(new Error('Chat timeline did not render'))
      }, 8000)
      watch.observe(document.body, { childList: true, subtree: true, characterData: true })
      button.click()
    }), seedText)
    const rendered = await renderer()
    const requestCount = requests - requestStart
    phase = `API iteration ${i + 4}`
    const timings = await page.evaluate(async id => {
      const paths = {
        directories: '/api/conversations',
        history: `/api/conversations/${id}/messages?limit=40&include_events=true`,
        search: `/api/conversations/${id}/messages/search`,
      }
      const times = {}
      for (const [name, path] of Object.entries(paths)) {
        const start = performance.now()
        const response = await fetch(path, name === 'search' ? {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ query: '1199' }),
        } : undefined)
        if (!response.ok) throw new Error(`Benchmark route ${name} returned ${response.status}`)
        await response.json()
        times[name] = performance.now() - start
      }
      return times
    }, fixture.conversation)
    if (i < 0) continue
    for (const [name, value] of Object.entries(timings)) samples[name].push(value)
    samples.open_list.push(listElapsed)
    samples.open_chat.push(render.elapsed)
    samples.react_commits.push(render.commits)
    samples.renderer_cpu.push((rendered.TaskDuration - initial.TaskDuration) * 1000)
    samples.layouts.push(rendered.LayoutCount - initial.LayoutCount)
    samples.api_requests.push(requestCount)
  }
  phase = 'realtime and scrolling'
  const peer = await browser.newPage({ viewport: { width: 1280, height: 800 } })
  await login(peer, fixture.accounts[1])
  await peer.goto(new URL(`?chat=${fixture.conversation}`, fixture.url).href)
  await seedMessage(peer).waitFor()
  const button = (target, name) => target.getByRole('button', { name, exact: true })
  const editor = target => target.getByRole('textbox', { name: 'Tin nhắn', exact: true })
  const message = historyRegion(page).locator('.message-entry').filter({ hasText: seedText }).locator('.message')
  for (let i = 0; i < count; i++) {
    const list = historyRegion(page)
    const frame = await list.evaluate(async panel => {
      const original = panel.scrollTop
      const last = performance.now()
      const intervals = []
      let previous = last
      for (let step = 0; step < 12; step++) {
        await new Promise(resolve => requestAnimationFrame(resolve))
        panel.scrollTop = original - (step <= 6 ? step : 12 - step) * 20
        const current = performance.now()
        intervals.push(current - previous)
        previous = current
      }
      panel.scrollTop = original
      return Math.max(...intervals)
    })
    const menuStart = performance.now()
    await message.evaluate(element => element.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true })))
    const dialog = page.getByRole('dialog', { name: 'Thao tác tin nhắn' })
    await dialog.waitFor()
    const menuElapsed = performance.now() - menuStart
    await page.keyboard.press('Escape')
    await dialog.waitFor({ state: 'hidden' })
    const sample = `Day 17 realtime sample ${i + 1}`
    await editor(page).fill(sample)
    const sendStart = performance.now()
    await button(page, 'Gửi tin nhắn').evaluate(element => element.click())
    await historyRegion(peer).getByText(sample, { exact: true }).waitFor()
    samples.realtime.push(performance.now() - sendStart)
    samples.menu.push(menuElapsed)
    samples.scroll_frames.push(frame)
    samples.heap_bytes.push((await client.send('Runtime.getHeapUsage')).usedSize)
  }
  phase = 'mention'
  await page.getByRole('navigation', { name: 'Hội thoại' }).getByRole('button').filter({ hasText: fixture.group }).first().click()
  await page.getByRole('heading', { name: fixture.group, exact: true }).waitFor()
  for (let i = -3; i < count; i++) {
    const mention = performance.now()
    await editor(page).fill('@fixture-b')
    await page.getByRole('option', { name: /fixture-bob/ }).waitFor()
    if (i >= 0) samples.mention.push(performance.now() - mention)
    await editor(page).clear()
  }
  console.log(JSON.stringify(Object.fromEntries(Object.entries(samples).map(([name, values]) => [name, summary(values)]))))
} catch (error) {
  if (/^Benchmark route [a-z]+ returned [0-9]+$/.test(error.message)) console.error(error.message)
  else {
    const detail = fixture.accounts.reduce((value, account) => value.replaceAll(account.password, '[redacted]'), error.message)
    console.error(`Benchmark stopped at ${phase} (${error.name}): ${detail.slice(0, 400)}`)
  }
  process.exitCode = 1
} finally {
  await browser.close()
}
