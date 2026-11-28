import { useContext } from 'react'
import type { ReactNode } from 'react'
import type { Page, SourceInfo } from '../../api/accountTypes'
import { Badge, EmptyState, ErrorState, LoadingState } from '../Feedback'
import type { ApiState } from '../../hooks/useApi'
import { label } from '../../lib/format'
import { weight } from '../../lib/accountFormat'
import { EvidenceContext } from './evidenceContext'

export function EvidenceButtons({
  ids,
}: {
  ids: ReadonlyArray<number | string>
}) {
  const open = useContext(EvidenceContext)
  const buttons = (values: ReadonlyArray<number | string>) =>
    values.map((id) => (
      <button
        key={id}
        className="evidence-button"
        onClick={() => open(id)}
        aria-label={`Inspect evidence ${id}`}
      >
        E#{id}
      </button>
    ))
  return (
    <div className="evidence-buttons">
      {ids.length ? (
        <>
          {buttons(ids.slice(0, 5))}
          {ids.length > 5 && (
            <details className="more-evidence">
              <summary>{ids.length - 5} more references</summary>
              <span>{buttons(ids.slice(5))}</span>
            </details>
          )}
        </>
      ) : (
        <span className="muted">No evidence references</span>
      )}
    </div>
  )
}
export function StatusBadge({ value }: { value: string | null }) {
  const text = value || 'unknown'
  const tone =
    /conflict|expired|stale|withdrawn|reject|unresolved|historical|future|inactive|cancel|unknown|synthetic|redacted|ineligible|not_current/.test(
      text,
    )
      ? 'amber'
      : /paid|fulfilled|view|search|observed|verified/.test(text)
        ? 'blue'
        : 'neutral'
  return <Badge tone={tone}>{label(text)}</Badge>
}
export function Source({
  source,
}: {
  source: Omit<SourceInfo, 'id'> & { id: string | number }
}) {
  const synthetic = /synthetic|fiction|demo/i.test(
    `${source.kind} ${source.purpose} ${source.name}`,
  )
  return (
    <div className="source-info">
      <strong>{source.name}</strong> <StatusBadge value={source.kind} />
      {synthetic && <Badge tone="amber">Fictional / synthetic source</Badge>}
      <small>
        Source #{source.id} · {label(source.status)} · Reliability weight{' '}
        {weight(source.reliability)} · {source.purpose}
      </small>
    </div>
  )
}
export function Panel({
  title,
  note,
  children,
}: {
  title: string
  note?: string
  children: ReactNode
}) {
  return (
    <section className="panel account-panel">
      <div className="panel-heading">
        <div>
          <h2>{title}</h2>
          {note && <p>{note}</p>}
        </div>
      </div>
      {children}
    </section>
  )
}
export function Facts({ entries }: { entries: Array<[string, ReactNode]> }) {
  return (
    <dl className="account-facts">
      {entries.map(([name, value]) => (
        <div key={name}>
          <dt>{name}</dt>
          <dd>{value ?? 'Not provided'}</dd>
        </div>
      ))}
    </dl>
  )
}
export function Empty({ name }: { name: string }) {
  return (
    <EmptyState
      title={`No ${name} available`}
      description="No matching stored records were returned at this reference time."
    />
  )
}
export function Resource<T>({
  result,
  children,
}: {
  result: ApiState<T> & { retry: () => void }
  children: (data: T) => ReactNode
}) {
  return result.loading ? (
    <LoadingState message="Loading account intelligence…" />
  ) : result.error ? (
    <ErrorState message={result.error.message} onRetry={result.retry} />
  ) : result.data ? (
    children(result.data)
  ) : null
}
export function Pagination({
  data,
  name,
  onPage,
}: {
  data: Page<unknown>
  name: string
  onPage: (page: number) => void
}) {
  return (
    <nav className="account-pagination" aria-label={`${name} pagination`}>
      <span>
        {data.total.toLocaleString()} records · Page {data.page} of{' '}
        {Math.max(1, data.total_pages)}
      </span>
      <div>
        <button
          className="button secondary"
          aria-label={`Previous ${name} page`}
          disabled={data.page <= 1}
          onClick={() => onPage(data.page - 1)}
        >
          Previous
        </button>
        <button
          className="button secondary"
          aria-label={`Next ${name} page`}
          disabled={data.page >= data.total_pages}
          onClick={() => onPage(data.page + 1)}
        >
          Next
        </button>
      </div>
    </nav>
  )
}
export interface SectionProps {
  companyId: string
  asOf: string
  active: boolean
}
