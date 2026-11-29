import { useCallback, useState } from 'react'
import { Radio, ListChecks } from 'lucide-react'
import type { TrajectoryMetadataResponse } from '../../api/trajectoryTypes'
import { getTrajectorySignals } from '../../api/trajectoryIntelligence'
import { useTrajectoryIntelligence } from '../../hooks/useTrajectoryIntelligence'
import type { CancelRegistration } from '../../hooks/useTrajectoryIntelligence'
import { useTrajectoryQuery } from '../../hooks/useTrajectoryQuery'
import { querySubset, readLifecycleOptions, signalKeys } from '../../lib/trajectoryQuery'
import { timestamp } from '../../lib/accountFormat'
import { nullableWeight } from '../../lib/trajectoryFormat'
import { label } from '../../lib/format'
import { Empty, EvidenceButtons, Facts, Resource, Source, StatusBadge } from '../account/Shared'
import { ConstellationLinks, TemporalPanel, TrajectoryEvidence, TrajectoryPagination } from './TrajectoryShared'
import type { OpenConstellation } from './TrajectoryShared'

function SignalFilter({ value, apply }: { value: string; apply: (id: string) => void }) {
  const [id, setId] = useState(value)
  return <form className="trajectory-inline-form" onSubmit={(event) => { event.preventDefault(); apply(id) }}><label>Signal ID (optional)<input aria-label="Signal ID filter" value={id} onChange={(event) => setId(event.target.value)} inputMode="numeric" pattern="[1-9][0-9]{0,18}" placeholder="All scoped signals" /></label><button className="button secondary">Apply signal filter</button></form>
}
export function SignalLifecycleSection({ companyId, asOf, active, metadata, register, openGraph }: { companyId: string; asOf: string; active: boolean; metadata: TrajectoryMetadataResponse; register: CancelRegistration; openGraph: OpenConstellation }) {
  const { params, change } = useTrajectoryQuery()
  const query = querySubset(params, signalKeys)
  const load = useCallback((signal: AbortSignal) => getTrajectorySignals(companyId, asOf, readLifecycleOptions(new URLSearchParams(query)), signal), [companyId, asOf, query])
  const result = useTrajectoryIntelligence(`trajectory-signals:${companyId}:${asOf}:${query}`, active, load, register)
  return <div className="trajectory-stack">
    <TemporalPanel title="Signal observations & requirement versions" note="Freshness, confidence, lifecycle and eligibility are independent dimensions.">
      <SignalFilter key={params.get('t_signal')} value={params.get('t_signal') ?? ''} apply={(id) => change({ t_signal: id }, ['t_signal_page', 't_requirement_page'])} />
      <button className="trajectory-text-button" onClick={() => change({}, signalKeys)}>Reset signal filters</button>
      <p className="trajectory-caution">No complete lifecycle transition history is persisted. Observation stamps do not establish an active → paused → completed sequence.</p>
    </TemporalPanel>
    <Resource result={result}>{(data) => <>
      <TemporalPanel title={`Signal observations · ${data.signals.total}`} note="Publication and discovery are separate recorded clocks, not interchangeable dates.">
        {data.signals.items.length ? <div className="trajectory-stack">{data.signals.items.map((signal) => <article className={`trajectory-record ${signal.freshness.effective_status === 'conflicting' ? 'conflicting' : ''}`} key={signal.id} data-signal-id={signal.id}>
          <div className="trajectory-record-title"><Radio size={17} /><h4>{signal.title}</h4><span>#{signal.id}</span></div>
          <div className="trajectory-state-counts"><StatusBadge value={signal.freshness.effective_status} /><StatusBadge value={signal.freshness.eligible ? 'eligible' : 'ineligible'} /><StatusBadge value={signal.verification_status} /></div>
          <Facts entries={[
            ['Publication', timestamp(signal.published_at)], ['Discovery', timestamp(signal.discovered_at)], ['Last confirmation', timestamp(signal.last_seen)], ['Expiry', signal.expires_at ? timestamp(signal.expires_at) : 'Not recorded'],
            ['Stored signal status', label(signal.stored_status)], ['Latest project status', label(signal.project_status)], ['Signal type', label(signal.signal_type)], ['Association', label(signal.association)],
            ['Confidence weight', nullableWeight(signal.confidence)], ['Relevance weight', nullableWeight(signal.relevance)], ['Effective weight', nullableWeight(signal.freshness.effective_weight)], ['Age / days since confirmation', `${signal.freshness.age_days} / ${signal.freshness.days_since_confirmation}`],
          ]} />
          {!signal.freshness.eligible && <p className="trajectory-caution">Ineligible at this reference, even when a stored weight is positive. This is not verified current demand.</p>}
          <Source source={signal.source} />
          <details><summary>Recorded observation stamps · {signal.observations.length} shown</summary><ol className="trajectory-observations">{signal.observations.map((observation) => <li key={observation.evidence_id}><strong>{timestamp(observation.observed_at)}</strong><span>First seen {timestamp(observation.first_seen)} · Last seen {timestamp(observation.last_seen)}</span><span>{observation.source.name} · {label(observation.verification_status)}</span><EvidenceButtons ids={[observation.evidence_id]} /></li>)}</ol>{signal.observations_omitted > 0 && <p>{signal.observations_omitted} additional observation stamps omitted from this preview.</p>}</details>
          <p className="trajectory-footnote">{signal.lifecycle_note}</p>
          <TrajectoryEvidence evidence={signal.evidence} />
          <ConstellationLinks reference={signal.graph} open={openGraph} />
        </article>)}</div> : <Empty name="signal observations" />}
        <TrajectoryPagination data={data.signals} name="Signals" parameter="t_signal_page" sizeParameter="t_signal_size" metadata={metadata} />
      </TemporalPanel>
      <TemporalPanel title={`Persisted requirement versions · ${data.requirements.total}`} note="Extraction-version validity is not a project lifecycle or verified technical compatibility.">
        {data.requirements.items.length ? <div className="trajectory-stack">{data.requirements.items.map((requirement) => <article className="trajectory-record" key={requirement.id} data-requirement-id={requirement.id}>
          <div className="trajectory-record-title"><ListChecks size={17} /><h4>{requirement.category}</h4><span>Version #{requirement.id}</span></div>
          <div className="trajectory-validity"><span><small>Validity begins</small><strong>{timestamp(requirement.valid_from)}</strong></span><span aria-hidden="true">→</span><span><small>Validity ends</small><strong>{requirement.valid_to ? timestamp(requirement.valid_to) : 'Open-ended in latest store'}</strong></span></div>
          <Facts entries={[[ 'Signal', `#${requirement.signal_id}` ], ['Extraction method', label(requirement.extraction_method)], ['Relevance weight', nullableWeight(requirement.relevance)], ['Active version at reference', requirement.version_active_at_reference ? 'Yes' : 'No'], ['Closed in latest store', requirement.closed_in_latest_store ? 'Yes' : 'No']]} />
          {!requirement.valid_to && <p className="trajectory-footnote">No persisted end date. Open-ended validity is not a forecast of continued demand.</p>}
          <details><summary>Stored category matches · {requirement.matches_total}</summary>{requirement.matches.map((match) => <div className="trajectory-match" key={match.id}><strong>{match.product.name}</strong><span>{match.product.sku} · Match #{match.id}</span><div className="trajectory-state-counts"><StatusBadge value={match.eligible ? 'eligible' : 'ineligible'} /><StatusBadge value={match.relationship_confidence_status} /></div><p>Relevance weight {nullableWeight(match.relevance)} · Created {timestamp(match.created_at)}</p><p>{match.stored_explanation ?? 'Stored explanation unavailable in this provenance scope.'}</p><TrajectoryEvidence evidence={match.evidence} /><ConstellationLinks reference={match.graph} open={openGraph} /></div>)}{requirement.matches_omitted > 0 && <p>{requirement.matches_omitted} matches omitted from this preview.</p>}</details>
          <p className="trajectory-footnote">{requirement.interpretation} Product attributes are latest catalogue values.</p>
          <TrajectoryEvidence evidence={requirement.evidence} /><ConstellationLinks reference={requirement.graph} open={openGraph} />
        </article>)}</div> : <Empty name="requirement versions" />}
        <TrajectoryPagination data={data.requirements} name="Requirements" parameter="t_requirement_page" sizeParameter="t_requirement_size" metadata={metadata} />
      </TemporalPanel>
    </>}</Resource>
  </div>
}
