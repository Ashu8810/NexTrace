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
