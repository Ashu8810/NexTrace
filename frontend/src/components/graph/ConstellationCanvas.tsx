import { useEffect, useMemo, useRef, useState } from 'react'
import type { CSSProperties } from 'react'
import { ReactFlow, useNodesState, MarkerType } from '@xyflow/react'
import type { ReactFlowInstance, Viewport } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import type { GraphView } from '../../lib/graphMerge'
import { parallelOffsets } from '../../lib/graphMerge'
import { NATURE_VISUALS } from '../../lib/graphMapping'
import type { GraphPositions, Point } from '../../lib/graphLayout'
import type { GraphMetadata } from '../../api/graphTypes'
import type { StarFlowNode, RelationshipFlowEdge } from './flowTypes'
import { StarNode } from './StarNode'
import { RelationshipEdge } from './RelationshipEdge'

export type GraphSelection = { kind: 'node' | 'edge'; id: string } | null
const nodeTypes = { star: StarNode }
const edgeTypes = { relationship: RelationshipEdge }
export function ConstellationCanvas({
  view,
  positions,
  metadata,
  selection,
  onSelect,
  onExpand,
  completed,
  expanding,
  labels,
  layoutVersion,
  onMoveNode,
  onFlow,
  viewport,
  onViewport,
}: {
  view: GraphView
  positions: GraphPositions
  metadata: GraphMetadata
  selection: GraphSelection
  onSelect: (selection: GraphSelection) => void
  onExpand: (id: string) => void
  completed: string[]
  expanding?: string
  labels: boolean
  layoutVersion: number
  onMoveNode: (id: string, point: Point) => void
  onFlow: (flow: ReactFlowInstance<StarFlowNode, RelationshipFlowEdge>) => void
  viewport?: Viewport
  onViewport: (viewport: Viewport) => void
}) {
  const [flow, setFlow] = useState<ReactFlowInstance<
    StarFlowNode,
    RelationshipFlowEdge
  > | null>(null)
  const [zoom, setZoom] = useState(viewport?.zoom ?? 1)
  const canvas = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const element = canvas.current
    if (!flow || !element) return
    let width = element.clientWidth,
      height = element.clientHeight
    const observer = new ResizeObserver(() => {
      const nextWidth = element.clientWidth,
        nextHeight = element.clientHeight
      // Hidden geographic/constellation views report zero dimensions. Preserve
      // the last visible camera instead of translating it by half the canvas.
      if (!nextWidth || !nextHeight) return
      if (width && height && (nextWidth !== width || nextHeight !== height)) {
        if (Math.abs(nextWidth - width) > 24 || Math.abs(nextHeight - height) > 24) {
          void flow.fitView({
            padding: { top: 0.12, right: 0.16, bottom: 0.28, left: 0.16 },
            maxZoom: 0.95,
            duration: 0,
          })
        } else {
          const current = flow.getViewport()
          void flow.setViewport(
            {
              ...current,
              x: current.x + (nextWidth - width) / 2,
              y: current.y + (nextHeight - height) / 2,
            },
            { duration: 0 },
          )
        }
      }
      width = nextWidth
      height = nextHeight
    })
    observer.observe(element)
    return () => observer.disconnect()
  }, [flow])
  const highlighted = useMemo(() => {
    if (!selection) return null
    const ids = new Set<string>()
    if (selection.kind === 'node') {
      ids.add(selection.id)
      for (const edge of view.edges)
        if (edge.source === selection.id || edge.target === selection.id) {
          ids.add(edge.source)
          ids.add(edge.target)
        }
    } else {
      const edge = view.edges.find((item) => item.id === selection.id)
      if (edge) {
        ids.add(edge.source)
        ids.add(edge.target)
      }
    }
    return ids
  }, [view.edges, selection])
  const mapped = useMemo<StarFlowNode[]>(
    () =>
      view.nodes.map((record) => ({
        id: record.id,
        type: 'star',
        position: positions[record.id] ?? { x: 0, y: 0 },
        selected: selection?.kind === 'node' && selection.id === record.id,
        ariaLabel: `${record.label}, ${metadata.node_types.find((type) => type.entity_kind === record.entity_kind)?.label ?? record.entity_kind}, ${record.id}`,
        data: {
          record,
          typeLabel:
            metadata.node_types.find(
              (type) => type.entity_kind === record.entity_kind,
            )?.label ?? record.entity_kind,
          dimmed: highlighted !== null && !highlighted.has(record.id),
          canExpand:
            record.can_expand && !completed.includes(record.id) && !expanding,
          expand: onExpand,
        },
      })),
    [
      view.nodes,
      positions,
      selection,
      metadata.node_types,
      highlighted,
      completed,
      expanding,
      onExpand,
    ],
  )
  const [nodes, setNodes, onNodesChange] = useNodesState<StarFlowNode>(mapped)
  useEffect(() => {
    let cancelled = false
    Promise.resolve().then(() => {
      if (!cancelled) setNodes(mapped)
    })
    return () => {
      cancelled = true
    }
  }, [mapped, setNodes])
  useEffect(() => {
    if (layoutVersion && flow) {
      const frame = requestAnimationFrame(
        () =>
          void flow.fitView({
            padding: { top: 0.12, right: 0.16, bottom: 0.28, left: 0.16 },
            maxZoom: 0.95,
            duration: 0,
          }),
      )
      return () => cancelAnimationFrame(frame)
    }
  }, [layoutVersion, flow])
  const edges = useMemo<RelationshipFlowEdge[]>(() => {
    const offsets = parallelOffsets(view.edges)
    return view.edges.map((record) => {
      const info = metadata.relationship_types.find(
        (item) => item.relationship_type === record.relationship_type,
      )
      const related =
        !selection ||
        (selection.kind === 'edge'
          ? record.id === selection.id
          : record.source === selection.id || record.target === selection.id)
      return {
        id: record.id,
        source: record.source,
        target: record.target,
        type: 'relationship',
        selected: selection?.kind === 'edge' && selection.id === record.id,
        focusable: true,
        ariaLabel: `${info?.label ?? record.relationship_type}, ${record.id}`,
        markerEnd: record.directed
          ? {
              type: MarkerType.ArrowClosed,
              color: NATURE_VISUALS[record.relationship_nature].color,
              width: 14,
              height: 14,
            }
          : undefined,
        data: {
          record,
          label: info?.label ?? record.relationship_type,
          interpretation: info?.interpretation ?? 'Interpretation unavailable.',
          offset: offsets.get(record.id) ?? 0,
          dimmed: !related,
          showLabels: labels,
          inspect: (id) => onSelect({ kind: 'edge', id }),
        },
      }
    })
  }, [view.edges, metadata.relationship_types, selection, labels, onSelect])
  const canvasStyle: CSSProperties & { '--label-scale': number } = {
    '--label-scale': Math.min(1.3, Math.max(0.88, 1 / Math.max(zoom, 0.72))),
  }
  return (
    <div
      ref={canvas}
      className="constellation-canvas"
      style={canvasStyle}
      data-testid="constellation-canvas"
      role="region"
      aria-label="Account constellation canvas"
    >
      <div className="constellation-canvas-caption" aria-hidden="true">
        ACCOUNT NETWORK <span>SCOPED PROJECTION</span>
      </div>
      <ReactFlow<StarFlowNode, RelationshipFlowEdge>
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        onNodesChange={onNodesChange}
        onNodeDragStop={(_, node) => onMoveNode(node.id, node.position)}
        onNodeClick={(_, node) => onSelect({ kind: 'node', id: node.id })}
        onEdgeClick={(_, edge) => onSelect({ kind: 'edge', id: edge.id })}
        onPaneClick={() => onSelect(null)}
        onInit={(instance) => {
          setFlow(instance)
          onFlow(instance)
        }}
        onMove={(_, next) => setZoom(next.zoom)}
        onMoveEnd={(_, next) => {
          setZoom(next.zoom)
          onViewport(next)
        }}
        defaultViewport={viewport}
        fitView={!viewport}
        fitViewOptions={{
          padding: { top: 0.12, right: 0.16, bottom: 0.28, left: 0.16 },
          maxZoom: 0.95,
        }}
        minZoom={0.2}
        maxZoom={2.5}
        nodesConnectable={false}
        edgesReconnectable={false}
        deleteKeyCode={null}
        multiSelectionKeyCode={null}
        nodeOrigin={[0.5, 0.5]}
        onlyRenderVisibleElements={false}
      />
      <p className="constellation-presentation-note">
        Position, star size and halo are presentation only. Zoom or use Loaded
        records for full labels.
      </p>
    </div>
  )
}
