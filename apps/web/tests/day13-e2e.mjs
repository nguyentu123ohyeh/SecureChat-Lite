import assert from 'node:assert/strict'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { chromium } from 'playwright-core'

// The runner sends synthetic credentials through stdin. Keep them out of browser traces and logs.
const fixture = JSON.parse(readFileSync(0, 'utf8'))
const launch = { channel: fixture.browser ?? 'chrome', headless: true }
const browser = await chromium.launch(launch)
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
    await message.dispatchEvent('pointerdown', { pointerType: 'touch', clientX: 30, clientY: 40 })
    await page.getByRole('dialog').waitFor({ timeout })
    await message.dispatchEvent('pointerup', { pointerType: 'touch' })
  }
  await button(page.getByRole('dialog'), action).click()
}

async function send(page, value) {
  await editor(page).fill(value)
  await button(page, 'Gửi tin nhắn').click()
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

try {
  const desktop = await browser.newContext({ timezoneId: 'Asia/Bangkok' })
  const mobile = await browser.newContext({
    viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, timezoneId: 'Asia/Bangkok',
  })
  const a = await desktop.newPage()
  const b = await mobile.newPage()
  stage = 'login and reload'
  await Promise.all([login(a, fixture.accounts[0]), login(b, fixture.accounts[1])])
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
  await a.getByRole('dialog').getByRole('button').filter({ hasText: fixture.group }).click()
  await a.getByRole('status').filter({ hasText: 'Đã chuyển tiếp tin nhắn.' }).waitFor({ timeout })
  stage = 'hide on one account'
  await menu(b, 'Bản nháp mất mạng', 'Xóa ở phía tôi')
  await timeline(b).getByText('Bản nháp mất mạng', { exact: true }).waitFor({ state: 'hidden' })
  await see(a, 'Bản nháp mất mạng')
  stage = 'recall for both accounts'
  await menu(a, 'Nội dung đã sửa', 'Thu hồi với mọi người', true)
  await button(a.getByRole('dialog'), 'Thu hồi').click()
  await timeline(b).getByText('Nội dung đã sửa', { exact: true }).first().waitFor({ state: 'hidden' })
  console.log('PASS login/reload, Member admin denial, emoji, time/date, reply/edit, offline reconnect, forward/hide/recall (desktop and mobile viewport).')
  if (fixture.profiles) {
    stage = 'browser restart without restore'
    await verifyRestart(false)
    stage = 'browser restart with restore'
    await verifyRestart(true)
  }
} catch (error) {
  console.error(`FAIL ${stage} (${error.name}).`)
  if (!/login|startup/.test(stage)) {
    const detail = fixture.accounts.reduce((value, account) => value.replaceAll(account.password, '[redacted]'), error.message)
    console.error(detail.slice(0, 600))
  }
  process.exitCode = 1
} finally { await browser.close() }
