import { useCallback } from 'react'
import type { EvidenceItem } from '../../api/accountTypes'
import { getEvidence } from '../../api/accountIntelligence'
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
  Source,
} from './Shared'
import type { SectionProps } from './Shared'

export function EvidenceDetail({ item }: { item: EvidenceItem }) {
  return (
    <div className="evidence-detail">
      <div className="inline-badges">
        <StatusBadge value={item.verification_status} />
        <StatusBadge value={item.freshness_status} />
        {item.redacted && <StatusBadge value="redacted" />}
      </div>
      <Facts
        entries={[
          ['Evidence ID', item.id],
          ['Entity type / ID', `${item.entity_kind} / ${item.entity_id}`],
          ['Attribute', item.attribute_name],
          ['Confidence weight', weight(item.confidence)],
          ['Observed', timestamp(item.observed_at)],
          ['First seen', timestamp(item.first_seen)],
          ['Last seen', timestamp(item.last_seen)],
          ['Age (descriptive)', `${item.age_days} days`],
        ]}
      />
      {item.redacted ? (
        <p className="caution-note">
          Value or explanation withheld by the API’s privacy allowlist. Redacted
          information is not reconstructed.
        </p>
      ) : (
        <>
          <h4>Observation value</h4>
          <p className="observation-value">{item.value ?? 'Not provided'}</p>
          <h4>Explanation</h4>
          <p>{item.explanation ?? 'Not provided'}</p>
        </>
      )}
      <Source source={item.source} />
      <h4>Provenance contexts</h4>
      {item.contexts.length ? (
        <ul>
          {item.contexts.map((context, index) => (
            <li key={index} className="break-anywhere">
              {context}
            </li>
          ))}
        </ul>
      ) : (
        <p>No provenance contexts returned.</p>
      )}
      <p className="muted">
        Contexts describe explicit account provenance, including any cited peer
        evidence. Evidence age alone does not establish expiry or verification.
      </p>
    </div>
  )
}
export function EvidenceSection({ companyId, asOf, active }: SectionProps) {
  const [page, setPage] = useAccountPage('evidence_page')
  const load = useCallback(
    (signal: AbortSignal) =>
      getEvidence(companyId, { as_of: asOf, page, page_size: 10 }, signal),
    [companyId, asOf, page],
  )
  const result = useAccountIntelligence(`evidence:${page}`, active, load)
  return (
    <Resource result={result}>
      {(data) => (
        <Panel
          title={`Evidence explorer · ${data.evidence.total}`}
          note={data.interpretation}
        >
          {data.evidence.items.length ? (
            <div className="table-scroll">
              <table className="detail-table evidence-table">
                <thead>
                  <tr>
                    <th>Evidence / entity</th>
                    <th>Attribute / observation</th>
                    <th>Source</th>
                    <th>Verification / freshness</th>
                    <th>Observed</th>
                    <th>Inspect</th>
                  </tr>
                </thead>
                <tbody>
                  {data.evidence.items.map((item) => (
                    <tr key={item.id}>
                      <td>
                        #{item.id}
                        <small>
                          {item.entity_kind} #{item.entity_id}
                        </small>
                      </td>
                      <td>
                        {item.attribute_name}
                        <small className="observation-preview">
                          {item.redacted
                            ? 'Withheld · redacted'
                            : (item.value ?? 'Not provided')}
                        </small>
                      </td>
                      <td>
                        {item.source.name}
                        <small>
                          {item.source.kind} · Reliability{' '}
                          {weight(item.source.reliability)}
                        </small>
                      </td>
                      <td>
                        <StatusBadge value={item.verification_status} />
                        <StatusBadge value={item.freshness_status} />
                      </td>
                      <td>{timestamp(item.observed_at)}</td>
                      <td>
                        <EvidenceButtons ids={[item.id]} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <Empty name="account evidence" />
          )}
          <Pagination data={data.evidence} name="evidence" onPage={setPage} />
        </Panel>
      )}
    </Resource>
  )
}
