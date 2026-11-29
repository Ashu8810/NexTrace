import './territory.css'
import { useCallback, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { getCompanies } from '../api/client'
import { useAccountIntelligence } from '../hooks/useAccountIntelligence'
import { LoadingState, ErrorState, PageHeading } from '../components/Feedback'

export default function TrajectoryEntryPage() {
  const [params,setParams]=useSearchParams(),[search,setSearch]=useState(()=>params.get('q')||'')
  const q=params.get('q')||'',page=Number(params.get('page')||1)
  const load=useCallback((signal:AbortSignal)=>getCompanies({q,page,pageSize:20},signal),[q,page])
  const result=useAccountIntelligence(`trajectory-entry:${q}:${page}`,true,load)
  const change=(key:string,value:string)=>setParams(previous=>{const next=new URLSearchParams(previous);next.set(key,value);if(key==='q')next.delete('page');return next})
  const href=(id:number)=>{const p=new URLSearchParams({tab:'trajectory'});for(const k of ['as_of','reference_mode']){const v=params.get(k);if(v)p.set(k,v)}return `/accounts/${id}?${p}`}
  return <>
    <PageHeading eyebrow="WORKSPACE / TRAJECTORY" title="Trajectory Intelligence" description="Choose an account to explore its existing Past–Present–Future workspace."/>
    <section className="panel territory-company-panel"><form className="territory-search" onSubmit={e=>{e.preventDefault();change('q',search.trim())}}><input aria-label="Find trajectory account" placeholder="Search an existing company…" value={search} onChange={e=>setSearch(e.target.value)}/><button>Search accounts</button></form>
      {result.error?<ErrorState message={result.error.message} onRetry={result.retry}/>:result.loading?<LoadingState message="Finding trajectory accounts…"/>:result.data&&<>
        {!result.data.items.length&&<p>No accounts found.</p>}{result.data.items.map(c=><article className="territory-company" key={c.id}><div><Link to={href(c.id)}>{c.legal_name} ↗</Link><p>{c.industry||'Industry unknown'}</p></div><Link to={href(c.id)}>Open trajectory</Link></article>)}
        <div className="territory-pagination"><span>{result.data.total} existing accounts · Page {result.data.page} of {result.data.total_pages||1}</span><div><button disabled={page<=1} onClick={()=>change('page',String(page-1))}>Previous</button><button disabled={page>=result.data.total_pages} onClick={()=>change('page',String(page+1))}>Next</button></div></div>
      </>}
    </section>
  </>
}
