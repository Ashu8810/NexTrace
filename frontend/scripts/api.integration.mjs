import assert from 'node:assert/strict'
import { test } from 'node:test'

// Run the actual Vite-transformed frontend request utility against live FastAPI.
// Both development servers must be running. No data or responses are mocked.
const frontend =
  process.env.NEXTRACE_FRONTEND_URL ||
  process.env.NEXTRACK_FRONTEND_URL || // Compatibility with the previous test-script override.
  'http://localhost:5173'
const transformed = await fetch(`${frontend}/src/api/client.ts`)
assert.equal(
  transformed.status,
  200,
  'The Vite development server must be running',
)
const source = (await transformed.text()).replace(
  /\/\/# sourceMappingURL=.*$/m,
  '',
)
const api = await import(
  `data:text/javascript;base64,${Buffer.from(source).toString('base64')}`
)

test('health and frontend-origin CORS', async () => {
  const health = await api.getHealth()
  assert.equal(health.status, 'ok')
  assert.equal(health.database, 'connected')
  const document = await (
    await fetch(`${api.API_BASE_URL.replace(/\/api$/, '')}/openapi.json`)
  ).json()
  assert.equal(health.version, document.info.version)
  assert.equal(
    document.info.title,
    'NexTrace — Industrial Opportunity Intelligence',
  )
  const response = await fetch(`${api.API_BASE_URL}/health`, {
    headers: { Origin: frontend },
  })
  assert.equal(response.headers.get('access-control-allow-origin'), frontend)
})

test('company listing and actual response fields', async () => {
  const result = await api.getCompanies({ pageSize: 10 })
  assert.equal(result.page, 1)
  assert.equal(result.page_size, 10)
  assert.equal(typeof result.total, 'number')
  assert.ok(result.items.length <= 10)
  for (const company of result.items) {
    assert.equal(typeof company.id, 'number')
    assert.equal(typeof company.legal_name, 'string')
    assert.equal(typeof company.identity_confidence, 'number')
    assert.equal(typeof company.verification_status, 'string')
  }
})

test('search uses a name from the real directory', async () => {
  const { items } = await api.getCompanies({ pageSize: 1 })
  assert.ok(
    items.length,
    'This integration check needs the existing populated database',
  )
  const result = await api.getCompanies({
    q: items[0].legal_name,
    pageSize: 100,
  })
  assert.ok(result.items.some((company) => company.id === items[0].id))
})

test('pagination returns distinct pages and consistent totals', async () => {
  const first = await api.getCompanies({ pageSize: 1 })
  assert.ok(first.total > 1, 'This check needs at least two existing accounts')
  const second = await api.getCompanies({ page: 2, pageSize: 1 })
  assert.equal(second.page, 2)
  assert.equal(first.total, second.total)
  assert.notEqual(first.items[0].id, second.items[0].id)
})

test('detail preserves actual identity relationships', async () => {
  const { items } = await api.getCompanies({ pageSize: 1 })
  const company = await api.getCompany(String(items[0].id))
  assert.equal(company.legal_name, items[0].legal_name)
  for (const key of ['identifiers', 'locations', 'contacts']) {
    assert.ok(Array.isArray(company[key]))
    assert.ok(company[key].every((record) => record.company_id === company.id))
  }
})

test('unmatched searches and out-of-range pages are empty', async () => {
  assert.equal(
    (await api.getCompanies({ q: 'zzzz-nextrace-no-such-account' })).total,
    0,
  )
  assert.deepEqual((await api.getCompanies({ page: 2147483647 })).items, [])
})

test('unknown and malformed IDs become structured frontend errors', async () => {
  await assert.rejects(
    api.getCompany('9223372036854775807'),
    (error) =>
      error instanceof api.ApiError &&
      error.status === 404 &&
      error.message === 'Company not found',
  )
  await assert.rejects(
    api.getCompany('invalid-id'),
    (error) =>
      error instanceof api.ApiError &&
      error.status === 422 &&
      error.message.length > 0,
  )
})

test('cancelled requests can be ignored during navigation', async () => {
  const controller = new AbortController()
  controller.abort()
  await assert.rejects(api.getCompanies({}, controller.signal), {
    name: 'AbortError',
  })
})

