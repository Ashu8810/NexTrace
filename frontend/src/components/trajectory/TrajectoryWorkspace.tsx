import './trajectory.css'
import '../geography/geography.css'
import { lazy, Suspense, useCallback, useLayoutEffect, useRef, useState } from 'react'
import { ArrowUpRight, Clock3, History, Layers3, Orbit, Radio, RefreshCw, Sparkles } from 'lucide-react'
import { getTrajectoryMetadata, getTrajectoryOverview } from '../../api/trajectoryIntelligence'
import { useTrajectoryIntelligence } from '../../hooks/useTrajectoryIntelligence'
import type { CancelRegistration } from '../../hooks/useTrajectoryIntelligence'
import { useTrajectoryQuery } from '../../hooks/useTrajectoryQuery'
import { trajectoryView } from '../../lib/trajectoryQuery'
import type { TrajectoryView } from '../../lib/trajectoryQuery'
import { timestamp } from '../../lib/accountFormat'
import { Resource } from '../account/Shared'
import { TrajectoryOverview } from './TrajectoryOverview'
import { TimelineSection } from './TimelineSection'
import { SignalLifecycleSection } from './SignalLifecycleSection'
import { OpportunityEvolutionSection } from './OpportunityEvolutionSection'
import type { OpenConstellation } from './TrajectoryShared'
const AccountGeographicView=lazy(()=>import('../geography/AccountGeographicView'))

