import assert from 'node:assert/strict'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { chromium, webkit } from 'playwright-core'
import { readFixture } from './fixture-input.mjs'

// The runner sends synthetic credentials through stdin. Keep them out of browser traces and logs.
const fixture = readFixture()
const isWebKit = fixture.browser === 'webkit'
const launch = isWebKit ? { headless: true } : { channel: fixture.browser ?? 'chrome', headless: true }
const browser = await (isWebKit ? webkit : chromium).launch(launch)
let stage = 'startup'
const timeout = 16000
const timeline = page => page.getByRole('region', { name: 'Dòng tin nhắn' })
const editor = page => page.getByRole('textbox', { name: 'Tin nhắn', exact: true })
const button = (page, name) => page.getByRole('button', { name, exact: true })

async function login(page, account) {
  await page.goto(fixture.url)
  await page.getByLabel('Tên đăng nhập').fill(account.username)
  await page.locator('#password').fill(account.password)
  await button(page, 'Đăng nhập').click()
  await page.getByRole('heading', { name: 'Hội thoại', exact: true }).waitFor({ timeout })
}

async function openConversation(page, label) {
  await page.getByRole('navigation', { name: 'Hội thoại' }).getByRole('button')
    .filter({ hasText: label }).first().click({ timeout })
  await page.getByRole('heading', { name: label, exact: true }).waitFor({ timeout })
  await editor(page).waitFor({ timeout })
}

async function see(page, text) {
  await timeline(page).locator('.message-content > p').filter({ hasText: text }).waitFor({ timeout })
}

async function menu(page, text, action, rightClick = false) {
  const entry = timeline(page).locator('.message-entry').filter({ hasText: text }).first()
  if (rightClick) await entry.locator('.message').click({ button: 'right' })
  else {
    const message = entry.locator('.message')
    await message.dispatchEvent('pointerdown', { pointerType: 'touch', isPrimary: true, clientX: 30, clientY: 40 })
    await page.getByRole('dialog').waitFor({ timeout })
    await message.dispatchEvent('pointerup', { pointerType: 'touch' })
  }
  await button(page.getByRole('dialog'), action).click()
}

async function send(page, value) {
  await editor(page).fill(value)
  await button(page, 'Gửi tin nhắn').click()
}

async function loseNextSendResponse(page, held = false) {
  await page.evaluate(held => {
    const original = window.fetch
    window.fetch = async (input, options) => {
      const url = new URL(input instanceof Request ? input.url : input, location.href)
      if (options?.method !== 'POST' || !/^\/api\/conversations\/[^/]+\/messages$/.test(url.pathname)) {
        return original(input, options)
      }
      window.fetch = original
      const committed = await original(input, options)
      if (committed.status !== 201) return committed
      if (held) await new Promise(resolve => { window.releaseSyntheticSend = resolve })
      throw new TypeError('Synthetic lost response after a successful commit')
    }
  }, held)
}

