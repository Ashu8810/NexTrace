import { ApiError } from '../api/client'
import { evaluationStates, trajectoryEventKinds } from '../api/trajectoryTypes'
import type { EvaluationState, TrajectoryEventKind } from '../api/trajectoryTypes'
import type { EvolutionOptions, LifecycleOptions, TimelineOptions } from '../api/trajectoryIntelligence'

export type TrajectoryView = 'overview' | 'past' | 'present' | 'future'
export function trajectoryView(value: string | null): TrajectoryView {
  return value === 'past' || value === 'present' || value === 'future' ? value : 'overview'
}
export const timelineKeys = ['t_timeline_page', 't_timeline_size', 't_from', 't_to', 't_kind']
export const signalKeys = ['t_signal_page', 't_signal_size', 't_requirement_page', 't_requirement_size', 't_signal']
export const opportunityKeys = ['t_header_page', 't_header_size', 't_revision_page', 't_revision_size', 't_suggestion_page', 't_suggestion_size', 't_opportunity', 't_evaluation']
export function querySubset(params: URLSearchParams, keys: ReadonlyArray<string>) {
  const result = new URLSearchParams()
  for (const key of keys) for (const value of params.getAll(key)) result.append(key, value)
  return result.toString()
}
function isKind(value: string): value is TrajectoryEventKind { return trajectoryEventKinds.some((kind) => kind === value) }
function isState(value: string): value is EvaluationState { return evaluationStates.some((state) => state === value) }
function page(params: URLSearchParams, name: string, fallback = 1) { return Number(params.get(name) || fallback) }
export function readTimelineOptions(params: URLSearchParams): TimelineOptions {
  const kinds = params.getAll('t_kind')
  if (!kinds.every(isKind)) throw new ApiError('Unsupported timeline event type. Reset the timeline filters.', 422)
  return { page: page(params, 't_timeline_page'), page_size: page(params, 't_timeline_size', 20),
    from: params.get('t_from') || undefined, to: params.get('t_to') || undefined, event_kinds: kinds }
}
export function readLifecycleOptions(params: URLSearchParams): LifecycleOptions {
  return { page: page(params, 't_signal_page'), page_size: page(params, 't_signal_size', 20),
    requirement_page: page(params, 't_requirement_page'), requirement_page_size: page(params, 't_requirement_size', 20), signal_id: params.get('t_signal') || undefined }
}
export function readEvolutionOptions(params: URLSearchParams): EvolutionOptions {
  const states = params.getAll('t_evaluation')
  if (!states.every(isState)) throw new ApiError('Unsupported evaluation state. Reset the opportunity filters.', 422)
  return { page: page(params, 't_header_page'), page_size: page(params, 't_header_size', 20),
    revision_page: page(params, 't_revision_page'), revision_page_size: page(params, 't_revision_size', 20),
    suggestion_page: page(params, 't_suggestion_page'), suggestion_page_size: page(params, 't_suggestion_size', 20),
    opportunity_id: params.get('t_opportunity') || undefined, evaluation_states: states }
}
export function referenceParams(previous: URLSearchParams, asOf: string) {
  const next = new URLSearchParams(previous)
  for (const key of [...next.keys()])
    if (key.endsWith('_page') || (key.startsWith('t_') && !['t_view', 't_days'].includes(key)) || key.startsWith('g_inspect_')) next.delete(key)
  next.set('as_of', asOf)
  next.set('reference_mode', 'explicit')
  return next
}
