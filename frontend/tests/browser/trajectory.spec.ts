import { test as base, expect } from '@playwright/test'
import type { APIRequestContext, Page } from '@playwright/test'
import type { BriefResponse, EvidenceResponse } from '../../src/api/accountTypes'
import type { TimelineItem, TimelineResponse, TrajectoryMetadataResponse, TrajectoryOverviewResponse, OpportunityEvolutionResponse, SignalLifecycleResponse } from '../../src/api/trajectoryTypes'
import type { GraphResponse } from '../../src/api/graphTypes'

const api = 'http://127.0.0.1:8000/api'
const test = base.extend<{ pageExceptions: void }>({
  pageExceptions: [async ({ page }, use) => {
    const errors: string[] = []
    page.on('pageerror', (error) => errors.push(error.message))
    await use()
    expect(errors, 'Unexpected browser exceptions').toEqual([])
  }, { auto: true }],
})
test.use({ viewport: { width: 1440, height: 1000 } })
const workspace = (page: Page) => page.locator('.trajectory-workspace')
async function brief(request: APIRequestContext, companyId = '1'): Promise<BriefResponse> {
  const response = await request.get(`${api}/companies/${companyId}/brief`)
  expect(response.ok()).toBeTruthy()
  return response.json()
}
async function metadata(request: APIRequestContext, companyId: string, asOf: string): Promise<TrajectoryMetadataResponse> {
  const response = await request.get(`${api}/companies/${companyId}/trajectory/metadata`, { params: { as_of: asOf } })
  expect(response.ok()).toBeTruthy(); return response.json()
}
async function timeline(request: APIRequestContext, companyId: string, asOf: string, page = 1): Promise<TimelineResponse> {
  const response = await request.get(`${api}/companies/${companyId}/trajectory/timeline`, { params: { as_of: asOf, page_size: 100, page } })
  expect(response.ok()).toBeTruthy(); return response.json()
}
async function evolution(request: APIRequestContext, companyId: string, asOf: string): Promise<OpportunityEvolutionResponse> {
  const response = await request.get(`${api}/companies/${companyId}/trajectory/opportunities`, { params: { as_of: asOf, revision_page_size: 100 } })
  expect(response.ok()).toBeTruthy(); return response.json()
}
async function signals(request: APIRequestContext, companyId: string, asOf: string): Promise<SignalLifecycleResponse> {
  const response = await request.get(`${api}/companies/${companyId}/trajectory/signals`, { params: { as_of: asOf } })
  expect(response.ok()).toBeTruthy(); return response.json()
}
function accountUrl(companyId: string, asOf: string, view = 'overview', extra: Record<string, string> = {}) {
  return `/accounts/${companyId}?${new URLSearchParams({ tab: 'trajectory', as_of: asOf, reference_mode: 'current', t_view: view, ...extra })}`
}
async function open(page: Page, request: APIRequestContext, view = 'overview', companyId = '1', extra: Record<string, string> = {}) {
  const account = await brief(request, companyId)
  await page.goto(accountUrl(companyId, account.as_of, view, extra))
  await expect(workspace(page).getByRole('heading', { name: 'Trajectory Intelligence', exact: true })).toBeVisible()
  return account
}
async function shot(page: Page, name: string) { await page.screenshot({ path: test.info().outputPath(name), fullPage: false }) }
async function scrollToWorkspace(page: Page) { await workspace(page).evaluate((element) => element.scrollIntoView({ block: 'start' })) }

