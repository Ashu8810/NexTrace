import { expect, test } from '@playwright/test'
import type { APIRequestContext, Page } from '@playwright/test'
import type {
  BriefResponse,
  EvidenceResponse,
  IdentityResponse,
  OpportunitiesResponse,
  PurchasesResponse,
  SignalsResponse,
} from '../../src/api/accountTypes'

const api = 'http://127.0.0.1:8000/api/companies'
async function brief(request: APIRequestContext): Promise<BriefResponse> {
  return (await request.get(`${api}/1/brief`)).json()
}
async function open(page: Page, tab = 'brief') {
  await page.goto(`/accounts/1?tab=${tab}`)
  await expect(page.locator('.account-tabs')).toBeVisible()
  await expect(
    page.locator('.account-tabs button[aria-current="page"]'),
  ).toHaveText(tab === 'signals' ? 'Business Signals' : new RegExp(tab, 'i'))
}
function section(page: Page) {
  return page.locator('.account-content > div:not([hidden])')
}
let errors: string[] = []
test.beforeEach(async ({ page }) => {
  errors = []
  page.on('pageerror', (error) => errors.push(error.message))
})
test.afterEach(() => expect(errors).toEqual([]))

test('all seven URL sections, history, direct links, refresh and lazy requests', async ({
  page,
}) => {
  const consoleErrors: string[] = []
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text())
  })
  const endpoints = new Set<string>()
  page.on('request', (request) => {
    const match = new URL(request.url()).pathname.match(/\/companies\/1\/(\w+)/)
    if (match) endpoints.add(match[1])
  })
  await open(page)
  await expect(page.locator('#contacts')).toBeVisible()
  expect([...endpoints]).toEqual(['brief'])
  await page.screenshot({
    path: test.info().outputPath('brief-desktop.png'),
    fullPage: true,
  })
  for (const tab of [
    'Purchases',
    'Activity',
    'Business Signals',
    'Identity',
    'Opportunities',
    'Evidence',
  ]) {
    await page
      .getByRole('navigation', { name: 'Account intelligence sections' })
      .getByRole('button', { name: tab, exact: true })
      .click()
    await expect(
      page.locator('.account-tabs button[aria-current="page"]'),
    ).toHaveText(tab)
    await expect(section(page).getByRole('heading').first()).toBeVisible()
  }
  expect(endpoints.size).toBe(7)
  await page.reload()
  await expect(
    section(page).getByRole('heading', { name: /Evidence explorer/ }),
  ).toBeVisible()
  expect(consoleErrors).toEqual([])
  await page.goBack()
  await expect(
    section(page).getByRole('heading', { name: /Stored opportunities/ }),
  ).toBeVisible()
  await page.goForward()
  await expect(
    section(page).getByRole('heading', { name: /Evidence explorer/ }),
  ).toBeVisible()
})

test('real purchase totals, precise INR, order expansion and paginated history', async ({
  page,
  request,
}) => {
  const actual: PurchasesResponse = await (
    await request.get(`${api}/1/purchases`)
  ).json()
  expect(actual.summary.completed_value_paise).toBe(9315000)
  expect(actual.summary.completed_order_count).toBe(3)
  await open(page, 'purchases')
  await expect(
    section(page).getByText('₹93,150.00', { exact: true }).first(),
  ).toBeVisible()
  const order = actual.orders.items[0]
  await section(page)
    .getByRole('button', { name: `Expand ${order.order_number}` })
    .click()
  await expect(
    section(page).getByRole('heading', { name: 'Order line items' }),
  ).toBeVisible()
  await expect(
    section(page).getByText(order.items[0].product.sku, { exact: true }),
  ).toBeVisible()
  await section(page).getByRole('button', { name: 'Next orders page' }).click()
  await expect(page).toHaveURL(/purchase_page=2/)
  await expect(
    section(page).getByRole('navigation', { name: 'orders pagination' }),
  ).toContainText('Page 2 of 2')
  await expect(
    section(page).getByText(actual.orders.items[2].order_number, {
      exact: true,
    }),
  ).toBeVisible()
  await page.evaluate(() => window.scrollTo(0, 0))
  await page.screenshot({
    path: test.info().outputPath('purchases-desktop.png'),
    fullPage: true,
  })
})

