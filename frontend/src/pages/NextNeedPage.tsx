import './leads.css'
import './next-needs.css'
import '../components/account/account.css'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ArrowUpRight, Lightbulb, X } from 'lucide-react'
import { getNextNeedMetadata, getNextNeedOverview, getNextNeeds, getNextNeedDetail } from '../api/nextNeedIntelligence'
import type { NextNeedFilters } from '../api/nextNeedIntelligence'
import type { NeedCompany, NeedEvaluation, NextNeedQuery } from '../api/nextNeedTypes'
import { useAccountIntelligence } from '../hooks/useAccountIntelligence'
import { MultiChoice } from '../components/SearchableMultiChoice'
import { useWorkspace } from '../hooks/useWorkspace'
import { LoadingState, ErrorState } from '../components/Feedback'
import { EvidenceInspector } from '../components/account/EvidenceInspector'
import { timestamp } from '../lib/accountFormat'
import { exactMoney } from '../lib/territoryFormat'
import { awareUTC, utcInput } from '../lib/trajectoryFormat'

const labels: Record<string, string> = { repeat_purchase: 'Completed purchase history', product_gap: 'Supported gap in chosen scope',
  engagement: 'Recorded product interest', project_requirement: 'Applicable requirements', stored_recommendation: 'Retained inference',
  competitor_purchase: 'Other known suppliers', unattributed_purchase: 'Unknown seller records', insufficient_support: 'Insufficient supporting context',
  at_evaluation_cutoff: 'At evaluation cutoff', historical_evaluation: 'Historical evaluation', future_evaluation: 'Future evaluation cutoff', inactive: 'Inactive evaluation' }
const label = (value: string) => labels[value] || value.replaceAll('_', ' ')

function CompanyPicker({ companies, selected, choose }: { companies: NeedCompany[]; selected: string; choose: (id: string) => void }) {
  const [search, setSearch] = useState('')
  const filtered = companies.filter(c => `${c.legal_name} ${c.industry || ''}`.toLowerCase().includes(search.toLowerCase()))
  const current = companies.find(c => c.id === selected)
  return <div className="need-company-picker"><label>Find an account<input type="search" aria-label="Search next-need companies" placeholder="Search company or industry…" value={search} onChange={e => setSearch(e.target.value)}/></label><label>Selected company<select aria-label="Next-need company" value={selected} onChange={e => choose(e.target.value)}><option value="">Choose an existing company</option>{current && !filtered.includes(current) && <option value={current.id}>{current.legal_name}</option>}{filtered.map(c => <option key={c.id} value={c.id}>{c.legal_name}</option>)}</select></label></div>
}


function Reference({ asOf, apply }: { asOf: string; apply: (value: string) => void }) {
  const [value, setValue] = useState(() => utcInput(asOf)), [error, setError] = useState('')
  return <form className="lead-reference" onSubmit={e => { e.preventDefault(); try { apply(awareUTC(value)); setError('') } catch { setError('Enter a valid UTC reference.') } }}><label>Shared reference · UTC<input aria-label="Next-need reference UTC" type="datetime-local" step="1" min="1990-01-01T00:00" max="2100-12-31T23:59:59" required value={value} onChange={e => setValue(e.target.value)}/></label><button>Apply reference</button>{error && <span role="alert">{error}</span>}</form>
}

