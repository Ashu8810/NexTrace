import { expect, test } from '@playwright/test'

test('public collection reviews claims before import and links the account', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  let imports = 0
  await page.route('**/api/collection/status', route => route.fulfill({ json: {
    claude_configured: false, live_workspace: true, public_company_count: imports,
  } }))
  await page.route('**/api/collection/preview', route => route.fulfill({ json: {
    token: 'review-token', url: 'https://industrial.test/', provider: 'metadata',
    collected_at: '2026-11-29T10:00:00+00:00', facts: [
      { field: 'name', value: 'Controls Co', quote: 'Controls Co' },
    ],
  } }))
  await page.route('**/api/collection/import', route => {
    imports++
    expect(route.request().headers()['x-nextrace-import']).toBe('1')
    return route.fulfill({ json: { company_id: '1', created: true, fact_count: 1 } })
  })
  await page.goto('/collect')
  await page.getByLabel('Official company website or About page').fill('https://industrial.test/')
  await page.getByRole('button', { name: 'Collect and preview' }).click()
  await expect(page.getByRole('heading', { name: 'Review source claims' })).toBeVisible()
  expect(imports).toBe(0)
  await expect(page.getByRole('option', { name: /Claude/ })).toBeDisabled()
  await page.getByRole('button', { name: 'Import reviewed facts' }).click()
  await expect(page.getByRole('heading', { name: 'Company imported' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Explore graph' })).toHaveAttribute('href', '/accounts/1?tab=graph')
  expect(imports).toBe(1)
  expect(errors).toEqual([])
})

test('collection failure is visible without creating an account', async ({ page }) => {
  await page.route('**/api/collection/status', route => route.fulfill({ json: {
    claude_configured: false, live_workspace: true, public_company_count: 0,
  } }))
  await page.route('**/api/collection/preview', route => route.fulfill({ status: 422,
    json: { detail: 'This website disallows collection at this URL in robots.txt.' } }))
  await page.goto('/collect')
  await page.getByLabel('Official company website or About page').fill('https://industrial.test/')
  await page.getByRole('button', { name: 'Collect and preview' }).click()
  await expect(page.getByRole('alert')).toContainText('disallows collection')
  await expect(page.getByRole('button', { name: 'Import reviewed facts' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Collect and preview' })).toBeEnabled()
})