test('activity events and sessions paginate independently', async ({
  page,
}) => {
  await open(page, 'activity')
  await expect(section(page).locator('.activity-timeline > li')).toHaveCount(5)
  await section(page).getByRole('button', { name: 'Next events page' }).click()
  await expect(
    section(page).getByRole('navigation', { name: 'events pagination' }),
  ).toContainText('Page 2 of 3')
  const events = await section(page).locator('.activity-timeline').textContent()
  await section(page)
    .getByRole('button', { name: 'Next sessions page' })
    .click()
  await expect(
    section(page).getByRole('navigation', { name: 'sessions pagination' }),
  ).toContainText('Page 2 of 2')
  await expect(section(page).locator('.activity-timeline')).toHaveText(
    events || '',
  )
  await expect(page).toHaveURL(/event_page=2.*session_page=2/)
})

test('effective conflict and eligibility, synthetic source and project requirements', async ({
  page,
  request,
}) => {
  const data: SignalsResponse = await (
    await request.get(`${api}/1/signals`)
  ).json()
  expect(
    data.signals.items.some(
      (signal) =>
        signal.freshness.effective_status === 'conflicting' &&
        !signal.freshness.eligible,
    ),
  ).toBeTruthy()
  await open(page, 'signals')
  const conflict = section(page)
    .locator('.signal-record')
    .filter({ hasText: data.signals.items[0].title })
  await expect(conflict.getByText('Conflicting', { exact: true })).toBeVisible()
  await expect(
    conflict.locator('.inline-badges').getByText('Ineligible', { exact: true }),
  ).toBeVisible()
  await expect(
    conflict.getByText('Fictional / synthetic source', { exact: true }),
  ).toBeVisible()
  expect(await section(page).locator('a[href^="javascript:"]').count()).toBe(0)
  const withRequirements = data.signals.items.find(
    (signal) => signal.requirements.length,
  )
  expect(withRequirements).toBeTruthy()
  const record = section(page)
    .locator('.signal-record')
    .filter({ hasText: withRequirements?.title })
  await record.getByText(/Project requirements \(/).click()
  await expect(
    record.getByText(withRequirements!.requirements[0].requirement_text, {
      exact: true,
    }),
  ).toBeVisible()
  await expect(
    record.getByText(
      /Category matches are not confirmed technical compatibility/,
    ),
  ).toBeVisible()
  await page.evaluate(() => window.scrollTo(0, 0))
  await page.screenshot({
    path: test.info().outputPath('signals-desktop.png'),
    fullPage: true,
  })
})

test('identity source links and unresolved candidates stay separate; match reasons paginate', async ({
  page,
  request,
}) => {
  const data: IdentityResponse = await (
    await request.get(`${api}/1/identity`)
  ).json()
  expect(data.unresolved_candidates.length).toBeGreaterThan(0)
  await open(page, 'identity')
  const candidates = section(page)
    .locator('section')
    .filter({
      has: page.getByRole('heading', { name: /Unresolved candidates/ }),
    })
  await expect(
    candidates.getByText(data.unresolved_candidates[0].name!, { exact: true }),
  ).toBeVisible()
  await expect(
    candidates.getByText(/these are not confirmed aliases/),
  ).toBeVisible()
  await section(page).locator('.identity-match summary').first().click()
  await expect(
    section(page).getByText('Matching rule', { exact: true }).first(),
  ).toBeVisible()
  await expect(
    section(page)
      .getByRole('heading', { name: 'Stored component weights' })
      .first(),
  ).toBeVisible()
  await section(page)
    .getByRole('button', { name: 'Next identity matches page' })
    .click()
  await expect(
    section(page).getByRole('navigation', {
      name: 'identity matches pagination',
    }),
  ).toContainText('Page 2')
})

test('historical opportunities keep legacy supplier scope, explanations and revision dates', async ({
  page,
  request,
}) => {
  const data: OpportunitiesResponse = await (
    await request.get(`${api}/1/opportunities`)
  ).json()
  expect(data.opportunities.items[0].freshness_status).toBe(
    'historical_evaluation',
  )
  await open(page, 'opportunities')
  await expect(
    section(page).getByText('Historical Evaluation', { exact: true }).first(),
  ).toBeVisible()
  await expect(
    section(page).getByText('Not Current', { exact: true }).first(),
  ).toBeVisible()
  await expect(
    section(page)
      .getByText('Legacy recommendation — supplier unattributed.', {
        exact: true,
      })
      .first(),
  ).toBeVisible()
  await section(page)
    .getByText(`Explain recommendation #${data.opportunities.items[0].id}`, {
      exact: true,
    })
    .click()
  await expect(
    section(page).getByRole('heading', { name: 'Stored score components' }),
  ).toBeVisible()
  await expect(
    section(page).getByText('Recorded', { exact: true }).first(),
  ).toBeVisible()
})

test('evidence inspector uses the pinned context, redacts, traps focus, closes on Escape and restores focus', async ({
  page,
  request,
}) => {
  const data: EvidenceResponse = await (
    await request.get(`${api}/1/evidence?page_size=100`)
  ).json()
  const redacted = data.evidence.items.find((item) => item.redacted)!
  await open(page, 'evidence')
  const button = section(page).getByRole('button', {
    name: `Inspect evidence ${redacted.id}`,
  })
  await button.click()
  const dialog = page.getByRole('dialog')
  await expect(
    dialog.getByRole('heading', { name: `Evidence #${redacted.id}` }),
  ).toBeVisible()
  await expect(dialog.getByText(/Value or explanation withheld/)).toBeVisible()
  await expect(
    dialog.getByRole('button', { name: 'Close evidence inspector' }),
  ).toBeFocused()
  await page.keyboard.press('Shift+Tab')
  expect(
    await page.evaluate(
      () => document.activeElement?.closest('dialog') !== null,
    ),
  ).toBeTruthy()
  await page.evaluate(() => window.scrollTo(0, 0))
  await page.screenshot({
    path: test.info().outputPath('evidence-desktop.png'),
    fullPage: false,
  })
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
  await expect(button).toBeFocused()
})

test('all detailed requests share the brief reference; reset obtains a new reference', async ({
  page,
}) => {
  const refs: string[] = []
  page.on('request', (request) => {
    const url = new URL(request.url())
    if (
      /\/companies\/1\/(purchases|activity|signals|identity|opportunities|evidence)$/.test(
        url.pathname,
      )
    )
      refs.push(url.searchParams.get('as_of') || '')
  })
  await open(page, 'purchases')
  const pinned = new URL(page.url()).searchParams.get('as_of')
  expect(pinned).toMatch(/Z$/)
  for (const name of [
    'Activity',
    'Business Signals',
    'Identity',
    'Opportunities',
    'Evidence',
  ]) {
    await page
      .locator('.account-tabs')
      .getByRole('button', { name, exact: true })
      .click()
    await expect(
      page.locator('.account-tabs button[aria-current="page"]'),
    ).toHaveText(name)
    await expect(section(page).getByRole('heading').first()).toBeVisible()
  }
  await section(page)
    .getByRole('button', { name: /Inspect evidence/ })
    .first()
    .click()
  await expect(
    page.getByRole('dialog').locator('.evidence-detail'),
  ).toBeVisible()
  expect(refs.length).toBeGreaterThanOrEqual(7)
  expect(refs.every((ref) => ref === pinned)).toBeTruthy()
  await page.keyboard.press('Escape')
  await page.getByRole('button', { name: 'Reset reference' }).click()
  await expect(page.locator('.account-tabs')).toBeVisible()
  await expect(page.locator('.reference-control')).toContainText(
    'Current reference',
  )
  expect(new URL(page.url()).searchParams.get('reference_mode')).toBe('current')
})

test('explicit historical reference is labelled and rejects naive timestamps', async ({
  page,
  request,
}) => {
  const actual = await brief(request)
  const cutoff = new Date(
    Date.parse(actual.as_of) - 365 * 86400000,
  ).toISOString()
  await page.goto(
    `/accounts/1?tab=purchases&as_of=${encodeURIComponent(cutoff)}`,
  )
  await expect(page.locator('.reference-control')).toContainText(
    'Explicit reference',
  )
  await expect(
    section(page).getByRole('heading', { name: 'No orders available' }),
  ).toBeVisible()
  await page.goto('/accounts/1?as_of=2026-11-26T00%3A00%3A00')
  await expect(page.getByRole('alert')).toContainText('timezone-aware')
})

test('failed section retries without discarding the account header; unknown evidence stays empty', async ({
  page,
}) => {
  let fail = true
  await page.route('**/api/companies/1/signals?**', async (route) =>
    fail
      ? route.fulfill({
          status: 503,
          json: { detail: 'The database is currently unavailable.' },
        })
      : route.continue(),
  )
  await open(page, 'signals')
  await expect(section(page).getByRole('alert')).toContainText(
    'database is currently unavailable',
  )
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(
    'RoboTech Industries Pvt Ltd',
  )
  fail = false
  await section(page).getByRole('button', { name: 'Try again' }).click()
  await expect(section(page).locator('.signal-record')).toHaveCount(2)
  await page.route('**/api/companies/1/evidence?**', async (route) => {
    const response = await route.fetch()
    const data: EvidenceResponse = await response.json()
    await route.fulfill({
      response,
      json: {
        ...data,
        evidence: { ...data.evidence, items: [], total: 0, total_pages: 0 },
      },
    })
  })
  await section(page)
    .getByRole('button', { name: /Inspect evidence/ })
    .first()
    .click()
  await expect(
    page.getByRole('dialog').getByRole('heading', {
      name: 'No evidence in this account context available',
    }),
  ).toBeVisible()
})

test('network failure is retryable and a delayed tab response cannot replace the active section', async ({
  page,
}) => {
  let fail = true
  await page.route('**/api/companies/1/purchases?**', (route) =>
    fail ? route.abort('connectionrefused') : route.continue(),
  )
  await open(page, 'purchases')
  await expect(section(page).getByRole('alert')).toContainText(
    'Unable to reach NexTrace',
  )
  fail = false
  await section(page).getByRole('button', { name: 'Try again' }).click()
  await expect(
    section(page).getByRole('heading', { name: 'Order history' }),
  ).toBeVisible()
  let release!: () => void
  const held = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.route('**/api/companies/1/activity?**', async (route) => {
    await held
    await route.continue().catch(() => {})
  })
  await page
    .locator('.account-tabs')
    .getByRole('button', { name: 'Activity', exact: true })
    .click()
  await page
    .locator('.account-tabs')
    .getByRole('button', { name: 'Business Signals', exact: true })
    .click()
  release()
  await expect(
    section(page).getByRole('heading', {
      name: 'Business signals · 2',
      exact: true,
    }),
  ).toBeVisible()
  await expect(
    section(page).getByRole('heading', { name: 'Activity timeline' }),
  ).toHaveCount(0)
})

test('mixed currency aggregates, null sellers, fractional amounts and cancelled orders are explicit', async ({
  page,
}) => {
  await page.route('**/api/companies/1/purchases?**', async (route) => {
    const response = await route.fetch()
    const data: PurchasesResponse = await response.json()
    data.summary.completed_value_paise = null
    data.summary.currency = null
    data.summary.by_supplier_and_currency.push({
      currency: 'USD',
      seller_company_id: null,
      completed_order_count: 1,
      completed_value_paise: 12345,
    })
    data.orders.items[0].seller = null
    data.orders.items[0].currency = 'INR'
    data.orders.items[0].total_paise = 12345
    data.orders.items[0].status = 'cancelled'
    await route.fulfill({ response, json: data })
  })
  await open(page, 'purchases')
  await expect(
    section(page).getByText(/Multiple currencies are present/),
  ).toBeVisible()
  await expect(
    section(page).getByText('₹123.45', { exact: true }),
  ).toBeVisible()
  await expect(
    section(page).getByText('Cancelled', { exact: true }),
  ).toBeVisible()
  await expect(
    section(page).getByText('Unattributed', { exact: true }).first(),
  ).toBeVisible()
})

test('mobile sections, long names, scrolling tables and evidence drawer fit the viewport', async ({
  page,
}) => {
  await page.route('**/api/companies/1/brief?**', async (route) => {
    const response = await route.fetch()
    const data: BriefResponse = await response.json()
    data.company.legal_name =
      'Industrial Research and Advanced Automation Manufacturing Corporation '.repeat(
        3,
      )
    await route.fulfill({ response, json: data })
  })
  await page.setViewportSize({ width: 390, height: 844 })
  await open(page, 'purchases')
  await expect(
    section(page).getByRole('heading', { name: 'Order history' }),
  ).toBeVisible()
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy()
  await page.evaluate(() => window.scrollTo(0, 0))
  await page.screenshot({
    path: test.info().outputPath('purchases-mobile.png'),
    fullPage: true,
  })
  await page
    .locator('.account-tabs')
    .getByRole('button', { name: 'Evidence', exact: true })
    .click()
  await section(page)
    .getByRole('button', { name: /Inspect evidence/ })
    .first()
    .click()
  await expect(
    page.getByRole('dialog').locator('.evidence-detail'),
  ).toBeVisible()
  expect(
    await page
      .getByRole('dialog')
      .evaluate((el) => el.scrollWidth <= innerWidth),
  ).toBeTruthy()
  await page.evaluate(() => window.scrollTo(0, 0))
  await page.screenshot({
    path: test.info().outputPath('evidence-mobile.png'),
    fullPage: false,
  })
})

test('configured reference meaning survives explicit pinning, refresh and section caching', async ({
  page,
}) => {
  await page.route('**/api/companies/1/brief?**', async (route) => {
    const response = await route.fetch()
    const data: BriefResponse = await response.json()
    if (!new URL(route.request().url()).searchParams.has('as_of'))
      data.reference_mode = 'configured'
    await route.fulfill({ response, json: data })
  })
  let purchases = 0
  page.on('request', (request) => {
    if (new URL(request.url()).pathname.endsWith('/1/purchases')) purchases++
  })
  await open(page, 'purchases')
  await expect(
    section(page).getByRole('heading', { name: 'Order history' }),
  ).toBeVisible()
  const initialPurchaseRequests = purchases
  await expect(page.locator('.reference-control')).toContainText(
    'Configured demonstration reference',
  )
  await page
    .locator('.account-tabs')
    .getByRole('button', { name: 'Activity', exact: true })
    .click()
  await expect(
    section(page).getByRole('heading', { name: 'Activity timeline' }),
  ).toBeVisible()
  await page
    .locator('.account-tabs')
    .getByRole('button', { name: 'Purchases', exact: true })
    .click()
  await expect(
    section(page).getByRole('heading', { name: 'Order history' }),
  ).toBeVisible()
  // Strict Mode cancels its first mount request; returning to the loaded tab
  // must reuse the successful response without starting another request.
  expect(purchases).toBe(initialPurchaseRequests)
  await page.reload()
  await expect(page.locator('.reference-control')).toContainText(
    'Configured demonstration reference',
  )
})

test('empty collections and nullable dates render across all detailed sections', async ({
  page,
  request,
}) => {
  const actual = await brief(request)
  const cutoff = new Date(
    Date.parse(actual.as_of) - 3650 * 86400000,
  ).toISOString()
  await page.goto(
    `/accounts/1?tab=activity&as_of=${encodeURIComponent(cutoff)}`,
  )
  await expect(
    section(page).getByRole('heading', {
      name: 'No activity events available',
    }),
  ).toBeVisible()
  await expect(
    section(page).getByRole('heading', {
      name: 'No browsing sessions available',
    }),
  ).toBeVisible()
  await page
    .locator('.account-tabs')
    .getByRole('button', { name: 'Business Signals', exact: true })
    .click()
  await expect(
    section(page).getByRole('heading', {
      name: 'No business signals available',
    }),
  ).toBeVisible()
  await page
    .locator('.account-tabs')
    .getByRole('button', { name: 'Evidence', exact: true })
    .click()
  await expect(
    section(page).getByRole('heading', {
      name: 'No account evidence available',
    }),
  ).toBeVisible()
  await page.route('**/api/companies/1/opportunities?**', async (route) => {
    const response = await route.fetch()
    const data: OpportunitiesResponse = await response.json()
    data.opportunities = {
      ...data.opportunities,
      total: 0,
      total_pages: 0,
      items: [],
    }
    await route.fulfill({ response, json: data })
  })
  await page
    .locator('.account-tabs')
    .getByRole('button', { name: 'Opportunities', exact: true })
    .click()
  await expect(
    section(page).getByRole('heading', {
      name: 'No stored opportunities available',
    }),
  ).toBeVisible()
})

test('switching company or reference discards old evidence and delayed account responses', async ({
  page,
  request,
}) => {
  await open(page, 'evidence')
  await section(page)
    .getByRole('button', { name: /Inspect evidence/ })
    .first()
    .click()
  await expect(
    page.getByRole('dialog').locator('.evidence-detail'),
  ).toBeVisible()
  const directory = await (await request.get(`${api}?page_size=2`)).json()
  const other = directory.items.find((item: { id: number }) => item.id !== 1)
  await page.goto(`/accounts/${other.id}?tab=evidence`)
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(
    other.legal_name,
  )
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(
    section(page).getByRole('heading', { name: /Evidence explorer/ }),
  ).toBeVisible()
  let release!: () => void
  let seen = false
  const held = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.route('**/api/companies/1/purchases?**', async (route) => {
    seen = true
    await held
    await route.continue().catch(() => {})
  })
  await open(page, 'purchases')
  await expect.poll(() => seen).toBeTruthy()
  await page.getByRole('link', { name: 'Back to account directory' }).click()
  await page
    .locator('.company-link')
    .filter({ hasText: other.legal_name })
    .click()
  await page
    .locator('.account-tabs')
    .getByRole('button', { name: 'Purchases', exact: true })
    .click()
  release()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(
    other.legal_name,
  )
  await expect(
    section(page).getByRole('heading', { name: 'Purchase summary' }),
  ).toBeVisible()
  await expect(
    page.getByText('RoboTech Industries Pvt Ltd', { exact: true }),
  ).toHaveCount(0)
})

test('evidence failures retry and never expose redacted canaries', async ({
  page,
}) => {
  let fault = true
  await page.route('**/api/companies/1/evidence?**', async (route) => {
    const url = new URL(route.request().url())
    if (!url.searchParams.has('evidence_id')) return route.continue()
    if (fault) return route.abort('connectionrefused')
    const response = await route.fetch()
    const data: EvidenceResponse = await response.json()
    for (const item of data.evidence.items) {
      item.redacted = true
      item.value = 'PRIVATE-VALUE-CANARY'
      item.explanation = 'PRIVATE-EXPLANATION-CANARY'
    }
    return route.fulfill({ response, json: data })
  })
  await open(page, 'evidence')
  await section(page)
    .getByRole('button', { name: /Inspect evidence/ })
    .first()
    .click()
  await expect(page.getByRole('dialog').getByRole('alert')).toBeVisible()
  fault = false
  await page
    .getByRole('dialog')
    .getByRole('button', { name: 'Try again' })
    .click()
  await expect(
    page.getByRole('dialog').getByText(/Value or explanation withheld/),
  ).toBeVisible()
  await expect(page.getByText('PRIVATE-VALUE-CANARY')).toHaveCount(0)
  await expect(page.getByText('PRIVATE-EXPLANATION-CANARY')).toHaveCount(0)
})

test('a stalled section request times out while the account header remains usable', async ({
  page,
}) => {
  let release!: () => void
  const held = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.route('**/api/companies/1/signals?**', async (route) => {
    await held
    await route.abort().catch(() => {})
  })
  await open(page, 'signals')
  try {
    await expect(section(page).getByRole('alert')).toContainText(
      'took too long',
      { timeout: 20000 },
    )
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(
      'RoboTech Industries Pvt Ltd',
    )
  } finally {
    release()
  }
})
