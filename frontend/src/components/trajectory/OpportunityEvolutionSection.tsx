import { useCallback, useState } from 'react'
import { Link } from 'react-router-dom'
import { nextNeedHref } from '../../lib/nextNeedNavigation'
import type { StoredComponents, TrajectoryMetadataResponse } from '../../api/trajectoryTypes'
import { getTrajectoryOpportunities } from '../../api/trajectoryIntelligence'
import { useTrajectoryIntelligence } from '../../hooks/useTrajectoryIntelligence'
import type { CancelRegistration } from '../../hooks/useTrajectoryIntelligence'
import { useTrajectoryQuery } from '../../hooks/useTrajectoryQuery'
import { opportunityKeys, querySubset, readEvolutionOptions } from '../../lib/trajectoryQuery'
import { timestamp } from '../../lib/accountFormat'
import { nullableWeight } from '../../lib/trajectoryFormat'
import { label } from '../../lib/format'
import { Empty, EvidenceButtons, Facts, Resource, StatusBadge } from '../account/Shared'
import { ConstellationLinks, TemporalPanel, TrajectoryEvidence, TrajectoryPagination } from './TrajectoryShared'
import type { OpenConstellation } from './TrajectoryShared'
import { RevisionChart } from './RevisionChart'

function Components({ components }: { components: StoredComponents }) {
  return <Facts entries={Object.entries(components).map(([key, value]) => [label(key), nullableWeight(value)])} />
}
function OpportunityFilter({ value, apply }: { value: string; apply: (id: string) => void }) {
  const [id, setId] = useState(value)
  return <form className="trajectory-inline-form" onSubmit={(event) => { event.preventDefault(); apply(id) }}><label>Opportunity ID (optional)<input aria-label="Opportunity ID filter" inputMode="numeric" pattern="[1-9][0-9]{0,18}" value={id} placeholder="All stored opportunities" onChange={(event) => setId(event.target.value)} /></label><button className="button secondary">Apply opportunity filter</button></form>
}
export function OpportunityEvolutionSection({ companyId, asOf, active, metadata, register, openGraph }: { companyId: string; asOf: string; active: boolean; metadata: TrajectoryMetadataResponse; register: CancelRegistration; openGraph: OpenConstellation }) {
  const { params, change, toggle } = useTrajectoryQuery()
  const query = querySubset(params, opportunityKeys)
  const load = useCallback((signal: AbortSignal) => getTrajectoryOpportunities(companyId, asOf, readEvolutionOptions(new URLSearchParams(query)), signal), [companyId, asOf, query])
  const result = useTrajectoryIntelligence(`trajectory-opportunities:${companyId}:${asOf}:${query}`, active, load, register)
  const pages = ['t_header_page', 't_revision_page', 't_suggestion_page']
  const selected = params.getAll('t_evaluation')
  return <div className="trajectory-stack">
    <TemporalPanel title="Stored opportunity evolution" note="Latest headers, retained recordings and customer suggestions are separate collections. No new evaluation runs.">
      <Link className="button secondary" to={nextNeedHref(companyId, asOf)}>Open Next-Need Intelligence ↗</Link>
      <OpportunityFilter key={params.get('t_opportunity')} value={params.get('t_opportunity') ?? ''} apply={(id) => change({ t_opportunity: id }, pages)} />
      <details className="trajectory-filter-list"><summary>Evaluation states · {selected.length ? `${selected.length} selected` : 'All states'}</summary><div>{metadata.evaluation_states.map((state) => <label key={state}><input key={`${state}:${selected.includes(state)}`} type="checkbox" defaultChecked={selected.includes(state)} onChange={(event) => toggle('t_evaluation', state, event.target.checked, pages)} />{label(state)}</label>)}</div></details>
      <button className="trajectory-text-button" onClick={() => change({}, opportunityKeys)}>Reset opportunity filters</button>
      <p className="trajectory-caution">Future means stored prospective intelligence, not confirmed future events. Scores are rankings and confidence values are uncalibrated weights. Historical scoring methods are not asserted comparable.</p>
    </TemporalPanel>
    <Resource result={result}>{(data) => <>
      <p className="trajectory-footnote">{data.interpretation}</p>
      <TemporalPanel title={`Latest stored product headers · ${data.opportunities.total}`} note="Legacy product recommendations remain supplier unattributed. Catalogue ownership does not restore historical supplier attribution.">
        {data.opportunities.items.length ? <div className="trajectory-stack">{data.opportunities.items.map((row) => <details className="trajectory-record" key={row.id} data-opportunity-id={row.id}><summary><span><strong>{row.product.name}</strong><small>Opportunity #{row.id} · {row.product.sku} · {row.revision_count} retained revisions</small></span><span>Score {row.score} <StatusBadge value={row.evaluation_state} /></span></summary>
          <div className="trajectory-record-body">{row.generated_after_reference && <p className="trajectory-caution">Generated after the selected reference. This is the latest retained header, not an as-known-then header.</p>}
            <Facts entries={[[ 'Evaluation cutoff', timestamp(row.evaluation_as_of) ], ['Generation', timestamp(row.generated_at)], ['Evaluation timing', row.evaluation_timing ? label(row.evaluation_timing) : 'Unavailable'], ['Confidence weight', nullableWeight(row.confidence)], ['Stored status', label(row.stored_status)], ['Category', row.category], ['Product gap inference', row.is_product_gap ? 'Yes' : 'No'], ['Supplier scope', 'Legacy single supplier · unattributed']]} />
            <h4>Stored reasons</h4><ul>{row.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>{row.reasons_omitted > 0 && <p>{row.reasons_omitted} reasons omitted.</p>}
            <Components components={row.components} />
            <p>{row.sales_action ? `Stored action #${row.sales_action.id}: ${row.sales_action.action} · ${label(row.sales_action.status)}` : 'No stored action available.'}</p>
            <p className="trajectory-footnote">{row.header_semantics}</p><TrajectoryEvidence evidence={row.evidence} /><ConstellationLinks reference={row.graph} open={openGraph} />
            <button className="button secondary" onClick={() => change({ t_opportunity: row.id }, pages)}>Focus opportunity #{row.id}</button>
            <Link className="button secondary" to={nextNeedHref(companyId, asOf, { product_ids: [row.product.id], population: 'all' })}>Review product in Next-Need Intelligence ↗</Link>
          </div>
        </details>)}</div> : <Empty name="stored product headers" />}
        <TrajectoryPagination data={data.opportunities} name="Headers" parameter="t_header_page" sizeParameter="t_header_size" metadata={metadata} />
      </TemporalPanel>
      <TemporalPanel title={`Retained revision recordings · ${data.revisions.total}`} note="Several recordings may share one evaluation cutoff. Recording time and evaluation time remain separate.">
        <RevisionChart revisions={data.revisions.items} asOf={asOf} />
        {data.revisions.items.length ? <div className="trajectory-table-scroll"><table className="trajectory-revisions"><caption>Exact retained revision records · current page</caption><thead><tr><th>Revision / opportunity</th><th>Historical product</th><th>Evaluation cutoff · UTC</th><th>Recorded · UTC</th><th>Stored score</th><th>State / timing</th><th>Snapshot</th></tr></thead><tbody>{data.revisions.items.map((row) => <tr key={row.id} data-revision-row={row.id}>
          <td>#{row.id}<small>Opportunity #{row.opportunity_id}</small></td><td>{row.product?.name ?? 'Historical product identity unavailable'}<small>Latest header product: {row.current_product.name}</small></td><td>{timestamp(row.evaluation_as_of)}</td><td>{timestamp(row.recorded_at)}{row.recorded_after_reference && <strong className="trajectory-later">Recorded after reference</strong>}</td><td>{row.score ?? 'Unavailable'}</td><td><StatusBadge value={row.evaluation_state} /><small>{row.evaluation_timing ? label(row.evaluation_timing) : 'Timing unavailable'}</small></td>
          <td><details><summary>Snapshot #{row.id} details</summary><Facts entries={[[ 'Snapshot generation', row.generated_at ? timestamp(row.generated_at) : 'Not retained' ], ['Confidence weight', nullableWeight(row.confidence)], ['Stored status', row.stored_status ?? 'Not retained'], ['Category', row.category ?? 'Not retained'], ['Product gap inference', row.is_product_gap === null ? 'Not retained' : row.is_product_gap ? 'Yes' : 'No'], ['Supplier', 'Legacy recommendation · unattributed']]} />
            <p>{row.product_note}</p><h4>Retained reasons</h4>{row.reasons === null ? <p>Historical reasons not retained.</p> : row.reasons.length ? <ul>{row.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul> : <p>No reasons in this snapshot.</p>}{row.reasons_omitted != null && row.reasons_omitted > 0 && <p>{row.reasons_omitted} reasons omitted.</p>}
            <Components components={row.components} /><p>{row.sales_action ? `Retained action #${row.sales_action.id}: ${row.sales_action.action} · ${label(row.sales_action.status)}` : 'Historical action not retained.'}</p><p>{row.snapshot_note}</p><TrajectoryEvidence evidence={row.evidence} /><p>No graph record exists for this revision.</p>
          </details></td>
        </tr>)}</tbody></table></div> : <Empty name="retained revisions" />}
        <TrajectoryPagination data={data.revisions} name="Revisions" parameter="t_revision_page" sizeParameter="t_revision_size" metadata={metadata} />
      </TemporalPanel>
      <TemporalPanel title={`Stored customer suggestions · ${data.suggested_customers.total}`} note="Inferred suggested customers remain separate from observed CUSTOMER_OF relationships. Related companies are public-summary leaves.">
        {data.suggested_customers.items.length ? <div className="trajectory-suggestions">{data.suggested_customers.items.map(({ relationship: edge, related_company: company, interpretation }) => <article className="trajectory-record" key={edge.id}>
          <h4>{company.legal_name}</h4><p>{company.industry ?? 'Industry unavailable'} · Company #{company.id}</p><div className="trajectory-state-counts"><StatusBadge value={edge.relationship_nature} /><StatusBadge value={edge.confidence_status} /><StatusBadge value={edge.freshness_status} /></div>
          <Facts entries={[[ 'Stored relationship', edge.id ], ['Evaluation cutoff', edge.recommendation ? timestamp(edge.recommendation.as_of) : 'Unavailable'], ['Evaluation recorded', edge.recommendation ? timestamp(edge.recommendation.recorded_at) : 'Unavailable'], ['Stored rank / score', `${edge.recommendation?.rank ?? 'Unavailable'} / ${edge.recommendation?.score ?? 'Unavailable'}`], ['Confidence weight', nullableWeight(edge.confidence)], ['Lifecycle', edge.status ?? 'Unavailable'], ['Cutoff timing', !edge.recommendation ? 'Unavailable' : Date.parse(edge.recommendation.as_of) < Date.parse(asOf) ? 'Before selected reference' : Date.parse(edge.recommendation.as_of) > Date.parse(asOf) ? 'After selected reference' : 'At selected reference']]} />
          <p className="trajectory-footnote">{interpretation}</p><div className="trajectory-evidence"><p>{edge.evidence_ids.length} offered evidence references · {edge.unavailable_evidence_count} unavailable</p><EvidenceButtons ids={edge.evidence_ids} />{edge.evidence_note && <p>{edge.evidence_note}</p>}</div>
          <ConstellationLinks reference={{ node_id: null, edge_id: edge.id }} open={openGraph} />
        </article>)}</div> : <Empty name="stored customer suggestions" />}
        <TrajectoryPagination data={data.suggested_customers} name="Suggestions" parameter="t_suggestion_page" sizeParameter="t_suggestion_size" metadata={metadata} />
      </TemporalPanel>
    </>}</Resource>
  </div>
}
