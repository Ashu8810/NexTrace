import type { GraphNode, GraphEdge, GraphResponse } from '../api/graphTypes'

export interface GraphView {
  company_id: string
  as_of: string
  root_node_id: string
  nodes: GraphNode[]
  edges: GraphEdge[]
}
export function graphView(response: GraphResponse): GraphView {
  const view = {
    company_id: response.company_id,
    as_of: response.as_of,
    root_node_id: response.root_node_id,
    nodes: response.nodes,
    edges: response.edges,
  }
  validateView(view)
  return view
}
function validateView(view: GraphView) {
  const nodes = new Set(view.nodes.map((node) => node.id))
  if (
    nodes.size !== view.nodes.length ||
    !nodes.has(view.root_node_id) ||
    new Set(view.edges.map((edge) => edge.id)).size !== view.edges.length ||
    view.edges.some(
      (edge) => !nodes.has(edge.source) || !nodes.has(edge.target),
    )
  )
    throw new Error(
      'The graph response has inconsistent identifiers or endpoints.',
    )
}
export function mergeGraph(
  current: GraphView,
  incoming: GraphResponse,
  maxNodes: number,
  maxEdges: number,
) {
  if (
    current.company_id !== incoming.company_id ||
    current.as_of !== incoming.as_of ||
    current.root_node_id !== incoming.root_node_id
  )
    throw new Error('Cannot merge different account or reference contexts.')
  validateView(graphView(incoming))
  const nodes = new Map(current.nodes.map((node) => [node.id, node]))
  const edges = new Map(current.edges.map((edge) => [edge.id, edge]))
  for (const node of incoming.nodes) nodes.set(node.id, node)
  for (const edge of incoming.edges) edges.set(edge.id, edge)
  if (nodes.size > maxNodes || edges.size > maxEdges)
    return { accepted: false, view: current, addedNodes: 0, addedEdges: 0 }
  const view = {
    ...current,
    nodes: [...nodes.values()],
    edges: [...edges.values()],
  }
  validateView(view)
  return {
    accepted: true,
    view,
    addedNodes: nodes.size - current.nodes.length,
    addedEdges: edges.size - current.edges.length,
  }
}
export function parallelOffsets(edges: GraphEdge[]): Map<string, number> {
  const bundles = new Map<string, GraphEdge[]>()
  for (const edge of edges) {
    const pair = JSON.stringify([edge.source, edge.target].sort())
    const bundle = bundles.get(pair) ?? []
    bundle.push(edge)
    bundles.set(pair, bundle)
  }
  const offsets = new Map<string, number>()
  for (const bundle of bundles.values())
    bundle
      .sort((a, b) => a.id.localeCompare(b.id))
      .forEach((edge, index) =>
        offsets.set(edge.id, (index - (bundle.length - 1) / 2) * 24),
      )
  return offsets
}
