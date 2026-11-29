import { apiRequest, ApiError } from './client'
import { evaluationStates, trajectoryEventKinds } from './trajectoryTypes'
import type {
  EvaluationState, TrajectoryEventKind, TrajectoryOverviewResponse,
  TimelineResponse, SignalLifecycleResponse, OpportunityEvolutionResponse,
  TrajectoryMetadataResponse,
} from './trajectoryTypes'

export interface PageOptions { page?: number; page_size?: number }
export interface TimelineOptions extends PageOptions {
  from?: string
  to?: string
  event_kinds?: ReadonlyArray<TrajectoryEventKind>
}
export interface LifecycleOptions extends PageOptions {
  signal_id?: string
  requirement_page?: number
  requirement_page_size?: number
}
export interface EvolutionOptions extends PageOptions {
  opportunity_id?: string
  revision_page?: number
  revision_page_size?: number
  suggestion_page?: number
  suggestion_page_size?: number
  evaluation_states?: ReadonlyArray<EvaluationState>
}
type QueryValue = string | number | ReadonlyArray<string> | undefined
type Query = Readonly<Record<string, QueryValue>>

export function assertTrajectoryId(value: string) {
  if (!/^[1-9]\d{0,18}$/.test(value) || BigInt(value) > 9223372036854775807n)
    throw new ApiError('Trajectory identifiers must be positive SQLite decimal strings.', 422)
}
export function assertAwareTime(value: string) {
  if (!/(Z|[+-]\d{2}:\d{2})$/i.test(value) || !Number.isFinite(Date.parse(value)))
    throw new ApiError('Use a valid timezone-aware timestamp for trajectory dates.', 422)
}
export function trajectoryQueryString(asOf: string, options: Query = {}) {
  assertAwareTime(asOf)
  const params = new URLSearchParams({ as_of: asOf })
  for (const [key, value] of Object.entries(options)) {
    if (value === undefined) continue
    if (typeof value === 'number') {
      const maximum = key.endsWith('page_size') ? 100 : key === 'recent_days' ? 365 : 2147483647
      if (!Number.isInteger(value) || value < 1 || value > maximum)
        throw new ApiError(`Invalid ${key.replaceAll('_', ' ')}.`, 422)
      params.set(key, String(value))
    } else if (typeof value === 'string') {
      if (key === 'from' || key === 'to') assertAwareTime(value)
      if (key === 'signal_id' || key === 'opportunity_id') assertTrajectoryId(value)
      params.set(key, value)
    } else {
      for (const item of value) params.append(key, item)
    }
  }
  return params.toString()
}
function read<T>(companyId: string, suffix: string, asOf: string, options: Query, signal?: AbortSignal) {
  assertTrajectoryId(companyId)
  return apiRequest<T>(`/companies/${encodeURIComponent(companyId)}/trajectory${suffix}?${trajectoryQueryString(asOf, options)}`, signal)
}
export const getTrajectoryOverview = (companyId: string, asOf: string, options: { recent_days?: number } = {}, signal?: AbortSignal) =>
  read<TrajectoryOverviewResponse>(companyId, '', asOf, { ...options }, signal)
export function getTrajectoryTimeline(companyId: string, asOf: string, options: TimelineOptions = {}, signal?: AbortSignal) {
  if (options.event_kinds?.some((kind) => !trajectoryEventKinds.includes(kind))) throw new ApiError('Unsupported trajectory event type.', 422)
  // Validate awareness before comparing instants. Inclusive bounds remain server filters.
  const query = trajectoryQueryString(asOf, { ...options })
  if ((options.to && Date.parse(options.to) > Date.parse(asOf)) ||
      (options.from && Date.parse(options.from) > Date.parse(options.to ?? asOf)))
    throw new ApiError('Timeline dates must satisfy from ≤ to ≤ reference.', 422)
  assertTrajectoryId(companyId)
  return apiRequest<TimelineResponse>(`/companies/${encodeURIComponent(companyId)}/trajectory/timeline?${query}`, signal)
}
export const getTrajectorySignals = (companyId: string, asOf: string, options: LifecycleOptions = {}, signal?: AbortSignal) =>
  read<SignalLifecycleResponse>(companyId, '/signals', asOf, { ...options }, signal)
export function getTrajectoryOpportunities(companyId: string, asOf: string, options: EvolutionOptions = {}, signal?: AbortSignal) {
  if (options.evaluation_states?.some((state) => !evaluationStates.includes(state))) throw new ApiError('Unsupported evaluation state.', 422)
  return read<OpportunityEvolutionResponse>(companyId, '/opportunities', asOf, { ...options }, signal)
}
export const getTrajectoryMetadata = (companyId: string, asOf: string, signal?: AbortSignal) =>
  read<TrajectoryMetadataResponse>(companyId, '/metadata', asOf, {}, signal)
