import type { GraphQuery } from '../api/knowledgeGraph'
export const GRAPH_PARAMS = {
  node_types: 'g_node',
  relationship_types: 'g_relation',
  relationship_natures: 'g_nature',
  confidence_states: 'g_confidence_state',
  lifecycle_states: 'g_lifecycle',
  freshness_states: 'g_freshness',
}
export function readGraphQuery(params: URLSearchParams): GraphQuery {
  const query: GraphQuery = {}
  for (const [field, param] of Object.entries(GRAPH_PARAMS)) {
    const values = [...new Set(params.getAll(param))].sort()
    if (values.length) {
      if (field === 'node_types') query.node_types = values
      if (field === 'relationship_types') query.relationship_types = values
      if (field === 'relationship_natures') query.relationship_natures = values
      if (field === 'confidence_states') query.confidence_states = values
      if (field === 'lifecycle_states') query.lifecycle_states = values
      if (field === 'freshness_states') query.freshness_states = values
    }
  }
  if (params.has('g_depth')) query.depth = Number(params.get('g_depth'))
  if (params.has('g_nodes')) query.max_nodes = Number(params.get('g_nodes'))
  if (params.has('g_edges')) query.max_edges = Number(params.get('g_edges'))
  if (params.has('g_confidence'))
    query.min_confidence = Number(params.get('g_confidence'))
  if (params.get('g_eligible') === 'true') query.eligible = true
  if (params.get('g_eligible') === 'false') query.eligible = false
  return query
}
export function filterCount(query: GraphQuery) {
  return (
    [
      query.node_types,
      query.relationship_types,
      query.relationship_natures,
      query.confidence_states,
      query.lifecycle_states,
      query.freshness_states,
    ].filter((value) => value?.length).length +
    Number(query.min_confidence !== undefined) +
    Number(query.eligible !== undefined)
  )
}
