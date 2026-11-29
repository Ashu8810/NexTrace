import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useReducer,
  useRef,
  useState,
} from 'react'
import { ApiError } from '../api/client'
import { getGraph, expandGraphNode } from '../api/knowledgeGraph'
import type { GraphQuery } from '../api/knowledgeGraph'
import type { GraphResponse } from '../api/graphTypes'
import { graphView, mergeGraph } from '../lib/graphMerge'
import type { GraphView } from '../lib/graphMerge'
import { constellationLayout } from '../lib/graphLayout'
import type { GraphPositions, Point } from '../lib/graphLayout'
import { graphLimits } from '../lib/graphMapping'

interface Session {
  key: string
  attempt: number
  response?: GraphResponse
  report?: GraphResponse
  view?: GraphView
  positions: GraphPositions
  error?: ApiError
  expanding?: string
  expansionError?: ApiError
  message?: string
  completed: string[]
}
type Action =
  | { type: 'loading'; key: string; attempt: number }
  | { type: 'loaded'; key: string; attempt: number; response: GraphResponse }
  | { type: 'failed'; key: string; attempt: number; error: ApiError }
  | { type: 'move'; key: string; id: string; position: Point }
  | { type: 'layout'; key: string }
  | { type: 'expand'; key: string; id: string }
  | { type: 'expanded'; key: string; id: string; response: GraphResponse }
  | { type: 'cancel-expansion'; key: string }
  | { type: 'expansion-failed'; key: string; error: ApiError }
function reducer(state: Session, action: Action): Session {
  if (action.type === 'loading')
    return {
      key: action.key,
      attempt: action.attempt,
      response: state.response,
      positions: {},
      completed: [],
    }
  if (action.type === 'loaded') {
    const view = graphView(action.response)
    return {
      key: action.key,
      attempt: action.attempt,
      response: action.response,
      report: action.response,
      view,
      positions: constellationLayout(view),
      completed: [],
    }
  }
  if (action.type === 'failed')
    return {
      key: action.key,
      attempt: action.attempt,
      positions: {},
      error: action.error,
      completed: [],
    }
  if (state.key !== action.key) return state
  if (action.type === 'cancel-expansion')
    return { ...state, expanding: undefined }
  if (action.type === 'move')
    return {
      ...state,
      positions: { ...state.positions, [action.id]: action.position },
    }
  if (action.type === 'layout')
    return state.view
      ? { ...state, positions: constellationLayout(state.view) }
      : state
  if (action.type === 'expand')
    return {
      ...state,
      expanding: action.id,
      expansionError: undefined,
      message: undefined,
    }
  if (action.type === 'expansion-failed')
    return { ...state, expanding: undefined, expansionError: action.error }
  if (action.type === 'expanded' && state.view) {
    const limits = graphLimits(action.response.metadata)
    const merged = mergeGraph(
      state.view,
      action.response,
      limits.maximum_nodes,
      limits.maximum_edges,
    )
    if (!merged.accepted)
      return {
        ...state,
        expanding: undefined,
        message: `Display budget reached (${limits.maximum_nodes} stars / ${limits.maximum_edges} relationships). Reset the graph or narrow filters; no partial connector path was added.`,
      }
    return {
      ...state,
      expanding: undefined,
      expansionError: undefined,
      view: merged.view,
      report: action.response,
      positions: constellationLayout(merged.view, state.positions, action.id),
      completed: [...new Set([...state.completed, action.id])],
      message:
        merged.addedNodes || merged.addedEdges
          ? `Added ${merged.addedNodes} stars and ${merged.addedEdges} relationships.`
          : 'No new visible records at these settings. Try a different node or increase response limits.',
    }
  }
  return state
}
function apiError(error: unknown) {
  return error instanceof ApiError
    ? error
    : new ApiError(
        error instanceof Error ? error.message : 'Unable to read graph data.',
      )
}

