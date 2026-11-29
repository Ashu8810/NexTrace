import { ArrowRight, History, Radio, Sparkles } from 'lucide-react'
import type { TrajectoryOverviewResponse, TemporalCoverage } from '../../api/trajectoryTypes'
import type { TrajectoryView } from '../../lib/trajectoryQuery'
import { money, timestamp } from '../../lib/accountFormat'
import { label } from '../../lib/format'
import { StatusBadge } from '../account/Shared'
import { TemporalPanel, TrajectoryEvidence } from './TrajectoryShared'

export function Coverage({ coverage }: { coverage: TemporalCoverage }) {
  const ranges = [
    ['Primary event time', coverage.timeline_primary_time_range],
    ['Observed event time', coverage.observed_event_time_range],
    ['Recording time', coverage.recording_time_range],
    ['Evaluation cutoff', coverage.evaluation_time_range],
  ] satisfies Array<[string, TemporalCoverage['timeline_primary_time_range']]>
  return <TemporalPanel title="What the records cover" note="Available observations, not continuous history or a company founding date.">
    <div className="trajectory-coverage">{ranges.map(([name, range]) => <div key={name}><span>{name}</span>
      <strong>{range.minimum ? timestamp(range.minimum) : 'Unavailable'}</strong><small>through {range.maximum ? timestamp(range.maximum) : 'unavailable'}</small>
    </div>)}</div>
    <p className="trajectory-footnote">{coverage.recording_note} Evaluation coverage may extend beyond the reference because retained knowledge is inspectable.</p>
  </TemporalPanel>
}
export function TrajectoryOverview({ data, select, navigate }: { data: TrajectoryOverviewResponse; select: (view: TrajectoryView) => void; navigate: (section: string) => void }) {
  const { past, present, future } = data
  return <div className="trajectory-stack">
    <div className="trajectory-perspective-cards">
      <section className="trajectory-perspective-card past"><div className="trajectory-card-kicker"><History size={17} /> PAST <span>01</span></div>
        <h3>Recorded history</h3><p>Purchases, engagement and retained observations.</p>
        <strong className="trajectory-big-value">{money(past.purchases.completed_value_paise, past.purchases.currency)}</strong><span className="trajectory-caption">Completed customer purchase value</span>
        <dl><div><dt>Completed / stored orders</dt><dd>{past.purchases.completed_order_count} / {past.purchases.order_count}</dd></div><div><dt>Events / browsing sessions</dt><dd>{past.activity.event_count} / {past.activity.session_count}</dd></div><div><dt>Timeline records</dt><dd>{past.timeline_item_count}</dd></div><div><dt>Retained recordings by reference</dt><dd>{past.retained_revision_recording_events}</dd></div></dl>
        <button onClick={() => select('past')}>Explore recorded history <ArrowRight size={14} /></button>
      </section>
      <section className="trajectory-perspective-card present"><div className="trajectory-card-kicker"><Radio size={17} /> PRESENT <span>02</span></div>
        <h3>Intelligence at the pin</h3><p>Applicable observations within an explicit window.</p>
        <strong className="trajectory-big-value">{present.recent_activity.summary.event_count}<small> observed events</small></strong><span className="trajectory-caption">{present.recent_activity.window_days}-day inclusive observation window</span>
        <dl><div><dt>Signals / eligible signals</dt><dd>{present.signal_count} / {present.eligible_signal_count}</dd></div><div><dt>Active / stored requirement versions</dt><dd>{present.active_requirement_version_count} / {present.requirement_version_count}</dd></div></dl>
        <div className="trajectory-state-counts">{present.signal_freshness_counts.map((row) => <span key={row.state}><StatusBadge value={row.state} /> {row.count}</span>)}</div>
        <button onClick={() => select('present')}>Inspect present context <ArrowRight size={14} /></button>
      </section>
      <section className="trajectory-perspective-card future"><div className="trajectory-card-kicker"><Sparkles size={17} /> FUTURE <span>03</span></div>
        <h3>Stored possibilities</h3><p>Existing prospective inferences, with evidence.</p>
        <strong className="trajectory-big-value">{future.stored_product_opportunity_count}<small> product headers</small></strong><span className="trajectory-caption">Latest stored recommendations · no new evaluation</span>
        <dl><div><dt>Retained revisions</dt><dd>{future.stored_revision_count}</dd></div><div><dt>Suggested customers</dt><dd>{future.stored_suggested_customer_count}</dd></div><div><dt>Eligible / stored project matches</dt><dd>{future.eligible_project_product_match_count} / {future.stored_project_product_match_count}</dd></div></dl>
        <button onClick={() => select('future')}>Explore stored opportunities <ArrowRight size={14} /></button>
      </section>
    </div>
    <p className="trajectory-interpretation">{data.interpretation}</p>
    <div className="trajectory-two-columns">
      <TemporalPanel title="Purchase attribution" note={past.purchases.interpretation}>
        {past.purchases.by_supplier_and_currency.length ? <div className="trajectory-table-scroll"><table><caption>Exact completed purchase buckets</caption><thead><tr><th>Seller</th><th>Currency</th><th>Completed orders</th><th>Purchase value</th></tr></thead><tbody>{past.purchases.by_supplier_and_currency.map((row) => <tr key={`${row.seller_company_id}:${row.currency}`}><td>{row.seller_company_id ? `Company #${row.seller_company_id}` : 'Unattributed seller'}</td><td>{row.currency}</td><td>{row.completed_order_count}</td><td>{money(row.completed_value_paise, row.currency)}</td></tr>)}</tbody></table></div> : <p>No completed purchase buckets recorded at this reference.</p>}
        <div className="trajectory-links"><button className="button secondary" onClick={() => navigate('purchases')}>Open purchases</button><button className="button secondary" onClick={() => navigate('activity')}>Open activity</button></div>
      </TemporalPanel>
      <TemporalPanel title="Present observation window" note="Observed engagement is not verified current demand.">
        <dl className="trajectory-facts"><div><dt>Inclusive start</dt><dd>{timestamp(present.recent_activity.window_from)}</dd></div><div><dt>Inclusive end</dt><dd>{timestamp(present.recent_activity.window_to)}</dd></div><div><dt>Sessions in window</dt><dd>{present.recent_activity.summary.session_count}</dd></div></dl>
        <div className="trajectory-state-counts">{present.relationship_nature_counts.map((row) => <span key={row.state}>{label(row.state)} relationships <strong>{row.count}</strong></span>)}</div>
      </TemporalPanel>
    </div>
    <Coverage coverage={data.coverage} />
    <TemporalPanel title="Account provenance" note="The bounded preview is separate from complete availability counts."><TrajectoryEvidence evidence={data.evidence} /></TemporalPanel>
  </div>
}
