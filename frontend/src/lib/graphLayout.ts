import type { GraphView } from './graphMerge'
export interface Point {
  x: number
  y: number
}
export type GraphPositions = Record<string, Point>

// Static layout only: no simulation, randomness, geographic or score meaning.
export function constellationLayout(
  view: GraphView,
  previous: GraphPositions = {},
  anchorId = view.root_node_id,
): GraphPositions {
  const positions: GraphPositions = { ...previous }
  positions[view.root_node_id] ??= { x: 0, y: 0 }
  const root = positions[anchorId] ?? positions[view.root_node_id]
  const fresh = view.nodes
    .filter((node) => !positions[node.id])
    .sort(
      (a, b) =>
        a.entity_kind.localeCompare(b.entity_kind) || a.id.localeCompare(b.id),
    )
  const groups = [...new Set(fresh.map((node) => node.entity_kind))]
  for (const [groupIndex, kind] of groups.entries()) {
    const members = fresh.filter((node) => node.entity_kind === kind)
    const angle = -Math.PI / 2 + (groupIndex * Math.PI * 2) / groups.length
    const step = members.length > 5 ? 0.34 : 0.42
    members.forEach((node, index) => {
      const spread = (index - (members.length - 1) / 2) * step
      const radialStagger = (index % 2) * 65
      const ring = 420 + Math.floor(index / 4) * 230 + radialStagger
      positions[node.id] = {
        x: root.x + Math.cos(angle + spread) * ring * 1.45,
        y: root.y + Math.sin(angle + spread) * ring * 1.1,
      }
    })
  }
  // Place deeper leaves beside a real connected parent, rather than creating
  // visual proximity between unrelated records. The graph itself stays intact.
  const distance = new Map([[view.root_node_id, 0]])
  for (let depth = 0; depth < view.nodes.length; depth++) {
    let added = false
    for (const edge of view.edges) {
      if (distance.get(edge.source) === depth && !distance.has(edge.target)) {
        distance.set(edge.target, depth + 1)
        added = true
      }
      if (distance.get(edge.target) === depth && !distance.has(edge.source)) {
        distance.set(edge.source, depth + 1)
        added = true
      }
    }
    if (!added) break
  }
  const children = new Map<string, string[]>()
  for (const node of fresh) {
    const depth = distance.get(node.id) ?? 1
    if (depth < 2) continue
    const parents = view.edges
      .flatMap((edge) =>
        edge.source === node.id
          ? [edge.target]
          : edge.target === node.id
            ? [edge.source]
            : [],
      )
      .filter((id) => (distance.get(id) ?? Infinity) < depth)
      .sort()
    const parent = parents[0]
    if (parent) children.set(parent, [...(children.get(parent) ?? []), node.id])
  }
  for (const [parent, ids] of [...children].sort(
    (a, b) =>
      (distance.get(a[0]) ?? 0) - (distance.get(b[0]) ?? 0) ||
      a[0].localeCompare(b[0]),
  )) {
    const point = positions[parent]
    if (!point) continue
    const outward = Math.atan2(point.y - root.y, point.x - root.x)
    ids.forEach((id, index) => {
      const angle = outward + (index - (ids.length - 1) / 2) * 0.7
      positions[id] = {
        x: point.x + Math.cos(angle) * 250,
        y: point.y + Math.sin(angle) * 190,
      }
    })
  }
  // Allocate each new label rectangle once; keep prior positions fixed.
  // A finite deterministic grid search avoids pairwise relaxation cycles.
  const placed = view.nodes
    .filter((node) => !fresh.some((item) => item.id === node.id))
    .map((node) => node.id)
  for (const node of fresh) {
    const desired = positions[node.id]
    let found = false
    for (let ring = 0; ring <= view.nodes.length && !found; ring++) {
      const candidates: Point[] = []
      for (let x = -ring; x <= ring; x++)
        for (let y = -ring; y <= ring; y++) {
          if (Math.max(Math.abs(x), Math.abs(y)) === ring)
            candidates.push({ x: desired.x + x * 255, y: desired.y + y * 155 })
        }
      candidates.sort(
        (a, b) =>
          Math.hypot(a.x - desired.x, a.y - desired.y) -
            Math.hypot(b.x - desired.x, b.y - desired.y) ||
          a.y - b.y ||
          a.x - b.x,
      )
      for (const candidate of candidates) {
        const blocked = placed.some((id) => {
          const other = positions[id]
          const isRoot = id === view.root_node_id
          return (
            Math.abs(candidate.x - other.x) < (isRoot ? 300 : 250) &&
            Math.abs(candidate.y - other.y) < (isRoot ? 170 : 145)
          )
        })
        if (!blocked) {
          positions[node.id] = candidate
          found = true
          break
        }
      }
    }
    placed.push(node.id)
  }
  return positions
}
