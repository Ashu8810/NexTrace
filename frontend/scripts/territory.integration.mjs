import assert from 'node:assert/strict'
import { test } from 'node:test'
const api=process.env.NEXTRACE_TERRITORY_API||'http://127.0.0.1:8002/api'
const original=process.env.NEXTRACE_ORIGINAL_API||'http://127.0.0.1:8003/api'
const ref='2026-11-28T00:00:00+00:00'
const pin='as_of='+encodeURIComponent(ref)
async function get(path){const r=await fetch(api+path);assert.equal(r.status,200,await r.clone().text());return r.json()}
test('enhanced territory totals and complete geographic metadata are actual HTTP records',async()=>{
  const o=await get('/territories/overview?'+pin),m=await get('/territories/metadata?'+pin)
  assert.equal(o.metrics.company_count,110);assert.equal(o.metrics.location_count,139)
  assert.equal(m.suppliers.length,10);assert.equal(m.cities.length,19);assert.equal(m.states.length,11)
  assert.equal(m.products.length,52);assert.equal(o.metrics.unattributed_event_count,48)
})
test('original regression fixture also supports additive territory endpoints',async()=>{
  const r=await fetch(original+'/territories/overview?'+pin);assert.equal(r.status,200)
  assert.equal((await r.json()).metrics.company_count,28)
})
test('suppliers, observed relationships and stored suggestions remain distinct',async()=>{
  const a=await get('/territories/overview?'+pin+'&supplier_id=677'),b=await get('/territories/overview?'+pin+'&supplier_id=680')
  assert.ok(a.metrics.completed_customers>0);assert.ok(a.metrics.other_supplier_customers>0)
  assert.ok(a.metrics.stored_suggestion_companies>0)
  assert.notDeepEqual(a.metrics.purchase_totals,b.metrics.purchase_totals)
  for(const p of a.metrics.purchase_totals)assert.match(p.completed_value_paise,/^\d+$/)
})
test('city filtering and paging use stable project city identifiers',async()=>{
  const m=await get('/territories/metadata?'+pin),p=m.cities.find(c=>c.name==='Pune')
  assert.equal(p.lgd_state_code,'27');assert.equal(p.id,'IN-CITY-Q1538')
  const a=await get('/territories/companies?'+pin+'&city_id='+p.id+'&page_size=1')
  const b=await get('/territories/companies?'+pin+'&city_id='+p.id+'&page_size=1&page=2')
  assert.equal(a.total,b.total);assert.notEqual(a.items[0].id,b.items[0].id)
  assert.ok(a.items[0].locations.every(l=>l.city==='Pune'))
  assert.ok(a.items[0].account_href.includes('as_of='))
})
test('product aggregation exposes only actual events, matches and catalogue availability',async()=>{
  const r=await get('/territories/products?'+pin+'&category=Sensors&page_size=100')
  assert.ok(r.items.length);assert.ok(r.items.every(p=>p.category==='Sensors'))
  assert.ok(r.items.some(p=>p.event_count>0&&p.offering_supplier_count>1))
  assert.ok(r.items.every(p=>typeof p.quantity==='string'))
})
test('historical cutoffs do not generate new scores or include future observed orders',async()=>{
  const current=await get('/territories/overview?'+pin),past=await get('/territories/overview?as_of=2026-06-01T00%3A00%3A00Z')
  assert.ok(past.metrics.order_count<current.metrics.order_count)
  assert.ok(past.metrics.future_evaluation_count>0)
  assert.equal(past.metrics.stored_suggestion_companies,0)
})
test('query validation rejects unsupported dates, unsafe identifiers and repeated filters',async()=>{
  for(const q of ['as_of=2026-01-01','page_size=101','supplier_id=9223372036854775808','state_id=fake','page=1&page=2','unknown=true']){
    assert.equal((await fetch(api+'/territories/companies?'+q)).status,422)
  }
})
test('all three account geographic scopes keep identifiers and evidence context exact',async()=>{
  for(const scope of ['locations','graph','trajectory']){
    const g=await get(`/companies/13/geography?${pin}&scope=${scope}`)
    assert.equal(g.company_id,'13');assert.equal(g.scope,scope)
    assert.ok(g.locations.every(l=>typeof l.location_id==='string'&&l.qualification))
    assert.ok(g.entities.every(e=>!['products','company_records','activity_events'].includes(e.entity_kind)))
    const text=JSON.stringify(g);assert.ok(!text.includes('raw_gstin'));assert.ok(!text.includes('source_ip'))
    if(scope==='trajectory'){
      const item=g.observations.find(o=>o.evidence_ids.length)
      assert.ok(item)
      assert.equal((await fetch(api+`/companies/13/evidence?${pin}&evidence_id=${item.evidence_ids[0]}`)).status,200)
    }
  }
})
test('restricted map is explicit local-only response and is absent from default server',async()=>{
  const m=await get('/territories/metadata?'+pin)
  assert.equal(m.map_asset.available,true)
  const r=await fetch(api+'/territories/map');assert.equal(r.status,200)
  assert.match(r.headers.get('cache-control'),/private/)
  assert.equal((await r.json()).type,'FeatureCollection')
  assert.equal((await fetch(original+'/territories/map')).status,404)
})
test('territory remains GET-only',async()=>{
  assert.equal((await fetch(api+'/territories/overview',{method:'POST'})).status,405)
})
