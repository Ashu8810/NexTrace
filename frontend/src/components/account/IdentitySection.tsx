import { useCallback } from 'react'
import { getIdentity } from '../../api/accountIntelligence'
import type { SourceRecord } from '../../api/accountTypes'
import {
  useAccountIntelligence,
  useAccountPage,
} from '../../hooks/useAccountIntelligence'
import { CompanyIdentifiers } from '../profile/CompanyIdentifiers'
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

function Records({
  records,
  unresolved = false,
}: {
  records: SourceRecord[]
  unresolved?: boolean
}) {
  return records.length ? (
    records.map((record) => (
      <article className="account-row" key={record.id}>
        <div className="record-title">
          <h3>{record.name || 'Name not provided'}</h3>
          <StatusBadge
            value={
              unresolved
                ? 'unresolved_candidate'
                : record.link?.confidence_status || 'unlinked'
            }
          />
        </div>
        <Facts
          entries={[
            ['Source record / source', `${record.id} / ${record.source_id}`],
            ['GSTIN', record.gstin],
            ['Domain', record.domain],
            ['PIN code', record.pin_code],
            ['Observed', timestamp(record.observed_at)],
            ['Imported', timestamp(record.imported_at)],
          ]}
        />
        {record.link && (
          <>
            <Facts
              entries={[
                ['Linked canonical account', record.link.company_id],
                ['Link confidence weight', weight(record.link.confidence)],
                ['Link method', record.link.method],
                ['Decision recorded', timestamp(record.link.decided_at)],
              ]}
            />
            <p>{record.link.explanation}</p>
          </>
        )}
      </article>
    ))
  ) : (
    <Empty
      name={unresolved ? 'unresolved candidates' : 'linked source records'}
    />
  )
}

export function IdentitySection({ companyId, asOf, active }: SectionProps) {
  const [page, setPage] = useAccountPage('match_page')
  const load = useCallback(
    (signal: AbortSignal) =>
      getIdentity(companyId, { as_of: asOf, page, page_size: 5 }, signal),
    [companyId, asOf, page],
  )
  const result = useAccountIntelligence(`identity:${page}`, active, load)
  return (
    <Resource result={result}>
      {(data) => (
        <div className="account-stack">
          <Panel title="Canonical company identity" note={data.interpretation}>
            <h3>{data.company.legal_name}</h3>
            <Facts
              entries={[
                ['Canonical account ID', data.company.id],
                ['Normalized name', data.company.normalized_name],
                ['Identity weight', weight(data.company.identity_confidence)],
                ['Verification', data.company.verification_status],
                ['Company status', data.company.status],
                ['Updated', timestamp(data.company.updated_at)],
              ]}
            />
            <p className="caution-note">
              Conflicting identifiers, including different GSTINs, can prevent a
              merge even when names are similar. Unresolved and rejected
              candidates do not establish confirmed aliases.
            </p>
          </Panel>
          <CompanyIdentifiers identifiers={data.identifiers} />
          <Panel
            title={`Linked source records & aliases · ${data.source_records.length}`}
            note="Stored link decisions retain their own confidence status and method."
          >
            <Records records={data.source_records} />
          </Panel>
          <Panel
            title={`Unresolved candidates · ${data.unresolved_candidates.length}`}
            note="Candidates for review; these are not confirmed aliases."
          >
            <Records records={data.unresolved_candidates} unresolved />
          </Panel>
          <Panel
            title={`Identity match explanations · ${data.matches.total}`}
            note="Read-only stored decisions. Confidence and similarity weights are not calibrated probabilities."
          >
            {data.matches.items.length ? (
              data.matches.items.map((match) => (
                <details
                  className="account-disclosure identity-match"
                  key={match.id}
                >
                  <summary>
                    <span>
                      Records #{match.record_a} ↔ #{match.record_b}
                    </span>{' '}
                    <StatusBadge value={match.status} />{' '}
                    <span>Weight {weight(match.score)}</span>
                  </summary>
                  <Facts
                    entries={[
                      ['Match ID', match.id],
                      ['Created', timestamp(match.created_at)],
                      ['Reviewed', timestamp(match.reviewed_at)],
                      [
                        'Name similarity weight',
                        weight(match.reasons.name_similarity),
                      ],
                      [
                        'GSTIN conflict',
                        match.reasons.gstin_conflict === null
                          ? 'Not provided'
                          : match.reasons.gstin_conflict
                            ? 'Yes — conflicting identifiers'
                            : 'No',
                      ],
                      [
                        'Strong anchor',
                        match.reasons.strong_anchor === null
                          ? 'Not provided'
                          : match.reasons.strong_anchor
                            ? 'Yes'
                            : 'No',
                      ],
                      ['Matching rule', match.reasons.rule],
                      ['Review explanation', match.reasons.review_explanation],
                    ]}
                  />
                  <h4>Stored component weights</h4>
                  {Object.keys(match.reasons.components).length ? (
                    <Facts
                      entries={Object.entries(match.reasons.components).map(
                        ([name, value]) => [name, weight(value)],
                      )}
                    />
                  ) : (
                    <p className="muted">No component weights available.</p>
                  )}
                  <EvidenceButtons ids={match.evidence_ids} />
                </details>
              ))
            ) : (
              <Empty name="identity matches" />
            )}
            <Pagination
              data={data.matches}
              name="identity matches"
              onPage={setPage}
            />
          </Panel>
        </div>
      )}
    </Resource>
  )
}