async function verifyComposerDuringSend(a, b) {
  stage = 'Phase 5 signed-out conversation deep link'
  const guest = await browser.newContext()
  try {
    const page = await guest.newPage()
    await page.goto(a.url())
    await page.getByLabel('Tên đăng nhập').waitFor({ timeout })
    assert.equal(await timeline(page).count(), 0)
    assert.equal(await page.evaluate(async () => {
      const id = new URL(location.href).searchParams.get('chat')
      return (await fetch('/api/conversations/' + id + '/messages')).status
    }), 401)
  } finally { await guest.close() }

  stage = 'Phase 5 live typing and expiration'
  await editor(a).fill('Một bản nháp tổng hợp')
  const typing = b.getByRole('status').filter({ hasText: 'đang nhập' })
  await typing.waitFor({ timeout })
  await typing.waitFor({ state: 'hidden', timeout: 5500 })
  stage = 'Phase 5 simultaneous compose and retry after lost response'
  const first = 'Tin đầu đã đến đúng một lần'
  const next = 'Tin tiếp theo có dấu tiếng Việt'
  await loseNextSendResponse(a, true)
  await send(a, first)
  await a.waitForFunction(() => typeof window.releaseSyntheticSend === 'function')
  assert.equal(await editor(a).inputValue(), '')
  await editor(a).pressSequentially('Tin tiep theo ')
  await editor(a).fill(next)
  assert.equal(await editor(a).inputValue(), next)
  await a.evaluate(() => window.releaseSyntheticSend())
  await button(a, 'Gửi lại').click()
  await button(a, 'Gửi tin nhắn').waitFor({ timeout })
  assert.equal(await editor(a).inputValue(), next)
  await button(a, 'Gửi tin nhắn').click()
  await see(b, next)
  assert.equal(await timeline(b).getByText(first, { exact: true }).count(), 1)
  assert.equal(await timeline(b).getByText(next, { exact: true }).count(), 1)

  stage = 'Phase 5 draft label and restore'
  const marker = a.getByRole('navigation', { name: 'Hội thoại' }).getByRole('button')
    .filter({ hasText: fixture.accounts[1].label }).first().getByText('Bản nháp', { exact: true })
  await marker.waitFor({ state: 'hidden', timeout })
  await editor(a).fill('Bản nháp để kiểm tra nhãn')
  await marker.waitFor({ timeout })
  await a.waitForFunction(() => Object.keys(localStorage).some(key => key.startsWith('securechat-draft:v2:')))
  await a.reload()
  await marker.waitFor({ timeout })
  await a.waitForFunction(() => document.querySelector('textarea[aria-label="Tin nhắn"]')?.value === 'Bản nháp để kiểm tra nhãn')
  await editor(a).clear()
  await marker.waitFor({ state: 'hidden', timeout })

  stage = 'Phase 5 light and dark theme persistence'
  for (const [label, value] of [
    ['Chuyển sang giao diện sáng', 'light'], ['Chuyển sang giao diện tối', 'dark'],
  ]) {
    const toggle = a.locator('.theme-button[aria-label="' + label + '"]:visible').first()
    if (await a.locator('html').getAttribute('data-theme') !== value) await toggle.click()
    await a.reload()
    await a.waitForFunction(theme => document.documentElement.dataset.theme === theme, value)
    assert.equal(await a.evaluate(() => localStorage.getItem('securechat-theme')), value)
  }

  stage = 'Phase 5 group all mention visibility and delivery'
  await openConversation(a, fixture.group)
  await button(b, 'Quay lại hội thoại').click()
  await openConversation(b, fixture.group)
  await editor(b).fill('@all')
  assert.equal(await b.getByRole('option').filter({ hasText: '@all' }).count(), 0)
  await send(b, '@all thử với quyền Member')
  await b.getByRole('alert').filter({ hasText: 'Tin nhắn bị từ chối' }).waitFor({ timeout })
  await send(b, 'Tin nhóm hợp lệ sau khi bị từ chối')
  await see(a, 'Tin nhóm hợp lệ sau khi bị từ chối')
  await editor(a).fill('@all')
  await a.getByRole('option').filter({ hasText: '@all' }).click()
  await editor(a).pressSequentially('Phase 5 UAT')
  await button(a, 'Gửi tin nhắn').click()
  await see(b, 'Phase 5 UAT')
  await openConversation(a, fixture.accounts[1].label)
  await button(b, 'Quay lại hội thoại').click()
  await openConversation(b, fixture.accounts[0].label)
  console.log('PASS Phase 5 deep link authentication, typing expiry, encrypted draft label, background send retry, themes and group all mention.')
}

async function verifyRestart(restore) {
  const profile = join(fixture.profiles, restore ? 'restore' : 'default')
  const preferences = join(profile, 'Default')
  mkdirSync(preferences, { recursive: true })
  writeFileSync(join(preferences, 'Preferences'), JSON.stringify({ session: { restore_on_startup: restore ? 1 : 5 } }))
  const first = await chromium.launchPersistentContext(profile, launch)
  try {
    await login(first.pages()[0], fixture.accounts[0])
  } finally { await first.close() }
  const second = await chromium.launchPersistentContext(profile, restore ? { ...launch, args: ['--restore-last-session'] } : launch)
  try {
    const page = second.pages().find(tab => tab.url().startsWith(fixture.url)) ?? second.pages()[0]
    await page.goto(fixture.url)
    const me = await page.evaluate(async () => (await fetch('/api/auth/me')).status)
    if (!restore) assert.equal(me, 401)
    console.log(`Browser restart ${restore ? 'with session restore enabled' : 'default mode'}: /api/auth/me HTTP ${me}`)
  } finally { await second.close() }
}

