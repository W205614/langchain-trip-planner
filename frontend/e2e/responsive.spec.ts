import { expect, test } from '@playwright/test'

test('mobile home keeps every signed-in navigation action on screen', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.addInitScript(() => {
    sessionStorage.setItem('access_token', 'fixture-browser-token')
    sessionStorage.setItem('username', 'mobile-fixture')
  })
  await page.route('**/api/preferences/me', route => route.fulfill({ json: { success: true, data: { saved: false } } }))
  await page.route('**/api/capabilities', route => route.fulfill({ json: { agent: 'ready', rag: 'disabled', map: 'ready', vision: 'disabled' } }))

  await page.goto('/')
  const actions = page.locator('.top-actions')
  const city = page.getByPlaceholder('例如: 北京', { exact: true })
  await expect(city).toBeInViewport({ ratio: 1 })
  await page.getByRole('button', { name: '杭州', exact: true }).click()
  await expect(city).toHaveValue('杭州')
  const toggle = actions.locator('summary')
  await toggle.focus()
  await page.keyboard.press('Enter')
  const buttons = actions.getByRole('button')
  const expectedActions = [
    '账号安全', '我的数据', '问题反馈', '行程广场', '景点发现', '我的行程',
    '投稿攻略', '旅行资料研究', '退出'
  ]
  await expect(buttons).toHaveCount(expectedActions.length)
  for (const name of expectedActions) {
    await expect(actions.getByRole('button', { name, exact: true })).toBeVisible()
  }
  for (const button of await buttons.all()) {
    const box = await button.boundingBox()
    expect(box).not.toBeNull()
    expect(box!.x).toBeGreaterThanOrEqual(0)
    expect(box!.x + box!.width).toBeLessThanOrEqual(390)
  }
  await page.keyboard.press('Escape')
  await expect(actions.getByRole('button', { name: '我的数据' })).toBeHidden()
  await expect(toggle).toBeFocused()
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})

test('itinerary details fit tablet and phone widths without horizontal clipping', async ({ page }) => {
  await page.addInitScript(() => {
    sessionStorage.setItem('tripPlan', JSON.stringify({
      city: '北京', start_date: '2026-10-01', end_date: '2026-10-01', overall_suggestions: '行程建议',
      constraints: { must_visit: [], avoid: [], daily_minutes: 600 }, weather_info: [], days: [{
        date: '2026-10-01', day_index: 0, description: '故宫一日游', transportation: '步行',
        accommodation: '经济型酒店', attractions: [{ poi_id: 'B0001', name: '故宫博物院',
          location: { longitude: 116.4, latitude: 39.9 }, visit_duration: 180, photos: [] }], meals: []
      }]
    }))
    sessionStorage.setItem('tripQuality', JSON.stringify({ outcome: 'complete', issues: [] }))
  })
  await page.route('**/api/poi/photo/image**', route => route.fulfill({ status: 404 }))

  for (const width of [737, 390]) {
    await page.setViewportSize({ width, height: 844 })
    await page.goto('/result')
    await expect(page.getByText('北京旅行计划')).toBeVisible()
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  }
})
