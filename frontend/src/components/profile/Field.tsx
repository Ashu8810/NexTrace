import type { ReactNode } from 'react'

export function Field({
  name,
  children,
}: {
  name: string
  children?: ReactNode
}) {
  return (
    <div className="detail-field">
      <dt>{name}</dt>
      <dd>{children ?? <span className="muted">Not provided</span>}</dd>
    </div>
  )
}
