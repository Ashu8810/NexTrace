import { useCallback } from 'react'
import { Building2, Search, X } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import { getCompanies } from '../api/client'
import { useApi } from '../hooks/useApi'
import { useWorkspace } from '../hooks/useWorkspace'
import { CompanyTable, Pagination } from '../components/CompanyTable'
import {
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeading,
} from '../components/Feedback'

export function AccountsPage() {
  const [params, setParams] = useSearchParams()
  const q = (params.get('q') ?? '').trim()
  const requestedPage = Number(params.get('page') ?? 1)
  const page =
    Number.isInteger(requestedPage) &&
    requestedPage >= 1 &&
    requestedPage <= 2_147_483_647
      ? requestedPage
      : 1
  const requestedSize = Number(params.get('page_size') ?? 20)
  const pageSize = [10, 20, 50, 100].includes(requestedSize)
    ? requestedSize
    : 20
  const { refreshVersion, refresh } = useWorkspace()
  const load = useCallback(
    (signal: AbortSignal) => getCompanies({ q, page, pageSize }, signal),
    [q, page, pageSize],
  )
  const result = useApi(
    `accounts:${q}:${page}:${pageSize}:${refreshVersion}`,
    load,
  )

  function changeQuery(query: string, nextPage = 1, size = pageSize) {
    const next = new URLSearchParams()
    if (query) next.set('q', query)
    if (nextPage !== 1) next.set('page', String(nextPage))
    if (size !== 20) next.set('page_size', String(size))
    setParams(next)
  }

  return (
    <>
      <PageHeading
        eyebrow="WORKSPACE / ACCOUNTS"
        title="Account Intelligence"
        description="Find a company. Understand the account behind it."
        action={
          <span className="heading-note">
            <Building2 size={15} />
            Live company directory
          </span>
        }
      />
      <section className="panel accounts-panel">
        <div className="accounts-toolbar">
          <div>
            <h2>
              Company accounts{' '}
              {result.data && (
                <Badge tone="purple">
                  {result.data.total.toLocaleString()}
                </Badge>
              )}
            </h2>
            <p>
              Canonical profiles, connected to their original source identity.
            </p>
          </div>
          <Badge>READ-ONLY</Badge>
        </div>
        <form
          className="account-search-form"
          role="search"
          onSubmit={(event) => {
            event.preventDefault()
            const form = new FormData(event.currentTarget)
            changeQuery(String(form.get('q') ?? '').trim())
          }}
        >
          <div className="account-search">
            <Search size={18} />
            <input
              key={q}
              name="q"
              type="search"
              defaultValue={q}
              maxLength={200}
              placeholder="Search by company name, GSTIN, domain or phone…"
              aria-label="Search company directory"
              aria-describedby="account-search-help"
            />
            {q && (
              <button
                type="button"
                className="icon-button"
                aria-label="Clear company search"
                onClick={() => changeQuery('')}
              >
                <X size={15} />
              </button>
            )}
          </div>
          <button className="button primary" type="submit">
            Search accounts <Search size={15} />
          </button>
        </form>
        <p id="account-search-help" className="search-help">
          Names, including original source names, support partial matches. Use a
          full GSTIN, domain or phone number.
        </p>
        <div className="results-caption">
          <span>
            {q ? (
              <>
                Search results for <strong>“{q}”</strong>
              </>
            ) : (
              'All company accounts'
            )}
          </span>
          <span>Sorted by company ID</span>
        </div>
        {result.loading ? (
          <LoadingState />
        ) : result.error ? (
          <ErrorState message={result.error.message} onRetry={refresh} />
        ) : result.data?.items.length ? (
          <CompanyTable companies={result.data.items} />
        ) : (
          <EmptyState
            title={
              q
                ? 'No matching accounts'
                : page > 1
                  ? 'No accounts on this page'
                  : 'No accounts yet'
            }
            description={
              q
                ? 'Try a different company name or clear the search to browse all accounts.'
                : page > 1
                  ? 'This page is beyond the available results.'
                  : 'The backend returned an empty company directory.'
            }
            action={
              q || page > 1 ? (
                <button
                  className="button secondary"
                  onClick={() => changeQuery('')}
                >
                  Show all accounts
                </button>
              ) : undefined
            }
          />
        )}
        {result.data && (
          <Pagination
            result={result.data}
            onPageChange={(next) => changeQuery(q, next)}
            onPageSizeChange={(size) => changeQuery(q, 1, size)}
          />
        )}
      </section>
      <div className="directory-note">
        <span className="status-dot purple" />
        <p>
          Identity confidence reflects stored matching evidence. Verification
          labels, including synthetic data, are shown directly from the source.
        </p>
        <Link to="/">Workspace overview</Link>
      </div>
    </>
  )
}
