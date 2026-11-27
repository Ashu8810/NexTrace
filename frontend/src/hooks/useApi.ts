import { useEffect, useState } from 'react'
import { ApiError } from '../api/client'

export interface ApiState<T> {
  data?: T
  error?: ApiError
  loading: boolean
}

export function useApi<T>(
  key: string,
  load: (signal: AbortSignal) => Promise<T>,
): ApiState<T> {
  const [result, setResult] = useState<{
    key: string
    data?: T
    error?: ApiError
  }>()

  useEffect(() => {
    const controller = new AbortController()
    load(controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setResult({ key, data })
      },
      (error: unknown) => {
        if (!controller.signal.aborted)
          setResult({
            key,
            error:
              error instanceof ApiError
                ? error
                : new ApiError('Something went wrong while loading data.'),
          })
      },
    )
    return () => controller.abort()
  }, [key, load])

  // A changed query immediately hides old results, even before its effect runs.
  const current = result?.key === key ? result : undefined
  return {
    data: current?.data,
    error: current?.error,
    loading: current === undefined,
  }
}
