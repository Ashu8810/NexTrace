import { useEffect, useRef, useState } from 'react'
import { ApiError } from '../api/client'
import type { ApiState } from './useApi'
import { useLocation, useSearchParams } from 'react-router-dom'

export function useAccountPage(name: string): [number, (page: number) => void] {
  const [params, setParams] = useSearchParams()
  const location = useLocation()
  const raw = Number(params.get(name) || 1)
  const page = Number.isInteger(raw) && raw > 0 && raw <= 2147483647 ? raw : 1
  return [
    page,
    (next: number) =>
      setParams(
        (previous) => {
          const copy = new URLSearchParams(previous)
          copy.set(name, String(next))
          return copy
        },
        { state: location.state },
      ),
  ]
}

// Each mounted section owns a bounded cache. A workspace remount discards it on
// company/reference changes; inactive sections never start network requests.
export function useAccountIntelligence<T>(
  key: string,
  active: boolean,
  load: (signal: AbortSignal) => Promise<T>,
) {
  const cache = useRef(new Map<string, T>())
  const [attempt, setAttempt] = useState(0)
  const [result, setResult] = useState<
    { key: string; attempt: number } & ApiState<T>
  >()
  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    const cached = cache.current.get(key)
    const request =
      cached === undefined ? load(controller.signal) : Promise.resolve(cached)
    request.then(
      (data) => {
        if (controller.signal.aborted) return
        if (cache.current.size >= 20) cache.current.clear()
        cache.current.set(key, data)
        setResult({ key, attempt, data, loading: false })
      },
      (error: unknown) => {
        if (!controller.signal.aborted)
          setResult({
            key,
            attempt,
            loading: false,
            error:
              error instanceof ApiError
                ? error
                : new ApiError('Unable to load this section.'),
          })
      },
    )
    return () => controller.abort()
  }, [key, active, load, attempt, cache])
  const current =
    result?.key === key && result.attempt === attempt ? result : undefined
  return {
    data: current?.data,
    error: current?.error,
    loading: current === undefined,
    retry: () => {
      cache.current.delete(key)
      setAttempt((value) => value + 1)
    },
  }
}
