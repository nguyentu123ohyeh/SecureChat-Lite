import assert from 'node:assert/strict'
import { writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { chromium, webkit } from 'playwright-core'
import { readFixture } from './fixture-input.mjs'

const fixture = readFixture()
const browser = fixture.browser === 'webkit' ? await webkit.launch() : await chromium.launch({ channel: fixture.browser })
const notes = []
const errors = []
const suffix = fixture.recordOverflow ? 'baseline' : 'candidate'
const viewports = [[320, 568], [360, 800], [390, 844], [430, 932], [768, 1024], [1024, 768], [1366, 768], [1920, 1080]]
const main = ['.sidebar', '.timeline-frame', '.composer', '.chat-panel']
let stage = 'login'

async function measure(page) {
  return page.evaluate(selectors => {
    const map = Object.fromEntries(selectors.map(selector => {
      const node = document.querySelector(selector)
      if (!node) return [selector, null]
      const css = getComputedStyle(node)
      return [selector, { rect: node.getBoundingClientRect().toJSON(), position: css.position, width: css.width,
        minWidth: css.minWidth, maxWidth: css.maxWidth, overflow: css.overflow, columns: css.gridTemplateColumns,
        transform: css.transform, backdropFilter: css.backdropFilter, offsetParent: node.offsetParent?.className }]
    }))
    return { client: document.documentElement.clientWidth, width: document.documentElement.scrollWidth,
      visual: { width: visualViewport.width, height: visualViewport.height, x: visualViewport.offsetLeft, y: visualViewport.offsetTop }, map }
  }, [...main, '.emoji-picker-panel', '.emoji-picker', '.composer-field', '.workspace'])
}

try {
  for (const hasTouch of [false, true]) {
    const context = await browser.newContext({ hasTouch, serviceWorkers: 'block', viewport: { width: 1366, height: 768 } })
    const page = await context.newPage()
    page.on('pageerror', error => errors.push(error.name))
    const button = (name) => page.getByRole('button', { name, exact: true })
    const emoji = button('Chọn emoji')
    const panel = page.getByRole('region', { name: 'Bộ chọn emoji' })
    const editor = page.getByRole('textbox', { name: 'Tin nhắn', exact: true })
    await page.goto(fixture.url)
    await page.getByLabel('Tên đăng nhập').fill(fixture.accounts[0].username)
    await page.locator('#password').fill(fixture.accounts[0].password)
    await button('Đăng nhập').click()
    await page.locator('.directory-rows .conversation').filter({ hasText: fixture.group }).click()
    await editor.waitFor()
    for (const theme of ['light', 'dark']) {
      await page.evaluate(theme => localStorage.setItem('securechat-theme', theme), theme)
      await page.reload()
      await editor.fill('Tiếng Việt trên nhiều dòng\ndòng thứ hai\ndòng thứ ba')
      for (const [width, height] of viewports.filter(([w]) => hasTouch ? w < 681 : w > 680)) {
        stage = `${theme} ${width}x${height}`
        await page.setViewportSize({ width, height })
        await page.locator('.timeline-frame').waitFor()
        await emoji.waitFor()
        const closed = await measure(page)
        await emoji.click()
        await panel.waitFor()
        const opened = await measure(page)
        notes.push({ stage, hasTouch, closed, opened })
        if (width === 390 || width === 1366) {
          await page.screenshot({ path: join(fixture.emojiScreenshots, `${suffix}-${fixture.browser}-${theme}-${width}.png`) })
        }
        if (!fixture.recordOverflow) {
          assert.ok(opened.width <= opened.client, stage)
          for (const selector of main) {
            for (const axis of ['x','y','width','height']) assert.ok(Math.abs(closed.map[selector].rect[axis]
              - opened.map[selector].rect[axis]) < 2, `${stage}: ${selector} ${axis}`)
          }
          assert.equal(opened.map['.emoji-picker-panel'].position, 'fixed')
          const bounds = opened.map['.emoji-picker-panel'].rect
          assert.ok(bounds.left >= opened.visual.x && bounds.right <= opened.visual.x + opened.visual.width + 1, stage)
          assert.ok(bounds.top >= opened.visual.y && bounds.bottom <= opened.visual.y + opened.visual.height + 1, stage)
        }
        await page.keyboard.press('Escape')
        await panel.waitFor({ state: 'hidden' })
      }
    }
    if (!fixture.recordOverflow && !hasTouch) {
      for (const zoom of [80, 90, 100, 110, 125, 150]) {
        stage = `effective CSS viewport at ${zoom}% zoom`
        await page.setViewportSize({ width: Math.floor(1366 * 100 / zoom), height: Math.floor(768 * 100 / zoom) })
        await emoji.click()
        await panel.waitFor()
        const result = await measure(page)
        const bounds = result.map['.emoji-picker-panel'].rect
        assert.ok(result.width <= result.client && bounds.right <= result.visual.width)
        await emoji.click()
      }
      stage = 'outside close and group info'
      const info = page.locator('.chat-info summary')
      await info.click()
      await emoji.click()
      await panel.waitFor()
      const result = await measure(page)
      assert.ok(result.width <= result.client)
      await page.keyboard.press('Escape')
      await panel.waitFor({ state: 'hidden' })
      await page.setViewportSize({ width: 1366, height: 768 })
      await editor.fill('Fixture chuyển tiếp')
      await button('Gửi tin nhắn').click()
      const message = page.locator('.message').filter({ hasText: 'Fixture chuyển tiếp' }).first()
      await message.click({ button: 'right' })
      await button('Chuyển tiếp').click()
      stage = 'forward selection and compact check'
      const forward = page.getByRole('dialog', { name: 'Chuyển tiếp tin nhắn' })
      assert.equal(await forward.getByRole('button', { name: 'Chuyển tiếp', exact: true }).isDisabled(), true)
      await forward.getByRole('checkbox').filter({ hasText: fixture.accounts[1].label }).click()
      const check = await forward.locator('.selection-row-check').first().boundingBox()
      assert.ok(check.width >= 18 && check.width <= 22)
      await page.screenshot({ path: join(fixture.emojiScreenshots, `candidate-${fixture.browser}-forward.png`) })
      await forward.getByRole('button', { name: 'Chuyển tiếp (1)' }).click()
      await forward.waitFor({ state: 'hidden' })
      const menu = page.getByLabel('Menu tài khoản', { exact: true })
      stage = 'profile and device settings'
      await menu.click()
      await button('Hồ sơ cá nhân').click()
      const profile = page.getByRole('dialog', {name:'Hồ sơ cá nhân'})
      await profile.getByLabel('Giới thiệu').fill('Hồ sơ tổng hợp')
      await profile.getByRole('button', { name:'Lưu hồ sơ' }).click()
      await profile.getByRole('status').filter({hasText:'Đã lưu.'}).waitFor()
      await page.screenshot({ path: join(fixture.emojiScreenshots, `candidate-${fixture.browser}-profile.png`) })
      await profile.getByRole('button', { name:'Đóng', exact:true }).click()
      await menu.click()
      await button('Thiết bị đăng nhập').click()
      const devices = page.getByRole('dialog', {name:'Thiết bị đăng nhập'})
      await devices.getByText('Thiết bị hiện tại', {exact:false}).waitFor()
      await page.screenshot({ path: join(fixture.emojiScreenshots, `candidate-${fixture.browser}-devices.png`) })
      await devices.getByRole('button', { name:'Đóng', exact:true }).click()
      stage = 'manual app lock, wrong PIN and account recovery'
      await menu.click()
      await button('Khóa ứng dụng').click()
      const lock = page.getByRole('dialog', {name:'Khóa ứng dụng'})
      await lock.getByLabel('Mật khẩu tài khoản').fill(fixture.accounts[0].password)
      await lock.getByLabel('Mã khóa mới').fill('574829')
      await lock.getByLabel('Nhập lại mã khóa').fill('574829')
      await lock.getByRole('button', { name:'Lưu khóa' }).click()
      await lock.getByRole('button', {name:'Khóa ngay'}).click()
      await page.getByRole('heading', {name:'Ứng dụng đã khóa'}).waitFor()
      assert.equal(await page.locator('.workspace').count(), 0)
      await page.screenshot({ path: join(fixture.emojiScreenshots, `candidate-${fixture.browser}-locked.png`) })
      await page.getByLabel('Mã khóa ứng dụng').fill('652173')
      await button('Mở khóa').click()
      await page.getByRole('alert').filter({hasText:'Mã khóa không đúng'}).waitFor()
      await button('Quên mã khóa').click()
      await page.getByLabel('Mật khẩu tài khoản').fill(fixture.accounts[0].password)
      await button('Xác thực và tắt khóa').click()
      await page.locator('.workspace').waitFor()
    }
    if (!fixture.recordOverflow && hasTouch) {
      stage = 'caret insertion, repeat, category and no send'
      await page.setViewportSize({ width: 390, height: 844 })
      await editor.fill('Tiếng Việt')
      await editor.evaluate(field => field.setSelectionRange(5, 5))
      await emoji.tap()
      await button('Cử chỉ').tap()
      await page.getByLabel('Tìm emoji').fill('lập trình viên')
      await button('lập trình viên technologist').tap()
      await button('lập trình viên technologist').tap()
      assert.equal(await editor.inputValue(), 'Tiếng👩🏽‍💻👩🏽‍💻 Việt')
      await button('Gửi tin nhắn').tap()
      await panel.waitFor({ state: 'hidden' })
      await page.locator('.message-list').getByText('Tiếng👩🏽‍💻👩🏽‍💻 Việt', {exact:true}).waitFor()
      for (let index = 0; index < 30; index++) {
        await emoji.tap()
        await panel.waitFor()
        await emoji.tap()
        await panel.waitFor({ state: 'hidden' })
      }
    }
    await context.close()
  }
  assert.deepEqual(errors, [])
  console.log(fixture.recordOverflow ? 'Baseline layout captured' : 'PASS emoji viewport, themes, portal, caret, Unicode, category and 30 cycles.')
} catch (error) {
  console.error(`FAIL emoji layout: ${stage}`, error.message)
  process.exitCode = 1
} finally {
  writeFileSync(join(fixture.emojiScreenshots, `${suffix}-${fixture.browser}.json`), JSON.stringify(notes, null, 2))
  await browser.close()
}
