import { apiRequest, ApiError } from './client'
import type {
  GraphResponse,
  NodeResponse,
  EdgeResponse,
  MetadataResponse,
} from './graphTypes'

export interface GraphQuery {
  depth?: number
  max_nodes?: number
  max_edges?: number
  node_types?: string[]
  relationship_types?: string[]
  relationship_natures?: string[]
  min_confidence?: number
  confidence_states?: string[]
  lifecycle_states?: string[]
  freshness_states?: string[]
  eligible?: boolean
}
export function graphQueryString(asOf: string, query: GraphQuery = {}) {
  if (!/(Z|[+-]\d{2}:\d{2})$/i.test(asOf) || Number.isNaN(Date.parse(asOf)))
    throw new ApiError(
      'Graph reference must be a timezone-aware timestamp.',
      422,
    )
  const params = new URLSearchParams({ as_of: asOf })
  for (const [key, value] of Object.entries(query)) {
    if (Array.isArray(value)) for (const item of value) params.append(key, item)
    else if (value !== undefined) params.set(key, String(value))
  }
  return params.toString()
}
function read<T>(
  companyId: string,
  path: string,
  asOf: string,
  query: GraphQuery,
  signal?: AbortSignal,
) {
  return apiRequest<T>(
    `/companies/${encodeURIComponent(companyId)}/graph${path}?${graphQueryString(asOf, query)}`,
    signal,
  )
}
export const getGraph = (
  companyId: string,
  asOf: string,
  query: GraphQuery = {},
  signal?: AbortSignal,
) => read<GraphResponse>(companyId, '', asOf, query, signal)
export const expandGraphNode = (
  companyId: string,
  nodeId: string,
  asOf: string,
  query: GraphQuery,
  signal?: AbortSignal,
) =>
  read<GraphResponse>(
    companyId,
    `/nodes/${encodeURIComponent(nodeId)}/neighbors`,
    asOf,
    query,
    signal,
  )
export const getGraphNode = (
  companyId: string,
  nodeId: string,
  asOf: string,
  signal?: AbortSignal,
) =>
  read<NodeResponse>(
    companyId,
    `/nodes/${encodeURIComponent(nodeId)}`,
    asOf,
    {},
    signal,
  )
export const getGraphEdge = (
  companyId: string,
  edgeId: string,
  asOf: string,
  signal?: AbortSignal,
) =>
  read<EdgeResponse>(
    companyId,
    `/edges/${encodeURIComponent(edgeId)}`,
    asOf,
    {},
    signal,
  )
export const getGraphMetadata = (
  companyId: string,
  asOf: string,
  signal?: AbortSignal,
) => read<MetadataResponse>(companyId, '/metadata', asOf, {}, signal)