export function useKnowledgeGraph(
  companyId: string,
  asOf: string,
  query: GraphQuery,
  active: boolean,
) {
  const options = useMemo(() => query, [query])
  const key = `${companyId}:${asOf}:${JSON.stringify(options)}`
  const [attempt, setAttempt] = useState(0)
  const cache = useRef(new Map<string, GraphResponse>())
  const expansionController = useRef<AbortController | null>(null)
  const baseController = useRef<AbortController | null>(null)
  const requestGeneration = useRef(0)
  const loadedContext = useRef('')
  const [state, dispatch] = useReducer(reducer, {
    key: '',
    attempt: 0,
    positions: {},
    completed: [],
  })
  const cancelPending = useCallback(() => {
    // Invalidate before navigation commits, including transports ignoring abort.
    requestGeneration.current += 1
    baseController.current?.abort()
    expansionController.current?.abort()
    expansionController.current = null
    dispatch({ type: 'cancel-expansion', key })
  }, [key])
  useLayoutEffect(() => cancelPending, [cancelPending, active])
  useEffect(() => {
    const requestKey = `${key}:${attempt}`
    if (!active || loadedContext.current === requestKey) return
    loadedContext.current = ''
    const controller = new AbortController()
    baseController.current = controller
    const generation = requestGeneration.current
    Promise.resolve().then(() => {
      if (!controller.signal.aborted && generation === requestGeneration.current)
        dispatch({ type: 'loading', key, attempt })
    })
    const cached = cache.current.get(key)
    const promise = cached
      ? Promise.resolve(cached)
      : getGraph(companyId, asOf, options, controller.signal)
    promise
      .then((response) => {
        if (controller.signal.aborted || generation !== requestGeneration.current) return
        if (
          BigInt(response.company_id) !== BigInt(companyId) ||
          response.as_of !== asOf
        )
          throw new ApiError(
            'The graph response does not match the pinned account context.',
          )
        graphView(response)
        if (cache.current.size >= 10) cache.current.clear()
        cache.current.set(key, response)
        loadedContext.current = requestKey
        dispatch({ type: 'loaded', key, attempt, response })
      })
      .catch((error) => {
        if (!controller.signal.aborted && generation === requestGeneration.current)
          dispatch({ type: 'failed', key, attempt, error: apiError(error) })
      })
    return () => controller.abort()
  }, [key, active, attempt, companyId, asOf, options])
  const expand = useCallback(
    (id: string) => {
      if (
        !active ||
        (expansionController.current &&
          !expansionController.current.signal.aborted) ||
        state.completed.includes(id)
      )
        return
      const controller = new AbortController()
      const generation = requestGeneration.current
      expansionController.current = controller
      dispatch({ type: 'expand', key, id })
      expandGraphNode(companyId, id, asOf, options, controller.signal)
        .then((response) => {
          if (!controller.signal.aborted && generation === requestGeneration.current) {
            if (
              response.company_id !== state.view?.company_id ||
              response.as_of !== asOf ||
              response.root_node_id !== state.view?.root_node_id
            )
              throw new ApiError(
                'Expansion does not match the pinned account context.',
              )
            graphView(response)
            dispatch({ type: 'expanded', key, id, response })
          }
        })
        .catch((error) => {
          if (!controller.signal.aborted && generation === requestGeneration.current)
            dispatch({ type: 'expansion-failed', key, error: apiError(error) })
        })
        .finally(() => {
          if (expansionController.current === controller)
            expansionController.current = null
        })
    },
    [key, active, state.completed, state.view, companyId, asOf, options],
  )
  const current =
    state.key === key && state.attempt === attempt ? state : undefined
  return {
    key,
    view: current?.view,
    report: current?.report,
    metadata: current?.response?.metadata ?? state.response?.metadata,
    positions: current?.positions ?? {},
    error: current?.error,
    loading: !current || (!current.view && !current.error),
    expanding: current?.expanding,
    expansionError: current?.expansionError,
    message: current?.message,
    completed: current?.completed ?? [],
    expand,
    cancelPending,
    retry: () => {
      cancelPending()
      cache.current.delete(key)
      setAttempt((value) => value + 1)
    },
    move: (id: string, position: Point) =>
      dispatch({ type: 'move', key, id, position }),
    layout: () => dispatch({ type: 'layout', key }),
  }
}
