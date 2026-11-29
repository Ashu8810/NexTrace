import './territory.css'
import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ArrowUpRight, Building2, Compass, MapPin, Radio, Search, ShoppingBag } from 'lucide-react'
import { getTerritoryMetadata, getTerritoryOverview, getTerritoryRegions, getTerritoryCompanies, getTerritoryProducts } from '../api/territoryIntelligence'
import type { TerritoryFilters } from '../api/territoryIntelligence'
import type { TerritoryMetrics, TerritoryQuery } from '../api/territoryTypes'
import { useAccountIntelligence } from '../hooks/useAccountIntelligence'
import { useWorkspace } from '../hooks/useWorkspace'
import { ErrorState, LoadingState } from '../components/Feedback'
import { utcInput, awareUTC } from '../lib/trajectoryFormat'
import { timestamp } from '../lib/accountFormat'
import { label } from '../lib/format'
import { exactMoney } from '../lib/territoryFormat'
import { nextNeedHref } from '../lib/nextNeedNavigation'
const IndiaMap=lazy(()=>import('../components/geography/IndiaMap'))
type Layer='accounts'|'coverage'|'engagement'|'signals'
const layers=[{id:'accounts',label:'Account concentration',icon:Building2},{id:'coverage',label:'Supplier customer coverage',icon:ShoppingBag},{id:'engagement',label:'Observed product engagement',icon:Compass},{id:'signals',label:'Applicable business signals',icon:Radio}] as const
const n=(value:number|undefined)=>value??0
const metric=(m:TerritoryMetrics,layer:Layer)=>n(layer==='coverage'?m.completed_customers:layer==='engagement'?m.event_count:layer==='signals'?m.eligible_signal_count:m.company_count)
const metricLabels={accounts:'accounts',coverage:'completed customers',engagement:'observed events',signals:'eligible signals'}

function ReferenceEditor({asOf,apply}:{asOf:string;apply:(value:string)=>void}) {
  const [value,setValue]=useState(()=>utcInput(asOf)),[error,setError]=useState('')
  return <form className="territory-reference" onSubmit={e=>{e.preventDefault();try{const next=awareUTC(value);if(Date.parse(next)<Date.parse('1990-01-01T00:00:00Z')||Date.parse(next)>Date.parse('2100-12-31T23:59:59Z'))throw new Error('Choose a reference between 1990 and 2100 UTC.');apply(next);setError('')}catch(reason){setError(reason instanceof Error?reason.message:'Invalid reference')}}}>
    <label>Shared reference · UTC<input aria-label="Territory reference UTC" type="datetime-local" step="1" required value={value} min="1990-01-01T00:00" max="2100-12-31T23:59:59" onChange={e=>setValue(e.target.value)}/></label><button className="button secondary">Apply reference</button>{error&&<span role="alert">{error}</span>}
  </form>
}

