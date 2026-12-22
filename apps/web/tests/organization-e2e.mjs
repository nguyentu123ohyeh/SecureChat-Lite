import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { chromium, webkit } from 'playwright-core'

const fixture = JSON.parse(readFileSync(0, 'utf8'))
const browser = fixture.browser === 'webkit' ? await webkit.launch() : await chromium.launch({ channel: fixture.browser })
const context = () => browser.newContext({ viewport: { width: 1366, height: 768 } })
const admin = await (await context()).newPage()
const member = await (await context()).newPage()
const peer = await (await context()).newPage()
const device = await (await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })).newPage()
const exact = (page, name) => page.getByRole('button', { name, exact: true })
const visibleOutline = element => {
  const style = getComputedStyle(element)
  return style.outlineStyle !== 'none' && style.outlineColor !== 'rgba(0, 0, 0, 0)'
}
let stage = 'sign in'

async function login(page, account) {
  await page.goto(fixture.url)
  await page.getByLabel('Tên đăng nhập').fill(account.username)
  await page.locator('#password').fill(account.password)
  await exact(page, 'Đăng nhập').click()
  await page.getByRole('heading', { name: 'Hội thoại', exact: true }).waitFor()
}

try {
  await Promise.all([login(admin, fixture.admin), login(member, fixture.accounts[0]), login(peer, fixture.accounts[1])])
  stage = 'build department in admin UI'
  await admin.goto(`${fixture.url}#/admin/departments`)
  await admin.getByLabel('Tên phòng ban').fill('Đội thiết kế')
  await admin.getByLabel('Mô tả').fill('Dữ liệu tổng hợp cho kiểm thử')
  await exact(admin, 'Tạo phòng ban').click()
  await admin.getByLabel('Tìm nhân viên').fill(fixture.accounts[0].username)
  await exact(admin, 'Thêm').click()
  admin.on('dialog', dialog => dialog.accept())
  await admin.getByLabel(`Vai trò phòng ban @${fixture.accounts[0].username}`).selectOption('manager')
  await admin.getByLabel('Tìm nhóm chat').fill(fixture.group)
  await exact(admin, 'Gán nhóm').click()
  stage = 'live department tab & restricted roster'
  await member.locator('.directory-filter').getByRole('button', { name: 'Đội thiết kế' }).click()
  await member.getByRole('navigation', { name: 'Hội thoại' }).getByRole('button').filter({ hasText: fixture.group }).waitFor()
  await exact(member, 'Thành viên phòng ban').click()
  await member.getByRole('dialog').getByText('Quản lý phòng ban', { exact: true }).waitFor()
  await exact(member.getByRole('dialog'), 'Đóng').click()
  assert.equal(await peer.locator('.directory-filter').getByRole('button', { name: 'Đội thiết kế' }).count(), 0)
  stage = 'folder creation and realtime cross-device update'
  await login(device, fixture.accounts[0])
  await exact(member, 'Quản lý thư mục cá nhân').click()
  const folders = member.getByRole('dialog', { name: 'Thư mục cá nhân' })
  await folders.getByLabel('Tên thư mục').fill('Ưu tiên')
  await exact(folders, 'Tạo thư mục').click()
  await exact(folders, 'Ưu tiên').click()
  await folders.getByRole('checkbox', { name: fixture.accounts[1].label, exact: true }).click()
  await folders.locator('input[type=checkbox]:checked').waitFor()
  await exact(folders, 'Đóng').click()
  const mobileFolder = device.locator('.directory-filter').getByRole('button', { name: /^Ưu tiên/ })
  await mobileFolder.tap()
  assert.equal(await mobileFolder.evaluate(visibleOutline), false)
  await device.getByRole('navigation', { name: 'Hội thoại', exact: true }).getByRole('button')
    .filter({ hasText: fixture.accounts[1].label }).waitFor()
  stage = 'unread badge from a live message and active folder on reload'
  await peer.getByRole('navigation', { name: 'Hội thoại', exact: true }).getByRole('button')
    .filter({ hasText: fixture.accounts[0].label }).click()
  await peer.getByRole('textbox', { name: 'Tin nhắn', exact: true }).fill('Tin tổng hợp cho badge thư mục')
  await exact(peer, 'Gửi tin nhắn').click()
  await mobileFolder.locator('.unread-count').filter({ hasText: '1' }).waitFor()
  await device.reload()
  await device.locator('.directory-filter [aria-pressed=true]').filter({ hasText: 'Ưu tiên' }).waitFor()
  stage = 'six viewports, both themes and long press'
  const mobileRow = device.getByRole('navigation', { name: 'Hội thoại', exact: true }).getByRole('button')
    .filter({ hasText: fixture.accounts[1].label })
  const mobileNav = device.getByRole('navigation', { name: 'Điều hướng trên điện thoại' })
  const boxes = await Promise.all([mobileNav.boundingBox(), device.locator('.conversation-list').boundingBox()])
  assert.ok(boxes[0] && boxes[1] && boxes[1].y + boxes[1].height <= boxes[0].y + 1)
  assert.ok((await mobileNav.getByRole('button').first().boundingBox()).height >= 44)
  await mobileRow.tap()
  await exact(device, 'Quay lại hội thoại').waitFor()
  assert.equal(await device.locator('#chat-title').evaluate(visibleOutline), false)
  await exact(device, 'Quay lại hội thoại').tap()
  await mobileRow.waitFor()
  assert.equal(await mobileRow.evaluate(visibleOutline), false)
  await device.locator('.sidebar-search input').tap()
  assert.equal(await device.locator('.sidebar-search').evaluate(visibleOutline), false)
  await device.keyboard.press('Tab')
  assert.equal(await device.locator(':focus').evaluate(visibleOutline), true)
  await mobileRow.tap()
  const message = device.getByRole('region', { name: 'Dòng tin nhắn' }).locator('.message').filter({ hasText: 'Tin tổng hợp cho badge thư mục' })
  await message.dispatchEvent('pointerdown', { pointerType: 'touch', isPrimary: true, clientX: 80, clientY: 120 })
  await device.getByRole('dialog', { name: 'Thao tác tin nhắn' }).waitFor()
  await message.dispatchEvent('pointerup', { pointerType: 'touch', isPrimary: true, clientX: 80, clientY: 120 })
  await device.keyboard.press('Escape')
  const stableUrl = device.url()
  for (const [width, height] of [[360, 800], [390, 844], [430, 932], [768, 1024], [1366, 768], [1920, 1080]]) {
    await device.setViewportSize({ width, height })
    for (const theme of ['light', 'dark']) {
      await device.evaluate(value => localStorage.setItem('securechat-theme', value), theme)
      await device.goto(stableUrl)
      await device.getByRole('textbox', { name: 'Tin nhắn', exact: true }).waitFor()
      assert.equal(await device.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true)
      await device.screenshot({ path: join(fixture.organizationScreenshots, `${fixture.browser}-${width}x${height}-${theme}.png`), animations: 'disabled' })
    }
  }
  stage = 'folder rename & removal, chat stays visible'
  await exact(member, 'Quản lý thư mục cá nhân').click()
  await exact(folders, 'Ưu tiên').click()
  await folders.getByLabel('Tên thư mục').fill('Cần xử lý')
  await exact(folders, 'Đổi tên').click()
  await exact(folders, 'Cần xử lý').waitFor()
  member.on('dialog', dialog => dialog.accept())
  await exact(folders, 'Xóa thư mục Cần xử lý').click()
  await exact(folders, 'Cần xử lý').waitFor({ state: 'hidden' })
  await exact(folders, 'Đóng').click()
  await member.locator('.directory-filter').getByRole('button', { name: 'Tất cả' }).click()
  await member.getByRole('navigation', { name: 'Hội thoại', exact: true }).getByRole('button')
    .filter({ hasText: fixture.accounts[1].label }).waitFor()
  console.log('PASS organization admin, manager roster, folder CRUD, two devices, WSS unread badge, long press, six viewports and two themes.')
} catch (error) {
  console.error(`FAIL organization: ${stage} (${error.name})`)
  if (/locator\.|Timeout/.test(error.message)) console.error(error.message.split('\n').slice(0, 5).join('\n'))
  process.exitCode = 1
} finally { await browser.close() }
