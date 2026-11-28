import type { GraphView } from '../../lib/graphMerge'
import type { GraphMetadata } from '../../api/graphTypes'
import {
  NATURE_VISUALS,
  entityVisual,
  edgeCaution,
} from '../../lib/graphMapping'
import type { GraphSelection } from './ConstellationCanvas'

export function GraphEntityList({
  view,
  metadata,
  select,
  search,
}: {
  view: GraphView
  metadata: GraphMetadata
  select: (selection: GraphSelection) => void
  search: string
}) {
  const matching = (label: string, id: string) =>
    `${label} ${id}`.toLowerCase().includes(search.trim().toLowerCase())
  return (
    <section className="graph-record-list" aria-label="Loaded graph records">
      <p className="graph-small">
        Keyboard-accessible alternative. Search applies only to these loaded
        records; parallel relationships remain individual records.
      </p>
      <div className="graph-record-columns">
        <div>
          <h3>Loaded entities · {view.nodes.length}</h3>
          <ul>
            {view.nodes
              .filter((node) => matching(node.label, node.id))
              .map((node) => {
                const visual = entityVisual(node.entity_kind),
                  Icon = visual.icon
                return (
                  <li key={node.id}>
                    <button
                      onClick={() => select({ kind: 'node', id: node.id })}
                      aria-label={`Inspect node ${node.id}: ${node.label}`}
                    >
                      <Icon size={15} style={{ color: visual.color }} />
                      <span>
                        {node.label}
                        <small>
                          {metadata.node_types.find(
                            (type) => type.entity_kind === node.entity_kind,
                          )?.label ?? node.entity_kind}{' '}
                          · {node.id}
                        </small>
                      </span>
                      {node.is_root && <em>Focal</em>}
                    </button>
                  </li>
                )
              })}
          </ul>
        </div>
        <div>
          <h3>Loaded relationships · {view.edges.length}</h3>
          <ul>
            {view.edges
              .filter((edge) =>
                matching(
                  `${metadata.relationship_types.find((type) => type.relationship_type === edge.relationship_type)?.label ?? edge.relationship_type} ${edge.relationship_type}`,
                  edge.id,
                ),
              )
              .map((edge) => (
                <li key={edge.id}>
                  <button
                    onClick={() => select({ kind: 'edge', id: edge.id })}
                    aria-label={`Inspect edge ${edge.id}: ${edge.relationship_type}`}
                  >
                    <span
                      className="edge-list-swatch"
                      style={{
                        color: NATURE_VISUALS[edge.relationship_nature].color,
                      }}
                    >
                      ↗
                    </span>
                    <span>
                      {metadata.relationship_types.find(
                        (type) =>
                          type.relationship_type === edge.relationship_type,
                      )?.label ?? edge.relationship_type}
                      <small>
                        {edge.id} · {edge.relationship_nature} · {edge.source} →{' '}
                        {edge.target}
                      </small>
                    </span>
                    {edgeCaution(edge) && (
                      <em title="Inspect the exact confidence, lifecycle and freshness states">
                        ⚠
                      </em>
                    )}
                  </button>
                </li>
              ))}
          </ul>
        </div>
      </div>
    </section>
  )
}
