import { lazy, Suspense, useCallback, useLayoutEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { getAccountGeography } from '../../api/territoryIntelligence'
import type { GraphResponse } from '../../api/graphTypes'
import type { GeographicEntity } from '../../api/territoryTypes'
import { useTrajectoryIntelligence } from '../../hooks/useTrajectoryIntelligence'
import type { CancelRegistration } from '../../hooks/useTrajectoryIntelligence'
import { EvidenceButtons, Resource, StatusBadge } from '../account/Shared'
import { LoadingState } from '../Feedback'
import { timestamp } from '../../lib/accountFormat'
import type { MapConnection, MapMarker } from './IndiaMap'
const IndiaMap=lazy(()=>import('./IndiaMap'))

export default function AccountGeographicView({companyId,asOf,active,scope,graph,selectGraph,navigate,register,registerCancellation}:{
  companyId:string;asOf:string;active:boolean;scope:'graph'|'trajectory';graph?:Pick<GraphResponse,'nodes'|'edges'>;
  selectGraph?:(value:{kind:'node'|'edge';id:string})=>void;navigate:(section:string)=>void;register?:CancelRegistration;registerCancellation?:(cancel:(()=>void)|null)=>void
}) {
  const load=useCallback((signal:AbortSignal)=>getAccountGeography(companyId,asOf,scope,signal),[companyId,asOf,scope])
  const result=useTrajectoryIntelligence(`geographic:${scope}:${companyId}:${asOf}`,active,load,register)
  useLayoutEffect(()=>{registerCancellation?.(result.cancel);return()=>registerCancellation?.(null)},[registerCancellation,result.cancel])
  const [selected,setSelected]=useState('')
  const [kind,setKind]=useState('all')
  const data=result.data
  const entities=useMemo(()=>data?.entities.filter(e=>scope!=='graph'||graph?.nodes.some(n=>n.id===e.graph_node_id))||[],[data,scope,graph])
  const observations=data?.observations.filter(o=>kind==='all'||o.kind===kind)||[]
  const markers:MapMarker[]=scope==='graph'?entities.flatMap(e=>e.places.flatMap(p=>p.latitude!=null&&p.longitude!=null?[{id:e.graph_node_id,name:e.label,latitude:p.latitude,longitude:p.longitude,value:1,tone:e.entity_kind==='companies'?'teal':'blue'}]:[])):
    observations.flatMap(o=>o.places.flatMap(p=>p.latitude!=null&&p.longitude!=null?[{id:o.id,name:p.name,latitude:p.latitude,longitude:p.longitude,value:1,tone:o.nature==='inferred'?'violet':o.status==='conflicting'?'amber':'teal'}]:[]))
  const byNode=new Map(entities.map(e=>[e.graph_node_id,e]))
  const visibleEdges=scope==='graph'?(graph?.edges||[]).filter(e=>byNode.has(e.source)&&byNode.has(e.target)):[]
  const connections:MapConnection[]=[]
  for(const e of visibleEdges)for(const a of byNode.get(e.source)!.places)for(const b of byNode.get(e.target)!.places){
    if(a.longitude==null||a.latitude==null||b.longitude==null||b.latitude==null||a.longitude===b.longitude&&a.latitude===b.latitude)continue
    if(connections.length>=400)break
    connections.push({id:e.id+':'+connections.length,source:[a.longitude,a.latitude],target:[b.longitude,b.latitude],nature:e.relationship_nature,label:e.relationship_type})
  }
  const select=(id:string)=>{setSelected(id);if(scope==='graph')selectGraph?.({kind:'node',id})}
  const placeNames=(e:GeographicEntity)=>[...new Set(e.places.map(p=>p.name))].join(', ')
  return <Resource result={result}>{loaded=><div className="geographic-workspace" data-testid={`${scope}-geographic-view`}>
    <div><Suspense fallback={<LoadingState message="Opening geographic view…"/>}><IndiaMap asset={loaded.map_asset} markers={markers} selected={selected} onSelect={select} metricLabel={scope==='graph'?'locatable loaded entities':'attributable observations'} connections={connections} onConnectionSelect={id=>selectGraph?.({kind:'edge',id:id.slice(0,id.lastIndexOf(':'))})}/></Suspense>
      <p className="geographic-caption">{scope==='graph'?'Only geographically associated entities from the currently loaded, filtered focal graph are shown. Lines represent actual stored/projected relationships between current location associations, never routes.':'Actual order locations and explicit signal locations are distinguished from company-location context. Stored suggestions remain inference; no migration path or future movement is generated.'}</p>
      {scope==='graph'&&<p className="geographic-caption">Observed: teal · Inferred: violet dashed · Structural: grey dotted. Co-located relationships are listed without fake offsets. Up to 400 geographic line instances are drawn.</p>}
    </div>
    <aside className="geographic-details"><h3>{scope==='graph'?'Permitted geographic entities':'Geographically attributable history'}</h3><p>Reference {timestamp(asOf)}. {loaded.unavailable_entity_count} scoped entities have no supported coordinates; use the existing constellation or timeline to inspect them.</p><Link to={'/territory?'+new URLSearchParams({as_of:asOf})}>Open Territory Atlas ↗</Link>
      {scope==='trajectory'&&<label>Observation type<select aria-label="Geographic observation type" value={kind} onChange={e=>setKind(e.target.value)}><option value="all">All geographic observations</option>{[...new Set(loaded.observations.map(o=>o.kind))].map(k=><option key={k} value={k}>{k.replaceAll('_',' ')}</option>)}</select></label>}
      {scope==='graph'?<>
        {entities.map(e=><article className="geographic-record" key={e.entity_id}><button onClick={()=>select(e.graph_node_id)}><strong>{e.label}</strong></button><small>{placeNames(e)}</small><small>{e.attribution}</small><button onClick={()=>selectGraph?.({kind:'node',id:e.graph_node_id})}>Inspect in existing graph panel</button></article>)}
        <h3>Actual relationships</h3>{visibleEdges.map(e=><article className="geographic-record" key={e.id}><button onClick={()=>selectGraph?.({kind:'edge',id:e.id})}>{e.relationship_type.replaceAll('_',' ')}</button><small>{byNode.get(e.source)?.label} → {byNode.get(e.target)?.label}</small><small>{e.relationship_nature} · {e.confidence_status||'unknown confidence'}</small></article>)}
        {!entities.length&&<p>No loaded graph entity has usable geographic context under these filters.</p>}
      </>:<>
        {observations.map(o=><article className="geographic-record" key={o.id}><button onClick={()=>setSelected(o.id)}><strong>{o.title}</strong></button><small>{timestamp(o.occurred_at)} · {o.kind.replaceAll('_',' ')}</small><div><StatusBadge value={o.nature}/><StatusBadge value={o.status}/></div><small>{[...new Set(o.places.map(p=>p.name))].join(', ')}</small><small>{o.attribution}</small><EvidenceButtons ids={o.evidence_ids}/><button onClick={()=>navigate(o.account_section)}>Open account {o.account_section} ↗</button></article>)}
        {!observations.length&&<p>No geographically attributable observations at this reference/filter. Unknown geography is not fabricated.</p>}
      </>}
    </aside>
  </div>}</Resource>
}