test('ninth section lazy-loads actual overview and preserves URL history, reference meaning and caches', async ({ page, request }) => {
  const account = await brief(request)
  const hits = { overview: 0, timeline: 0, signals: 0, opportunities: 0 }
  page.on('response', (response) => {
    if (response.status() !== 200) return
    const path = new URL(response.url()).pathname
    if (path.endsWith('/trajectory')) hits.overview++
    if (path.endsWith('/trajectory/timeline')) hits.timeline++
    if (path.endsWith('/trajectory/signals')) hits.signals++
    if (path.endsWith('/trajectory/opportunities')) hits.opportunities++
  })
  await page.goto(`/accounts/1?as_of=${encodeURIComponent(account.as_of)}&reference_mode=current`)
  await expect(page.getByRole('button', { name: 'Open Trajectory Intelligence ↗', exact: true })).toBeVisible()
  expect(hits.overview).toBe(0)
  await page.getByRole('button', { name: 'Open Trajectory Intelligence ↗', exact: true }).click()
  await expect(workspace(page).getByRole('heading', { name: 'Recorded history', exact: true })).toBeVisible()
  await expect(page.locator('.account-tabs button')).toHaveCount(9)
  await expect(page).toHaveURL(/tab=trajectory/)
  await expect(workspace(page)).toContainText('₹93,150.00')
  expect(hits.timeline + hits.signals + hits.opportunities).toBe(0)
  await scrollToWorkspace(page); await shot(page, '01-trajectory-overview.png')
  await workspace(page).getByRole('button', { name: 'Past Recorded history', exact: true }).click()
  await expect(workspace(page).locator('.trajectory-event').first()).toBeVisible()
  const timelineHits = hits.timeline
  await scrollToWorkspace(page); await shot(page, '02-past-perspective.png')
  await page.goBack()
  await expect(workspace(page).getByRole('heading', { name: 'Recorded history', exact: true })).toBeVisible()
  await page.goForward()
  await expect(workspace(page).locator('.trajectory-event').first()).toBeVisible()
  expect(hits.timeline).toBe(timelineHits)
  await page.reload()
  await expect(workspace(page).locator('.trajectory-event').first()).toBeVisible()
  await expect(page.locator('.reference-control')).toContainText('Current reference · pinned on entry')
  expect(new URL(page.url()).searchParams.get('as_of')).toBe(account.as_of)
})

test('inclusive primary-date and event filters preserve backend ordering and genuine empty histories', async ({ page, request }) => {
  const account = await open(page, request, 'past')
  const actual = await timeline(request, '1', account.as_of)
  await expect(workspace(page).locator('.trajectory-event').first()).toBeVisible()
  const displayed = await workspace(page).locator('.trajectory-event').evaluateAll((elements) => elements.map((element) => element.getAttribute('data-event-id')))
  expect(displayed).toEqual(actual.timeline.items.slice(0, 20).map((item) => item.id))
  await workspace(page).getByRole('button', { name: 'Next Timeline page', exact: true }).click()
  await expect(page).toHaveURL(/t_timeline_page=2/)
  await expect.poll(() => workspace(page).locator('.trajectory-event').evaluateAll((elements) => elements.map((element) => element.getAttribute('data-event-id')))).toEqual(actual.timeline.items.slice(20, 40).map((item) => item.id))
  await workspace(page).getByRole('heading', { name: 'Chronological timeline', exact: true }).evaluate((element) => element.scrollIntoView({ block: 'start' }))
  await shot(page, '06-chronological-timeline.png')
  const publication = actual.timeline.items.find((item) => item.event_kind === 'signal_published')!
  await workspace(page).getByLabel('Timeline from UTC', { exact: true }).fill(publication.occurred_at.slice(0, 19))
  await workspace(page).getByLabel('Timeline to UTC', { exact: true }).fill(publication.occurred_at.slice(0, 19))
  await workspace(page).getByRole('button', { name: 'Apply date range', exact: true }).click()
  await workspace(page).getByText(/^Event types ·/).click()
  await workspace(page).getByLabel(/Signal publication/).check()
  await expect(workspace(page).locator('.trajectory-event').first()).toBeVisible()
  await expect.poll(() => workspace(page).locator('.trajectory-event').evaluateAll((elements) => elements.map((element) => element.getAttribute('data-occurred-at')))).toEqual(actual.timeline.items.filter((item) => item.event_kind === 'signal_published' && item.occurred_at === publication.occurred_at).map((item) => item.occurred_at))
  expect(new URL(page.url()).searchParams.get('as_of')).toBe(account.as_of)
  await workspace(page).getByRole('heading', { name: 'Chronological timeline', exact: true }).evaluate((element) => element.scrollIntoView({ block: 'start' }))
  await shot(page, '07-filtered-timeline.png')
  await workspace(page).getByRole('button', { name: 'Reset timeline filters', exact: true }).click()
  const meta = await metadata(request, '1', account.as_of)
  const closure = meta.event_kinds.find((kind) => kind.event_kind === 'requirement_version_closed')!
  await workspace(page).getByLabel(new RegExp(closure.label)).check()
  await expect(workspace(page).getByRole('heading', { name: 'No timeline records available', exact: true })).toBeVisible()
})

