import { expect, test } from '@playwright/test'
const pin = 'as_of=2026-11-28T00%3A00%3A00Z&supplier_id=677'
test.beforeEach(async ({ page }) => {
  page.on('pageerror', error => { throw error })
})

test('sidebar activates real supplier catalogue discovery and live summary counts', async ({ page, request }) => {
  await page.goto('/territory?' + pin)
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Lead Discovery', exact: true }).click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Lead Discovery')
  await expect(page.getByLabel('Lead supplier')).toHaveValue('677')
  await expect(page.locator('.lead-result').first()).toBeVisible()
  const asOf = new URL(page.url()).searchParams.get('as_of')!
  const response = await request.get('http://127.0.0.1:8002/api/leads/overview?' + new URLSearchParams({ supplier_id: '677', as_of: asOf }))
  expect(response.ok()).toBeTruthy()
  await expect(page.locator('.lead-metrics article').first().locator('strong')).toHaveText(String((await response.json()).metrics.relevant_companies))
  await expect(page.getByLabel('Lead products').locator('option')).toHaveCount(13)
  await expect(page.getByText('PLANNED · NOT YET IMPLEMENTED')).toHaveCount(0)
  await page.reload(); await expect(page.locator('.lead-result').first()).toBeVisible()
})

test('supplier changes reset incompatible catalogue selections and use actual offerings', async ({ page }) => {
  await page.goto('/leads?' + pin + '&product_ids=1083')
  await expect(page.locator('.lead-result').first()).toBeVisible()
  await page.getByLabel('Lead supplier').selectOption('680')
  await expect(page.getByLabel('Lead products').locator('option')).toHaveCount(12)
  expect(new URL(page.url()).searchParams.getAll('product_ids')).toEqual([])
  await expect(page.getByLabel('Lead products').locator('option[value="1083"]')).toHaveCount(0)
  await expect(page.locator('.lead-result').first()).toBeVisible()
})

test('multiple product and category selections use the catalogue union', async ({ page }) => {
  await page.goto('/leads?' + pin)
  await page.getByLabel('Lead products').selectOption(['97', '1083'])
  await expect(page.locator('.lead-result').first()).toBeVisible()
  expect(new URL(page.url()).searchParams.getAll('product_ids')).toEqual(['97', '1083'])
  await expect(page.locator('.lead-help')).toContainText('2 catalogue products selected')
  await page.getByLabel('Lead categories').selectOption(['Sensors'])
  await expect(page.locator('.lead-result').first()).toBeVisible()
  expect(new URL(page.url()).searchParams.getAll('categories')).toEqual(['Sensors'])
})

test('geographic industry filters and empty searches are truthful', async ({ page }) => {
  await page.goto('/leads?' + pin)
  await page.getByLabel('Lead state', { exact: true }).selectOption('IN-STATE-LGD-33')
  await page.getByLabel('Lead city', { exact: true }).selectOption('IN-CITY-Q1352')
  await page.getByLabel('Lead industry').selectOption('Drones')
  await expect(page.locator('.lead-result').first()).toContainText('Chennai')
  await page.getByLabel('Search discovered companies').fill('no-such-fictional-account')
  await page.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'No accounts match this selection' })).toBeVisible()
  await expect(page.locator('.lead-metrics article').first().locator('strong')).toHaveText('0')
})

test('selected lead explains inferred requirements and opens existing scoped evidence', async ({ page }) => {
  await page.goto('/leads?' + pin + '&lead=17')
  const panel = page.getByTestId('lead-inspection')
  await expect(panel.getByRole('heading', { name: 'Fictional Demo Skyloom Drone Systems' })).toBeVisible()
  await expect(panel).toContainText('inferred category fit')
  const evidence = panel.locator('.lead-evidence-list button').first()
  await expect(evidence).toBeVisible(); await evidence.click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await expect(page.getByRole('dialog')).toContainText('Account #17')
  await page.keyboard.press('Escape'); await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(evidence).toBeFocused()
})

