import { readFileSync } from 'node:fs'
import { chromium, expect } from '@playwright/test'

const { username, password, task, trip_id, recovery } = JSON.parse(readFileSync(0, 'utf8'))
const base = 'http://127.0.0.1:18080'
const browser = await chromium.launch({ executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE })
try {
  const page = await browser.newPage()
  await page.route(/^https?:/, route => new URL(route.request().url()).origin === base ? route.continue() : route.abort())
  await page.goto(base + '/login')
  await page.getByPlaceholder('用户名', { exact: true }).fill(username)
  await page.getByPlaceholder('密码', { exact: true }).fill(password)
  await page.getByRole('button', { name: '登 录' }).click()
  await page.waitForURL(url => url.pathname !== '/login')
  await page.goto(base + '/history?tab=tasks')
  const row = page.getByTestId(`task-${task}`)
  const all = page.getByText('全部任务', { exact: true })
  await all.click()
  const summary = row.getByTestId('task-recovery')
  await expect(summary).toContainText('已复用有效草稿')
  await expect(summary).toContainText(`有效路线复用 ${recovery.routes_reused}`)
  await expect(summary).toContainText(`供应商发起 ${recovery.provider_dispatches}`)
  const original = await summary.innerText()
  const loaded = page.waitForResponse(response => new URL(response.url()).pathname === `/api/history/${trip_id}`)
  await row.getByRole('button', { name: '查看结果' }).click()
  expect((await loaded).ok()).toBe(true)
  await page.waitForURL(/\/result/)
  await expect(page.getByRole('button', { name: /行程执行/ })).toBeVisible()
  await page.goto(base + '/history?tab=tasks')
  await all.click()
  await expect(summary).toHaveText(original, { useInnerText: true })
  console.log('Browser read the saved trip and matched the recovery summary after reopening History.')
} finally {
  await browser.close()
}