async function verifyDeviceDrafts(b) {
  stage = 'Day 18 encrypted draft reload'
  const draft = 'Bản nháp mã hóa Day 18'
  const draftKeyRequests = []
  b.on('request', request => { if (new URL(request.url()).pathname === '/api/auth/draft-key') draftKeyRequests.push(request) })
  await editor(b).fill(draft)
  await b.waitForFunction(() => Object.keys(localStorage).some(k => k.startsWith('securechat-draft:v2:')))
  assert.ok(await b.evaluate(text => Object.keys(localStorage).filter(k => k.startsWith('securechat-draft:v2:'))
    .every(k => !localStorage.getItem(k).includes(text)), draft))
  await b.reload()
  await b.waitForFunction(text => document.querySelector('textarea[aria-label="Tin nhắn"]')?.value === text, draft)
  assert.equal(draftKeyRequests.length, 0)
  const legacyDraft = 'Bản nháp có trước khi nâng cấp'
  await b.evaluate(async text => {
    const prefix = 'securechat-draft:v2:'
    const name = Object.keys(localStorage).find(key => key.startsWith(prefix))
    const id = name.slice(prefix.length)
    const response = await fetch('/api/auth/draft-key', { cache: 'no-store' })
    const { key: hex } = await response.json()
    const encoder = new TextEncoder()
    const key = await crypto.subtle.importKey('raw',
      Uint8Array.from(hex.match(/../g), byte => parseInt(byte, 16)), 'AES-GCM', false, ['encrypt'])
    const iv = crypto.getRandomValues(new Uint8Array(12))
    const data = await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: encoder.encode(id) },
      key, encoder.encode(JSON.stringify({ text })))
    localStorage.setItem('securechat-draft:v1:' + id, JSON.stringify({
      iv: Array.from(iv), data: Array.from(new Uint8Array(data)),
    }))
    localStorage.removeItem(name)
  }, legacyDraft)
  await b.reload()
  await b.waitForFunction(text => document.querySelector('textarea[aria-label="Tin nhắn"]')?.value === text &&
    Object.keys(localStorage).some(k => k.startsWith('securechat-draft:v2:')) &&
    !Object.keys(localStorage).some(k => k.startsWith('securechat-draft:v1:')), legacyDraft)
  await editor(b).clear()
}

