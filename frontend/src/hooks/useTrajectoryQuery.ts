import { useLocation, useSearchParams } from 'react-router-dom'

export function useTrajectoryQuery() {
  const [params, setParams] = useSearchParams()
  const location = useLocation()
  const change = (values: Readonly<Record<string, string | ReadonlyArray<string> | undefined>>, reset: ReadonlyArray<string> = []) =>
    setParams(() => {
      // Browser history updates before React commits a transition. Merge against
      // that latest URL so rapid changes to independent pages cannot clobber one another.
      const next = new URLSearchParams(window.location.search)
      for (const key of reset) next.delete(key)
      for (const [key, value] of Object.entries(values)) {
        next.delete(key)
        if (typeof value === 'string') { if (value) next.set(key, value) }
        else if (value) for (const item of value) next.append(key, item)
      }
      return next
    }, { state: location.state })
  const toggle = (key: string, value: string, enabled: boolean, reset: ReadonlyArray<string> = []) => {
    const current = new URLSearchParams(window.location.search).getAll(key)
    change({ [key]: enabled ? [...new Set([...current, value])] : current.filter((item) => item !== value) }, reset)
  }
  return { params, change, toggle }
}
