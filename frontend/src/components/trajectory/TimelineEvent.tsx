import { History, ShoppingBag, MousePointer2, Radio, Network, FileClock, Fingerprint } from 'lucide-react'
import type { TimelineItem } from '../../api/trajectoryTypes'
import { money, timestamp } from '../../lib/accountFormat'
import { additionalTimes, nullableWeight, timeMeaning } from '../../lib/trajectoryFormat'
import { label } from '../../lib/format'
import { Facts, Source, StatusBadge } from '../account/Shared'
import { ConstellationLinks, TrajectoryEvidence } from './TrajectoryShared'
import type { OpenConstellation } from './TrajectoryShared'

function EventDetails({ item }: { item: TimelineItem }) {
  const details = item.details
  switch (details.kind) {
    case 'purchase': return <Facts entries={[
      ['Order', details.order_number], ['Stored value', money(details.total_paise, details.currency)], ['Currency', details.currency], ['Seller', details.seller_company_id ? `Company #${details.seller_company_id}` : 'Unattributed seller'],
    ]} />
    case 'session': return <Facts entries={[[ 'Identity resolution', label(details.resolution_status) ]]} />
    case 'activity': return <Facts entries={[[ 'Recorded activity', label(details.event_type) ], ['Product', details.product ? `${details.product.name} · ${details.product.sku}` : 'Product not recorded']]} />
    case 'source_record': return <Facts entries={[[ 'Identity link method', label(details.link_method) ], ['Link confidence status', label(details.link_confidence_status)]]} />
    case 'signal': return <Facts entries={[[ 'Signal type', label(details.signal_type) ], ['Latest project status', label(details.project_status)], ['Effective freshness', label(details.freshness.effective_status)], ['Eligible', details.freshness.eligible ? 'Yes' : 'No'], ['Effective weight', nullableWeight(details.freshness.effective_weight)]]} />
    case 'relationship': return <Facts entries={[[ 'Relationship', label(details.relationship_type) ], ['Direction', `${details.source_node_id} → ${details.target_node_id}`], ['Stored kind', details.relationship_kind ?? 'Unavailable'], ['Confidence status', details.confidence_status ?? 'Unavailable'], ['Temporal state', details.temporal_state ?? 'Unavailable'], ['Freshness', details.freshness_status ?? 'Unavailable'], ['Eligibility', details.eligible == null ? 'Undefined' : details.eligible ? 'Eligible' : 'Ineligible']]} />
    case 'requirement': return <Facts entries={[[ 'Signal', `#${details.signal_id}` ], ['Category', details.category], ['Extraction', label(details.extraction_method)], ['Relevance weight', nullableWeight(details.relevance)], ['Version active at reference', details.version_active_at_reference ? 'Yes' : 'No']]} />
    case 'product_opportunity': return <Facts entries={[[ 'Product', details.product.name ], ['Stored ranking score', details.score], ['Evaluation state', label(details.evaluation_state)], ['Evaluation timing', details.evaluation_timing ? label(details.evaluation_timing) : 'Unavailable'], ['Supplier', 'Legacy recommendation · unattributed']]} />
    case 'opportunity_revision': return <Facts entries={[[ 'Opportunity', `#${details.opportunity_id}` ], ['Historical product', details.product?.name ?? 'Historical product identity unavailable'], ['Recorded ranking score', details.score ?? 'Unavailable'], ['Evaluation state', label(details.evaluation_state)], ['Evaluation timing', details.evaluation_timing ? label(details.evaluation_timing) : 'Unavailable']]} />
    case 'suggested_customer': return <Facts entries={[[ 'Evaluation', details.evaluation_id ?? 'Unavailable' ], ['Recommendation', details.recommendation_id ?? 'Unavailable'], ['Direction', `${details.source_node_id} → ${details.target_node_id}`], ['Stored score', details.score ?? 'Unavailable'], ['Stored rank', details.rank ?? 'Unavailable'], ['Evaluation state', label(details.evaluation_state)], ['Timing', details.evaluation_timing ? label(details.evaluation_timing) : 'Unavailable']]} />
    default: return <p>Detail discriminator unavailable. No historical details have been reconstructed.</p>
  }
}
function EventIcon({ item }: { item: TimelineItem }) {
  switch (item.details.kind) {
    case 'purchase': return <ShoppingBag size={16} />
    case 'activity': case 'session': return <MousePointer2 size={16} />
    case 'signal': case 'requirement': return <Radio size={16} />
    case 'relationship': case 'suggested_customer': return <Network size={16} />
    case 'opportunity_revision': case 'product_opportunity': return <FileClock size={16} />
    case 'source_record': return <Fingerprint size={16} />
    default: return <History size={16} />
  }
}
export function TimelineEvent({ item, eventLabel, openGraph, navigate, asOf }: { item: TimelineItem; eventLabel: string; openGraph: OpenConstellation; navigate: (section: string) => void; asOf: string }) {
  const later = Object.values(item.times).some((value) => typeof value === 'string' && Date.parse(value) > Date.parse(asOf))
  return <li className={`trajectory-event ${item.nature}`} data-event-id={item.id} data-occurred-at={item.occurred_at}>
    <span className="trajectory-event-marker"><EventIcon item={item} /></span>
    <details><summary><span><span className="trajectory-event-kind">{eventLabel}</span><strong>{item.title}</strong><span className="trajectory-event-stamp"><time dateTime={item.occurred_at}>{timestamp(item.occurred_at)}</time> · {timeMeaning(item.timestamp_meaning)}</span></span><span className="trajectory-event-badges"><span>Nature <StatusBadge value={item.nature} /></span>{item.stored_status && <span>Stored status <StatusBadge value={item.stored_status} /></span>}</span></summary>
      <div className="trajectory-event-body">
        {later && <p className="trajectory-caution">Includes later-recorded metadata. This is latest stored knowledge, not what was necessarily known at the reference.</p>}
        {item.event_kind === 'relationship_first_seen' && <p className="trajectory-caution">First observation is not a proven business transition date.</p>}
        {item.event_kind === 'opportunity_revision' && <p className="trajectory-caution">The primary timestamp is snapshot recording time; its evaluation cutoff is a separate clock.</p>}
        <Facts entries={[[ 'Stable record ID', item.id ], ['Stored entity', `${item.entity.kind} #${item.entity.id}`], ['Nature', label(item.nature)], ['Stored status', item.stored_status ?? 'Not recorded'], ['Verification', item.verification_status ?? 'Unavailable'], ['Confidence weight', nullableWeight(item.confidence)], ['Confidence basis', item.confidence_basis ? label(item.confidence_basis) : 'Not recorded']]} />
        <EventDetails item={item} />
        <h4>Recorded clocks · UTC</h4><Facts entries={additionalTimes(item.times)} />
        {item.source ? <Source source={item.source} /> : <p className="trajectory-muted">Source metadata unavailable.</p>}
        <TrajectoryEvidence evidence={item.evidence} />
        <ConstellationLinks reference={item.graph} open={openGraph} />
        {item.workspace_section && <button className="button secondary" onClick={() => item.workspace_section && navigate(item.workspace_section)}>Open account {label(item.workspace_section)}</button>}
      </div>
    </details>
  </li>
}
