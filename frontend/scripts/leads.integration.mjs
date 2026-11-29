import assert from 'node:assert/strict'
import { test } from 'node:test'
const base = process.env.NEXTRACE_LEAD_API || 'http://127.0.0.1:8002/api'
const pin = 'supplier_id=677&as_of=2026-11-28T00%3A00%3A00Z'
async function get(path, query = pin) { const response = await fetch(base + '/leads' + path + '?' + query); assert.equal(response.status, 200, await response.clone().text()); return response.json() }
test('actual suppliers and catalogue are scoped, never fake metadata', async () => {
  const a = await get('/metadata'), b = await get('/metadata', pin.replace('677', '680'))
  assert.equal(a.suppliers.length, 10); assert.equal(a.products.length, 13); assert.equal(b.products.length, 12)
  assert.notDeepEqual(a.products.map(p => p.id), b.products.map(p => p.id))
})
test('only evidence-supported companies appear by default', async () => {
  const page = await get('', pin + '&page_size=100')
  assert.ok(page.total > 0); assert.ok(page.items.every(r => r.relevance === 'supported'))
  assert.ok(!page.items.some(r => ['29', '49', '677'].includes(r.company_id)))
})
test('completed and competing customers overlap with actual counts', async () => {
  const { company } = await get('/65')
  assert.equal(company.selected_supplier_completed_orders, 1); assert.equal(company.competitor_completed_orders, 8)
  assert.ok(company.classifications.includes('completed_customer') && company.classifications.includes('competitor_customer'))
})
test('unknown sellers and conflicting projects remain distinct', async () => {
  const d = await get('/41')
  assert.equal(d.company.unknown_seller_order_count, 1); assert.equal(d.requirements.length, 0)
  assert.ok(d.signals.every(s => !s.eligible))
})
test('multiple products paginate without changing full totals', async () => {
  const query = pin + '&product_ids=97&product_ids=1083&page_size=2'
  const a = await get('', query), b = await get('', query + '&page=2')
  assert.equal(a.total, b.total); assert.notEqual(a.items[0].company_id, b.items[0].company_id)
  assert.deepEqual(a.effective_product_ids, ['97', '1083'])
})
test('historic and empty searches do not create forecasts', async () => {
  assert.equal((await get('', pin + '&q=no-such-account')).total, 0)
  assert.equal((await get('', 'supplier_id=677&as_of=2020-01-01T00:00:00Z')).total, 0)
})
test('stored scores retain whole request scope and actual confidence', async () => {
  const page = await get('', pin + '&relationship=stored_suggestion')
  assert.ok(page.items.length)
  assert.ok(page.items.every(r => r.stored_scores.every(s => s.request_id && s.confidence >= 0 && s.confidence <= 1 && s.qualification.includes('full request snapshot'))))
})
test('selected evidence resolves inside the existing focal account endpoint', async () => {
  const d = await get('/17'); assert.ok(d.evidence_ids.length)
  const response = await fetch(base + '/companies/17/evidence?as_of=2026-11-28T00:00:00Z&evidence_id=' + d.evidence_ids[0])
  assert.equal(response.status, 200); assert.equal(String((await response.json()).evidence.items[0].id), d.evidence_ids[0])
  assert.match(d.company.navigation.graph, /tab=graph/); assert.match(d.company.navigation.territory, /supplier_id=677/)
})
test('out-of-catalogue and unsafe inputs fail explicitly', async () => {
  for (const query of ['supplier_id=680&product_ids=1083', pin + '&page_size=101', pin + '&unknown=true']) assert.equal((await fetch(base + '/leads?' + query)).status, 422)
})
test('GET-only API preserves exact money and string identities', async () => {
  const d = await get('/65')
  assert.equal(typeof d.company.company_id, 'string')
  assert.ok(d.company.purchase_totals.every(t => /^\d+$/.test(t.completed_value_paise)))
  assert.equal((await fetch(base + '/leads', { method: 'POST' })).status, 405)
})
