import assert from 'node:assert/strict'
import { test } from 'node:test'
import { writeFile } from 'node:fs/promises'

const frontend = process.env.NEXTRACE_FRONTEND_URL || 'http://localhost:5173'
async function source(path) {
  const response = await fetch(`${frontend}/src/${path}.ts`)
  assert.equal(response.status, 200)
  return (await response.text()).replace(/\/\/# sourceMappingURL=.*$/m, '')
}
const dataUrl = (value) => `data:text/javascript;base64,${Buffer.from(value).toString('base64')}`
const clientSource = await source('api/client')
const clientUrl = dataUrl(clientSource)
const typesUrl = dataUrl(await source('api/trajectoryTypes'))
const rewrite = (value) => value.replace(/from\s*["']\/src\/api\/client\.ts["']/g, `from '${clientUrl}'`).replace(/from\s*["']\/src\/api\/trajectoryTypes\.ts["']/g, `from '${typesUrl}'`)
const api = await import(dataUrl(rewrite(await source('api/trajectoryIntelligence'))))
const query = await import(dataUrl(rewrite(await source('lib/trajectoryQuery'))))
const client = await import(clientUrl)
const { money } = await import(dataUrl(await source('lib/accountFormat')))
const brief = await client.apiRequest('/companies/1/brief')
const pin = brief.as_of
const overview = await api.getTrajectoryOverview('1', pin)
const metadata = await api.getTrajectoryMetadata('1', pin)

test('trajectory clients integrate all five real GET endpoints and 58-schema shapes', async () => {
  const timeline = await api.getTrajectoryTimeline('1', pin)
  const signals = await api.getTrajectorySignals('1', pin)
  const opportunities = await api.getTrajectoryOpportunities('1', pin)
  for (const response of [overview, metadata, timeline, signals, opportunities]) {
    assert.equal(response.company_id, '1'); assert.equal(response.as_of, pin)
    assert.equal(response.reference_mode, 'explicit')
  }
  assert.equal(overview.past.purchases.completed_value_paise, '9315000')
  assert.equal(overview.past.purchases.completed_order_count, 3)
  assert.equal(overview.past.activity.event_count, 12)
  assert.equal(timeline.timeline.total, overview.past.timeline_item_count)
  assert.equal(metadata.event_kinds.length, 17)
  assert.equal(signals.requirements.total, 5)
  assert.equal(opportunities.revisions.total, 19)
  assert.equal(metadata.comparison_supported, false)
})

test('aware query strings preserve exact IDs, repeated filters and inclusive ranges', async () => {
  const encoded = new URLSearchParams(api.trajectoryQueryString(pin, { signal_id: '9223372036854775807', event_kinds: ['signal_published', 'signal_discovered'], page: 2 }))
  assert.equal(encoded.get('signal_id'), '9223372036854775807')
  assert.deepEqual(encoded.getAll('event_kinds'), ['signal_published', 'signal_discovered'])
  const signals = await api.getTrajectorySignals('1', pin)
  const first = signals.signals.items[0]
  const filtered = await api.getTrajectoryTimeline('1', pin, { from: first.published_at, to: first.published_at, event_kinds: ['signal_published'], page_size: 100 })
  assert.ok(filtered.timeline.items.length)
  assert.ok(filtered.timeline.items.every((item) => Date.parse(item.occurred_at) === Date.parse(first.published_at)))
  assert.equal(filtered.applied_filters.from_time, filtered.applied_filters.to_time)
})

test('timeline ordering, discriminated details and timestamp meanings come from real records', async () => {
  const pages = await api.getTrajectoryTimeline('1', pin, { page_size: 100 })
  const rest = await api.getTrajectoryTimeline('1', pin, { page: 2, page_size: 100 })
  const items = [...pages.timeline.items, ...rest.timeline.items]
  assert.equal(new Set(items.map((item) => item.id)).size, pages.timeline.total)
  for (let i = 1; i < items.length; i++) {
    const a = items[i - 1], b = items[i]
    assert.ok(Date.parse(a.occurred_at) >= Date.parse(b.occurred_at))
    if (a.occurred_at === b.occurred_at) assert.ok(a.event_kind < b.event_kind || (a.event_kind === b.event_kind && a.id <= b.id))
  }
  const published = items.find((item) => item.event_kind === 'signal_published')
  const discovered = items.find((item) => item.event_kind === 'signal_discovered')
  const revision = items.find((item) => item.event_kind === 'opportunity_revision')
  assert.equal(published.timestamp_meaning, 'published_at')
  assert.equal(discovered.timestamp_meaning, 'discovered_at')
  assert.equal(revision.timestamp_meaning, 'recorded_at')
  assert.notEqual(revision.times.recorded_at, revision.times.evaluation_as_of)
  assert.equal(revision.graph, null)
})

test('signals and requirements use independent pagination; conflicts retain separate eligibility', async () => {
  const first = await api.getTrajectorySignals('1', pin, { page_size: 1, requirement_page_size: 1 })
  const next = await api.getTrajectorySignals('1', pin, { page_size: 1, requirement_page: 2, requirement_page_size: 1 })
  assert.equal(first.signals.items[0].id, next.signals.items[0].id)
  assert.notEqual(first.requirements.items[0].id, next.requirements.items[0].id)
  assert.equal(next.signals.page, 1)
  const actual = await api.getTrajectorySignals('1', pin)
  const conflict = actual.signals.items.find((item) => item.freshness.effective_status === 'conflicting')
  assert.ok(conflict && conflict.freshness.effective_weight > 0)
  assert.equal(conflict.freshness.eligible, false)
  assert.equal(conflict.lifecycle_transition_history_available, false)
})

test('header, revision and suggestion pages remain independent and same-cutoff recordings survive', async () => {
  const first = await api.getTrajectoryOpportunities('1', pin, { page_size: 1, revision_page_size: 1, suggestion_page_size: 1 })
  const next = await api.getTrajectoryOpportunities('1', pin, { page_size: 1, revision_page: 2, revision_page_size: 1, suggestion_page_size: 1 })
  assert.equal(first.opportunities.items[0].id, next.opportunities.items[0].id)
  assert.notEqual(first.revisions.items[0].id, next.revisions.items[0].id)
  assert.equal(next.suggested_customers.page, 1)
  const history = await api.getTrajectoryOpportunities('1', pin, { revision_page_size: 100 })
  const duplicate = history.revisions.items.filter((row) => row.opportunity_id === history.revisions.items[0].opportunity_id)
  assert.ok(duplicate.length > 1)
  assert.equal(new Set(duplicate.map((row) => row.evaluation_as_of)).size, 1)
  assert.equal(new Set(duplicate.map((row) => row.id)).size, duplicate.length)
  assert.ok(duplicate.every((row) => typeof row.current_product.id === 'string' && row.supplier_company_id === null))
})

test('URL adapters preserve independent collections and reset incompatible reference pagination', () => {
  const params = new URLSearchParams({ tab: 'trajectory', t_view: 'future', t_days: '90', t_header_page: '2', t_revision_page: '3', t_suggestion_page: '4', g_depth: '2', purchase_page: '8', g_inspect_node: 'entity:97' })
  const options = query.readEvolutionOptions(params)
  assert.equal(options.page, 2); assert.equal(options.revision_page, 3); assert.equal(options.suggestion_page, 4)
  const next = query.referenceParams(params, pin)
  assert.equal(next.get('t_view'), 'future'); assert.equal(next.get('t_days'), '90'); assert.equal(next.get('g_depth'), '2')
  assert.equal(next.get('reference_mode'), 'explicit')
  assert.ok(!next.has('t_revision_page') && !next.has('purchase_page') && !next.has('g_inspect_node'))
})

test('invalid dates, ranges, enums, pagination and IDs fail safely before transport', () => {
  for (const run of [
    () => api.getTrajectoryOverview('1', '2026-11-28T00:00:00'),
    () => api.getTrajectoryOverview('1', pin, { recent_days: 366 }),
    () => api.getTrajectoryTimeline('1', pin, { page_size: 101 }),
    () => api.getTrajectoryTimeline('1', pin, { from: pin, to: metadata.limits.minimum_query_time }),
    () => api.getTrajectoryTimeline('1', pin, { event_kinds: ['forecast_order'] }),
    () => api.getTrajectoryOpportunities('1', pin, { evaluation_states: ['predicted'] }),
    () => api.assertTrajectoryId('9223372036854775808'),
    () => query.readEvolutionOptions(new URLSearchParams('t_evaluation=predicted')),
  ]) assert.throws(run, (error) => error instanceof client.ApiError && error.status === 422)
})

test('money and transport preserve decimal strings, zero, null and mixed currency semantics', async () => {
  assert.equal(money('9223372036854775807', 'INR'), '₹92,23,37,20,36,85,47,758.07')
  assert.match(money('0', 'INR'), /0\.00/)
  assert.equal(money(null, null), 'Separate currency totals')
  const original = globalThis.fetch
  try {
    globalThis.fetch = async () => new Response(JSON.stringify({ ...overview, company_id: '9223372036854775806', past: { ...overview.past, purchases: { ...overview.past.purchases, completed_value_paise: null, currency: null, by_supplier_and_currency: [{ currency: 'INR', seller_company_id: null, completed_order_count: 1, completed_value_paise: '9223372036854775807' }, { currency: 'USD', seller_company_id: '9223372036854775805', completed_order_count: 1, completed_value_paise: '100' }] } } }))
    const data = await api.getTrajectoryOverview('9223372036854775806', pin)
    assert.equal(data.company_id, '9223372036854775806')
    assert.equal(data.past.purchases.by_supplier_and_currency[0].completed_value_paise, '9223372036854775807')
    assert.equal(data.past.purchases.by_supplier_and_currency[0].seller_company_id, null)
    assert.equal(data.past.purchases.completed_value_paise, null)
  } finally { globalThis.fetch = original }
})

test('trajectory clients retain HTTP error strings, validation arrays and unavailable-account errors', async () => {
  await assert.rejects(api.getTrajectoryOverview('9223372036854775807', pin), (error) => error.status === 404)
  const original = globalThis.fetch
  try {
    globalThis.fetch = async () => new Response(JSON.stringify({ detail: 'Supported work budget exceeded' }), { status: 503 })
    await assert.rejects(api.getTrajectoryMetadata('1', pin), (error) => error.status === 503 && /budget/.test(error.message))
    globalThis.fetch = async () => new Response(JSON.stringify({ detail: [{ loc: ['query', 'from'], msg: 'Aware date required', type: 'value_error' }] }), { status: 422 })
    await assert.rejects(api.getTrajectoryTimeline('1', pin), (error) => error.status === 422 && /Aware date/.test(error.message))
  } finally { globalThis.fetch = original }
})

test('historical references retain future recordings and empty timelines without creating forecasts', async () => {
  const early = metadata.limits.minimum_query_time
  const timeline = await api.getTrajectoryTimeline('1', early)
  const opportunities = await api.getTrajectoryOpportunities('1', early)
  assert.equal(timeline.timeline.total, 0)
  assert.ok(opportunities.revisions.items.every((row) => row.recorded_after_reference && row.evaluation_timing === 'after_reference'))
})

test('all five trajectory clients verify all 28 accounts with actual shared-pin responses', async () => {
  const directory = await client.apiRequest('/companies?page_size=100')
  assert.equal(directory.total, 28); assert.equal(directory.items.length, 28)
  const companies = []
  for (const company of directory.items) {
    const id = String(company.id)
    const [summary, timeline, signals, opportunities, meta] = await Promise.all([
      api.getTrajectoryOverview(id, pin), api.getTrajectoryTimeline(id, pin), api.getTrajectorySignals(id, pin), api.getTrajectoryOpportunities(id, pin), api.getTrajectoryMetadata(id, pin),
    ])
    for (const response of [summary, timeline, signals, opportunities, meta]) { assert.equal(response.company_id, id); assert.equal(response.as_of, pin) }
    assert.equal(summary.past.timeline_item_count, timeline.timeline.total)
    assert.equal(meta.event_kinds.reduce((sum, row) => sum + row.applicable_count, 0), timeline.timeline.total)
    companies.push({ company_id: id, company: company.legal_name, endpoint_checks: 5, timeline_items: timeline.timeline.total, completed_orders: summary.past.purchases.completed_order_count, completed_value_paise: summary.past.purchases.completed_value_paise, activity_events: summary.past.activity.event_count, signal_states: summary.present.signal_freshness_counts, requirements: signals.requirements.total, revisions: opportunities.revisions.total, suggested_customers: opportunities.suggested_customers.total })
  }
  const supplier = companies.find((row) => row.company_id === '677')
  assert.equal(supplier.suggested_customers, 30); assert.equal(supplier.activity_events, 0)
  await writeFile(new URL('../../docs/PHASE_3B_LIVE_TRAJECTORY.json', import.meta.url), JSON.stringify({ captured_at: new Date().toISOString(), as_of: pin, trajectory_endpoint_checks_passed: companies.length * 5, companies }, null, 2) + '\n')
})
