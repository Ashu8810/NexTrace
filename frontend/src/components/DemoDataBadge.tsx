import { useCallback } from 'react'
import { getCompanies } from '../api/client'
import { useApi } from '../hooks/useApi'

export function DemoDataBadge({ refreshVersion }: { refreshVersion: number }) {
  const load = useCallback(async (signal: AbortSignal) => {
    const configured =
      import.meta.env.VITE_WORKSPACE_DATA_MODE?.trim().toLowerCase()
    if (['demo', 'live', 'mixed'].includes(configured ?? '')) return configured
    const records = await getCompanies({ pageSize: 100 }, signal)
    // A sample alone cannot establish that the entire workspace is fictional.
    if (!records.total || records.total !== records.items.length)
      return 'unknown'
    const synthetic = records.items.filter(
      (company) => company.verification_status === 'synthetic',
    ).length
    return synthetic === records.total
      ? 'demo'
      : synthetic
        ? 'mixed'
        : 'unknown'
  }, [])
  const mode = useApi(`workspace-metadata:${refreshVersion}`, load).data
  if (mode !== 'demo' && mode !== 'mixed') return null
  const explanation =
    mode === 'demo'
      ? 'This workspace contains fictional demonstration business records.'
      : 'This workspace includes fictional demonstration records alongside other business records.'
  return (
    <div className="workspace-data-mode">
      <span
        className="demo-indicator"
        tabIndex={0}
        title={explanation}
        aria-label={`${mode === 'demo' ? 'Demo data' : 'Mixed data'}. ${explanation}`}
      >
        {mode === 'demo' ? 'DEMO DATA' : 'MIXED DATA'}
      </span>
    </div>
  )
}
