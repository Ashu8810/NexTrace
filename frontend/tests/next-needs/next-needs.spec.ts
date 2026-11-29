import { expect, test } from '@playwright/test'
const ref = '2026-11-28T00:00:00Z'
const pin = 'as_of=' + encodeURIComponent(ref)
const base = '/next-need?company_id=1&' + pin
const focused = base + '&product_ids=97&product=97'
test.beforeEach(async ({ page }) => { page.on('pageerror', error => { throw error }) })

test('standalone company search loads actual account and product summaries', async ({ page, request }) => {
  await page.goto('/next-need?' + pin)
  await expect(page.getByRole('heading', { name: 'Choose an existing account' })).toBeVisible()
  await page.getByLabel('Search next-need companies').fill('RoboTech')
  await page.getByLabel('Next-need company', { exact: true }).selectOption('1')
  await expect(page.locator('.need-account-summary')).toContainText('Fictional Demo RoboTech Industries')
  const r = await request.get('http://127.0.0.1:8002/api/companies/1/next-needs/overview?' + pin)
  expect(r.ok()).toBeTruthy()
  await expect(page.locator('.need-metrics article').first().locator('strong')).toHaveText(String((await r.json()).metrics.products_with_support))
  await expect(page.getByText('PLANNED · NOT YET IMPLEMENTED')).toHaveCount(0)
  await page.reload(); await expect(page.locator('.lead-result').first()).toBeVisible()
})

test('searchable checkbox product selection and supplier catalogue reset are functional', async ({ page }) => {
  await page.goto(base)
  await page.getByText('Products · All available', { exact: true }).click()
  await page.getByLabel('Search products', { exact: true }).fill('robot arm')
  const product = page.getByRole('checkbox', { name: 'Select products 6-axis educational robot arm', exact: true })
  await product.click()
  await expect(product).toBeChecked()
  await expect(page).toHaveURL(/product_ids=97/)
  await page.getByLabel('Next-need supplier').selectOption('677')
  await page.getByText('Products · All available', { exact: true }).click()
  await expect(page.getByRole('checkbox', { name: /^Select products / })).toHaveCount(13)
  expect(new URL(page.url()).searchParams.getAll('product_ids')).toEqual([])
  await page.getByLabel('Next-need supplier').selectOption('680')
  await page.getByText('Products · All available', { exact: true }).click()
  await expect(page.getByRole('checkbox', { name: /^Select products / })).toHaveCount(12)
})

test('selected product exposes reasons purchase context and distinct sales action origin', async ({ page }) => {
  await page.goto(focused)
  const panel = page.getByTestId('next-need-inspection')
  await expect(panel.getByRole('heading', { name: '6-axis educational robot arm', exact: true })).toBeVisible()
  await expect(panel).toContainText('Observed purchase context')
  await expect(panel).toContainText('No reorder date is predicted')
  await expect(panel.locator('.need-action')).toContainText(/STORED SUGGESTION|REVIEW GUIDANCE/)
  await expect(panel).toContainText('Public catalogue specifications')
})

test('revision table preserves exact recordings methods and historical classifications', async ({ page }) => {
  await page.goto(focused)
  await page.getByRole('button', { name: 'Revision history', exact: true }).click()
  const history = page.getByTestId('next-need-history')
  await expect(history.getByRole('table')).toBeVisible()
  await expect(history).toContainText('Recorded after reference')
  await expect(history).toContainText('Not retained — comparisons are not assumed equivalent')
  await expect(history).toContainText('Legacy · supplier unattributed')
  await expect(history).toContainText('low')
})

test('existing evidence inspector uses the selected company and reference', async ({ page }) => {
  await page.goto(focused)
  await page.getByRole('button', { name: 'Evidence', exact: true }).click()
  const button = page.getByTestId('next-need-inspection').locator('.lead-evidence-list button').first()
  await button.click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await expect(page.getByRole('dialog')).toContainText('Account #1')
  await page.keyboard.press('Escape'); await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(button).toBeFocused()
})

test('later recordings can be hidden without inventing an applicable score', async ({ page }) => {
  await page.goto(focused)
  await page.getByLabel('Next-need recording scope').selectOption('at_or_before_reference')
  await page.locator('.lead-result').first().getByRole('button', { name: 'Inspect product' }).click()
  await page.getByRole('button', { name: 'Revision history', exact: true }).click()
  await expect(page.getByTestId('next-need-history')).toContainText('No retained revisions in this recording filter')
  await expect(page.getByTestId('next-need-history')).toContainText('No applicable retained score at this reference')
})

test('applicable project products remain visible independently of score', async ({ page, request }) => {
  const response = await request.get('http://127.0.0.1:8002/api/companies/17/next-needs?' + pin + '&page_size=100')
  const rows = (await response.json()).items
  const product = rows.find((r: { applicable_requirement_count: number }) => r.applicable_requirement_count > 0)
  expect(product).toBeTruthy()
  await page.goto('/next-need?company_id=17&' + pin + '&product=' + product.id)
  const panel = page.getByTestId('next-need-inspection')
  await expect(panel).toContainText('Applicable requirement')
  await expect(panel).toContainText('inferred category match')
})

