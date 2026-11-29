import { useCallback } from 'react'
import { Link } from 'react-router-dom'
import { nextNeedHref } from '../../lib/nextNeedNavigation'
import { getOpportunities } from '../../api/accountIntelligence'
import {
  useAccountIntelligence,
  useAccountPage,
} from '../../hooks/useAccountIntelligence'
import { timestamp, weight } from '../../lib/accountFormat'
import {
  Panel,
  Facts,
  Empty,
  Resource,
  Pagination,
  StatusBadge,
  EvidenceButtons,
} from './Shared'
import type { SectionProps } from './Shared'

export function OpportunitiesSection({
  companyId,
  asOf,
  active,
}: SectionProps) {
  const [page, setPage] = useAccountPage('opportunity_page')
  const load = useCallback(
    (signal: AbortSignal) =>
      getOpportunities(companyId, { as_of: asOf, page, page_size: 5 }, signal),
    [companyId, asOf, page],
  )
  const result = useAccountIntelligence(`opportunities:${page}`, active, load)
  return (
    <Resource result={result}>
      {(data) => (
        <Panel
          title={`Stored opportunities · ${data.opportunities.total}`}
          note={data.interpretation}
        >
          <p className="caution-note">
            Legacy recommendation — supplier unattributed. Catalogue ownership
            does not establish which supplier a historical score was calculated
            for. Sales actions below are stored suggestions.
          </p>
          {data.opportunities.items.length ? (
            data.opportunities.items.map((item) => (
              <article className="account-row opportunity-record" key={item.id}>
                <div className="record-title">
                  <div>
                    <h3>{item.product.name}</h3>
                    <Link to={nextNeedHref(companyId, asOf, { product_ids: [String(item.product.id)], population: 'all' })}>Review product in Next-Need Intelligence ↗</Link>
                    <small>
                      {item.product.sku} · {item.product.category}
                    </small>
                  </div>
                  <div className="ranking-score">
                    <strong>{item.score}</strong>
                    <span>/ 100 ranking score</span>
                  </div>
                </div>
                <div className="inline-badges">
                  <StatusBadge value={item.freshness_status} />
                  <StatusBadge value={item.status} />
                  <StatusBadge
                    value={item.is_current ? 'at_stored_cutoff' : 'not_current'}
                  />
                  {item.is_product_gap && <StatusBadge value="product_gap" />}
                </div>
                <Facts
                  entries={[
                    ['Evaluation cutoff', timestamp(item.as_of)],
                    ['Generated', timestamp(item.generated_at)],
                    ['Stored confidence weight', weight(item.confidence)],
                    ['Opportunity category', item.category],
                    [
                      'Supplier scope',
                      'Legacy recommendation — supplier unattributed.',
                    ],
                    ['Supplier ID', item.supplier_company_id ?? 'Unattributed'],
                    [
                      'Catalogue owners (separate from score attribution)',
                      item.catalogue_owners
                        .map((owner) => `${owner.legal_name} (#${owner.id})`)
                        .join(', ') || 'None recorded',
                    ],
                  ]}
                />
                <p className="account-note">{item.freshness_note}</p>
                <details className="account-disclosure">
                  <summary>Explain recommendation #{item.id}</summary>
                  <h4>Stored reasons</h4>
                  {item.reasons.length ? (
                    <ul>
                      {item.reasons.map((reason, index) => (
                        <li key={index}>{reason}</li>
                      ))}
                    </ul>
                  ) : (
                    <p>No stored reasons available.</p>
                  )}
                  <h4>Stored score components</h4>
                  <Facts
                    entries={Object.entries(item.components).map(
                      ([name, value]) => [name, weight(value)],
                    )}
                  />
                  <p className="muted">
                    Stored component values are displayed without rescaling.
                  </p>
                  <h4>Supporting signal states</h4>
                  {Object.keys(item.supporting_signal_statuses).length ? (
                    <Facts
                      entries={Object.entries(
                        item.supporting_signal_statuses,
                      ).map(([id, status]) => [
                        `Signal #${id}`,
                        <StatusBadge value={status} />,
                      ])}
                    />
                  ) : (
                    <p>No supporting signal states available.</p>
                  )}
                  <Facts
                    entries={[
                      [
                        'Related signal IDs',
                        item.related_signal_ids.join(', ') || 'None recorded',
                      ],
                      [
                        'Related requirement IDs',
                        item.related_requirement_ids.join(', ') ||
                          'None recorded',
                      ],
                    ]}
                  />
                  <h4>Supporting evidence contributions</h4>
                  {item.supporting_evidence.length ? (
                    item.supporting_evidence.map((support, index) => (
                      <div
                        className="match-record"
                        key={`${support.evidence_id}:${index}`}
                      >
                        <Facts
                          entries={[
                            ['Component', support.component],
                            ['Stored contribution', support.contribution],
                            [
                              'Contribution state',
                              support.is_current
                                ? 'Current at evaluation'
                                : 'Not current',
                            ],
                          ]}
                        />
                        <p>{support.explanation}</p>
                        <EvidenceButtons ids={[support.evidence_id]} />
                      </div>
                    ))
                  ) : (
                    <Empty name="supporting evidence" />
                  )}
                  <h4>Suggested sales action</h4>
                  {item.sales_action ? (
                    <p>
                      {item.sales_action.action}{' '}
                      <StatusBadge value={item.sales_action.status} />
                    </p>
                  ) : (
                    <p className="muted">No stored sales action available.</p>
                  )}
                  <h4>Stored revisions · {item.revisions.length}</h4>
                  <p className="muted">
                    Evaluation cutoffs and recording dates are distinct.
                    Revisions may share a cutoff and do not form a chronological
                    forecast.
                  </p>
                  {item.revisions.length ? (
                    item.revisions.map((revision) => (
                      <div className="match-record" key={revision.id}>
                        <Facts
                          entries={[
                            ['Revision ID', revision.id],
                            ['Evaluation cutoff', timestamp(revision.as_of)],
                            ['Recorded', timestamp(revision.recorded_at)],
                            [
                              'Ranking score',
                              revision.score === null
                                ? 'Not provided'
                                : `${revision.score} / 100`,
                            ],
                            ['Confidence weight', weight(revision.confidence)],
                            ['Status', revision.status],
                          ]}
                        />
                        <ul>
                          {revision.reasons.map((reason, index) => (
                            <li key={index}>{reason}</li>
                          ))}
                        </ul>
                        <EvidenceButtons ids={revision.evidence_ids} />
                      </div>
                    ))
                  ) : (
                    <Empty name="stored revisions" />
                  )}
                </details>
              </article>
            ))
          ) : (
            <Empty name="stored opportunities" />
          )}
          <Pagination
            data={data.opportunities}
            name="opportunities"
            onPage={setPage}
          />
        </Panel>
      )}
    </Resource>
  )
}
