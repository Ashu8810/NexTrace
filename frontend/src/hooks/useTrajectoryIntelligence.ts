import { useCallback, useLayoutEffect, useRef, useState } from 'react'
import { ApiError } from '../api/client'
import type { ApiState } from './useApi'

export type CancelRegistration = (cancel: () => void) => () => void

// Same bounded, request-local caching pattern as account sections. Layout cleanup
// and navigation registration invalidate request generations before late results.
export function useTrajectoryIntelligence<T>(
  key: string,
  active: boolean,
  load: (signal: AbortSignal) => Promise<T>,
  register?: CancelRegistration,
) {
  const cache = useRef(new Map<string, T>())
  const generation = useRef(0)
  const controller = useRef<AbortController | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [result, setResult] = useState<({ key: string; attempt: number } & ApiState<T>)>()
  const cancel = useCallback(() => {
    generation.current += 1
    controller.current?.abort()
  }, [])
  useLayoutEffect(() => register?.(cancel), [register, cancel])
  useLayoutEffect(() => {
    if (!active) return
    const token = ++generation.current
    const request = new AbortController()
    controller.current = request
    // Also catches synchronous client-side query validation errors.
    Promise.resolve().then(() => {
      if (request.signal.aborted) throw new DOMException('Cancelled request', 'AbortError')
      return cache.current.get(key) ?? load(request.signal)
    }).then(
      (data) => {
        if (request.signal.aborted || token !== generation.current) return
        if (cache.current.size >= 20) cache.current.clear()
        cache.current.set(key, data)
        setResult({ key, attempt, data, loading: false })
      },
      (error: unknown) => {
        if (request.signal.aborted || token !== generation.current) return
        setResult({ key, attempt, loading: false, error: error instanceof ApiError ? error : new ApiError('Unable to load trajectory intelligence.') })
      },
    )
    return cancel
  }, [key, active, load, attempt, cancel])
  const current = result?.key === key && result.attempt === attempt ? result : undefined
  return {
    data: current?.data,
    error: current?.error,
    loading: current === undefined,
    cancel,
    retry: () => { cancel(); cache.current.delete(key); setAttempt((value) => value + 1) },
  }
}