async function runRegression(a, b, desktop, mobile) {
  const sessionCookie = (await desktop.cookies()).find(cookie => cookie.name === 'securechat_session')
  assert.equal(sessionCookie?.expires, -1)
  await a.reload()
  await a.getByRole('heading', { name: 'Hội thoại', exact: true }).waitFor({ timeout })
  await b.goto(fixture.url + '#/admin/users')
  await b.getByRole('alert').filter({ hasText: 'không có quyền' }).waitFor({ timeout })
  assert.equal(await b.evaluate(async () => (await fetch('/api/admin/users')).status), 403)
  await b.goto(new URL('/admin/users', fixture.url).href)
  await b.getByRole('alert').filter({ hasText: 'không có quyền' }).waitFor({ timeout })
  await b.goto(fixture.url)
  await Promise.all([openConversation(a, fixture.accounts[1].label), openConversation(b, fixture.accounts[0].label)])
  await verifyComposerDuringSend(a, b)
  if (fixture.day14) {
    stage = 'Day 14 responsive layout and conversation deep link'
    const separator = a.getByRole('separator')
    const before = (await a.locator('.sidebar').boundingBox()).width
    await separator.press('ArrowRight')
    assert.ok((await a.locator('.sidebar').boundingBox()).width > before)
    const link = b.url()
    assert.equal(new URL(link).searchParams.has('chat'), true)
    assert.equal(await b.locator('.sidebar').isVisible(), false)
    await button(b, 'Quay lại hội thoại').click()
    assert.equal(await b.locator('.sidebar').isVisible(), true)
    await b.goto(link)
    await editor(b).waitFor({ timeout })
    assert.ok(await b.evaluate(() => document.documentElement.scrollWidth === document.documentElement.clientWidth))
    await button(b, 'Quay lại hội thoại').click()
    await openConversation(b, fixture.group)
    assert.ok(await b.evaluate(() => document.documentElement.scrollWidth === document.documentElement.clientWidth))
    assert.ok(await button(b, 'Tìm trong hội thoại').evaluate(element => element.getBoundingClientRect().right <=
      document.documentElement.clientWidth))
    await button(b, 'Quay lại hội thoại').click()
    await openConversation(b, fixture.accounts[0].label)
    if (!isWebKit) await desktop.grantPermissions(['clipboard-read', 'clipboard-write'])
  }

  stage = 'emoji, time, reply and edit'
  await editor(a).fill('Kiểm thử emoji ')
  await button(a, 'Chọn emoji').click()
  await a.getByLabel('Tìm emoji').fill('cuoi ra nuoc mat')
  await button(a, 'cười ra nước mắt laugh tears').click()
  assert.equal(await editor(a).inputValue(), 'Kiểm thử emoji 😂')
  await button(a, 'Gửi tin nhắn').click()
  await see(b, 'Kiểm thử emoji 😂')
  const times = timeline(b).locator('.message-entry').filter({ hasText: 'Kiểm thử emoji 😂' }).locator('.message-meta time')
  assert.match(await times.innerText(), /^\d{2}:\d{2}$/)
  assert.equal(await times.evaluate(element => element.textContent === new Intl.DateTimeFormat('vi-VN', {
    hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Bangkok',
  }).format(new Date(element.dateTime))), true)
  assert.equal(await timeline(b).locator('.message-day').count() > 0, true)
  await menu(b, 'Kiểm thử emoji 😂', 'Trả lời')
  await send(b, 'Nội dung trả lời')
  await see(a, 'Nội dung trả lời')
  await a.locator('.message-quote').filter({ hasText: 'Kiểm thử emoji 😂' }).click()
  await menu(a, 'Kiểm thử emoji 😂', 'Chỉnh sửa', true)
  await send(a, 'Nội dung đã sửa')
  await see(b, 'Nội dung đã sửa')
  await timeline(b).getByText('Đã chỉnh sửa', { exact: true }).waitFor({ timeout })
  if (fixture.day14) {
    stage = 'Day 14 authorized content search and copy'
    await button(b, 'Tìm trong hội thoại').click()
    const search = b.getByRole('dialog')
    await search.getByRole('searchbox').fill('nội dung đã sửa')
    await button(search, 'Tìm').click()
    await search.getByRole('button').filter({ hasText: 'Nội dung đã sửa' }).click()
    if (isWebKit) {
      // WebKit permits writes during the click but exposes no test permission for reading.
      await a.evaluate(() => {
        const original = navigator.clipboard.writeText.bind(navigator.clipboard)
        navigator.clipboard.writeText = async text => {
          await original(text)
          window.lastSuccessfulClipboardWrite = text
        }
      })
    }
    await menu(a, 'Nội dung đã sửa', 'Sao chép', true)
    await a.getByRole('status').filter({ hasText: 'Đã sao chép tin nhắn.' }).waitFor({ timeout })
    assert.equal(await a.evaluate(webkit => webkit
      ? window.lastSuccessfulClipboardWrite : navigator.clipboard.readText(), isWebKit), 'Nội dung đã sửa')
    stage = 'Day 14 retry without duplication'
    await loseNextSendResponse(a)
    await send(a, 'Đã gửi một lần sau khi thử lại')
    await button(a, 'Gửi lại').waitFor({ timeout })
    await button(a, 'Gửi lại').click()
    await a.getByRole('status').filter({ hasText: 'Đã gửi tin nhắn.' }).waitFor({ timeout })
    await see(b, 'Đã gửi một lần sau khi thử lại')
    assert.equal(await timeline(b).getByText('Đã gửi một lần sau khi thử lại', { exact: true }).count(), 1)
  }

  stage = 'authenticated upload and download with Unicode filename'
  const file = 'Hồ sơ 中文 & +.txt'
  const input = Buffer.from('SecureChat Day 13: synthetic bytes.')
  await a.locator('input[type=file]').setInputFiles({ name: file, mimeType: 'text/plain', buffer: input })
  await send(a, 'Tệp thử qua trình duyệt')
  const [download] = await Promise.all([
    b.waitForEvent('download', { timeout }),
    button(b, 'Tải xuống ' + file).click({ timeout }),
  ])
  assert.equal(download.suggestedFilename(), file)
  assert.deepEqual(readFileSync(await download.path()), input)
  if (fixture.day15) {
    stage = 'Day 15 protected text preview'
    await button(b, 'Xem trước ' + file).click()
    await b.locator('.attachment-text-preview').getByText(input.toString(), { exact: true }).waitFor({ timeout })
    await button(b.getByRole('dialog'), 'Đóng').click()
  }

  stage = 'offline draft and reconnect'
  await editor(a).fill('Bản nháp mất mạng')
  await desktop.setOffline(true)
  await a.getByRole('status').filter({ hasText: 'Mất kết nối mạng' }).waitFor({ timeout })
  await send(b, 'Tin gửi trong lúc thiết bị kia mất mạng')
  await desktop.setOffline(false)
  await see(a, 'Tin gửi trong lúc thiết bị kia mất mạng')
  assert.equal(await editor(a).inputValue(), 'Bản nháp mất mạng')
  await button(a, 'Gửi tin nhắn').click()
  await see(b, 'Bản nháp mất mạng')
  assert.equal(await timeline(b).getByText('Bản nháp mất mạng', { exact: true }).count(), 1)

  stage = 'open forward dialog'
  await menu(a, 'Bản nháp mất mạng', 'Chuyển tiếp', true)
  stage = 'forward to the selected group'
  await a.getByRole('dialog').getByRole('checkbox').filter({ hasText: fixture.group }).click()
  await button(a.getByRole('dialog'), 'Chuyển tiếp (1)').click()
  await a.getByRole('status').filter({ hasText: 'Đã chuyển tiếp tin nhắn.' }).waitFor({ timeout })
  stage = 'hide on one account'
  await menu(b, 'Bản nháp mất mạng', 'Xóa ở phía tôi')
  await timeline(b).getByText('Bản nháp mất mạng', { exact: true }).waitFor({ state: 'hidden' })
  await see(a, 'Bản nháp mất mạng')
  stage = 'recall for both accounts'
  await menu(a, 'Nội dung đã sửa', 'Thu hồi với mọi người', true)
  await button(a.getByRole('dialog'), 'Thu hồi').click()
  await timeline(b).getByText('Nội dung đã sửa', { exact: true }).first().waitFor({ state: 'hidden' })
  if (fixture.day14) {
    stage = 'Day 14 recalled marker, manifest, static cache and offline navigation'
    await timeline(b).getByText('Tin nhắn đã được thu hồi', { exact: true }).waitFor({ timeout })
    const result = await a.evaluate(async () => {
      const registration = await navigator.serviceWorker.ready
      const manifest = await fetch('/manifest.webmanifest').then(response => response.json())
      await fetch('/api/conversations')
      await fetch('/api/auth/me')
      const keys = (await Promise.all((await caches.keys()).map(async name =>
        (await (await caches.open(name)).keys()).map(request => new URL(request.url).pathname)))).flat()
      return { scope: new URL(registration.scope).pathname, manifest, keys }
    })
    assert.equal(result.scope, '/')
    assert.equal(result.manifest.display, 'standalone')
    assert.equal(result.manifest.id, '/')
    for (const purpose of ['any', 'maskable']) {
      for (const size of [192, 512]) {
        const icon = result.manifest.icons.find(item => item.purpose === purpose && item.sizes === `${size}x${size}`)
        assert.ok(icon && result.keys.includes(icon.src))
      }
    }
    assert.ok(result.keys.includes('/offline.html'))
    const allowedShell = fixture.day18 ? ['/offline.html', '/offline-reconnect.js'] : ['/offline.html']
    allowedShell.push(...result.manifest.icons.map(icon => icon.src), '/icons/app-v31-apple-180.png',
      ...[16, 32, 48].map(size => `/icons/app-v31-favicon-${size}.png`))
    if (fixture.day18) assert.ok(result.keys.includes('/offline-reconnect.js'))
    assert.ok(result.keys.every(key => allowedShell.includes(key) || /^\/assets\/[^/]+\.(js|css)$/.test(key)))
    const isolated = await desktop.newPage()
    await desktop.setOffline(true)
    await isolated.goto(fixture.url)
    await isolated.getByRole('heading', { name: 'Mất kết nối mạng' }).waitFor({ timeout })
    await desktop.setOffline(false)
    if (fixture.day18) {
      await isolated.getByRole('heading', { name: 'Hội thoại', exact: true }).waitFor({ timeout })
    }
    await isolated.close()
    console.log('PASS Day 14 responsive layout, search, clipboard, recall marker, manifest, static cache and offline navigation.')
  }
  if (fixture.day15) {
    stage = 'Day 15 group activity, mention, pins and advanced search'
    await button(b, 'Quay lại hội thoại').click()
    await Promise.all([openConversation(a, fixture.group), openConversation(b, fixture.group)])
    await timeline(a).locator('.system-activity').filter({ hasText: 'đã tạo nhóm' }).waitFor({ timeout })
    await editor(a).fill('@fixture-b')
    await a.getByRole('option', { name: /fixture-bob/ }).waitFor({ timeout })
    if (fixture.screenshots) {
      mkdirSync(fixture.screenshots, { recursive: true })
      await a.screenshot({ path: join(fixture.screenshots, `${fixture.browser}-desktop-mention.png`) })
    }
    await editor(a).press('Enter')
    await editor(a).press('End')
    await editor(a).pressSequentially('Tai lieu tong hop Day 15')
    await button(a, 'Gửi tin nhắn').click()
    await timeline(b).locator('.message-mention').getByText('@fixture-bob', { exact: true }).waitFor({ timeout })
    await button(b, '@ Có tin nhắc đến bạn').waitFor({ timeout })
    await menu(a, 'Tai lieu tong hop Day 15', 'Ghim tin nhắn', true)
    await button(a.getByRole('dialog'), 'Ghim không thông báo').click()
    await button(b, '1 tin đã ghim').waitFor({ timeout })
    await timeline(b).locator('.system-activity').filter({ hasText: 'đã ghim' }).waitFor({ timeout })
    if (fixture.screenshots) await b.screenshot({ path: join(fixture.screenshots, `${fixture.browser}-mobile-pinned.png`) })
    await button(b, 'Tìm trong hội thoại').click()
    const search = b.getByRole('dialog')
    await search.getByRole('searchbox').fill('tai lieu tong hop')
    await search.getByLabel('Nhắc đến tôi').check()
    await button(search, 'Tìm').click()
    await search.getByText('1 tin khớp', { exact: true }).waitFor({ timeout })
    await search.getByRole('button').filter({ hasText: 'Tai lieu tong hop' }).click()
    stage = 'Day 15 account-specific pin and Saved Messages draft'
    await a.getByRole('heading', { name: fixture.group, exact: true }).getByRole('button').click()
    await button(a.getByRole('dialog'), 'Ghim hội thoại').click()
    await button(a.getByRole('dialog'), 'Đóng').click()
    await a.getByRole('heading', { name: 'Đã ghim', exact: true }).waitFor({ timeout })
    await button(a, 'Tin nhắn đã lưu').click()
    await a.getByRole('heading', { name: 'Tin nhắn đã lưu', exact: true }).waitFor({ timeout })
    await send(a, 'Ghi chú tổng hợp riêng')
    await see(a, 'Ghi chú tổng hợp riêng')
    console.log('PASS Day 15 group activity, keyboard mention, private mention badge, pin, filtered search, conversation pin and Saved Messages.')
  }
  if (fixture.day16) {
    stage = 'Day 16 multiple pins across tabs and reconnect'
    await openConversation(a, fixture.group)
    const fixtures = ['Tin ghim hai', 'Tin ghim ba']
    for (const content of fixtures) {
      stage = 'Day 16 sending ' + content
      await editor(a).fill(content)
      assert.equal(await editor(a).inputValue(), content)
      await button(a, 'Gửi tin nhắn').click({ timeout })
      await see(a, content)
      await see(b, content)
      stage = 'Day 16 multiple pin updates'
      await menu(a, content, 'Ghim tin nhắn', true)
      await button(a.getByRole('dialog'), 'Ghim không thông báo').click()
      await a.getByRole('dialog').waitFor({ state: 'hidden', timeout })
    }
    await button(b, '3 tin đã ghim').waitFor({ timeout })
    await b.getByRole('button', { name: /Ghim · Tin ghim ba/ }).click()
    const highlighted = timeline(b).locator('.message-entry').filter({ hasText: 'Tin ghim ba' })
    await highlighted.getByLabel('Tin nhắn đã ghim').waitFor({ timeout })
    const highlightedId = await highlighted.getAttribute('id')
    await b.waitForFunction(id => document.getElementById(id)?.querySelector('.message-content')?.getAnimations().length > 0, highlightedId, { timeout })
    await highlighted.locator('.message-located').waitFor({ state: 'detached', timeout: 2500 })
    await mobile.setOffline(true)
    await menu(a, 'Tin ghim ba', 'Bỏ ghim tin nhắn', true)
    await button(a, '2 tin đã ghim').waitFor({ timeout })
    await mobile.setOffline(false)
    await button(b, '2 tin đã ghim').waitFor({ timeout })
    await b.reload()
    await button(b, '2 tin đã ghim').waitFor({ timeout })

    stage = 'Day 16 touch mention, menu and keyboard viewport'
    await editor(b).fill('@fixture-a')
    await b.getByRole('option', { name: /fixture-alice/ }).tap()
    assert.match(await editor(b).inputValue(), /@fixture-alice /)
    if (fixture.day17) assert.ok(await editor(b).evaluate(input => document.activeElement === input))
    await editor(b).focus()
    await b.evaluate(() => {
      Object.defineProperty(visualViewport, 'height', { configurable: true, value: 480 })
      Object.defineProperty(visualViewport, 'offsetTop', { configurable: true, value: 42 })
      visualViewport.dispatchEvent(new Event('resize'))
    })
    await b.waitForFunction(() => document.querySelector('.workspace')?.getBoundingClientRect().top === 42)
    assert.ok(await editor(b).evaluate(input => input.getBoundingClientRect().bottom <= 522))
    await b.evaluate(() => {
      Reflect.deleteProperty(visualViewport, 'height')
      Reflect.deleteProperty(visualViewport, 'offsetTop')
      visualViewport.dispatchEvent(new Event('resize'))
    })
    await menu(b, 'Tin ghim hai', 'Trả lời')
    await button(b, 'Bỏ thao tác tin nhắn').click()
    await editor(b).fill('')

    stage = 'Day 16 avatar realtime, library tabs and PDF canvas'
    await a.locator('summary[aria-label="Thông tin nhóm"]').click()
    await button(a, 'Chỉnh sửa nhóm').click()
    await a.locator('#group-avatar').setInputFiles(fixture.avatar)
    await button(a, 'Lưu thay đổi').click()
    await b.locator('.chat-header > .avatar img').waitFor({ timeout })
    await b.waitForFunction(() => document.querySelector('.chat-header > .avatar img')?.naturalWidth > 0)
    if (fixture.day17) {
      stage = 'Day 17 group activity alert'
      const activity = timeline(b).locator('.system-activity').filter({ hasText: 'đã đổi ảnh đại diện nhóm' })
      await activity.waitFor({ timeout })
      await button(b, 'Hoạt động nhóm mới').click()
      assert.equal(await activity.count(), 1)
    }
    await timeline(b).locator('.system-activity').filter({ hasText: 'đã đổi ảnh đại diện' }).waitFor({ timeout })
    await a.locator('input[type=file]').setInputFiles(fixture.pdf)
    await send(a, 'PDF tổng hợp kiểm thử')
    await button(b, 'Xem trước sample.pdf').click({ timeout })
    await b.getByLabel('Trang PDF 1', { exact: true }).waitFor({ timeout })
    await b.waitForFunction(() => {
      const canvas = document.querySelector('.pdf-preview canvas')
      if (!canvas || canvas.hidden) return false
      const pixel = canvas.getContext('2d').getImageData(canvas.width / 2, canvas.height / 2, 1, 1).data
      return pixel[3] === 255 && pixel[1] > pixel[0] + 20
    })
    await button(b.getByRole('dialog'), 'Đóng').click()
    await b.getByRole('heading', { name: fixture.group, exact: true }).getByRole('button').click()
    await button(b.getByRole('dialog'), 'Kho thông tin hội thoại').click()
    await button(b.getByRole('dialog'), 'Hình ảnh').click()
    await button(b.getByRole('dialog'), 'Video').waitFor({ timeout })
    await button(b.getByRole('dialog'), 'Đường dẫn').waitFor({ timeout })
    await button(b.getByRole('dialog'), 'Tin nhắn đã ghim (2)').click()
    await b.getByRole('dialog').getByRole('button').filter({ hasText: 'Tin ghim hai' }).click()
    if (fixture.screenshots) await b.screenshot({ path: join(fixture.screenshots, `${fixture.browser}-day16-pins.png`) })
    console.log('PASS Day 16 three pins, synchronized unpin, touch mention/menu, simulated keyboard viewport, avatar, library tabs and PDF.')
  }
  console.log('PASS login/reload, Member admin denial, emoji, time/date, reply/edit, offline reconnect, forward/hide/recall (desktop and mobile viewport).')
  if (fixture.day17) {
    stage = 'Day 17 multiline composer'
    await editor(b).fill('Dòng thứ nhất')
    await editor(b).press('Shift+Enter')
    await editor(b).pressSequentially('Dòng thứ hai')
    assert.equal(await editor(b).inputValue(), 'Dòng thứ nhất\nDòng thứ hai')

    stage = 'Day 17 mention composition guard'
    await editor(b).fill('@fixture-a')
    await editor(b).dispatchEvent('compositionstart')
    await editor(b).dispatchEvent('keydown', { key: 'Enter', cancelable: true })
    assert.equal(await editor(b).inputValue(), '@fixture-a')
    await editor(b).dispatchEvent('compositionend')
    await editor(b).press('Enter')
    assert.match(await editor(b).inputValue(), /@fixture-alice /)

    stage = 'Day 17 draft survives switching conversations'
    await editor(b).fill('Bản nháp Day 17')
    await button(b, 'Quay lại hội thoại').click()
    await openConversation(b, fixture.accounts[0].label)
    await button(b, 'Quay lại hội thoại').click()
    await openConversation(b, fixture.group)
    assert.equal(await editor(b).inputValue(), 'Bản nháp Day 17')
    console.log('PASS Day 17 multiline input, composition guard and private draft across conversation switches.')
  }
  if (fixture.day18) {
    stage = 'Day 18 touch scroll and native context menu arbitration'
    const bubble = timeline(b).locator('.message').filter({ hasText: 'Tin ghim hai' }).first()
    await bubble.dispatchEvent('pointerdown', { pointerType: 'touch', pointerId: 11, isPrimary: true, clientX: 30, clientY: 40 })
    await bubble.dispatchEvent('pointermove', { pointerType: 'touch', pointerId: 11, clientX: 30, clientY: 65 })
    await bubble.evaluate(node => node.dispatchEvent(new PointerEvent('contextmenu', {
      pointerType: 'touch', button: 2, bubbles: true, cancelable: true,
    })))
    await b.waitForTimeout(580)
    assert.equal(await b.getByRole('dialog').count(), 0)
    await menu(b, 'Tin ghim hai', 'Trả lời')
    await button(b, 'Bỏ thao tác tin nhắn').click()

    stage = 'Day 18 mute from group info'
    await b.locator('summary[aria-label="Thông tin nhóm"]').click()
    const options = b.getByRole('combobox', { name: 'Thông báo hội thoại' })
    await options.selectOption('8')
    await b.waitForFunction(() => [...document.querySelectorAll('select')].some(field => field.value === 'timed'))
    await button(b, 'Đóng thông tin nhóm').click()

    await verifyDeviceDrafts(b)

    stage = 'Day 18 committed send recovery does not duplicate'
    const pending = 'Tin Day 18 đã gửi nhưng trình duyệt mất phản hồi'
    await loseNextSendResponse(b)
    await send(b, pending)
    await button(b, 'Gửi lại').waitFor({ timeout })
    await b.reload()
    await b.waitForFunction(text => document.querySelector('textarea[aria-label="Tin nhắn"]')?.value === text, pending)
    await button(b, 'Gửi tin nhắn').click()
    await b.waitForFunction(() => document.querySelector('textarea[aria-label="Tin nhắn"]')?.value === '')
    await see(b, pending)
    assert.equal(await timeline(b).getByText(pending, { exact: true }).count(), 1)
    console.log('PASS Day 18 touch arbitration, group mute duration, encrypted draft and idempotent recovery.')
  }
  if (fixture.profiles) {
    stage = 'browser restart without restore'
    await verifyRestart(false)
    stage = 'browser restart with restore'
    await verifyRestart(true)
  }
}