test('present windows, conflicting signals and independently paginated requirement versions retain actual clocks', async ({ page, request }) => {
  const account = await open(page, request, 'present')
  await expect(workspace(page).locator('[data-signal-id]').first()).toBeVisible()
  await workspace(page).getByRole('button', { name: '7 days', exact: true }).click()
  await expect(page).toHaveURL(/t_days=7/)
  const response = await request.get(`${api}/companies/1/trajectory`, { params: { as_of: account.as_of, recent_days: 7 } })
  const data: TrajectoryOverviewResponse = await response.json()
  await expect(workspace(page).locator('.trajectory-perspective-context')).toContainText(`${data.present.recent_activity.summary.event_count} recent observed events`)
  await scrollToWorkspace(page); await shot(page, '03-present-perspective.png')
  await expect(workspace(page)).toContainText('No complete lifecycle transition history is persisted')
  const conflict = workspace(page).locator('.trajectory-record.conflicting')
  await expect(conflict).toContainText('Ineligible at this reference')
  await workspace(page).getByLabel('Signals per page', { exact: true }).selectOption('1')
  await workspace(page).getByLabel('Requirements per page', { exact: true }).selectOption('1')
  await expect(workspace(page).locator('[data-requirement-id]')).toHaveCount(1)
  await expect(workspace(page).locator('[data-signal-id]')).toHaveCount(1)
  const firstSignal = await workspace(page).locator('[data-signal-id]').getAttribute('data-signal-id')
  const signalPage = new URL(page.url()).searchParams.get('t_signal_page')
  await workspace(page).getByRole('button', { name: 'Next Requirements page', exact: true }).click()
  await expect(page).toHaveURL(/t_requirement_page=2/)
  await expect(workspace(page).locator('[data-signal-id]')).toHaveAttribute('data-signal-id', firstSignal!)
  expect(new URL(page.url()).searchParams.get('t_signal_page')).toBe(signalPage)
  await expect(workspace(page)).toContainText('Open-ended in latest store')
  await workspace(page).getByRole('heading', { name: /Signal observations ·/ }).evaluate((element) => element.scrollIntoView({ block: 'start' }))
  await shot(page, '09-signals-and-requirements.png')
})

test('future preserves actual same-cutoff recordings, discrete chart points and exact table alternatives', async ({ page, request }) => {
  const account = await open(page, request, 'future')
  await expect(workspace(page).locator('[data-revision-row]').first()).toBeVisible()
  await scrollToWorkspace(page); await shot(page, '04-future-perspective.png')
  await workspace(page).locator('.trajectory-chart').evaluate((element) => element.scrollIntoView({ block: 'start' }))
  await shot(page, '10-revision-visualization.png')
  const history = await evolution(request, '1', account.as_of)
  const target = history.revisions.items[0].opportunity_id
  const same = history.revisions.items.filter((row) => row.opportunity_id === target)
  expect(same.length).toBeGreaterThan(1)
  expect(new Set(same.map((row) => row.evaluation_as_of)).size).toBe(1)
  await workspace(page).getByLabel('Opportunity ID filter', { exact: true }).fill(target)
  await workspace(page).getByRole('button', { name: 'Apply opportunity filter', exact: true }).click()
  await expect(workspace(page).locator('[data-revision-row]')).toHaveCount(same.length)
  await expect(workspace(page).locator('circle[data-revision-id]')).toHaveCount(same.filter((row) => row.score !== null).length)
  await workspace(page).getByLabel('Revision time axis', { exact: true }).selectOption('evaluation')
  await expect(workspace(page).getByRole('img', { name: /scores by evaluation cutoff/ })).toBeVisible()
  await workspace(page).locator('.trajectory-chart').evaluate((element) => element.scrollIntoView({ block: 'start' }))
  await shot(page, '11-same-cutoff-revisions.png')
  await expect(workspace(page)).toContainText('Legacy product recommendations remain supplier unattributed')
  await expect(workspace(page)).toContainText('No interpolation, score deltas')
})

test('shared UTC selector uses metadata bounds, resets incompatible pages and supports reset and history', async ({ page, request }) => {
  const account = await open(page, request, 'past', '1', { purchase_page: '2', t_timeline_page: '2' })
  const meta = await metadata(request, '1', account.as_of)
  const minimum = meta.limits.minimum_query_time!, maximum = meta.limits.maximum_query_time!
  await page.getByRole('button', { name: 'Change reference', exact: true }).click()
  const input = page.getByLabel('Reference date and time (UTC)', { exact: true })
  await expect(input).toHaveAttribute('min', minimum.slice(0, 19))
  await expect(input).toHaveAttribute('max', maximum.slice(0, 19))
  await input.fill('2300-01-01T00:00:00')
  await page.getByRole('button', { name: 'Apply reference', exact: true }).click()
  expect(new URL(page.url()).searchParams.get('as_of')).toBe(account.as_of)
  await input.fill(minimum.slice(0, 19))
  await shot(page, '05-reference-selector.png')
  await page.getByRole('button', { name: 'Apply reference', exact: true }).click()
  await expect(page).toHaveURL(new RegExp(encodeURIComponent(minimum)))
  await expect(workspace(page).getByRole('heading', { name: 'No timeline records available', exact: true })).toBeVisible()
  const params = new URL(page.url()).searchParams
  expect(params.has('purchase_page') || params.has('t_timeline_page')).toBeFalsy()
  await expect(page.locator('.reference-control')).toContainText('Explicit reference')
  await page.getByRole('button', { name: 'Reset reference', exact: true }).click()
  await expect(workspace(page).getByRole('heading', { name: 'Recorded history', exact: true })).toBeVisible()
  expect(new URL(page.url()).searchParams.get('reference_mode')).toBe(account.reference_mode)
  await page.goBack()
  await expect(workspace(page).getByRole('heading', { name: 'No timeline records available', exact: true })).toBeVisible()
})

