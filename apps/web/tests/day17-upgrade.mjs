import assert from 'node:assert/strict'
import { cpSync, readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { chromium } from 'playwright-core'
import { readFixture } from './fixture-input.mjs'

const fixture = readFixture()
const browser = await chromium.launch({ channel: fixture.browser, headless: true })
const context = await browser.newContext()
const page = await context.newPage()
const button = (name) => page.getByRole('button', { name, exact: true })
const read = (root, path) => readFileSync(join(root, path), 'utf8')
const oldIndex = read(fixture.upgrade_directory, 'index.html')
const oldWorker = read(fixture.upgrade_directory, 'sw.js')
const newIndex = read(fixture.release, 'index.html')
const newWorker = read(fixture.release, 'sw.js')
const version = source => source.match(/securechat-static-[a-f0-9]+/)?.[0]
const chat = new URL(`?chat=${fixture.conversation}`, fixture.url).href
let phase = 'startup'

async function checkCache(worker) {
  const expected = version(worker)
  assert.ok(expected)
  await page.waitForFunction(async key => {
    const keys = (await caches.keys()).filter(name => name.startsWith('securechat-static-'))
    return navigator.serviceWorker.controller && keys.length === 1 && keys[0] === key
  }, expected)
}

async function updateCheck() {
  const check = button('Kiểm tra bản cập nhật')
  const apply = button('Cập nhật và tải lại')
  if (!await apply.isVisible()) {
    try {
      await check.click({ timeout: 3000 })
    } catch (error) {
      if (!await apply.isVisible()) throw error
    }
  }
  await button('Cập nhật và tải lại').waitFor()
}

async function activate() {
  await Promise.all([page.waitForEvent('framenavigated', { predicate: frame => frame === page.mainFrame() }),
    button('Cập nhật và tải lại').click()])
  await page.getByRole('heading', { name: 'Hội thoại', exact: true }).waitFor()
}

try {
  await page.goto(fixture.url)
  await page.getByLabel('Tên đăng nhập').fill(fixture.accounts[0].username)
  await page.locator('#password').fill(fixture.accounts[0].password)
  await button('Đăng nhập').click()
  await page.getByRole('heading', { name: 'Hội thoại', exact: true }).waitFor()
  await checkCache(oldWorker)
  phase = 'forward update'
  cpSync(join(fixture.release, 'assets'), join(fixture.upgrade_directory, 'assets'), { recursive: true })
  writeFileSync(join(fixture.upgrade_directory, 'index.html'), newIndex)
  writeFileSync(join(fixture.upgrade_directory, 'sw.js'), newWorker)
  await button('Ứng dụng và thông báo').click()
  await updateCheck()
  await activate()
  await checkCache(newWorker)
  await page.goto(chat)
  const message = page.getByRole('region', { name: 'Dòng tin nhắn' }).getByText('Day 17 synthetic history 1199', { exact: true })
  await message.waitFor()
  const second = await context.newPage()
  await second.goto(chat)
  const secondEditor = second.getByRole('textbox', { name: 'Tin nhắn', exact: true })
  await secondEditor.fill('Bản nháp trong cửa sổ thứ hai')
  const editor = page.getByRole('textbox', { name: 'Tin nhắn', exact: true })
  await editor.fill('Bản nháp khi cập nhật Day 17')
  phase = 'rollback with active draft'
  writeFileSync(join(fixture.upgrade_directory, 'index.html'), oldIndex)
  writeFileSync(join(fixture.upgrade_directory, 'sw.js'), oldWorker)
  await button('Ứng dụng và thông báo').click()
  await updateCheck()
  await button('Cập nhật và tải lại').click()
  await page.getByText('Bản cập nhật đang chờ. Gửi hoặc xóa bản nháp trước khi tải lại.').waitFor()
  await button('Đóng').click()
  assert.equal(await editor.inputValue(), 'Bản nháp khi cập nhật Day 17')
  await editor.clear()
  phase = 'activate rollback'
  await button('Ứng dụng và thông báo').click()
  await activate()
  await checkCache(oldWorker)
  await message.waitFor()
  phase = 'rollback notice in another open window'
  await second.getByRole('button', { name: 'Có bản cập nhật', exact: true }).waitFor({ timeout: 12000 })
  await second.getByRole('button', { name: 'Có bản cập nhật', exact: true }).click()
  await second.getByRole('button', { name: 'Cập nhật và tải lại', exact: true }).click()
  await second.getByText('Bản cập nhật đang chờ. Gửi hoặc xóa bản nháp trước khi tải lại.').waitFor()
  assert.equal(await secondEditor.inputValue(), 'Bản nháp trong cửa sổ thứ hai')
  console.log(`PASS upgrade, rollback, session, history and Day 17 draft guard (${version(oldWorker)} -> ${version(newWorker)})`)
} catch (error) {
  const detail = fixture.accounts.reduce((value, account) => value.replaceAll(account.password, '[redacted]'), error.message)
  console.error(`FAIL ${phase} (${error.name}): ${detail.slice(0, 500)}`)
  process.exitCode = 1
} finally {
  await browser.close()
}