try {
  const desktop = await browser.newContext({ timezoneId: 'Asia/Bangkok' })
  const mobile = await browser.newContext({
    viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, timezoneId: 'Asia/Bangkok',
  })
  const a = await desktop.newPage()
  const b = await mobile.newPage()
  stage = 'login and reload'
  await Promise.all([login(a, fixture.accounts[0]), login(b, fixture.accounts[1])])
  if (fixture.deviceDrafts) {
    await openConversation(b, fixture.group)
    await verifyDeviceDrafts(b)
    stage = 'device drafts logout erases persisted state'
    await editor(b).fill('Synthetic logout draft')
    await b.waitForFunction(() => Object.keys(localStorage).some(k => k.startsWith('securechat-draft:v2:')))
    await b.evaluate(() => fetch('/api/auth/logout', { method: 'POST' }).then(response => {
      if (response.status !== 204) throw new Error('Logout failed')
    }))
    await b.reload()
    await b.getByLabel('Tên đăng nhập').waitFor({ timeout })
    await b.waitForFunction(async () => {
      if (Object.keys(localStorage).some(k => k.startsWith('securechat-draft:'))) return false
      return new Promise((resolve, reject) => {
        const opening = indexedDB.open('securechat-device-drafts', 1)
        opening.onerror = () => reject(opening.error)
        opening.onsuccess = () => {
          const database = opening.result
          const count = database.transaction('keys').objectStore('keys').count()
          count.onsuccess = () => { database.close(); resolve(count.result === 0) }
          count.onerror = () => { database.close(); reject(count.error) }
        }
      })
    })
    console.log('PASS device draft restore, legacy migration and logout cleanup.')
  } else await runRegression(a, b, desktop, mobile)
} catch (error) {
  console.error(`FAIL ${stage} (${error.name}).`)
  if (!/login|startup/.test(stage)) {
    const detail = fixture.accounts.reduce((value, account) => value.replaceAll(account.password, '[redacted]'), error.message)
    console.error(detail.slice(0, 600))
  }
  process.exitCode = 1
} finally { await browser.close() }
