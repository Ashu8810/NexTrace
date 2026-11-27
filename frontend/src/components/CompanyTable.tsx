import { ArrowUpRight, ChevronLeft, ChevronRight } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import type { CompanyList, CompanySummary } from '../api/types'
import { initials, label } from '../lib/format'
import { Badge } from './Feedback'

export function CompanyTable({ companies }: { companies: CompanySummary[] }) {
  const location = useLocation()
  return (
    <div className="table-scroll">
      <table className="company-table">
        <thead>
          <tr>
            <th>Company</th>
            <th>Industry</th>
            <th>Company size</th>
            <th title="Stored identity confidence; not a probability">
              Identity confidence
            </th>
            <th>Verification</th>
            <th>
              <span className="sr-only">Open profile</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {companies.map((company) => (
            <tr key={company.id}>
              <td>
                <Link
                  className="company-link"
                  to={`/accounts/${company.id}`}
                  state={{ from: location.pathname + location.search }}
                >
                  <span className="company-avatar">
                    {initials(company.legal_name)}
                  </span>
                  <span>
                    <strong>{company.legal_name}</strong>
                    <small>
                      ID {String(company.id).padStart(4, '0')} <span>·</span>{' '}
                      {label(company.status)}
                    </small>
                  </span>
                </Link>
              </td>
              <td>
                {company.industry || (
                  <span className="muted">Not provided</span>
                )}
              </td>
              <td>
                {company.company_size || (
                  <span className="muted">Not provided</span>
                )}
              </td>
              <td>
                <div className="confidence">
                  <span className="confidence-track">
                    <span
                      style={{
                        width: `${Math.max(0, Math.min(100, company.identity_confidence * 100))}%`,
                      }}
                    />
                  </span>
                  <span>{Math.round(company.identity_confidence * 100)}%</span>
                </div>
              </td>
              <td>
                <Badge
                  tone={
                    company.verification_status === 'synthetic'
                      ? 'amber'
                      : 'neutral'
                  }
                >
                  {label(company.verification_status)}
                </Badge>
              </td>
              <td>
                <Link
                  className="row-action"
                  to={`/accounts/${company.id}`}
                  state={{ from: location.pathname + location.search }}
                  aria-label={`Open ${company.legal_name} profile`}
                >
                  <ArrowUpRight size={17} />
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function Pagination({
  result,
  onPageChange,
  onPageSizeChange,
}: {
  result: CompanyList
  onPageChange: (page: number) => void
  onPageSizeChange: (size: number) => void
}) {
  const first = result.items.length
    ? (result.page - 1) * result.page_size + 1
    : 0
  const last = result.items.length ? first + result.items.length - 1 : 0
  return (
    <div className="pagination">
      <span>
        Showing{' '}
        <strong>
          {first}–{last}
        </strong>{' '}
        of <strong>{result.total}</strong> accounts
      </span>
      <div className="pagination-controls">
        <label>
          Rows{' '}
          <select
            value={result.page_size}
            onChange={(event) => onPageSizeChange(Number(event.target.value))}
          >
            {[10, 20, 50, 100].map((size) => (
              <option key={size}>{size}</option>
            ))}
          </select>
        </label>
        <span>
          Page {result.page} of {result.total_pages || 1}
        </span>
        <button
          className="icon-button"
          aria-label="Previous page"
          disabled={result.page <= 1}
          onClick={() => onPageChange(result.page - 1)}
        >
          <ChevronLeft size={17} />
        </button>
        <button
          className="icon-button"
          aria-label="Next page"
          disabled={result.page >= result.total_pages}
          onClick={() => onPageChange(result.page + 1)}
        >
          <ChevronRight size={17} />
        </button>
      </div>
    </div>
  )
}