test('all 17 timeline kinds render their actual discriminated detail shapes and keep private payloads absent', async ({ page, request }) => {
  const account = await brief(request)
  const [meta, first, tail, supplier] = await Promise.all([metadata(request, '1', account.as_of), timeline(request, '1', account.as_of), timeline(request, '1', account.as_of, 2), timeline(request, '677', account.as_of)])
  const all = [...first.timeline.items, ...tail.timeline.items, ...supplier.timeline.items]
  const activity = all.find((item) => item.details.kind === 'activity')!
  const requirement = all.find((item) => item.event_kind === 'requirement_version_started')!
  const samples: TimelineItem[] = meta.event_kinds.map(({ event_kind }) => {
    const actual = all.find((item) => item.event_kind === event_kind)
    let row: TimelineItem
    if (actual) row = actual
    else if (event_kind === 'requirement_version_closed') row = { ...requirement, event_kind, timestamp_meaning: 'valid_to', times: { ...requirement.times, valid_to: requirement.occurred_at } }
    else {
      switch (event_kind) {
        case 'view': case 'search': case 'enquiry': case 'add_to_cart': case 'download': case 'quote_request':
          row = { ...activity, event_kind, details: { kind: 'activity', event_type: event_kind, product: null } }; break
        default: throw new Error(`Missing actual renderer fixture for ${event_kind}`)
      }
    }
    return { ...row, id: `fixture:${event_kind}:${row.entity.id}`, graph: null, evidence: { evidence_ids: [], inspectable_count: 0, unavailable_count: 0, omitted_inspectable_count: 0, note: null } }
  })
  samples.sort((a, b) => b.occurred_at.localeCompare(a.occurred_at) || a.event_kind.localeCompare(b.event_kind) || a.id.localeCompare(b.id))
  await page.route('**/trajectory/timeline?**', async (route) => route.fulfill({ json: { ...first, timeline: { items: samples, page: 1, page_size: 100, total: samples.length, total_pages: 1 }, raw_payload: { source_ip: 'PRIVATE_TRAJECTORY_CANARY' } } }))
  await page.goto(accountUrl('1', account.as_of, 'past', { t_timeline_size: '100' }))
  await expect(workspace(page).locator('.trajectory-event')).toHaveCount(17)
  for (const summary of await workspace(page).locator('.trajectory-event > details > summary').all()) await summary.click()
  await expect(workspace(page)).not.toContainText('Detail discriminator unavailable')
  await expect(workspace(page)).toContainText('No compatible graph reference')
  await expect(workspace(page)).toContainText('its evaluation cutoff is a separate clock')
  await expect(workspace(page)).not.toContainText('PRIVATE_TRAJECTORY_CANARY')
  expect(await workspace(page).locator('.trajectory-event').evaluateAll((elements) => elements.map((element) => element.getAttribute('data-event-id')))).toEqual(samples.map((item) => item.id))
})

test('persisted closed and open requirement fixtures remain validity versions without invented transitions', async ({ page, request }) => {
  const account = await brief(request)
  const actual = await signals(request, '1', account.as_of)
  const original = actual.requirements.items[0]
  const end = new Date(Date.parse(original.valid_from) + 3600000).toISOString()
  await page.route('**/trajectory/signals?**', async (route) => route.fulfill({ json: { ...actual, requirements: { ...actual.requirements, total: 2, total_pages: 1, items: [{ ...original, valid_to: end, version_active_at_reference: false, closed_in_latest_store: true }, { ...original, id: '9007199254740993', valid_from: end, valid_to: null, version_active_at_reference: true, closed_in_latest_store: false }] } } }))
  await page.goto(accountUrl('1', account.as_of, 'present'))
  await expect(workspace(page).locator('[data-requirement-id]')).toHaveCount(2)
  await expect(workspace(page).locator('[data-requirement-id="9007199254740993"]')).toContainText('Open-ended in latest store')
  await expect(workspace(page).locator(`[data-requirement-id="${original.id}"]`)).toContainText(end.replace('T', ' ').replace('.000Z', '') + ' UTC')
  await expect(workspace(page)).toContainText('No complete lifecycle transition history')
  await expect(workspace(page)).toContainText('not a forecast of continued demand')
})