test('overlapping relationships and insufficient support are clearly distinguished', async ({ page }) => {
  await page.goto('/leads?' + pin + '&lead=65')
  const panel = page.getByTestId('lead-inspection')
  await expect(panel).toContainText('Existing completed customer')
  await expect(panel).toContainText('Also buys from other suppliers')
  await page.getByLabel('Lead relationship').selectOption('insufficient_evidence')
  await expect(page.getByLabel('Lead population')).toHaveValue('all')
  await expect(page.getByTestId('lead-inspection')).toHaveCount(0)
  await expect(page.locator('.lead-result').first()).toContainText('Insufficient selected-product support')
})

test('pagination sorting and account territory links preserve scope and reference', async ({ page }) => {
  await page.goto('/leads?' + pin)
  await page.getByLabel('Lead sort').selectOption('name')
  await expect(page.locator('.lead-result').first()).toBeVisible()
  const name = await page.locator('.lead-company-name').first().textContent()
  await page.getByRole('button', { name: 'Next', exact: true }).click()
  await expect(page.locator('.lead-pagination')).toContainText('Page 2')
  await expect(page.locator('.lead-company-name').first()).not.toHaveText(name!)
  await page.locator('.lead-result').first().getByRole('button', { name: 'Inspect account' }).click()
  const nav = page.getByRole('navigation', { name: 'Selected lead workspaces' })
  await expect(nav.getByRole('link', { name: 'Territory Atlas' })).toHaveAttribute('href', /supplier_id=677/)
  await expect(nav.getByRole('link', { name: 'Knowledge Graph' })).toHaveAttribute('href', /tab=graph/)
  await nav.getByRole('link', { name: 'Trajectory Intelligence' }).click()
  await expect(page).toHaveURL(/tab=trajectory/)
  expect(Date.parse(new URL(page.url()).searchParams.get('as_of')!)).toBe(Date.parse('2026-11-28T00:00:00Z'))
})

test('historical reference changes remove future observations and selected detail', async ({ page }) => {
  await page.goto('/leads?' + pin + '&lead=17')
  await expect(page.getByTestId('lead-inspection')).toBeVisible()
  await page.getByLabel('Lead reference UTC').fill('2020-01-01T00:00')
  await page.getByRole('button', { name: 'Apply reference', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'No accounts match this selection' })).toBeVisible()
  await expect(page.getByTestId('lead-inspection')).toHaveCount(0)
})

test('rapid supplier changes cannot display a late prior response', async ({ page, request }) => {
  await page.route('**/api/leads/overview?*', async route => {
    const response = await route.fetch()
    if (new URL(route.request().url()).searchParams.get('supplier_id') === '677') await new Promise(resolve => setTimeout(resolve, 900))
    try { await route.fulfill({ response }) } catch { /* superseded request was aborted */ }
  })
  await page.goto('/leads?' + pin)
  await page.getByLabel('Lead supplier').selectOption('680')
  await page.getByLabel('Lead supplier').selectOption('693')
  await expect(page.locator('.lead-result').first()).toBeVisible()
  await page.waitForTimeout(1000)
  const response = await request.get('http://127.0.0.1:8002/api/leads/overview?as_of=2026-11-28T00:00:00Z&supplier_id=693')
  await expect(page.locator('.lead-metrics article').first().locator('strong')).toHaveText(String((await response.json()).metrics.relevant_companies))
  await expect(page.getByLabel('Lead supplier')).toHaveValue('693')
})

test('request failures retry with real data and supplier changes dismiss old evidence', async ({ page }) => {
  let fail = true
  await page.route('**/api/leads?*', async route => {
    if (fail) { fail = false; await route.fulfill({ status: 503, json: { detail: 'Temporarily unavailable' } }) }
    else await route.continue()
  })
  await page.goto('/leads?' + pin)
  await expect(page.getByRole('alert')).toContainText('Temporarily unavailable')
  await page.getByRole('button', { name: /try again/i }).click()
  await expect(page.locator('.lead-result').first()).toBeVisible()
  await page.goto('/leads?' + pin + '&lead=17')
  await page.getByTestId('lead-inspection').locator('.lead-evidence-list button').first().click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await page.keyboard.press('Escape')
  await page.getByLabel('Lead supplier').selectOption('680')
  await expect(page.getByTestId('lead-inspection')).toHaveCount(0)
})

test('mobile discovery and selected inspection fit the viewport', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/leads?' + pin + '&lead=17')
  await expect(page.getByTestId('lead-inspection')).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})
