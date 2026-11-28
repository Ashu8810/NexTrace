import type { NodeResponse } from '../../api/graphTypes'
import { Facts, StatusBadge } from '../account/Shared'
import {
  money,
  timestamp,
  weight,
  safeSourceUrl,
} from '../../lib/accountFormat'

export function NodeDetails({
  details,
  synthetic,
}: {
  details: NodeResponse['details']
  synthetic: boolean
}) {
  switch (details.entity_kind) {
    case 'companies':
      return (
        <>
          <Facts
            entries={[
              ['Account context', details.context],
              ['Industry', details.industry],
              ['Company size', details.company_size],
              [
                'Website',
                safeSourceUrl(details.website) ? (
                  synthetic ? (
                    <span>{details.website} · synthetic website</span>
                  ) : (
                    <a
                      className="text-link"
                      href={safeSourceUrl(details.website)}
                      target="_blank"
                      rel="noreferrer"
                    >
                      {details.website}
                    </a>
                  )
                ) : (
                  'Not provided'
                ),
              ],
              ['Updated', timestamp(details.updated_at)],
            ]}
          />
          {details.context === 'related_company_public_summary' && (
            <p className="graph-notice">
              Public summary of a related company. This view does not open its
              private account records.
            </p>
          )}
        </>
      )
    case 'company_records':
      return (
        <Facts
          entries={[
            ['Identity record state', details.candidate_state],
            ['GSTIN', details.gstin],
            ['Domain', details.domain],
            ['PIN', details.pin_code],
            ['Link method', details.link_method],
            ['Link confidence state', details.link_confidence_status],
            ['Observed', timestamp(details.observed_at)],
            ['Imported', timestamp(details.imported_at)],
          ]}
        />
      )
    case 'contacts':
      return (
        <>
          <Facts
            entries={[
              ['Designation', details.designation],
              ['Recorded purpose', details.purpose],
            ]}
          />
          <p className="graph-small">
            Minimal business contact details. Private fields are not
            reconstructed.
          </p>
        </>
      )
    case 'locations':
      return (
        <Facts
          entries={[
            ['Address type', details.address_type],
            ['City', details.city],
            ['District', details.district],
            ['State', details.state],
            ['Country', details.country],
            ['PIN', details.pin_code],
            ['Primary location', details.is_primary ? 'Yes' : 'No'],
            ['Observed', timestamp(details.observed_at)],
          ]}
        />
      )
    case 'orders':
      return (
        <Facts
          entries={[
            ['Order number', details.order_number],
            ['Order date', timestamp(details.order_date)],
            ['Observed', timestamp(details.observed_at)],
            ['Order value', money(details.total_paise, details.currency)],
            ['Currency', details.currency],
            ['Seller ID', details.seller_company_id ?? 'Unattributed'],
          ]}
        />
      )
    case 'sessions':
      return (
        <Facts
          entries={[
            ['Started', timestamp(details.started_at)],
            ['Ended', timestamp(details.ended_at)],
            ['Resolution status', details.resolution_status],
          ]}
        />
      )
    case 'activity_events':
      return (
        <Facts
          entries={[
            ['Event type', details.event_type],
            ['Event time', timestamp(details.event_time)],
            ['Search query', details.search_query],
            ['Product ID', details.product_id],
          ]}
        />
      )
    case 'business_signals':
      return (
        <>
          <Facts
            entries={[
              ['Signal type', details.signal_type],
              ['Category', details.category],
              ['Project lifecycle', details.project_status],
              ['Published', timestamp(details.published_at)],
              ['Discovered', timestamp(details.discovered_at)],
              ['Last seen', timestamp(details.last_seen)],
              ['Expires', timestamp(details.expires_at)],
              [
                'Freshness',
                <StatusBadge value={details.freshness.effective_status} />,
              ],
              [
                'Signal eligibility',
                details.freshness.eligible ? 'Eligible' : 'Ineligible',
              ],
              ['Effective weight', weight(details.freshness.effective_weight)],
              ['Age', `${details.freshness.age_days} days`],
              [
                'Since confirmation',
                `${details.freshness.days_since_confirmation} days`,
              ],
              ['Source status', details.freshness.source_status],
            ]}
          />
          {details.source_url && (
            <p className="graph-small">
              {synthetic
                ? 'Synthetic source URL (not independently verified): '
                : 'Source URL: '}
              {synthetic || !safeSourceUrl(details.source_url) ? (
                <span>{details.source_url}</span>
              ) : (
                <a
                  className="text-link"
                  href={safeSourceUrl(details.source_url)}
                  target="_blank"
                  rel="noreferrer"
                >
                  {details.source_url}
                </a>
              )}
            </p>
          )}
        </>
      )
    case 'project_requirements':
      return (
        <>
          <Facts
            entries={[
              ['Category', details.category],
              ['Extraction method', details.extraction_method],
              ['Relevance weight', weight(details.relevance)],
              ['Valid from', timestamp(details.valid_from)],
              ['Valid to', timestamp(details.valid_to)],
              [
                'Version',
                details.version_active ? 'Active version' : 'Closed version',
              ],
            ]}
          />
          <p className="graph-notice">
            Extracted requirement. Category matches do not establish technical
            suitability; confirm specifications, quantities and budget.
          </p>
        </>
      )
    case 'company_capabilities':
      return (
        <Facts
          entries={[
            ['Capability kind', details.kind],
            ['Recorded state', details.state],
            ['Last verified', timestamp(details.last_verified)],
          ]}
        />
      )
    case 'products':
      return (
        <Facts
          entries={[
            ['SKU', details.sku],
            ['Product category', details.category],
            ['Subcategory', details.subcategory],
            ['Brand', details.brand],
            ['Stock status', details.stock_status],
          ]}
        />
      )
    case 'product_categories':
      return <Facts entries={[['Category name', details.name]]} />
    default:
      return <p>Entity-specific details are unavailable.</p>
  }
}
