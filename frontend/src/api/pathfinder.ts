import { apiRequest, API_BASE_URL, ApiError } from './client'
import type { PathfinderMetadata, PathfinderInput, PathfinderEvaluation, PathfinderHistory, PathfinderDetail } from './pathfinderTypes'
export const getPathfinderMetadata = (pin?: string, signal?: AbortSignal) => apiRequest<PathfinderMetadata>('/pathfinder/metadata' + (pin ? '?as_of=' + encodeURIComponent(pin) : ''), signal)
export const getPathfinderHistory = (pin: string, page: number, signal?: AbortSignal) => apiRequest<PathfinderHistory>('/pathfinder/evaluations?' + new URLSearchParams({ as_of: pin, page: String(page) }), signal)
export const getPathfinderStored = (id: string, signal?: AbortSignal) => apiRequest<PathfinderEvaluation>('/pathfinder/evaluations/' + encodeURIComponent(id), signal)
export const getPathfinderDetail = (href: string, signal?: AbortSignal) => apiRequest<PathfinderDetail>(href, signal)
export async function evaluatePathfinder(input: PathfinderInput, signal: AbortSignal): Promise<PathfinderEvaluation> {
  const timeout = AbortSignal.timeout(50_000)
  try {
    const response = await fetch(API_BASE_URL + '/pathfinder/evaluate', { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify(input), signal: AbortSignal.any([signal, timeout]) })
    const body = await response.json()
    if (!response.ok) throw new ApiError(typeof body.detail === 'string' ? body.detail : 'Review the evaluation inputs and try again.', response.status)
    return body
  } catch (error) {
    if (signal.aborted || error instanceof ApiError) throw error
    throw new ApiError(timeout.aborted ? 'Evaluation timed out. Try a smaller selection or retry.' : 'Unable to reach the evaluation service. Try again.')
  }
}