function Evaluation({ value, title }: { value: NeedEvaluation; title: string }) {
  return <article className="need-evaluation"><h4>{title}</h4><div className="lead-badges"><span>{label(value.evaluation_state)}</span><span>Legacy · supplier unattributed</span><span>{value.category || 'Classification unavailable'}</span></div><strong>{value.score === null ? 'Score unavailable' : `${value.score.toFixed(2)} / 100`}</strong><dl className="need-facts"><div><dt>Evaluation cutoff</dt><dd>{timestamp(value.evaluation_as_of)}</dd></div><div><dt>Generated</dt><dd>{value.generated_at ? timestamp(value.generated_at) : 'Not retained'}</dd></div><div><dt>Recorded</dt><dd>{value.recorded_at ? timestamp(value.recorded_at) : 'No recording timestamp on header'}{value.recorded_after_reference && <b>Recorded after reference</b>}</dd></div><div><dt>Stored confidence weight</dt><dd>{value.confidence === null ? 'Unavailable' : value.confidence.toFixed(4)}</dd></div><div><dt>Method identity</dt><dd>{value.scoring_method || 'Not retained — comparisons are not assumed equivalent'}</dd></div></dl><h4>Original components</h4><div className="need-components">{Object.entries(value.components).map(([key, weight]) => <span key={key}>{label(key)}<strong>{weight === null ? 'Unavailable' : weight.toFixed(4)}</strong></span>)}</div><ul>{value.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul><p className="lead-caution">{value.interpretation}</p></article>
}

function ProductInspection({ companyId, productId, filters, close, changeRevision }: { companyId: string; productId: string; filters: NextNeedFilters; close: () => void; changeRevision: (page: number) => void }) {
  const load = useCallback((signal: AbortSignal) => getNextNeedDetail(companyId, productId, filters, signal), [companyId, productId, filters])
  const result = useAccountIntelligence(`need-detail:${companyId}:${productId}:${JSON.stringify(filters)}`, true, load)
  const [tab, setTab] = useState<'context' | 'history' | 'evidence'>('context'), [evidence, setEvidence] = useState<string>()
  const panel = useRef<HTMLElement>(null)
  useEffect(() => { if (window.matchMedia('(max-width:1200px)').matches) panel.current?.scrollIntoView({ block: 'start' }) }, [productId])
  const data = result.data
  const navigationLabels: Record<string, string> = { account: 'Account Intelligence', graph: 'Knowledge Graph', trajectory: 'Trajectory Future', leads: 'Lead Discovery', territory: 'Territory Atlas' }
  return <aside ref={panel} className="lead-inspection need-inspection" data-testid="next-need-inspection" aria-label="Selected product inspection"><div className="lead-inspection-top"><span className="eyebrow">PRODUCT / SUPPORTING INTELLIGENCE</span><button aria-label="Close product inspection" onClick={close}><X size={17}/></button></div>
    {result.error ? <ErrorState message={result.error.message} onRetry={result.retry}/> : result.loading ? <LoadingState message="Reading product observations and retained evaluations…"/> : data && <>
      <h2>{data.product.name}</h2><p>{data.product.category} · {data.product.sku}</p><div className="lead-badges">{data.product.classifications.map(c => <span key={c}>{label(c)}</span>)}</div>
      <div className="need-detail-tabs" role="group" aria-label="Product inspection view">{(['context', 'history', 'evidence'] as const).map(t => <button key={t} aria-pressed={tab === t} onClick={() => setTab(t)}>{({ context: 'Supporting context', history: 'Revision history', evidence: 'Evidence' })[t]}</button>)}</div>
      {tab === 'context' && <>
        <h3>Why this product appears</h3><ul>{data.product.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul><article className="need-action"><span>{data.product.review_action.origin === 'stored_recommendation' ? 'STORED SUGGESTION · LEGACY SCOPE' : 'REVIEW GUIDANCE · BASED ON OBSERVATIONS'}</span><p>{data.product.review_action.text}</p>{data.product.review_action.evaluation_state && <small>{label(data.product.review_action.evaluation_state)} · verify current relevance before use</small>}<small>{data.product.review_action.interpretation}</small></article>
        <h3>Observed purchase context</h3><dl className="need-facts"><div><dt>Completed purchases · chosen scope</dt><dd>{data.product.purchases.completed_order_count}</dd></div><div><dt>Historical quantity</dt><dd>{data.product.purchases.quantity}</dd></div><div><dt>Last completed purchase</dt><dd>{data.product.purchases.last_completed_at ? timestamp(data.product.purchases.last_completed_at) : 'No attributable completed purchase'}</dd></div><div><dt>Other known suppliers</dt><dd>{data.product.purchases.other_supplier_completed_count} completed orders</dd></div><div><dt>Unknown sellers</dt><dd>{data.product.purchases.unknown_seller_completed_count} completed records</dd></div><div><dt>Recorded-only orders</dt><dd>{data.product.purchases.recorded_only_order_count}</dd></div></dl><p>{exactMoney(data.product.purchases.purchase_totals)}</p><p className="lead-caution">{data.product.purchases.interpretation}</p><p>Observed intervals: {data.product.purchases.intervals_days.length ? data.product.purchases.intervals_days.map(v => `${v.toFixed(2)} days`).join(' · ') : 'Insufficient history for an interval'}. No reorder date is predicted.</p>
        <h3>Public catalogue specifications</h3>{Object.keys(data.specifications).length ? <dl className="need-facts">{Object.entries(data.specifications).map(([key, value]) => <div key={key}><dt>{label(key)}</dt><dd>{value === null ? 'Unavailable' : String(value)}</dd></div>)}</dl> : <p>No allowlisted specifications retained.</p>}<p className="lead-caution">Current catalogue: {data.current_catalogue_suppliers.map(s => s.label).join(' · ') || 'No current offering'}. Offering is not proof of historical supply or stock.</p>
        <h3>Recorded product engagement</h3><div className="lead-badges">{Object.entries(data.product.engagement.event_types).map(([kind, count]) => <span key={kind}>{label(kind)} · {count}</span>)}</div><p className="lead-caution">{data.product.engagement.interpretation}</p>{data.events.map(event => <article className="lead-product" key={event.id}><strong>{label(event.event_type)}</strong><small>{timestamp(event.occurred_at)}</small>{event.evidence_ids.slice(0, 3).map(id => <button className="lead-evidence" key={id} onClick={() => setEvidence(id)}>Evidence #{id}</button>)}</article>)}{!data.events.length && <p>No recorded product interactions.</p>}
        <h3>Requirement versions and signal eligibility</h3>{data.requirements.map(r => <article className="lead-product" key={r.id}><strong>{r.category}</strong><div className="lead-badges"><span>{r.eligible ? 'Applicable requirement' : 'Ineligible requirement'}</span><span>{label(r.relationship_status)}</span><span>{r.version_active ? 'Active version' : 'Closed version'}</span></div><p>{r.reason}</p><small>Valid from {timestamp(r.valid_from)}{r.valid_to ? ` · until ${timestamp(r.valid_to)}` : ''}. {r.interpretation}</small>{r.evidence_ids.map(id => <button className="lead-evidence" key={id} onClick={() => setEvidence(id)}>Evidence #{id}</button>)}</article>)}{!data.requirements.length && <p>No requirement versions match this product in the account context.</p>}
        {data.signals.map(s => <article className="lead-product" key={s.id}><strong>{s.title}</strong><div className="lead-badges"><span>{label(s.effective_status)}</span><span>{s.eligible ? 'Eligible observation' : 'Not current demand support'}</span></div><small>{timestamp(s.published_at)} · source {s.source_status}</small></article>)}
      </>}
      {tab === 'history' && <section data-testid="next-need-history"><h3>Unchanged retained evaluations</h3><p className="lead-caution">Several recordings may share an evaluation cutoff. These are stored ranks, not probabilities or a forecast. No trend line or score delta is calculated.</p>{data.product.latest_applicable_evaluation ? <Evaluation value={data.product.latest_applicable_evaluation} title="Latest applicable retained evaluation"/> : <p>No applicable retained score at this reference.</p>}{data.product.current_header && <Evaluation value={data.product.current_header} title="Latest stored header · may be historical or future-cutoff"/>}<h3>Revision records · {data.revisions_total}</h3><div className="need-revision-scroll"><table><caption>Retained revision records · exact dates and values</caption><thead><tr><th>Revision / product</th><th>Evaluation cutoff · UTC</th><th>Recorded · UTC</th><th>Score / classification</th><th>State</th></tr></thead><tbody>{data.revisions.map(r => <tr key={r.id}><td>#{r.id}<small>{r.product_id ? `Product #${r.product_id}` : 'Historical product unavailable'}</small></td><td>{timestamp(r.evaluation_as_of)}</td><td>{r.recorded_at ? timestamp(r.recorded_at) : 'Unavailable'}{r.recorded_after_reference && <b>Recorded after reference</b>}</td><td>{r.score ?? 'Unavailable'}<small>{r.category || 'Not retained'}</small></td><td>{label(r.evaluation_state)}</td></tr>)}</tbody></table></div>{!data.revisions.length && <p>No retained revisions in this recording filter.</p>}<div className="lead-pagination"><span>Page {data.revision_page} of {Math.max(1, Math.ceil(data.revisions_total / data.revision_page_size))}</span><div><button aria-label="Previous revisions" disabled={data.revision_page <= 1} onClick={() => changeRevision(data.revision_page - 1)}>Previous</button><button aria-label="Next revisions" disabled={data.revision_page * data.revision_page_size >= data.revisions_total} onClick={() => changeRevision(data.revision_page + 1)}>Next</button></div></div><details><summary>Current page: exact historical reasons, components and actions</summary>{data.revisions.map(r => <div key={r.id}><Evaluation value={r} title={`Snapshot #${r.id}`}/><p>{r.action ? `Stored historical action: ${r.action.action} · ${r.action.status}` : 'No action retained in this snapshot.'}</p></div>)}</details><h3>Limited peer context</h3><p>Stored peer component: {data.stored_peer_component ?? 'Unavailable'}. Peer count: unavailable.</p><p className="lead-caution">{data.peer_interpretation}</p></section>}
      {tab === 'evidence' && <><h3>Account-scoped supporting evidence</h3><p>{data.evidence_ids.length} offered · {data.unavailable_evidence_count} unavailable in scope · {data.omitted_evidence_count} omitted from preview</p><div className="lead-evidence-list">{data.evidence_ids.map(id => <button className="lead-evidence" key={id} onClick={() => setEvidence(id)}>Evidence #{id}</button>)}</div>{!data.evidence_ids.length && <p>No inspectable supporting evidence at this company/reference.</p>}</>}
      <nav className="lead-navigation" aria-label="Next-need connected workspaces">{Object.entries(data.product.navigation).map(([key, href]) => <Link key={key} to={href} title={key === 'leads' && !data.supplier_id ? 'Opens broader discovery; choose a supplier there.' : undefined}>{navigationLabels[key]} <ArrowUpRight size={13}/></Link>)}</nav>{!data.supplier_id && <p className="lead-caution">Lead Discovery needs a supplier; that link opens broader discovery for this account.</p>}
      {evidence && <EvidenceInspector companyId={companyId} asOf={data.as_of} evidenceId={evidence} onClose={() => setEvidence(undefined)}/>}
    </>}
  </aside>
}

function ProductSearch({ initial, apply }: { initial: string; apply: (value: string) => void }) {
  const [q, setQ] = useState(initial)
  return <form className="lead-search" onSubmit={e => { e.preventDefault(); apply(q.trim()) }}><input type="search" aria-label="Search next-need products" placeholder="Search product or category…" value={q} onChange={e => setQ(e.target.value)}/><button>Search products</button></form>
}

export default function NextNeedPage() {
  const [params, setParams] = useSearchParams(), { refreshVersion } = useWorkspace()
  const cid = params.get('company_id') || '', asOf = params.get('as_of') || undefined, supplier = params.get('supplier_id') || undefined
  const loadMeta = useCallback((signal: AbortSignal) => getNextNeedMetadata({ company_id: cid || undefined, supplier_id: supplier, as_of: asOf }, signal), [cid, supplier, asOf])
  const meta = useAccountIntelligence(`next-need-meta:${cid}:${supplier}:${asOf}:${refreshVersion}`, true, loadMeta)
  useEffect(() => { if (!asOf && meta.data) setParams(previous => { const next = new URLSearchParams(previous); next.set('as_of', meta.data!.as_of); next.set('reference_mode', meta.data!.reference_mode); return next }, { replace: true }) }, [asOf, meta.data, setParams])
  const raw = params.toString()
  const filters = useMemo<NextNeedFilters>(() => { const p = new URLSearchParams(raw); return {
    as_of: p.get('as_of') || undefined, supplier_id: p.get('supplier_id') || undefined,
    product_ids: p.getAll('product_ids'), categories: p.getAll('categories'), q: p.get('q') || undefined,
    classification: (p.get('classification') || 'all') as NextNeedQuery['classification'],
    population: (p.get('population') || 'supported') as NextNeedQuery['population'], sort: (p.get('sort') || 'evidence') as NextNeedQuery['sort'],
    recording_scope: (p.get('recording_scope') || 'all') as NextNeedQuery['recording_scope'], page: Number(p.get('page') || 1), page_size: 10,
  } }, [raw])
  const filterKey = JSON.stringify(filters)
  const load = useCallback(async (signal: AbortSignal) => { const [overview, products] = await Promise.all([getNextNeedOverview(cid, filters, signal), getNextNeeds(cid, filters, signal)]); return { overview, products } }, [cid, filters])
  const result = useAccountIntelligence(`next-needs:${cid}:${filterKey}:${refreshVersion}`, !!cid && !!asOf && !!meta.data, load)
  const change = (values: Record<string, string | string[] | undefined>) => setParams(previous => { const next = new URLSearchParams(previous); next.delete('product'); next.delete('revision_page'); if (!('page' in values)) next.delete('page'); for (const [key, value] of Object.entries(values)) { next.delete(key); for (const v of Array.isArray(value) ? value : value ? [value] : []) next.append(key, v) } return next })
  const clear = () => setParams(previous => new URLSearchParams([...previous].filter(([key]) => ['company_id', 'supplier_id', 'as_of', 'reference_mode'].includes(key))))
  const selected = params.get('product'), revisionPage = params.get('revision_page') || '1'
  const detailFilters = useMemo(() => ({ ...filters, revision_page: Number(revisionPage), revision_page_size: 10 }), [filters, revisionPage])
  const select = (key: string, value: string) => setParams(previous => { const next = new URLSearchParams(previous); next.set(key, value); if (key === 'product') next.delete('revision_page'); return next })
  const metadata = meta.data, data = result.data
  return <div className="lead-workspace need-workspace"><header className="lead-heading"><div><span className="eyebrow">NEXTRACE / PRODUCT INTELLIGENCE</span><h1>Next-Need Intelligence</h1><p>What might be relevant next — and what should you investigate?</p></div><span className="lead-live"><Lightbulb size={18}/> OBSERVATIONS · RETAINED INTELLIGENCE</span></header>
    {meta.error ? <><ErrorState message={meta.error.message} onRetry={meta.retry}/><button onClick={() => setParams({})}>Reset selection</button></> : !metadata ? <LoadingState message="Reading existing accounts and catalogue options…"/> : <>
      <section className="lead-controls">
        <div className="lead-control-top">
          <Reference key={asOf || metadata.as_of} asOf={asOf || metadata.as_of} apply={v => change({ as_of: v, reference_mode: 'explicit' })}/>
          <button type="button" onClick={clear}>Clear product filters</button>
        </div>
        <CompanyPicker companies={metadata.companies} selected={cid} choose={id => change({ company_id: id })}/>
        <div className="need-catalogue-controls">
          <label>
            <span>Catalogue supplier · optional</span>
            <select aria-label="Next-need supplier" value={supplier || ''} onChange={e => change({ supplier_id: e.target.value, product_ids: [], categories: [] })}>
              <option value="">All catalogue products · no supplier attribution</option>
              {metadata.suppliers.map(s => <option key={s.id} value={s.id}>{s.label.replace('Fictional Demo ', '')}</option>)}
            </select>
          </label>
          <label>
            <span>Catalogue products</span>
            <MultiChoice key={`products:${supplier}`} title="Products" choices={metadata.products} selected={filters.product_ids || []} choose={ids => change({ product_ids: ids })}/>
          </label>
          <label>
            <span>Product categories</span>
            <MultiChoice key={`categories:${supplier}`} title="Categories" choices={metadata.categories.map(c => ({ id: c, label: c }))} selected={filters.categories || []} choose={ids => change({ categories: ids })}/>
          </label>
          <label>
            <span>Recording visibility</span>
            <select aria-label="Next-need recording scope" value={filters.recording_scope} onChange={e => change({ recording_scope: e.target.value })}>
              <option value="all">Include and label later recordings</option>
              <option value="at_or_before_reference">Only recorded by reference</option>
            </select>
          </label>
        </div>
        <p className="lead-help">Current catalogue scope is separate from historical seller attribution. Product/category selections form a union. No purchase date, stock or conversion probability is predicted.</p>
      </section>
      {!cid ? (
        <section className="need-showcase-panel">
          <div className="need-showcase-header">
            <div>
              <span className="eyebrow">CHOOSE AN ACCOUNT</span>
              <h2>Select a Canonical Enterprise Account</h2>
              <p>Explore real product history, engagement, applicable requirements and retained evaluations.</p>
            </div>
            <span className="need-count-pill">{metadata.companies.length} Accounts Available</span>
          </div>
          <div className="need-company-grid">
            {metadata.companies.map((c) => (
              <button
                key={c.id}
                type="button"
                className="need-company-card"
                onClick={() => change({ company_id: c.id })}
              >
                <div className="need-card-header">
                  <div className="need-avatar">
                    {c.legal_name.slice(0, 2).toUpperCase()}
                  </div>
                  <span className="need-id-tag">ID {c.id.padStart(4, '0')}</span>
                </div>
                <div className="need-card-body">
                  <strong>{c.legal_name}</strong>
                  <span>{c.industry || 'Industrial Enterprise'}</span>
                </div>
                <div className="need-card-footer">
                  <span>Inspect next needs</span>
                  <span className="arrow">→</span>
                </div>
              </button>
            ))}
          </div>
        </section>
      ) : result.error ? <><ErrorState message={result.error.message} onRetry={result.retry}/><button onClick={clear}>Reset product filters</button></> : result.loading ? <LoadingState message="Reading product observations and unchanged recommendation history…"/> : data && <>
        <div className="need-account-summary"><div><span className="eyebrow">SELECTED ACCOUNT</span><h2>{data.overview.company?.legal_name}</h2><p>{data.overview.company?.industry || 'Industry unavailable'} · {timestamp(data.overview.as_of)}</p></div><Link to={`/accounts/${cid}?${new URLSearchParams({ as_of: data.overview.as_of })}`}>Open account <ArrowUpRight size={14}/></Link></div>
        <div className="lead-metrics need-metrics">{[
          ['SUPPORTED PRODUCTS', data.overview.metrics.products_with_support], ['RECORDED ENGAGEMENT', data.overview.metrics.engaged_products],
          ['APPLICABLE REQUIREMENTS', data.overview.metrics.requirement_matched_products], ['COMPLETED HISTORY', data.overview.metrics.previously_purchased_products],
          ['SUPPORTED GAPS', data.overview.metrics.product_gaps], ['RETAINED INFERENCE', data.overview.metrics.retained_recommendation_products],
        ].map(([name, value]) => <article key={name}><span>{name}</span><strong>{Number(value).toLocaleString()}</strong><small>Unique products · counts overlap</small></article>)}</div>
        <div className={`lead-results-layout ${selected ? 'has-selection' : ''}`}><section className="lead-results-panel" aria-label="Product opportunity results"><div className="lead-results-heading"><div><span className="eyebrow">PRODUCT OPPORTUNITY EXPLORER</span><h2>{data.products.total} products in this view</h2></div><button onClick={result.retry}>Refresh context</button></div><ProductSearch key={filters.q || ''} initial={filters.q || ''} apply={q => change({ q })}/><div className="lead-result-filters"><label>Opportunity type<select aria-label="Next-need classification" value={filters.classification} onChange={e => change({ classification: e.target.value, ...(e.target.value === 'insufficient_support' ? { population: 'all' } : {}) })}><option value="all">All opportunity types</option>{metadata.classifications.map(c => <option key={c} value={c}>{label(c)}</option>)}</select></label><label>Show<select aria-label="Next-need population" value={filters.population} onChange={e => change({ population: e.target.value })}><option value="supported">Products with supporting context</option><option value="all">All products, including unavailable support</option></select></label><label>Sort<select aria-label="Next-need sort" value={filters.sort} onChange={e => change({ sort: e.target.value })}><option value="evidence">Evidence groups</option><option value="name">Product name</option><option value="stored_score">Original retained score</option><option value="recent_purchase">Last completed purchase</option></select></label></div><p className="lead-caution">{data.overview.metrics.products_considered} products considered. Direct evidence stays discoverable even with low or unavailable legacy scores. A gap needs independent support; unknown sellers do not prove absence.</p>
          {!data.products.items.length ? <div className="lead-empty"><h3>No supported products match this selection</h3><p>Missing observations do not establish absence of business activity. Review all products or change catalogue filters.</p></div> : data.products.items.map(p => <article className={`lead-result ${selected === p.id ? 'selected' : ''}`} key={p.id}><div className="lead-row-title"><div><button className="lead-company-name" onClick={() => select('product', p.id)}>{p.name}</button><p>{p.category} · {p.sku}</p></div><div className="need-score">{p.latest_applicable_evaluation?.score != null ? <><strong>{p.latest_applicable_evaluation.score.toFixed(2)}</strong><small>{p.latest_applicable_evaluation.category || 'Unclassified'} · legacy scope</small></> : <small>No applicable retained score</small>}</div></div><div className="lead-badges">{p.classifications.map(c => <span key={c}>{label(c)}</span>)}</div><p>{p.reasons[0]}</p><div className="need-row-context"><span>{p.purchases.completed_order_count} completed in scope</span><span>{p.engagement.event_count} interactions</span><span>{p.applicable_requirement_count} applicable matches</span><span>{p.retained_revision_count} retained revisions</span></div><div className="need-row-action"><small>{p.review_action.origin === 'stored_recommendation' ? 'Stored suggestion' : 'Review guidance'} · {p.review_action.text}</small><button onClick={() => select('product', p.id)}>Inspect product →</button></div></article>)}
          <div className="lead-pagination"><span>Page {data.products.page} of {data.products.total_pages || 1}</span><div><button disabled={data.products.page <= 1} onClick={() => change({ page: String(data.products.page - 1) })}>Previous</button><button disabled={data.products.page >= data.products.total_pages} onClick={() => change({ page: String(data.products.page + 1) })}>Next</button></div></div>
        </section>{selected && <ProductInspection key={`${cid}:${selected}:${filterKey}:${refreshVersion}`} companyId={cid} productId={selected} filters={detailFilters} close={() => change({})} changeRevision={page => select('revision_page', String(page))}/>}</div><details className="lead-notes"><summary>Interpretation, scoring scope and limits</summary><ul>{data.overview.interpretation.map(t => <li key={t}>{t}</li>)}</ul></details>
      </>}
    </>}
  </div>
}