test('three stored opportunity collections paginate independently even during rapid changes', async ({ page, request }) => {
  await open(page, request, 'future', '677')
  await expect(workspace(page).locator('[data-revision-row]').first()).toBeVisible()
  await workspace(page).getByLabel('Headers per page', { exact: true }).selectOption('1')
  await workspace(page).getByLabel('Revisions per page', { exact: true }).selectOption('1')
  await workspace(page).getByLabel('Suggestions per page', { exact: true }).selectOption('1')
  await expect(workspace(page).locator('[data-opportunity-id]')).toHaveCount(1)
  await expect(workspace(page).locator('[data-revision-row]')).toHaveCount(1)
  await expect(workspace(page).locator('.trajectory-suggestions > article')).toHaveCount(1)
  await workspace(page).getByRole('button', { name: 'Next Headers page', exact: true }).click()
  await expect(page).toHaveURL(/t_header_page=2/)
  await workspace(page).getByRole('button', { name: 'Next Revisions page', exact: true }).click()
  await expect(page).toHaveURL(/t_revision_page=2/)
  await workspace(page).getByRole('button', { name: 'Next Suggestions page', exact: true }).click()
  await expect(page).toHaveURL(/t_suggestion_page=2/)
  const params = new URL(page.url()).searchParams
  expect(params.get('t_header_page')).toBe('2'); expect(params.get('t_revision_page')).toBe('2')
  expect(params.get('t_header_size')).toBe('1'); expect(params.get('t_revision_size')).toBe('1'); expect(params.get('t_suggestion_size')).toBe('1')
})

test('missing historical product and score stay unavailable while zero, latest product and timing remain separate', async ({ page, request }) => {
  const account = await brief(request)
  const actual = await evolution(request, '1', account.as_of)
  const missing = actual.revisions.items[0], zero = actual.revisions.items[1]
  await page.route('**/trajectory/opportunities?**', async (route) => route.fulfill({ json: { ...actual, opportunities: { ...actual.opportunities, items: actual.opportunities.items.map((row, index) => index ? row : { ...row, stored_status: 'inactive', evaluation_state: 'inactive', evaluation_timing: 'after_reference', generated_after_reference: true }) }, revisions: { ...actual.revisions, items: actual.revisions.items.map((row, index) => index === 0 ? { ...row, product: null, score: null, confidence: null, reasons: null, reasons_omitted: null, generated_at: null, evaluation_state: 'unknown', evaluation_timing: 'after_reference', recorded_after_reference: true, sales_action: null } : index === 1 ? { ...row, score: 0 } : row) } } }))
  await page.goto(accountUrl('1', account.as_of, 'future'))
  const row = workspace(page).locator(`[data-revision-row="${missing.id}"]`)
  await expect(row).toContainText('Historical product identity unavailable')
  await expect(row).toContainText(`Latest header product: ${missing.current_product.name}`)
  await expect(row).toContainText('Unavailable')
  await expect(row).toContainText('Recorded after reference')
  await expect(workspace(page).locator(`circle[data-revision-id="${missing.id}"]`)).toHaveCount(0)
  await expect(workspace(page).locator(`circle[data-revision-id="${zero.id}"]`)).toHaveAttribute('cy', '180')
  await row.locator('summary').click()
  await expect(row).toContainText('Historical reasons not retained')
  await expect(row).toContainText('No graph record exists for this revision')
  await workspace(page).locator('[data-opportunity-id] > summary').first().click()
  await expect(workspace(page)).toContainText('Generated after the selected reference')
  await expect(workspace(page).locator('[data-opportunity-id]').first()).toContainText('After Reference')
})

test('supplier suggested customers remain public inferred leaves separate from observed relationships', async ({ page, request }) => {
  const account = await open(page, request, 'future', '677')
  const actual = await evolution(request, '677', account.as_of)
  await expect(workspace(page).getByRole('heading', { name: `Stored customer suggestions · ${actual.suggested_customers.total}`, exact: true })).toBeVisible()
  await expect(workspace(page).locator('.trajectory-suggestions')).toContainText(actual.suggested_customers.items[0].related_company.legal_name)
  await expect(workspace(page)).toContainText('public-summary leaves')
  await workspace(page).getByRole('heading', { name: /Stored customer suggestions ·/ }).evaluate((element) => element.scrollIntoView({ block: 'start' }))
  await shot(page, '12-stored-customer-suggestions.png')
  expect(new URL(page.url()).pathname).toBe('/accounts/677')
})

