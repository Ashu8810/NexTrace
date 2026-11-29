import assert from 'node:assert/strict'
import { test } from 'node:test'
import { createHash } from 'node:crypto'
import { readFile } from 'node:fs/promises'
const api=process.env.NEXTRACE_PATHFINDER_API||'http://127.0.0.1:8002/api'
const ref='2026-11-28T00:00:00Z'
async function get(path){const r=await fetch(api+path);assert.equal(r.status,200,await r.clone().text());return r.json()}
async function evaluate(body){const r=await fetch(api+'/pathfinder/evaluate',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({supplier_id:'677',as_of:ref,...body})});assert.equal(r.status,200,await r.clone().text());return r.json()}
let promise
const live=()=>promise||=evaluate({})

test('actual supplier metadata and supported single engine method',async()=>{
 const m=await get('/pathfinder/metadata?as_of='+ref);assert.equal(m.businesses.length,10);assert.equal(m.products.length,52)
 assert.equal(m.method,'objective_rules_v1');assert.equal(m.businesses.find(s=>s.id==='677').products.length,13)
 assert.ok(m.businesses.find(s=>s.id==='680').capabilities.length)
})
test('on-demand evaluation returns original ranks known-factor formula and session identity',async()=>{
 const r=await live();assert.equal(r.origin,'session');assert.match(r.id,/^session:[a-f0-9]{32}$/);assert.equal(r.reference_mode,'explicit')
 assert.ok(r.candidates.length);assert.ok(r.executed_at>r.as_of)
 for(const c of r.candidates){const known=c.factors.filter(f=>f.value!==null&&f.weight>0);const score=100*known.reduce((n,f)=>n+f.weight*f.value,0)/known.reduce((n,f)=>n+f.weight,0);assert.equal(c.score,Math.round((score+Number.EPSILON)*100)/100);assert.ok(!('recommendation_id' in c))}
})
test('different actual suppliers and product inputs change actual original-engine outputs',async()=>{
 const a=await live(),b=await evaluate({supplier_id:'680'}),c=await evaluate({product_ids:['97']})
 assert.notDeepEqual(a.effective_product_ids,b.effective_product_ids);assert.notDeepEqual(a.candidates.map(r=>[r.company_id,r.score]),b.candidates.map(r=>[r.company_id,r.score]))
 assert.deepEqual(c.effective_product_ids,['97']);assert.notDeepEqual(a.candidates,c.candidates)
})
test('custom profile is hypothetical with no authoritative supplier identity',async()=>{
 const r=await evaluate({mode:'custom',supplier_id:null,business_name:'Session supply workshop',product_ids:['1083']})
 assert.equal(r.supplier.id,null);assert.equal(r.supplier.hypothetical,true);assert.ok(r.candidates.length)
 assert.ok(r.candidates.every(c=>!c.navigation.leads.includes('supplier_id=')))
})
test('stored evaluations expose real scope recording times and original ranks',async()=>{
 const h=await get('/pathfinder/evaluations?as_of='+ref);assert.equal(h.total,6)
 const r=await get('/pathfinder/evaluations/'+h.items[0].id);assert.equal(r.origin,'stored');assert.equal(r.id,h.items[0].id)
 assert.equal(r.candidates[0].original_rank,1);assert.equal(r.recorded_after_reference,true)
 const d=await get(r.candidates[0].inspection_href);assert.equal(d.origin,'stored')
})
test('temporary results link only legitimate authoritative focal evidence',async()=>{
 const r=await live(),c=r.candidates[0],d=await get(c.inspection_href);assert.ok(d.evidence_ids.length);assert.ok(d.unavailable_evidence_count>0)
 const e=await get('/companies/'+c.company_id+'/evidence?'+new URLSearchParams({as_of:r.as_of,evidence_id:d.evidence_ids[0]}))
 assert.equal(String(e.evidence.items[0].id),d.evidence_ids[0]);assert.ok(!('source_reference' in d))
 assert.ok(c.navigation.next_need.includes('company_id='+c.company_id)&&c.navigation.graph.includes('tab=graph'))
})
test('geography is a separate result filter and keeps original ranks and scores',async()=>{
 const a=await live(),state=a.candidates[0].locations[0].state_id,b=await evaluate({result_state_id:state,limit:50})
 assert.ok(b.candidates.every(c=>c.locations.some(p=>p.state_id===state)))
 for(const c of b.candidates){const old=a.candidates.find(x=>x.company_id===c.company_id);if(old)assert.deepEqual([c.original_rank,c.score],[old.original_rank,old.score])}
})
test('old reference produces a truthful empty evaluation without fabricated demand',async()=>{
 const r=await evaluate({as_of:'2020-01-01T00:00:00Z'});assert.equal(r.returned_count,0);assert.deepEqual(r.candidates,[])
 assert.equal((await get('/pathfinder/evaluations?as_of=2020-01-01T00:00:00Z')).total,0)
})
test('unsafe paths unsupported method policies and out-of-catalogue inputs are rejected',async()=>{
 for(const body of [{database_path:'data/nextrace.sqlite'},{weights:{project:1}},{method:'expansion'},{supplier_id:'680',product_ids:['1083']},{as_of:'2026-01-01'},{limit:51}]){
 const r=await fetch(api+'/pathfinder/evaluate',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({supplier_id:'677',...body})});assert.equal(r.status,422)}
})
test('body concurrency and missing-context bounds are explicit',async()=>{
 const r=await fetch(api+'/pathfinder/evaluate',{method:'POST',headers:{'content-type':'application/json'},body:'x'.repeat(32769)});assert.equal(r.status,422)
 assert.equal((await fetch(api+'/pathfinder/sessions/'+'a'.repeat(32)+'/companies/17')).status,404)
 assert.equal((await fetch(api+'/pathfinder/evaluations/999999')).status,404)
})
test('concurrent isolated runs preserve normal read-only responsiveness',async()=>{
 const running=Promise.all([evaluate({supplier_id:'677',limit:10}),evaluate({supplier_id:'693',limit:10})])
 const start=performance.now();const h=await get('/health');assert.equal(h.status,'ok');assert.ok(performance.now()-start<5000)
 const [a,b]=await running;assert.notEqual(a.id,b.id);assert.equal(a.supplier.id,'677');assert.equal(b.supplier.id,'693')
})
test('both authoritative database fingerprints remain exact after live evaluations',async()=>{
 for(const [name,expected] of [['nextrace.sqlite','2488bc58ac93d70becd260e31f5b24c9b6a6ce0109cfb46e94f1e65e0af48172'],['nextrace_demo.sqlite','a3e4eecbefa4a9977578e3a2c89157f125b76cfcb065c7741f78c6bbcbf0355a']])assert.equal(createHash('sha256').update(await readFile(new URL('../../data/'+name,import.meta.url))).digest('hex'),expected)
})
