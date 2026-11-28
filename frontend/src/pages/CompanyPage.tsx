import { useCallback, useEffect } from 'react'
import { ArrowLeft } from 'lucide-react'
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom'
import { getBrief } from '../api/accountIntelligence'
import { useApi } from '../hooks/useApi'
import { useWorkspace } from '../hooks/useWorkspace'
import { ErrorState, LoadingState } from '../components/Feedback'
import { AccountWorkspace } from '../components/account/AccountWorkspace'

export function CompanyPage() {
  const { companyId = '' } = useParams()
  const location = useLocation()
  const [params, setParams] = useSearchParams()
  const asOf = params.get('as_of') || undefined
  const { refreshVersion, refresh } = useWorkspace()
  const load = useCallback(
    (signal: AbortSignal) => getBrief(companyId, { as_of: asOf }, signal),
    [companyId, asOf],
  )
  const result = useApi(`brief:${companyId}:${asOf}:${refreshVersion}`, load)
  const data = result.data
  useEffect(() => {
    if (!data || asOf) return
    setParams(
      (previous) => {
        const copy = new URLSearchParams(previous)
        copy.set('as_of', data.as_of)
        copy.set('reference_mode', data.reference_mode)
        return copy
      },
      { replace: true, state: location.state },
    )
  }, [data, asOf, setParams, location.state])
  const from: unknown = location.state?.from
  const back =
    typeof from === 'string' &&
    (from === '/accounts' || from.startsWith('/accounts?'))
      ? from
      : '/accounts'
  return (
    <>
      <Link className="back-link" to={back}>
        <ArrowLeft size={16} />
        Back to account directory
      </Link>
      {result.loading ? (
        <section className="panel">
          <LoadingState message="Loading account brief…" />
        </section>
      ) : result.error ? (
        <section className="panel">
          <ErrorState
            title={
              result.error.status === 404
                ? 'Company not found'
                : result.error.status === 422
                  ? 'Invalid company ID or reference time'
                  : 'Unable to load account workspace'
            }
            message={result.error.message}
            onRetry={refresh}
          />
        </section>
      ) : data && asOf ? (
        <AccountWorkspace
          key={`${companyId}:${data.as_of}:${refreshVersion}`}
          companyId={companyId}
          brief={data}
        />
      ) : (
        <LoadingState message="Pinning account reference…" />
      )}
    </>
  )
}
