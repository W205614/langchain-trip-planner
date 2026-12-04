import { expect, test } from '@playwright/test'

const pendingKey = 'fixture-generation-key'

test.beforeEach(async ({ page }) => {
  await page.route('**/api/capabilities', route => route.fulfill({ json: { agent: 'available' } }))
  await page.route('**/api/preferences/me', route => route.fulfill({ json: { data: { saved: false } } }))
  await page.route('**/api/auth/me', route => route.fulfill({ json: { username: 'fixture-user' } }))
})

for (const scenario of [
  { title: 'missing task', id: 'missing-task', status: 404, message: '任务不存在，请重新提交规划。' },
  { title: 'rejected submission', id: null, status: 422, message: '行程日期无效，请修改后重试。' },
]) {
  test(`home clears the pending request after a ${scenario.title}`, async ({ page }) => {
    await page.addInitScript(({ id, key }) => {
      if (sessionStorage.getItem('fixtureInitialized')) return
      sessionStorage.setItem('fixtureInitialized', 'true')
      sessionStorage.setItem('access_token', 'fixture-browser-token')
      const body = { city: '杭州' }
      sessionStorage.setItem('pendingTripTask', JSON.stringify({ id, body, fingerprint: JSON.stringify(body), key }))
    }, { id: scenario.id, key: pendingKey })
    let requests = 0
    const url = scenario.id ? `**/api/trip/tasks/${scenario.id}/events` : '**/api/trip/tasks'
    await page.route(url, route => {
      requests++
      return route.fulfill({ status: scenario.status, json: { message: scenario.message } })
    })

    await page.goto('/')
    await expect(page.getByText(scenario.message, { exact: true })).toBeVisible()
    expect(await page.evaluate(() => sessionStorage.getItem('pendingTripTask'))).toBeNull()
    await page.reload()
    await expect(page.getByText(scenario.message, { exact: true })).toHaveCount(0)
    expect(requests).toBe(1)
  })
}

test('refresh after losing the submission response reuses the same idempotency key', async ({ page }) => {
  await page.addInitScript(key => {
    if (sessionStorage.getItem('fixtureInitialized')) return
    sessionStorage.setItem('fixtureInitialized', 'true')
    sessionStorage.setItem('access_token', 'fixture-browser-token')
    const body = { city: '杭州' }
    sessionStorage.setItem('pendingTripTask', JSON.stringify({ id: null, body, fingerprint: JSON.stringify(body), key }))
  }, pendingKey)
  const keys: string[] = []
  await page.route('**/api/trip/tasks', route => {
    keys.push(route.request().headers()['idempotency-key'])
    if (keys.length === 1) return route.abort('connectionreset')
    return route.fulfill({ status: 202, json: { data: { id: 'existing-task' } } })
  })
  await page.route('**/api/trip/tasks/existing-task/events', route => route.fulfill({
    contentType: 'text/event-stream',
    body: 'event: error\ndata: {"message":"后台任务已取消"}\n\n',
  }))

  await page.goto('/')
  await expect(page.getByText(/刷新首页.*任务状态/)).toBeVisible()
  expect(await page.evaluate(() => JSON.parse(sessionStorage.getItem('pendingTripTask')!).key)).toBe(pendingKey)
  await page.reload()
  await expect(page.getByText('后台任务已取消', { exact: true })).toBeVisible()
  expect(keys).toEqual([pendingKey, pendingKey])
  expect(await page.evaluate(() => sessionStorage.getItem('pendingTripTask'))).toBeNull()
})

test('leaving the home page detaches its progress stream and keeps the server task', async ({ page }) => {
  await page.addInitScript(key => {
    sessionStorage.setItem('access_token', 'fixture-browser-token')
    const body = { city: '杭州' }
    sessionStorage.setItem('pendingTripTask', JSON.stringify({ id: 'running-task', body, fingerprint: JSON.stringify(body), key }))
  }, pendingKey)
  await page.route('**/api/history**', route => route.fulfill({ json: { data: [], total: 0 } }))
  let releaseStream!: () => void
  const streamCanFinish = new Promise<void>(resolve => { releaseStream = resolve })
  await page.route('**/api/trip/tasks/running-task/events', async route => {
    await streamCanFinish
    await route.fulfill({ contentType: 'text/event-stream', body: 'event: complete\ndata: {"success":true,"id":7,"data":{}}\n\n' })
  })

  const streamStarted = page.waitForRequest('**/api/trip/tasks/running-task/events')
  await page.goto('/')
  await streamStarted
  const streamDetached = page.waitForEvent('requestfailed', {
    predicate: request => request.url().endsWith('/running-task/events'), timeout: 5000,
  })
  try {
    await page.getByRole('button', { name: /我的行程 · 问答与修改/ }).click()
    await streamDetached
    await expect(page).toHaveURL(/\/history$/)
    expect(await page.evaluate(() => JSON.parse(sessionStorage.getItem('pendingTripTask')!).id)).toBe('running-task')
  } finally {
    releaseStream()
  }
})