test('trajectory evidence reuses redaction, exact pin, Escape and focus restoration', async ({ page, request }) => {
  const account = await open(page, request, 'past', '1', { t_kind: 'purchase' })
  const event = workspace(page).locator('.trajectory-event').first()
  await event.locator('summary').click()
  await expect(event).toContainText('Stored value')
  await event.evaluate((element) => element.scrollIntoView({ block: 'start' }))
  await shot(page, '08-expanded-event-details.png')
  const [first, rest, response] = await Promise.all([timeline(request, '1', account.as_of), timeline(request, '1', account.as_of, 2), request.get(`${api}/companies/1/evidence`, { params: { as_of: account.as_of, page_size: 100 } })])
  const evidence: EvidenceResponse = await response.json()
  const redacted = new Set(evidence.evidence.items.filter((row) => row.redacted).map((row) => String(row.id)))
  const target = [...first.timeline.items, ...rest.timeline.items].flatMap((item) => item.evidence.evidence_ids.slice(0, 5).map((id) => ({ item, id }))).find(({ id }) => redacted.has(id))!
  expect(target).toBeTruthy()
  await page.goto(accountUrl('1', account.as_of, 'past', { t_kind: target.item.event_kind, t_timeline_size: '100' }))
  const citedEvent = workspace(page).locator(`[data-event-id="${target.item.id}"]`)
  await citedEvent.locator('summary').click()
  const offered = citedEvent.getByRole('button', { name: `Inspect evidence ${target.id}`, exact: true })
  const evidenceName = await offered.getAttribute('aria-label')
  await offered.click()
  const dialog = page.getByRole('dialog', { name: /^Evidence #/ })
  await expect(dialog.locator('.evidence-detail')).toBeVisible()
  await expect(dialog).toContainText('Redacted')
  await shot(page, '13-shared-evidence-inspector.png')
  await page.keyboard.press('Escape')
  await expect(dialog).not.toBeVisible()
  await expect(citedEvent.getByRole('button', { name: evidenceName!, exact: true })).toBeFocused()
  expect(new URL(page.url()).searchParams.get('as_of')).toBe(account.as_of)
})

test('an exact trajectory graph reference outside the loaded radius opens the scoped existing inspector without changing filters', async ({ page, request }) => {
  const account = await brief(request)
  const [first, rest, graphResponse] = await Promise.all([timeline(request, '1', account.as_of), timeline(request, '1', account.as_of, 2), request.get(`${api}/companies/1/graph`, { params: { as_of: account.as_of, max_nodes: 10 } })])
  const graph: GraphResponse = await graphResponse.json()
  const loaded = new Set(graph.nodes.map((node) => node.id))
  const target = [...first.timeline.items, ...rest.timeline.items].find((item) => item.graph?.node_id && !loaded.has(item.graph.node_id))!
  expect(target).toBeTruthy()
  await page.goto(accountUrl('1', account.as_of, 'past', { t_kind: target.event_kind, t_timeline_size: '100', g_nodes: '10' }))
  const event = workspace(page).locator(`[data-event-id="${target.id}"]`)
  await event.locator('summary').click()
  await event.getByRole('button', { name: 'View in constellation · node', exact: true }).click()
  await expect(page).toHaveURL(/tab=graph/)
  await expect(page.locator('.graph-inspector')).toContainText(target.graph!.node_id!)
  await expect(page.getByRole('status').filter({ hasText: 'outside the loaded neighbourhood' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Locate star', exact: true })).toBeDisabled()
  await expect(page.getByLabel('Graph response node limit', { exact: true })).toHaveValue('10')
  expect(new URL(page.url()).searchParams.get('g_nodes')).toBe('10')
  expect(new URL(page.url()).searchParams.get('as_of')).toBe(account.as_of)
  await page.locator('.graph-workspace').evaluate((element) => element.scrollIntoView({ block: 'start' }))
  await shot(page, '14-trajectory-to-constellation.png')
})

test('metadata and timeline failures retry without losing account context and invalid filters are recoverable', async ({ page, request }) => {
  let failMetadata = true, failTimeline = true
  await page.route('**/trajectory/metadata?**', async (route) => failMetadata ? route.fulfill({ status: 503, json: { detail: 'Supported metadata work budget exceeded' } }) : route.continue())
  await page.route('**/trajectory/timeline?**', async (route) => failTimeline ? route.abort() : route.continue())
  await open(page, request, 'past')
  await expect(page.getByRole('heading', { name: 'RoboTech Industries Pvt Ltd', exact: true })).toBeVisible()
  await expect(workspace(page)).toContainText('Supported metadata work budget exceeded')
  failMetadata = false
  await workspace(page).getByRole('button', { name: 'Try again', exact: true }).click()
  await expect(workspace(page)).toContainText('Unable to reach NexTrace')
  failTimeline = false
  await workspace(page).getByRole('button', { name: 'Try again', exact: true }).click()
  await expect(workspace(page).locator('.trajectory-event').first()).toBeVisible()
  const current = new URL(page.url())
  current.searchParams.set('t_kind', 'forecast_order')
  await page.goto(current.toString())
  await expect(workspace(page)).toContainText('Unsupported timeline event type')
  await workspace(page).getByRole('button', { name: 'Reset timeline filters', exact: true }).click()
  await expect(workspace(page).locator('.trajectory-event').first()).toBeVisible()
})

test('a stalled trajectory request times out and retries while the account stays usable', async ({ page, request }) => {
  let release: () => void = () => {}, stalled = true
  const held = new Promise<void>((resolve) => { release = resolve })
  await page.route('**/trajectory/timeline?**', async (route) => { if (stalled) await held; await route.continue().catch(() => {}) })
  try {
    await open(page, request, 'past')
    await expect(workspace(page).getByText('The API took too long to respond. Please try again.', { exact: true })).toBeVisible({ timeout: 20000 })
    await expect(page.getByRole('heading', { name: 'RoboTech Industries Pvt Ltd', exact: true })).toBeVisible()
    stalled = false; release()
    await workspace(page).getByRole('button', { name: 'Try again', exact: true }).click()
    await expect(workspace(page).locator('.trajectory-event').first()).toBeVisible()
  } finally { release() }
})

test('late responses cannot replace a new reference or company and alternate-reference constellation stays pinned', async ({ page, request }) => {
  const account = await brief(request)
  const meta = await metadata(request, '1', account.as_of)
  const early = meta.limits.minimum_query_time!
  let release: () => void = () => {}, seen = false
  const held = new Promise<void>((resolve) => { release = resolve })
  await page.route('**/companies/1/trajectory/timeline?**', async (route) => {
    if (new URL(route.request().url()).searchParams.get('as_of') !== account.as_of) { await route.continue(); return }
    try { const response = await route.fetch(); seen = true; await held; await route.fulfill({ response }) } catch { /* Superseded transport can already be aborted. */ }
  })
  try {
    await page.goto(accountUrl('1', account.as_of, 'past'))
    await expect.poll(() => seen).toBeTruthy()
    await page.goto(accountUrl('1', early, 'past', { reference_mode: 'explicit' }))
    await expect(workspace(page).getByRole('heading', { name: 'No timeline records available', exact: true })).toBeVisible()
    release()
    await expect(workspace(page).locator('.trajectory-event')).toHaveCount(0)
    await workspace(page).getByRole('button', { name: 'Open constellation', exact: true }).click()
    await expect(page.getByTestId('constellation-canvas')).toBeVisible()
    expect(new URL(page.url()).searchParams.get('as_of')).toBe(early)
    await page.locator('.graph-workspace').evaluate((element) => element.scrollIntoView({ block: 'start' }))
    await shot(page, '15-alternate-reference-constellation.png')
    await page.goto(accountUrl('13', account.as_of, 'past'))
    await expect(page.getByRole('heading', { name: 'Torquevale Components Pvt Ltd', exact: true })).toBeVisible()
    await expect(workspace(page).locator('.trajectory-perspective-context')).toContainText('104 recorded timeline items')
  } finally { release() }
})

test('mobile trajectory and UTC controls support keyboard, Escape, focus restoration and viewport containment', async ({ page, request }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await open(page, request)
  await expect(workspace(page).getByRole('heading', { name: 'Recorded history', exact: true })).toBeVisible()
  await scrollToWorkspace(page); await shot(page, '16-mobile-trajectory.png')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy()
  await workspace(page).getByRole('button', { name: 'Past Recorded history', exact: true }).focus()
  await page.keyboard.press('Enter')
  await expect(workspace(page).locator('.trajectory-event').first()).toBeVisible()
  await page.getByRole('button', { name: 'Change reference', exact: true }).click()
  await page.getByLabel('Reference date and time (UTC)', { exact: true }).focus()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: 'Change reference', exact: true })).toBeFocused()
  await expect(page.getByRole('region', { name: 'Reference time selector', exact: true })).not.toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy()
})

test('configured reference origin survives trajectory navigation and refresh while shared requests stay pinned', async ({ page }) => {
  await page.route('**/companies/1/brief?**', async (route) => {
    try {
      const response = await route.fetch()
      const data: BriefResponse = await response.json()
      if (!new URL(route.request().url()).searchParams.has('as_of')) data.reference_mode = 'configured'
      await route.fulfill({ response, json: data })
    } catch { /* React Strict Mode may cancel its first mount. */ }
  })
  await page.goto('/accounts/1?tab=trajectory')
  await expect(workspace(page).getByRole('heading', { name: 'Recorded history', exact: true })).toBeVisible()
  await expect(page.locator('.reference-control')).toContainText('Configured demonstration reference')
  const pin = new URL(page.url()).searchParams.get('as_of')
  const requests: string[] = []
  page.on('request', (request) => { const url = new URL(request.url()); if (url.pathname.includes('/companies/1/trajectory')) requests.push(url.searchParams.get('as_of') ?? '') })
  await workspace(page).getByRole('button', { name: 'Past Recorded history', exact: true }).click()
  await expect(workspace(page).locator('.trajectory-event').first()).toBeVisible()
  await page.reload()
  await expect(workspace(page).locator('.trajectory-event').first()).toBeVisible()
  await expect(page.locator('.reference-control')).toContainText('Configured demonstration reference')
  expect(requests.length).toBeGreaterThan(0)
  expect(requests.every((value) => value === pin)).toBeTruthy()
})

test('trajectory currency buckets, exact large decimal strings and unsafe evidence responses remain explicit', async ({ page, request }) => {
  const account = await brief(request)
  const response = await request.get(`${api}/companies/1/trajectory`, { params: { as_of: account.as_of } })
  const actual: TrajectoryOverviewResponse = await response.json()
  await page.route((url) => url.pathname === '/api/companies/1/trajectory', async (route) => route.fulfill({ json: { ...actual,
    past: { ...actual.past, purchases: { ...actual.past.purchases, completed_value_paise: null, currency: null, by_supplier_and_currency: [{ currency: 'INR', seller_company_id: null, completed_order_count: 1, completed_value_paise: '9223372036854775807' }, { currency: 'USD', seller_company_id: '9223372036854775806', completed_order_count: 1, completed_value_paise: '100' }] } },
    evidence: { evidence_ids: ['9007199254740993'], inspectable_count: 8, unavailable_count: 2, omitted_inspectable_count: 7, note: 'Bounded inspectable preview; restricted IDs are unavailable.' },
  } }))
  await page.route('**/companies/1/evidence?**', async (route) => route.fulfill({ body: '{"company_id":1,"evidence":{"items":[{"id":9007199254740993}],"page":1,"page_size":20,"total":1,"total_pages":1}}', contentType: 'application/json' }))
  await page.goto(accountUrl('1', account.as_of))
  await expect(workspace(page)).toContainText('Separate currency totals')
  await expect(workspace(page)).toContainText('Unattributed seller')
  await expect(workspace(page)).toContainText('Company #9223372036854775806')
  await expect(workspace(page)).toContainText('₹92,23,37,20,36,85,47,758.07')
  await expect(workspace(page)).toContainText('8 inspectable · 2 unavailable · 7 omitted from preview')
  await workspace(page).getByRole('button', { name: 'Inspect evidence 9007199254740993', exact: true }).click()
  await expect(page.getByRole('dialog')).toContainText('integer outside JavaScript’s safe range')
  await expect(page.getByRole('dialog').locator('.evidence-detail')).toHaveCount(0)
})

test('sparse accounts and alternative signal states agree with live overview totals', async ({ page, request }) => {
  for (const companyId of ['680', '687', '693']) {
    const account = await brief(request, companyId)
    const response = await request.get(`${api}/companies/${companyId}/trajectory`, { params: { as_of: account.as_of } })
    const actual: TrajectoryOverviewResponse = await response.json()
    await page.goto(accountUrl(companyId, account.as_of, 'present'))
    await expect(page.getByRole('heading', { name: actual.company.legal_name, exact: true })).toBeVisible()
    await expect(workspace(page).locator('.trajectory-perspective-context')).toContainText(`${actual.present.signal_count} signals`)
    await expect(workspace(page).locator('[data-signal-id]').first()).toBeVisible()
    const visibleStates = await workspace(page).locator('[data-signal-id] .badge').allTextContents()
    for (const state of actual.present.signal_freshness_counts) expect(visibleStates.some((value) => value.toLowerCase() === state.state.replaceAll('_', ' '))).toBeTruthy()
  }
})
