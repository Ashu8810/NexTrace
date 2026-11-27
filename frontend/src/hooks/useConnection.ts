import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, getHealth } from '../api/client'

export const CONNECTION_LABELS = {
  connecting: {
    label: 'Connecting',
    description: 'Checking the API and database connection.',
  },
  connected: {
    label: 'Connected',
    description: 'The API and database are responding.',
  },
  disconnected: {
    label: 'Disconnected',
    description: 'The API is unreachable. Retrying automatically.',
  },
  'database-unavailable': {
    label: 'Database unavailable',
    description: 'The API is online, but the database cannot be read.',
  },
} as const

export interface ConnectionState {
  phase: keyof typeof CONNECTION_LABELS
  version?: string
}

export function useConnection() {
  const [connection, setConnection] = useState<ConnectionState>({
    phase: 'connecting',
  })
  const refreshRef = useRef<() => void>(() => {})

  useEffect(() => {
    let disposed = false
    let controller: AbortController | undefined
    let timer: ReturnType<typeof setTimeout>

    function publish(next: ConnectionState) {
      if (!disposed)
        setConnection((previous) =>
          previous.phase === next.phase && previous.version === next.version
            ? previous
            : next,
        )
    }

    async function check() {
      if (disposed || controller) return
      clearTimeout(timer)
      controller = new AbortController()
      try {
        const health = await getHealth(controller.signal)
        publish({
          phase:
            health.status === 'ok' && health.database === 'connected'
              ? 'connected'
              : 'database-unavailable',
          version: health.version,
        })
      } catch (error) {
        if (!controller.signal.aborted)
          publish({
            phase:
              error instanceof ApiError && error.status === 503
                ? 'database-unavailable'
                : 'disconnected',
          })
      } finally {
        controller = undefined
        // Schedule after completion so a slow request can never overlap the next one.
        if (!disposed)
          timer = setTimeout(() => {
            void check()
          }, 30_000)
      }
    }

    refreshRef.current = () => {
      void check()
    }
    // Strict Mode cleans up its first effect before this deferred initial request.
    timer = setTimeout(() => {
      void check()
    }, 0)
    return () => {
      disposed = true
      clearTimeout(timer)
      controller?.abort()
      refreshRef.current = () => {}
    }
  }, [])

  const refreshConnection = useCallback(() => refreshRef.current(), [])
  return { connection, refreshConnection }
}