test('account brief and opportunities open the company and precise product context', async ({ page }) => {
  await page.goto('/accounts/1?' + pin)
  await page.getByRole('link', { name: 'Open Next-Need Intelligence', exact: false }).click()
  await expect(page.getByLabel('Next-need company', { exact: true })).toHaveValue('1')
  expect(Date.parse(new URL(page.url()).searchParams.get('as_of')!)).toBe(Date.parse(ref))
  await page.goto('/accounts/1?tab=opportunities&' + pin)
  await page.locator('.opportunity-record').first().getByRole('link', { name: 'Review product in Next-Need Intelligence' }).click()
  await expect(page.getByTestId('next-need-inspection')).toBeVisible()
  expect(new URL(page.url()).searchParams.getAll('product_ids')).toHaveLength(1)
})

test('lead discovery carries supplier catalogue and company into Next-Need', async ({ page }) => {
  await page.goto('/leads?supplier_id=677&lead=17&' + pin)
  await page.getByRole('navigation', { name: 'Selected lead workspaces' }).getByRole('link', { name: 'Next-Need Intelligence' }).click()
  await expect(page.getByLabel('Next-need company', { exact: true })).toHaveValue('17')
  await expect(page.getByLabel('Next-need supplier')).toHaveValue('677')
  expect(new URL(page.url()).searchParams.getAll('product_ids')).toHaveLength(13)
  await expect(page.locator('.lead-result').first()).toBeVisible()
})

test('trajectory future and territory account links preserve company and pin', async ({ page }) => {
  await page.goto('/accounts/1?tab=trajectory&t_view=future&' + pin)
  await page.locator('.trajectory-workspace').getByRole('link', { name: 'Open Next-Need Intelligence', exact: false }).click()
  await expect(page.getByLabel('Next-need company', { exact: true })).toHaveValue('1')
  await page.goto('/territory?supplier_id=677&q=Skyloom&' + pin)
  await page.getByRole('link', { name: 'Product needs', exact: false }).click()
  await expect(page.getByLabel('Next-need company', { exact: true })).toHaveValue('17')
  await expect(page.getByLabel('Next-need supplier')).toHaveValue('677')
})

test('rapid account and supplier changes discard older responses and product detail', async ({ page, request }) => {
  await page.route('**/api/companies/1/next-needs/overview?*', async route => {
    const response = await route.fetch(); await new Promise(resolve => setTimeout(resolve, 900))
    try { await route.fulfill({ response }) } catch { /* superseded by a newer account */ }
  })
  await page.goto(focused)
  await page.getByLabel('Next-need company', { exact: true }).selectOption('17')
  await page.getByLabel('Next-need supplier').selectOption('680')
  await expect(page.locator('.lead-result').first()).toBeVisible()
  await page.waitForTimeout(1000)
  await expect(page.getByTestId('next-need-inspection')).toHaveCount(0)
  const response = await request.get('http://127.0.0.1:8002/api/companies/17/next-needs/overview?' + pin + '&supplier_id=680')
  await expect(page.locator('.need-metrics article').first().locator('strong')).toHaveText(String((await response.json()).metrics.products_with_support))
})

test('historical references and sparse accounts have truthful empty and review states', async ({ page }) => {
  await page.goto(base)
  await page.getByLabel('Next-need reference UTC').fill('2020-01-01T00:00')
  await page.getByRole('button', { name: 'Apply reference', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'No supported products match this selection' })).toBeVisible()
  await page.goto('/next-need?company_id=49&' + pin)
  await expect(page.getByRole('heading', { name: 'No supported products match this selection' })).toBeVisible()
  await page.getByLabel('Next-need population').selectOption('all')
  await expect(page.locator('.lead-result').first()).toContainText('Insufficient supporting context')
})

test('errors retry and mobile product inspection fits viewport', async ({ page }) => {
  let fail = true
  await page.route('**/api/companies/1/next-needs?*', async route => {
    if (fail) { fail = false; await route.fulfill({ status: 503, json: { detail: 'Temporarily unavailable' } }) }
    else await route.continue()
  })
  await page.goto(base)
  await expect(page.getByRole('alert')).toContainText('Temporarily unavailable')
  await page.getByRole('button', { name: /try again/i }).click()
  await expect(page.locator('.lead-result').first()).toBeVisible()
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(focused)
  await expect(page.getByTestId('next-need-inspection')).toBeVisible()
  await page.getByRole('button', { name: 'Revision history', exact: true }).click()
  await expect(page.getByTestId('next-need-history').getByRole('table')).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})

test('invalid company and reference URLs render explicit errors without page exceptions', async ({ page }) => {
  await page.goto('/next-need?company_id=invalid&' + pin)
  await expect(page.getByRole('alert')).toBeVisible()
  await page.getByRole('button', { name: 'Reset selection', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Choose an existing account' })).toBeVisible()
  await page.goto('/next-need?company_id=1&as_of=not-a-date')
  await expect(page.getByRole('alert')).toBeVisible()
})
