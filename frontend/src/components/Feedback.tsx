import { AlertTriangle, ArrowUpRight, SearchX } from 'lucide-react'
import type { ReactNode } from 'react'

export function PageHeading({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow: string
  title: string
  description: string
  action?: ReactNode
}) {
  return (
    <div className="page-heading">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {action}
    </div>
  )
}

export function LoadingState({
  message = 'Loading company records…',
}: {
  message?: string
}) {
  return (
    <div className="feedback" role="status">
      <span className="loading-indicator" />
      <p>{message}</p>
      <span className="muted text-sm">Retrieving data from NexTrack</span>
    </div>
  )
}

export function ErrorState({
  message,
  onRetry,
  title = 'Unable to load data',
}: {
  message: string
  onRetry: () => void
  title?: string
}) {
  return (
    <div className="feedback" role="alert">
      <div className="feedback-icon amber">
        <AlertTriangle size={24} />
      </div>
      <h3>{title}</h3>
      <p>{message}</p>
      <button className="button secondary" onClick={onRetry}>
        Try again <ArrowUpRight size={15} />
      </button>
    </div>
  )
}

export function EmptyState({
  title = 'No companies found',
  description,
  action,
}: {
  title?: string
  description: string
  action?: ReactNode
}) {
  return (
    <div className="feedback">
      <div className="feedback-icon">
        <SearchX size={25} />
      </div>
      <h3>{title}</h3>
      <p>{description}</p>
      {action}
    </div>
  )
}

export function Badge({
  children,
  tone = 'neutral',
}: {
  children: ReactNode
  tone?: 'neutral' | 'purple' | 'amber' | 'blue'
}) {
  return <span className={`badge ${tone}`}>{children}</span>
}
