import { useCallback, useRef, useState } from 'react'
import { CalendarClock } from 'lucide-react'
import { getTrajectoryMetadata } from '../../api/trajectoryIntelligence'
import { useTrajectoryIntelligence } from '../../hooks/useTrajectoryIntelligence'
import { awareUTC, utcInput } from '../../lib/trajectoryFormat'
import { timestamp } from '../../lib/accountFormat'
import { ErrorState, LoadingState } from '../Feedback'

export function TemporalReferenceControl({ companyId, asOf, apply }: { companyId: string; asOf: string; apply: (asOf: string) => void }) {
  const [open, setOpen] = useState(false)
  const [value, setValue] = useState(() => utcInput(asOf))
  const [error, setError] = useState('')
  const trigger = useRef<HTMLButtonElement>(null)
  const close = () => { setOpen(false); trigger.current?.focus() }
  const load = useCallback((signal: AbortSignal) => getTrajectoryMetadata(companyId, asOf, signal), [companyId, asOf])
  const metadata = useTrajectoryIntelligence(`reference-metadata:${companyId}:${asOf}`, open, load)
  const minimum = metadata.data?.limits.minimum_query_time
  const maximum = metadata.data?.limits.maximum_query_time
  return <div className="temporal-reference-selector">
    <button ref={trigger} className="button secondary" aria-expanded={open} onClick={() => setOpen((previous) => !previous)}><CalendarClock size={14} /> Change reference</button>
    {open && <section className="temporal-reference-editor" aria-label="Reference time selector" onKeyDown={(event) => { if (event.key === 'Escape') { event.preventDefault(); close() } }}>
      <button className="trajectory-text-button" type="button" onClick={close}>Close reference selector</button>
      <h3>Explore at a reference time</h3>
      <p>All account, trajectory, constellation and evidence requests share this UTC pin.</p>
      {metadata.loading ? <LoadingState message="Loading supported date bounds…" /> : metadata.error ? <ErrorState message={metadata.error.message} onRetry={metadata.retry} /> : <>
        <form onSubmit={(event) => {
          event.preventDefault()
          try {
            const next = awareUTC(value)
            if (!minimum || !maximum || Date.parse(next) < Date.parse(minimum) || Date.parse(next) > Date.parse(maximum)) throw new Error('Choose a reference within the supported bounds.')
            setError(''); apply(next); setOpen(false)
          } catch (reason) { setError(reason instanceof Error ? reason.message : 'Invalid reference time.') }
        }}>
          <label>Reference date and time (UTC)<input aria-label="Reference date and time (UTC)" type="datetime-local" step="1" required value={value} min={utcInput(minimum)} max={utcInput(maximum)} onChange={(event) => setValue(event.target.value)} /></label>
          <button className="button secondary" type="submit" disabled={!minimum || !maximum}>Apply reference</button>
        </form>
        <p>Supported inputs: {timestamp(minimum ?? null)} — {timestamp(maximum ?? null)}.</p>
        <p>Available primary records: {timestamp(metadata.data?.coverage.timeline_primary_time_range.minimum ?? null)} — {timestamp(metadata.data?.coverage.timeline_primary_time_range.maximum ?? null)}. Coverage is not continuous history.</p>
      </>}
      {error && <p role="alert">{error}</p>}
      <p>Changing the pin reads existing data. Identity and lifecycle remain latest stored knowledge.</p>
    </section>}
  </div>
}