export default function TerritoryPage() {
  const [params,setParams]=useSearchParams();const raw=params.toString();const asOf=params.get('as_of')||undefined
  const {refreshVersion}=useWorkspace()
  const loadMetadata=useCallback((signal:AbortSignal)=>getTerritoryMetadata({as_of:asOf},signal),[asOf])
  const meta=useAccountIntelligence(`territory-options:${asOf}:${refreshVersion}`,true,loadMetadata)
  useEffect(()=>{if(!asOf&&meta.data)setParams(previous=>{const next=new URLSearchParams(previous);next.set('as_of',meta.data!.as_of);next.set('reference_mode',meta.data!.reference_mode);return next},{replace:true})},[asOf,meta.data,setParams])
  const filters=useMemo(()=>{
    const p=new URLSearchParams(raw);const f:TerritoryFilters={as_of:p.get('as_of')||undefined,page:Number(p.get('page')||1),page_size:10,group_by:'city'}
    for(const key of ['supplier_id','state_id','city_id','country_id','industry','role','product_id','category','q'] as const){const v=p.get(key);if(v)f[key]=v}
    const relation=p.get('relationship');if(relation)f.relationship=relation as TerritoryQuery['relationship']
    return f
  },[raw])
  const change=(values:Record<string,string|undefined>)=>setParams(()=>{const next=new URLSearchParams(window.location.search);if(!('page' in values))next.delete('page');for(const[k,v]of Object.entries(values)){next.delete(k);if(v)next.set(k,v)}return next})
  const layer=(layers.some(x=>x.id===params.get('layer'))?params.get('layer'):'accounts') as Layer
  const load=useCallback(async(signal:AbortSignal)=>{
    const [overview,regions,companies,products]=await Promise.all([getTerritoryOverview(filters,signal),getTerritoryRegions(filters,signal),getTerritoryCompanies(filters,signal),getTerritoryProducts({...filters,page:1,page_size:6},signal)])
    return{overview,regions,companies,products}
  },[filters])
  const result=useAccountIntelligence(`territory:${JSON.stringify(filters)}:${refreshVersion}`,!!asOf,load)
  const data=result.data,metadata=meta.data
  const selected=data?.regions.items.find(r=>r.region.id===filters.city_id)
  const [search,setSearch]=useState(()=>params.get('q')||'')
  const clear=()=>setParams(previous=>{const next=new URLSearchParams();for(const k of ['as_of','reference_mode','layer']){const v=previous.get(k);if(v)next.set(k,v)}return next})
  const filterSelect=(title:string,key:string,options:Array<{id:string;label:string}>,extra?:Record<string,string|undefined>)=><label>{title}<select aria-label={`Territory ${title.toLowerCase()}`} value={params.get(key)||''} onChange={e=>change({[key]:e.target.value,...extra})}><option value="">All {title.toLowerCase().replace(/y$/,"ie")}s</option>{options.map(o=><option key={o.id} value={o.id}>{o.label}</option>)}</select></label>
  return <div className="territory-workspace">
    <header className="territory-header"><div><span className="eyebrow">NEXTRACE / GEOGRAPHIC INTELLIGENCE</span><div className="territory-title"><h1>Territory Intelligence</h1><span className="territory-live"><i/> LOCAL ATLAS</span></div><p>Find the regional context behind your industrial accounts.</p></div><div className="territory-reference-note"><Compass size={18}/><span>INDIA · CITY REFERENCE ATLAS<small>Stored observations. Connected account context.</small></span></div></header>
    {meta.error?<ErrorState message={meta.error.message} onRetry={meta.retry}/>:!metadata?<LoadingState message="Loading territory geography and filters…"/>:<>
      <section className="territory-control-panel">
        <div className="territory-control-top"><ReferenceEditor key={asOf||metadata.as_of} asOf={asOf||metadata.as_of} apply={value=>change({as_of:value,reference_mode:'explicit'})}/><button className="territory-clear" onClick={()=>{setSearch('');clear()}}>Clear filters</button></div>
        <div className="territory-filters">
          {filterSelect('Supplier','supplier_id',metadata.suppliers.map(s=>({id:s.id,label:s.label.replace('Fictional Demo ','')})))}
          {filterSelect('State','state_id',metadata.states.map(s=>({id:s.id,label:s.name})),{city_id:undefined})}
          {filterSelect('City','city_id',metadata.cities.filter(c=>!filters.state_id||c.state_id===filters.state_id).map(c=>({id:c.id,label:c.name})))}
          {filterSelect('Industry','industry',metadata.industries.map(v=>({id:v,label:v})))}
          {filterSelect('Category','category',metadata.categories.map(v=>({id:v,label:v})),{product_id:undefined})}
          {filterSelect('Product','product_id',metadata.products.filter(p=>!filters.category||p.category===filters.category).map(p=>({id:p.id,label:p.label})))}
        </div>
      </section>
      {result.error?<><ErrorState message={result.error.message} onRetry={result.retry}/><button className="button secondary" onClick={clear}>Reset territory filters</button></>:result.loading?<LoadingState message="Reading regional accounts and stored commercial observations…"/>:data&&<>
        <div className="territory-cards">{[
          {label:'UNIQUE ACCOUNTS',value:n(data.overview.metrics.company_count),note:`${n(data.overview.metrics.location_count)} stored locations`,icon:Building2},
          {label:'GEOGRAPHIC COVERAGE',value:data.overview.city_count,note:`cities across ${data.overview.state_count} states`,icon:MapPin},
          {label:filters.supplier_id?'COMPLETED CUSTOMERS':'COMPLETED TRANSACTIONS',value:n(filters.supplier_id?data.overview.metrics.completed_customers:data.overview.metrics.completed_order_count),note:filters.supplier_id?'attributed to selected supplier':'paid / fulfilled orders only',icon:ShoppingBag},
          {label:'APPLICABLE SIGNALS',value:n(data.overview.metrics.eligible_signal_count),note:`${n(data.overview.metrics.ineligible_signal_count)} ineligible · ${n(data.overview.metrics.active_requirement_count)} active requirements`,icon:Radio},
        ].map(({label:heading,value,note,icon:Icon})=><article className="territory-stat" key={heading}><Icon size={17}/><span>{heading}</span><strong>{value.toLocaleString()}</strong><small>{note}</small></article>)}</div>
        <section className="territory-atlas-panel">
          <div className="territory-atlas-title"><div><span className="eyebrow">REGIONAL INTELLIGENCE</span><h2>India Territory Atlas</h2></div><span>{timestamp(data.overview.as_of)} · {data.overview.reference_mode}</span></div>
          <div className="territory-layers" role="group" aria-label="Map intelligence layer">{layers.map(({id,label:heading,icon:Icon})=><button key={id} aria-pressed={layer===id} onClick={()=>change({layer:id,...(id==='coverage'&&!filters.supplier_id?{supplier_id:metadata.suppliers[0]?.id}:{})})}><Icon size={14}/>{heading}</button>)}</div>
          <div className="territory-atlas-grid"><div>
            <Suspense fallback={<LoadingState message="Opening geographic map…"/>}><IndiaMap asset={metadata.map_asset} metricLabel={metricLabels[layer]} selected={filters.city_id||undefined} markers={data.regions.items.flatMap(r=>r.region.latitude!=null&&r.region.longitude!=null?[{id:r.region.id,name:r.region.name,latitude:r.region.latitude,longitude:r.region.longitude,value:metric(r.metrics,layer),tone:layer==='signals'?'amber':layer==='engagement'?'violet':layer==='coverage'?(n(r.metrics.completed_customers)>0?'teal':n(r.metrics.stored_suggestion_companies)>0?'violet':n(r.metrics.recorded_only_customers)>0?'amber':'blue'):'teal'}]:[])} onSelect={id=>change({city_id:id})}/></Suspense>
            <p className="territory-map-note">{layer==='coverage'?'Marker value: completed customers of the selected supplier at their current city associations. Recorded-only relationships and stored suggestions are separate.':layer==='engagement'?'Actual interactions at associated company cities. This is not supplier-attributed traffic or predicted sales.':layer==='signals'?'Eligible signals under the existing freshness policy. Conflicting, expired, stale and completed observations remain available separately.':'Unique accounts per city, not population or market density. Multiple regional presences overlap.'}</p>
          </div><aside className="territory-region-panel" aria-label="Regional analysis">
            <span className="eyebrow">REGIONAL ANALYSIS</span><h3>{selected?.region.name||metadata.states.find(s=>s.id===filters.state_id)?.name||'India · all regions'}</h3>
            <p>{selected?.region.state||'Explore actual city-level account presence.'}</p>
            {filters.city_id&&<button className="territory-clear" onClick={()=>change({city_id:undefined})}>← All cities in this selection</button>}
            {selected&&<p className="territory-coordinates">{selected.region.latitude?.toFixed(4)}° N · {selected.region.longitude?.toFixed(4)}° E<br/>Shared city reference · no factory claim</p>}
            <div className="territory-region-facts">{[
              ['Accounts',data.overview.metrics.company_count],['Observed events',data.overview.metrics.event_count],['Stored suggestions',data.overview.metrics.stored_suggestion_companies],['Recorded order-only',data.overview.metrics.recorded_only_customers],['Other supplier customers',data.overview.metrics.other_supplier_customers],['Unknown seller accounts',data.overview.metrics.unattributed_order_companies],['Stored product headers',data.overview.metrics.stored_opportunity_count],['Future header cutoffs',data.overview.metrics.future_evaluation_count],['Unmapped accounts',data.overview.metrics.unmapped_company_count],['Unattributed events',data.overview.metrics.unattributed_event_count],
            ].map(([heading,value])=><div key={String(heading)}><span>{heading}</span><strong>{n(value as number|undefined)}</strong></div>)}</div>
            <small>Completed purchase value · destination geography</small><p className="territory-value">{exactMoney(data.overview.metrics.purchase_totals||[])}</p>
            <div className="territory-state-list"><h4>Signal states</h4>{data.overview.signal_states.map(s=><span key={s.label}>{label(s.label)} <strong>{s.count}</strong></span>)}</div>
            <div className="coverage-key"><span><i/>Completed customer</span><span><i/>Recorded orders only</span><span><i/>Stored inferred suggestion</span><span><i/>Other / unconfirmed</span></div>
          </aside></div>
        </section>
        <section className="territory-bottom-grid"><div className="territory-company-panel panel"><div className="territory-panel-heading"><div><span className="eyebrow">ACCOUNT EXPLORER</span><h2>Accounts in this territory <small>{data.companies.total}</small></h2></div><select aria-label="Territory relationship" value={filters.relationship||'all'} onChange={e=>change({relationship:e.target.value})}>{['all','completed_customer','recorded_order_only','stored_suggestion','other_supplier_customer','unattributed_orders','no_observed_relationship'].map(v=><option key={v} value={v}>{label(v)}</option>)}</select></div>
          <form className="territory-search" onSubmit={e=>{e.preventDefault();change({q:search.trim()||undefined})}}><Search size={15}/><input aria-label="Search territory companies" placeholder="Search companies or industries…" value={search} onChange={e=>setSearch(e.target.value)}/><button>Search</button></form>
          {!data.companies.items.length?<p className="territory-empty">No accounts match these filters. Missing observations do not establish absence of business activity.</p>:data.companies.items.map(c=><article className="territory-company" key={c.id}><div><Link to={c.account_href}>{c.legal_name}<ArrowUpRight size={13}/></Link><p>{c.industry||'Industry unknown'} · {[...new Set(c.locations.map(l=>l.city||'Unknown city'))].join(', ')||'Location unavailable'}</p><div className="territory-badges">{c.relationship_states.map(s=><span key={s}>{label(s)}</span>)}</div></div><div><strong>{c.completed_order_count} completed</strong><small>{c.event_count} observed events · {c.eligible_signal_count} eligible signals</small><Link to={`${c.account_href}&tab=trajectory`}>Trajectory ↗</Link><Link to={nextNeedHref(c.id, data.overview.as_of, { supplier_id: filters.supplier_id || undefined, product_ids: filters.product_id ? [filters.product_id] : undefined, categories: filters.category ? [filters.category] : undefined })} title="Review this account's product context at the same reference; geographic filters are not applied to its history.">Product needs ↗</Link></div></article>)}
          <div className="territory-pagination"><span>Page {data.companies.page} of {data.companies.total_pages||1} · {data.companies.total} accounts</span><div><button disabled={data.companies.page<=1} onClick={()=>change({page:String(data.companies.page-1)})}>Previous</button><button disabled={data.companies.page>=data.companies.total_pages} onClick={()=>change({page:String(data.companies.page+1)})}>Next</button></div></div>
        </div><div className="territory-product-panel panel"><span className="eyebrow">PRODUCT INTELLIGENCE</span><h2>Purchases & engagement</h2><p>Observed transactions, recorded engagement and inferred requirements remain distinct.</p>{data.products.items.map(p=><article key={p.id}><button onClick={()=>change({product_id:p.id})}>{p.name}</button><small>{p.category} · {p.sku}</small><div><span>{p.completed_order_count} completed orders</span><span>{p.event_count} events</span><span>{p.requirement_match_count} active inferred matches</span><span>{p.offering_supplier_count} current catalogue suppliers</span></div><small>{exactMoney(p.purchase_totals)}</small></article>)}</div></section>
        <section className="territory-city-directory"><h2>City references</h2><div>{data.regions.items.map(r=><button key={r.region.id} aria-pressed={r.region.id===filters.city_id} onClick={()=>change({city_id:r.region.id})}><span>{r.region.name}</span><strong>{metric(r.metrics,layer)}</strong><small>{metricLabels[layer]}</small></button>)}</div></section>
        <details className="territory-semantics"><summary>Geographic attribution, privacy and interpretation</summary><ul>{data.overview.interpretation.map(note=><li key={note}>{note}</li>)}</ul><p>{metadata.map_asset.terms} State and city filters use administrative identifiers and stored membership; state polygons are unavailable.</p><a href="https://surveyofindia.gov.in/documents/ibd-vectorformat.pdf" target="_blank" rel="noreferrer">Survey of India usage notice ↗</a><button className="button secondary" onClick={result.retry}>Refresh territory</button></details>
      </>}
    </>}
  </div>
}
