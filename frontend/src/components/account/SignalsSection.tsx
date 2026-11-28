import { useCallback } from 'react'
import { getSignals } from '../../api/accountIntelligence'
import {
  useAccountIntelligence,
  useAccountPage,
} from '../../hooks/useAccountIntelligence'
import { safeSourceUrl, timestamp, weight } from '../../lib/accountFormat'
import {
  Panel,
  Facts,
  Empty,
  Resource,
  Pagination,
  StatusBadge,
  EvidenceButtons,
  Source,
} from './Shared'
import type { SectionProps } from './Shared'

export function SignalsSection({ companyId, asOf, active }: SectionProps) {
  const [page, setPage] = useAccountPage('signal_page')
  const load = useCallback(
    (signal: AbortSignal) =>
      getSignals(companyId, { as_of: asOf, page, page_size: 5 }, signal),
    [companyId, asOf, page],
  )
  const result = useAccountIntelligence(`signals:${page}`, active, load)
  return (
    <Resource result={result}>
      {(data) => (
        <Panel
          title={`Business signals · ${data.signals.total}`}
          note="Effective freshness and eligibility are returned by the backend. A positive weight does not establish eligibility."
        >
          {data.signals.items.length ? (
            data.signals.items.map((signal) => {
              const url = safeSourceUrl(signal.source_url)
              const synthetic = /synthetic|fiction|demo/i.test(
                `${signal.source.kind} ${signal.source.purpose} ${signal.source.name}`,
              )
              return (
                <article className="account-row signal-record" key={signal.id}>
                  <div className="record-title">
                    <h3>{signal.title}</h3>
                    <span className="muted">Signal #{signal.id}</span>
                  </div>
                  <div className="inline-badges">
                    <StatusBadge value={signal.freshness.effective_status} />
                    <StatusBadge
                      value={
                        signal.freshness.eligible ? 'eligible' : 'ineligible'
                      }
                    />
                    <StatusBadge value={signal.verification_status} />
                  </div>
                  <p>{signal.description}</p>
                  <Facts
                    entries={[
                      [
                        'Category / type',
                        `${signal.category} / ${signal.signal_type}`,
                      ],
                      ['Association', signal.association],
                      ['Published', timestamp(signal.published_at)],
                      ['Discovered', timestamp(signal.discovered_at)],
                      ['Last seen', timestamp(signal.last_seen)],
                      ['Expires', timestamp(signal.expires_at)],
                      ['Stored status', signal.status],
                      ['Project lifecycle', signal.project_status],
                      ['Confidence weight', weight(signal.confidence)],
                      ['Relevance weight', weight(signal.relevance)],
                      [
                        'Effective weight',
                        weight(signal.freshness.effective_weight),
                      ],
                      [
                        'Age / since confirmation',
                        `${signal.freshness.age_days} / ${signal.freshness.days_since_confirmation} days`,
                      ],
                      ['Source availability', signal.freshness.source_status],
                    ]}
                  />
                  <Source source={signal.source} />
                  {url &&
                    (synthetic ? (
                      <p className="caution-note">
                        Synthetic source URL (not independently verified):{' '}
                        <span className="break-anywhere">{url}</span>
                      </p>
                    ) : (
                      <a
                        className="text-link"
                        href={url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Open source website
                      </a>
                    ))}
                  <EvidenceButtons ids={signal.evidence_ids} />
                  <details className="account-disclosure">
                    <summary>
                      Project requirements ({signal.requirements.length})
                    </summary>
                    <p className="caution-note">
                      Category matches are not confirmed technical
                      compatibility. Confirm specifications, quantities and
                      budgets.
                    </p>
                    {signal.requirements.length ? (
                      signal.requirements.map((requirement) => (
                        <div
                          className="requirement-record"
                          key={requirement.id}
                        >
                          <h4>
                            {requirement.category} · Requirement #
                            {requirement.id}
                          </h4>
                          <p>{requirement.requirement_text}</p>
                          <Facts
                            entries={[
                              [
                                'Extraction method',
                                requirement.extraction_method,
                              ],
                              [
                                'Relevance weight',
                                weight(requirement.relevance),
                              ],
                              ['Valid from', timestamp(requirement.valid_from)],
                              ['Valid to', timestamp(requirement.valid_to)],
                              [
                                'Version status',
                                requirement.version_active
                                  ? 'Active version'
                                  : 'Closed version',
                              ],
                            ]}
                          />
                          <EvidenceButtons ids={[requirement.evidence_id]} />
                          {requirement.matches.length ? (
                            requirement.matches.map((match) => (
                              <div className="match-record" key={match.id}>
                                <h4>{match.product.name}</h4>
                                <small>
                                  {match.product.sku} · {match.product.category}
                                </small>
                                <p>{match.explanation}</p>
                                <Facts
                                  entries={[
                                    [
                                      'Relevance weight',
                                      weight(match.relevance),
                                    ],
                                    [
                                      'Relationship confidence status',
                                      match.relationship_confidence_status,
                                    ],
                                    [
                                      'Eligibility',
                                      match.eligible
                                        ? 'Eligible'
                                        : 'Ineligible',
                                    ],
                                    ['Recorded', timestamp(match.created_at)],
                                  ]}
                                />
                                <EvidenceButtons ids={[match.evidence_id]} />
                              </div>
                            ))
                          ) : (
                            <Empty name="product matches" />
                          )}
                        </div>
                      ))
                    ) : (
                      <Empty name="project requirements" />
                    )}
                  </details>
                </article>
              )
            })
          ) : (
            <Empty name="business signals" />
          )}
          <Pagination data={data.signals} name="signals" onPage={setPage} />
        </Panel>
      )}
    </Resource>
  )
}
