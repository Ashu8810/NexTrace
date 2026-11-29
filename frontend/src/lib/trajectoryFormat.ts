import { assertAwareTime } from '../api/trajectoryIntelligence'
import type { EventTimes } from '../api/trajectoryTypes'
import { timestamp } from './accountFormat'

export function utcInput(value: string | null | undefined) {
  return value && Number.isFinite(Date.parse(value)) ? new Date(value).toISOString().slice(0, 19) : ''
}
export function awareUTC(value: string) {
  const aware = `${value}Z`
  assertAwareTime(aware)
  return new Date(aware).toISOString().replace('.000Z', 'Z')
}
export function recordedDay(value: string) {
  return new Date(value).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' })
}
export function timeMeaning(value: string) {
  const labels: Record<string, string> = {
    order_date: 'Order date', started_at: 'Session start', ended_at: 'Session end', event_time: 'Activity event time',
    business_event_at: 'Business event', observed_at: 'Source observation', imported_at: 'Source import',
    published_at: 'Publication', discovered_at: 'Discovery', expires_at: 'Expiry', last_seen: 'Last confirmation / observation',
    first_seen: 'First observation', generated_at: 'Generation', recorded_at: 'Recording', evaluation_as_of: 'Evaluation cutoff',
    valid_from: 'Validity start', valid_to: 'Validity end',
  }
  return labels[value] ?? value.replaceAll('_', ' ')
}
export function additionalTimes(times: EventTimes) {
  return Object.entries(times).flatMap(([key, value]) => typeof value === 'string' ? [[timeMeaning(key), timestamp(value)] satisfies [string, string]] : [])
}
export function nullableWeight(value: number | null | undefined) {
  return value == null ? 'Unavailable' : value.toLocaleString('en-IN', { maximumFractionDigits: 4 })
}
