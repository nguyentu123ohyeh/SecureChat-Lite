import { readFileSync } from 'node:fs'
import { performance } from 'node:perf_hooks'
import { chromium } from 'playwright-core'

const fixture = JSON.parse(readFileSync(0, 'utf8'))
const browser = await chromium.launch({ channel: fixture.browser, headless: true })
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
const client = await page.context().newCDPSession(page)
const samples = { directories: [], history: [], search: [], open_chat: [], renderer_cpu: [], layouts: [], api_requests: [] }
const count = 20
let requests = 0
let phase = 'login'
page.on('request', request => { if (new URL(request.url()).pathname.startsWith('/api/')) requests++ })

function summary(values) {
  const sorted = [...values].sort((a, b) => a - b)
  const percentile = p => Math.round(sorted[Math.ceil(p * sorted.length) - 1] * 100) / 100
  return { n: sorted.length, p50: percentile(0.5), p95: percentile(0.95) }
}

try {
  await page.goto(fixture.url)
  await page.getByLabel('Tên đăng nhập').fill(fixture.accounts[0].username)
  await page.locator('#password').fill(fixture.accounts[0].password)
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click()
  await page.getByRole('heading', { name: 'Hội thoại', exact: true }).waitFor()
  phase = 'CPU setup'
  await client.send('Performance.enable')
  async function renderer() {
    const { metrics } = await client.send('Performance.getMetrics')
    return Object.fromEntries(metrics.map(({ name, value }) => [name, value]))
  }
  for (let i = -3; i < count; i++) {
    phase = `open chat iteration ${i + 4}`
    await page.goto(fixture.url)
    const thread = page.getByRole('navigation', { name: 'Hội thoại' }).getByRole('button')
      .filter({ hasText: fixture.accounts[1].label }).first()
    await thread.waitFor()
    const requestStart = requests
    const initial = await renderer()
    const started = performance.now()
    await thread.evaluate(button => button.click())
    await page.getByRole('region', { name: 'Dòng tin nhắn' }).getByText('Day 17 synthetic history 1199', { exact: true }).waitFor()
    const elapsed = performance.now() - started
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
    samples.open_chat.push(elapsed)
    samples.renderer_cpu.push((rendered.TaskDuration - initial.TaskDuration) * 1000)
    samples.layouts.push(rendered.LayoutCount - initial.LayoutCount)
    samples.api_requests.push(requestCount)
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