function ObservationWindow({ value, change }: { value: string; change: (days: string) => void }) {
  const [days, setDays] = useState(value)
  return <div className="trajectory-window"><span>Observed engagement window</span><div>{[7, 30, 90].map((preset) => <button key={preset} className={Number(value) === preset ? 'selected' : ''} onClick={() => change(String(preset))}>{preset} days</button>)}</div><form onSubmit={(event) => { event.preventDefault(); change(days) }}><label>Custom days<input aria-label="Recent observation days" type="number" min="1" max="365" required value={days} onChange={(event) => setDays(event.target.value)} /></label><button type="submit">Apply window</button></form></div>
}
export default function TrajectoryWorkspace({ companyId, asOf, active, navigate, openGraph, registerCancellation }: { companyId: string; asOf: string; active: boolean; navigate: (section: string) => void; openGraph: OpenConstellation; registerCancellation: (cancel: (() => void) | null) => void }) {
  const { params, change } = useTrajectoryQuery()
  const [geographic,setGeographic]=useState(false)
  const [geographicVisited,setGeographicVisited]=useState(false)
  const view = trajectoryView(params.get('t_view'))
  const recentDays = Number(params.get('t_days') || 30)
  const cancellations = useRef(new Set<() => void>())
  const register: CancelRegistration = useCallback((cancel) => { cancellations.current.add(cancel); return () => { cancellations.current.delete(cancel) } }, [])
  const cancelAll = useCallback(() => { for (const cancel of cancellations.current) cancel() }, [])
  useLayoutEffect(() => { registerCancellation(cancelAll); return () => registerCancellation(null) }, [registerCancellation, cancelAll])
  const loadOverview = useCallback((signal: AbortSignal) => getTrajectoryOverview(companyId, asOf, { recent_days: recentDays }, signal), [companyId, asOf, recentDays])
  const overview = useTrajectoryIntelligence(`trajectory-overview:${companyId}:${asOf}:${recentDays}`, active, loadOverview, register)
  const loadMetadata = useCallback((signal: AbortSignal) => getTrajectoryMetadata(companyId, asOf, signal), [companyId, asOf])
  const metadata = useTrajectoryIntelligence(`trajectory-metadata:${companyId}:${asOf}`, active, loadMetadata, register)
  const select = (next: TrajectoryView) => change({ t_view: next })
  const views = [
    { key: 'overview', label: 'Overview', note: 'One account, three perspectives', icon: Layers3 },
    { key: 'past', label: 'Past', note: 'Recorded history', icon: History },
    { key: 'present', label: 'Present', note: 'Context at the reference', icon: Radio },
    { key: 'future', label: 'Future', note: 'Stored prospective inferences', icon: Sparkles },
  ] satisfies Array<{ key: TrajectoryView; label: string; note: string; icon: typeof History }>
  return <div className={`trajectory-workspace perspective-${view}`}>
    <header className="trajectory-hero"><div><span className="trajectory-eyebrow"><Clock3 size={13} /> NEXTRACE / TEMPORAL INTELLIGENCE</span><h2>Trajectory Intelligence</h2><p>Understand what was recorded. Inspect what applies.<br />Explore possibilities already in the evidence.</p></div><div className="trajectory-hero-reference"><span>ONE SHARED REFERENCE · UTC</span><time dateTime={asOf}>{timestamp(asOf)}</time><button className="button secondary" onClick={() => openGraph()}><Orbit size={14} /> Open constellation <ArrowUpRight size={13} /></button></div></header>
    <div className="geographic-switch" role="group" aria-label="Trajectory view"><button aria-pressed={!geographic} onClick={()=>setGeographic(false)}>Timeline View</button><button aria-pressed={geographic} onClick={()=>{setGeographicVisited(true);setGeographic(true)}}>Geographic View</button></div>
    {geographicVisited&&<div hidden={!geographic}><Suspense fallback={<p>Opening trajectory geography…</p>}><AccountGeographicView companyId={companyId} asOf={asOf} active={active&&geographic} scope="trajectory" navigate={navigate} register={register}/></Suspense></div>}
    <div hidden={geographic}>
    <nav className="trajectory-perspectives" aria-label="Trajectory perspectives">{views.map(({ key, label, note, icon: Icon }) => <button key={key} aria-current={view === key ? 'page' : undefined} className={view === key ? `selected ${key}` : key} onClick={() => select(key)}><Icon size={16} /><span><strong>{label}</strong><small>{note}</small></span></button>)}</nav>
    {(view === 'overview' || view === 'present') && <ObservationWindow key={recentDays} value={String(recentDays)} change={(value) => change({ t_days: value })} />}
    <Resource result={overview}>{(data) => view === 'overview' ? <TrajectoryOverview data={data} select={select} navigate={navigate} /> : <div className="trajectory-perspective-context">
      {view === 'past' ? <><strong>{data.past.timeline_item_count} recorded timeline items</strong><span>{data.past.purchases.completed_order_count} completed orders · {data.past.activity.event_count} activity events</span></> : view === 'present' ? <><strong>{data.present.recent_activity.summary.event_count} recent observed events · {data.present.signal_count} signals</strong><span>Inclusive window: {timestamp(data.present.recent_activity.window_from)} — {timestamp(data.present.recent_activity.window_to)}</span><small>{data.present.eligible_signal_count} eligible signals · {data.present.active_requirement_version_count} active requirement versions. Engagement is not verified demand.</small></> : <><strong>{data.future.stored_product_opportunity_count} product headers · {data.future.stored_revision_count} retained revisions · {data.future.stored_suggested_customer_count} customer suggestions</strong><span>{data.future.interpretation}</span></>}
    </div>}</Resource>
    <Resource result={metadata}>{(data) => <>
      <div hidden={view !== 'past'}><TimelineSection companyId={companyId} asOf={asOf} active={active && view === 'past'} metadata={data} register={register} openGraph={openGraph} navigate={navigate} /></div>
      <div hidden={view !== 'present'}><SignalLifecycleSection companyId={companyId} asOf={asOf} active={active && view === 'present'} metadata={data} register={register} openGraph={openGraph} /></div>
      <div hidden={view !== 'future'}><OpportunityEvolutionSection companyId={companyId} asOf={asOf} active={active && view === 'future'} metadata={data} register={register} openGraph={openGraph} /></div>
      <details className="trajectory-semantics"><summary>Interpretation, coverage and supported limits</summary><ul>{data.limitations.map((note) => <li key={note}>{note}</li>)}</ul><p>{data.graph_note}</p><p>{data.evidence_note}</p><p>{data.comparison_note}</p><p>Supported UTC inputs: {timestamp(data.limits.minimum_query_time ?? null)} — {timestamp(data.limits.maximum_query_time ?? null)}. Maximum page size {data.limits.maximum_page_size ?? 'unavailable'}. Primary records start at {timestamp(data.coverage.timeline_primary_time_range.minimum)}; this does not imply continuous coverage.</p><button className="button secondary" onClick={metadata.retry}><RefreshCw size={13} /> Refresh trajectory metadata</button></details>
    </>}</Resource>
    <div className="trajectory-bottom-note"><p>Past, Present and Future overlap. Latest stored identity, catalogue and lifecycle knowledge is not an exact historical snapshot. Rankings are not forecasts.</p><button className="trajectory-text-button" onClick={overview.retry}>Refresh trajectory overview</button></div>
    </div>
  </div>
}
