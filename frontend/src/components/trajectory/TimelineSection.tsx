import { useCallback, useState } from 'react'
import type { TimelineItem, TrajectoryMetadataResponse } from '../../api/trajectoryTypes'
import { getTrajectoryTimeline } from '../../api/trajectoryIntelligence'
import { useTrajectoryIntelligence } from '../../hooks/useTrajectoryIntelligence'
import type { CancelRegistration } from '../../hooks/useTrajectoryIntelligence'
import { useTrajectoryQuery } from '../../hooks/useTrajectoryQuery'
import { querySubset, readTimelineOptions, timelineKeys } from '../../lib/trajectoryQuery'
import { awareUTC, recordedDay, utcInput } from '../../lib/trajectoryFormat'
import { timestamp } from '../../lib/accountFormat'
import { Empty, Resource } from '../account/Shared'
import { TimelineEvent } from './TimelineEvent'
import { TemporalPanel, TrajectoryPagination } from './TrajectoryShared'
import type { OpenConstellation } from './TrajectoryShared'

function DateFilters({ from, to, asOf, minimum, apply }: { from: string; to: string; asOf: string; minimum?: string; apply: (from?: string, to?: string) => void }) {
  const [lower, setLower] = useState(() => utcInput(from))
  const [upper, setUpper] = useState(() => utcInput(to))
  const [error, setError] = useState('')
  return <form className="trajectory-date-filters" onSubmit={(event) => {
    event.preventDefault()
    try {
      const fromTime = lower ? awareUTC(lower) : undefined, toTime = upper ? awareUTC(upper) : undefined
      if ((toTime && Date.parse(toTime) > Date.parse(asOf)) || (fromTime && Date.parse(fromTime) > Date.parse(toTime ?? asOf))) throw new Error('Dates must satisfy from ≤ to ≤ reference.')
      setError(''); apply(fromTime, toTime)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Invalid date range.') }
  }}>
    <label>From · UTC (inclusive)<input type="datetime-local" step="1" aria-label="Timeline from UTC" min={utcInput(minimum)} max={utcInput(asOf)} value={lower} onChange={(event) => setLower(event.target.value)} /></label>
    <label>To · UTC (inclusive)<input type="datetime-local" step="1" aria-label="Timeline to UTC" min={utcInput(minimum)} max={utcInput(asOf)} value={upper} onChange={(event) => setUpper(event.target.value)} /></label>
    <button className="button secondary" type="submit">Apply date range</button>
    {error && <p role="alert">{error}</p>}
  </form>
}
function groups(items: TimelineItem[]) {
  const grouped: Array<{ day: string; items: TimelineItem[] }> = []
  for (const item of items) {
    const day = item.occurred_at.slice(0, 10), last = grouped.at(-1)
    if (last?.day === day) last.items.push(item)
    else grouped.push({ day, items: [item] })
  }
  return grouped
}
export function TimelineSection({ companyId, asOf, active, metadata, register, openGraph, navigate }: { companyId: string; asOf: string; active: boolean; metadata: TrajectoryMetadataResponse; register: CancelRegistration; openGraph: OpenConstellation; navigate: (section: string) => void }) {
  const { params, change, toggle } = useTrajectoryQuery()
  const query = querySubset(params, timelineKeys)
  const load = useCallback((signal: AbortSignal) => getTrajectoryTimeline(companyId, asOf, readTimelineOptions(new URLSearchParams(query)), signal), [companyId, asOf, query])
  const result = useTrajectoryIntelligence(`timeline:${companyId}:${asOf}:${query}`, active, load, register)
  const selected = params.getAll('t_kind')
  return <div className="trajectory-stack">
    <TemporalPanel title="Chronological timeline" note="Stored primary timestamps in descending order. A date filter does not change the account reference.">
      <DateFilters key={`${params.get('t_from')}:${params.get('t_to')}`} from={params.get('t_from') ?? ''} to={params.get('t_to') ?? ''} asOf={asOf} minimum={metadata.limits.minimum_query_time} apply={(from, to) => change({ t_from: from, t_to: to }, ['t_timeline_page'])} />
      <details className="trajectory-filter-list"><summary>Event types · {selected.length ? `${selected.length} selected` : 'All recorded types'}</summary><p>Choose specific types, or leave empty for all. Counts describe the complete account at this pin.</p><div>{metadata.event_kinds.map((kind) => <label key={kind.event_kind}><input key={`${kind.event_kind}:${selected.includes(kind.event_kind)}`} type="checkbox" defaultChecked={selected.includes(kind.event_kind)} onChange={(event) => toggle('t_kind', kind.event_kind, event.target.checked, ['t_timeline_page'])} /> {kind.label} <span>{kind.applicable_count}</span></label>)}</div></details>
      <button className="trajectory-text-button" onClick={() => change({}, timelineKeys)}>Reset timeline filters</button>
    </TemporalPanel>
    <Resource result={result}>{(data) => <>
      <div className="trajectory-collection-heading"><h3>{data.timeline.total} matching timeline records</h3><span>Primary clock · UTC · newest first</span></div>
      <p className="trajectory-footnote">Inclusive filter: {data.applied_filters.from_time ? timestamp(data.applied_filters.from_time) : 'Earliest available'} — {timestamp(data.applied_filters.to_time)}. {data.interpretation}</p>
      {data.timeline.items.length ? groups(data.timeline.items).map((group) => <section className="trajectory-day" key={group.day}><h4>{recordedDay(group.day)}</h4><ol>{group.items.map((item) => <TimelineEvent key={item.id} item={item} eventLabel={metadata.event_kinds.find((kind) => kind.event_kind === item.event_kind)?.label ?? item.event_kind} asOf={asOf} openGraph={openGraph} navigate={navigate} />)}</ol></section>) : <Empty name="timeline records" />}
      <TrajectoryPagination data={data.timeline} name="Timeline" parameter="t_timeline_page" sizeParameter="t_timeline_size" metadata={metadata} />
    </>}</Resource>
  </div>
}
