import { Fingerprint } from 'lucide-react'
import type { CompanyIdentifier } from '../../api/types'
import { dateLabel, label } from '../../lib/format'
import { Badge, EmptyState } from '../Feedback'

export function CompanyIdentifiers({
  identifiers,
}: {
  identifiers: CompanyIdentifier[]
}) {
  return (
    <section className="panel" id="identifiers">
      <div className="panel-heading">
        <div>
          <h2>
            <Fingerprint size={17} />
            Company identifiers <Badge>{identifiers.length}</Badge>
          </h2>
          <p>Source-linked identifiers associated with this account.</p>
        </div>
      </div>
      {identifiers.length ? (
        <div className="table-scroll">
          <table className="detail-table">
            <thead>
              <tr>
                <th>Type / source</th>
                <th>Identifier</th>
                <th>Verification</th>
                <th>Last seen</th>
              </tr>
            </thead>
            <tbody>
              {identifiers.map((identifier) => (
                <tr key={identifier.id}>
                  <td>
                    <strong>{label(identifier.kind)}</strong>
                    <small>
                      Source {identifier.source_id} · ID {identifier.id}
                    </small>
                  </td>
                  <td className="break-anywhere">
                    {identifier.original_value}
                    <small>Normalized: {identifier.normalized_value}</small>
                  </td>
                  <td>
                    <Badge tone={identifier.verified ? 'blue' : 'neutral'}>
                      {identifier.verified ? 'Verified' : 'Unverified'}
                    </Badge>
                  </td>
                  <td>
                    {dateLabel(identifier.last_seen)}
                    <small>First seen {dateLabel(identifier.first_seen)}</small>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <EmptyState
          title="No identifiers available"
          description="No identifiers were returned for this company."
        />
      )}
    </section>
  )
}
