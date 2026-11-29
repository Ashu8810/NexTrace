import assert from 'node:assert/strict'
import { test } from 'node:test'
const api=process.env.NEXTRACE_NEXT_NEED_API||'http://127.0.0.1:8002/api'
const pin='as_of=2026-11-28T00%3A00%3A00Z'
async function get(path,query=pin){const r=await fetch(api+path+'?'+query);assert.equal(r.status,200,await r.clone().text());return r.json()}
test('actual metadata supports optional suppliers and existing accounts',async()=>{
  const m=await get('/next-needs/metadata');assert.equal(m.companies.length,110);assert.equal(m.products.length,52)
  assert.equal((await get('/next-needs/metadata',pin+'&supplier_id=677')).products.length,13)
})
test('unique counts cover complete filtered results independent of pagination',async()=>{
  const o=await get('/companies/1/next-needs/overview'),a=await get('/companies/1/next-needs',pin+'&page_size=2'),b=await get('/companies/1/next-needs',pin+'&page_size=2&page=2')
  assert.equal(o.metrics.products_with_support,a.total);assert.equal(a.total,b.total);assert.notEqual(a.items[0].id,b.items[0].id)
})
test('repeat purchases and exact money remain descriptive not forecasts',async()=>{
  const d=await get('/companies/1/next-needs/97');assert.ok(d.product.purchases.completed_order_count>1)
  assert.ok(d.product.purchases.intervals_days.length);assert.equal(typeof d.product.purchases.quantity,'string')
  assert.ok(d.product.purchases.purchase_totals.every(t=>typeof t.completed_value_paise==='string'))
  assert.ok(!('predicted_reorder_at' in d.product))
})
test('supplier catalogue restriction does not relabel legacy scores',async()=>{
  for(const supplier of ['677','680','693']){
    const m=await get('/next-needs/metadata',pin+'&supplier_id='+supplier),p=await get('/companies/1/next-needs',pin+'&supplier_id='+supplier+'&population=all&page_size=100')
    assert.deepEqual(new Set(p.items.map(r=>r.id)),new Set(m.products.map(r=>r.id)))
    assert.ok(p.items.every(r=>!r.latest_applicable_evaluation||r.latest_applicable_evaluation.supplier_scope==='legacy_single_supplier_unattributed'))
  }
})
test('project support and engagement are independent overlapping classifications',async()=>{
  const p=await get('/companies/17/next-needs',pin+'&page_size=100')
  assert.ok(p.items.some(r=>r.applicable_requirement_count>0&&r.engagement.event_count>0))
  assert.ok(p.items.every(r=>!r.classifications.includes('product_gap')||r.supported))
})
test('sparse and historical reads do not invent products or current scores',async()=>{
  assert.equal((await get('/companies/49/next-needs')).total,0)
  assert.equal((await get('/companies/1/next-needs','as_of=2020-01-01T00:00:00Z')).total,0)
})
test('snapshots preserve recording timing and unavailable method identity',async()=>{
  const d=await get('/companies/1/next-needs/97')
  assert.ok(d.revisions.some(r=>r.recorded_after_reference));assert.ok(d.revisions.every(r=>r.scoring_method===null))
  assert.equal(d.product.latest_applicable_evaluation.origin,'revision');assert.equal(d.peer_count,null)
  const early=await get('/companies/1/next-needs/97',pin+'&recording_scope=at_or_before_reference')
  assert.ok(early.revisions.every(r=>!r.recorded_after_reference))
})
test('evidence resolves through the existing account allowlist',async()=>{
  const d=await get('/companies/1/next-needs/97');assert.ok(d.evidence_ids.length)
  const r=await get('/companies/1/evidence',pin+'&evidence_id='+d.evidence_ids[0]);assert.equal(String(r.evidence.items[0].id),d.evidence_ids[0])
  assert.match(d.product.navigation.graph,/tab=graph/);assert.match(d.product.navigation.trajectory,/t_view=future/)
})
test('invalid ids queries and catalogue selections fail explicitly',async()=>{
  for(const q of ['supplier_id=680&product_ids=1083','page_size=101','as_of=2026-01-01','unknown=true'])assert.equal((await fetch(api+'/companies/1/next-needs?'+q)).status,422)
  assert.equal((await fetch(api+'/companies/999999/next-needs')).status,404)
})
test('read-only endpoint rejects writes and exposes no raw private payloads',async()=>{
  assert.equal((await fetch(api+'/companies/1/next-needs',{method:'POST'})).status,405)
  const d=await get('/companies/1/next-needs/97');for(const key of ['raw_payload','contacts','device_identifier','source_ip','peer_orders'])assert.ok(!(key in d))
})