const accountSource = (
  await (await fetch(`${frontend}/src/api/accountIntelligence.ts`)).text()
)
  .replace(
    /from\s*["']\/src\/api\/client\.ts["']/g,
    `from 'data:text/javascript;base64,${Buffer.from(source).toString('base64')}'`,
  )
  .replace(/\/\/# sourceMappingURL=.*$/m, '')
const account = await import(
  `data:text/javascript;base64,${Buffer.from(accountSource).toString('base64')}`
)
let reference

test('brief client matches the actual seven-endpoint contract and returns backend totals', async () => {
  reference = await account.getBrief('1')
  assert.equal(reference.company.legal_name, 'RoboTech Industries Pvt Ltd')
  assert.equal(reference.purchase_summary.completed_value_paise, 9315000)
  assert.equal(reference.purchase_summary.completed_order_count, 3)
  assert.equal(reference.activity_summary.event_count, 12)
  assert.ok(reference.as_of.endsWith('Z'))
  assert.equal(reference.business_signals.total, 2)
  const document = await (
    await fetch(`${api.API_BASE_URL.replace(/\/api$/, '')}/openapi.json`)
  ).json()
  for (const suffix of [
    'brief',
    'purchases',
    'activity',
    'signals',
    'identity',
    'opportunities',
    'evidence',
  ]) {
    const route = document.paths[`/api/companies/{company_id}/${suffix}`].get
    for (const status of ['200', '404', '422', '503'])
      assert.ok(route.responses[status])
  }
})

for (const [method, collection] of [
  ['getPurchases', 'orders'],
  ['getActivity', 'events'],
  ['getSignals', 'signals'],
  ['getIdentity', 'matches'],
  ['getOpportunities', 'opportunities'],
  ['getEvidence', 'evidence'],
]) {
  test(`${method} uses the exact pinned reference, actual fields and pagination`, async () => {
    const query = {
      as_of: reference.as_of,
      page: 1,
      page_size: 1,
      session_page_size: 1,
    }
    const first = await account[method]('1', query)
    const second = await account[method]('1', { ...query, page: 2 })
    assert.equal(first.company_id, 1)
    assert.equal(first.as_of, reference.as_of)
    assert.equal(first.reference_mode, 'explicit')
    assert.equal(first[collection].page_size, 1)
    assert.equal(second[collection].page, 2)
    assert.equal(first[collection].total, second[collection].total)
    assert.notEqual(
      first[collection].items[0].id,
      second[collection].items[0].id,
    )
    assert.ok(first.identity_semantics)
    assert.ok(first.temporal_semantics)
    if (method === 'getPurchases') {
      assert.deepEqual(first.summary, reference.purchase_summary)
      assert.ok(Array.isArray(first.orders.items[0].items))
    }
    if (method === 'getActivity') {
      const sessions = await account.getActivity('1', {
        ...query,
        session_page: 2,
      })
      assert.equal(sessions.events.items[0].id, first.events.items[0].id)
      assert.notEqual(sessions.sessions.items[0].id, first.sessions.items[0].id)
    }
    if (method === 'getSignals') {
      assert.equal(
        first.signals.items[0].freshness.effective_status,
        'conflicting',
      )
      assert.equal(first.signals.items[0].freshness.eligible, false)
    }
    if (method === 'getIdentity') assert.ok(first.unresolved_candidates.length)
    if (method === 'getOpportunities') {
      assert.equal(
        first.opportunities.items[0].scope,
        'legacy_single_supplier_unattributed',
      )
      assert.equal(first.opportunities.items[0].supplier_company_id, null)
      assert.equal(first.opportunities.items[0].is_current, false)
    }
  })
}

test('evidence lookup respects context and redaction at the same reference', async () => {
  const data = await account.getEvidence('1', {
    as_of: reference.as_of,
    page_size: 100,
  })
  const redacted = data.evidence.items.find((item) => item.redacted)
  assert.ok(redacted, 'Actual company evidence contains a redacted record')
  const result = await account.getEvidence('1', {
    as_of: reference.as_of,
    evidence_id: redacted.id,
  })
  assert.equal(result.evidence.items[0].redacted, true)
  assert.equal(result.evidence.items[0].value, null)
  assert.equal(result.evidence.items[0].explanation, null)
  const empty = await account.getEvidence('1', {
    as_of: reference.as_of,
    evidence_id: 9223372036854775807n.toString(),
  })
  assert.deepEqual(empty.evidence.items, [])
})

test('account clients preserve identifiers, validate aware references and cancel requests', async () => {
  await assert.rejects(
    account.getBrief('9223372036854775807'),
    (error) => error.status === 404,
  )
  await assert.rejects(account.getBrief('bad'), (error) => error.status === 422)
  await assert.rejects(
    account.getBrief('1', { as_of: '2026-11-26T00:00:00' }),
    (error) => error.status === 422,
  )
  for (const method of [
    'getBrief',
    'getPurchases',
    'getActivity',
    'getSignals',
    'getIdentity',
    'getOpportunities',
    'getEvidence',
  ]) {
    const controller = new AbortController()
    controller.abort()
    await assert.rejects(
      account[method]('1', { as_of: reference.as_of }, controller.signal),
      { name: 'AbortError' },
    )
  }
})

test('shared parser refuses unsupported integers instead of silently rounding IDs', async () => {
  const original = globalThis.fetch
  globalThis.fetch = async () =>
    new Response('{"id":9223372036854775807}', { status: 200 })
  try {
    await assert.rejects(api.getCompany('1'), /outside JavaScript’s safe range/)
  } finally {
    globalThis.fetch = original
  }
})

test('frontend monetary formatting retains paise precision and separates unknown currencies', async () => {
  const code = (
    await (await fetch(`${frontend}/src/lib/accountFormat.ts`)).text()
  ).replace(/\/\/# sourceMappingURL=.*$/m, '')
  const format = await import(
    `data:text/javascript;base64,${Buffer.from(code).toString('base64')}`
  )
  assert.equal(format.money(9315000, 'INR'), '₹93,150.00')
  assert.equal(format.money(12345, 'INR'), '₹123.45')
  assert.equal(format.money(1, 'INR'), '₹0.01')
  assert.equal(format.money(-1, 'INR'), '-₹0.01')
  assert.ok(format.money(Number.MAX_SAFE_INTEGER, 'INR').endsWith('.91'))
  assert.equal(format.money(null, null), 'Separate currency totals')
  assert.equal(format.safeSourceUrl('javascript:alert(1)'), undefined)
  assert.equal(
    format.safeSourceUrl('https://user:password@example.org'),
    undefined,
  )
})
