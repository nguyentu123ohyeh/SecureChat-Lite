import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { chromium, webkit } from 'playwright-core'

const fixture = JSON.parse(readFileSync(0, 'utf8'))
const browser = fixture.browser === 'webkit'
  ? await webkit.launch({ headless: true })
  : await chromium.launch({ channel: fixture.browser, headless: true })

async function login(page, account) {
  await page.goto(fixture.url)
  await page.getByLabel('Tên đăng nhập').fill(account.username)
  await page.locator('#password').fill(account.password)
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click()
  await page.getByRole('heading', { name: 'Hội thoại', exact: true }).waitFor()
}

async function verifyTimelinePriority() {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })
  await login(page, fixture.accounts[0])
  const group = fixture.timelineGroupId
  const paths = [
    '/api/conversations/' + group + '/messages',
    '/api/groups/' + group,
    '/api/conversations/' + group + '/pins',
  ]
  const samples = []
  let historyFirst = 0
  for (let i = -3; i < 20; i++) {
    await page.goto(fixture.url)
    const row = page.getByRole('navigation').getByRole('button').filter({ hasText: fixture.group })
    const started = []
    const record = request => {
      const path = new URL(request.url()).pathname
      if (request.method() === 'GET' && paths.includes(path)) started.push(path)
    }
    page.on('request', record)
    try {
      const metadata = paths.slice(1).map(path => page.waitForResponse(response =>
        new URL(response.url()).pathname === path && response.ok()))
      const elapsed = await row.evaluate(button => new Promise((resolve, reject) => {
        const start = performance.now()
        const watch = new MutationObserver(() => {
          const shown = [...document.querySelectorAll('.message-content > p')]
            .some(node => node.textContent === 'Synthetic first timeline message')
          if (!shown) return
          watch.disconnect()
          clearTimeout(deadline)
          requestAnimationFrame(() => resolve(performance.now() - start))
        })
        const deadline = setTimeout(() => {
          watch.disconnect()
          reject(new Error('Timeline did not render'))
        }, 8000)
        watch.observe(document.body, { childList: true, subtree: true, characterData: true })
        button.click()
      }))
      await Promise.all(metadata)
      if (i >= 0) {
        samples.push(elapsed)
        if (started[0] === paths[0]) historyFirst++
      }
    } finally {
      page.off('request', record)
    }
  }
  samples.sort((a, b) => a - b)
  const at = fraction => Math.round(samples[Math.ceil(samples.length * fraction) - 1] * 100) / 100
  console.log(JSON.stringify({ samples: samples.length, historyFirst, p50: at(.5), p95: at(.95), p99: at(.99) }))
  assert.equal(historyFirst, samples.length, 'Timeline must start before group metadata and pins')
}
try {
  await verifyTimelinePriority()
  console.log('PASS history priority, visible timeline, group metadata and pins.')
} finally {
  await browser.close()
}
