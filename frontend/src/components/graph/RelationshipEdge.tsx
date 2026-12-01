import { memo, useState } from 'react'
import { BaseEdge, EdgeLabelRenderer } from '@xyflow/react'
import type { EdgeProps } from '@xyflow/react'
import { NATURE_VISUALS, edgeCaution } from '../../lib/graphMapping'
import type { RelationshipFlowEdge } from './flowTypes'

export const RelationshipEdge = memo(function RelationshipEdge({
  id,
  sourceX,
  sourceY,
  targetX,
  targetY,
  markerEnd,
  data,
  selected,
}: EdgeProps<RelationshipFlowEdge>) {
  const [hovered, setHovered] = useState(false)
  if (!data) return null
  const visual = NATURE_VISUALS[data.record.relationship_nature]
  const dx = targetX - sourceX,
    dy = targetY - sourceY,
    length = Math.hypot(dx, dy)
  const offset =
    data.offset * (data.record.source < data.record.target ? 1 : -1)
  const cx = (sourceX + targetX) / 2 - (dy / (length || 1)) * offset
  const cy = (sourceY + targetY) / 2 + (dx / (length || 1)) * offset
  const trim = 15 / (length || 1)
  const sx = sourceX + dx * trim,
    sy = sourceY + dy * trim
  const tx = targetX - dx * trim,
    ty = targetY - dy * trim
  const path =
    length < 1
      ? `M${sourceX + 12},${sourceY} C${sourceX + 90},${sourceY - 100} ${sourceX - 90},${sourceY - 100} ${sourceX - 12},${sourceY}`
      : `M${sx},${sy} Q${cx},${cy} ${tx},${ty}`
  const labelX = length < 1 ? sourceX : (sx + 2 * cx + tx) / 4
  const labelY = length < 1 ? sourceY - 75 : (sy + 2 * cy + ty) / 4
  const caution = edgeCaution(data.record)
  return (
    <g
      className={`constellation-relationship ${selected ? 'relationship-selected' : ''}`}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      data-nature={data.record.relationship_nature}
    >
      <BaseEdge
        id={id}
        path={path}
        markerEnd={markerEnd}
        interactionWidth={18}
        style={{
          stroke: visual.color,
          strokeWidth: selected ? 2.4 : hovered ? 1.9 : 1.25,
          strokeDasharray: visual.dash,
          opacity: data.dimmed ? 0.14 : selected || hovered ? 0.96 : 0.34,
        }}
      />
      {(selected || hovered || data.showLabels) && (
        <EdgeLabelRenderer>
          <button
            className="relationship-label nodrag nopan"
            style={{
              transform: `translate(-50%, -50%) translate(${labelX}px,${labelY}px)`,
              borderColor: visual.color,
            }}
            onClick={() => data.inspect(id)}
            title={data.interpretation}
            aria-label={`Inspect relationship ${id}: ${data.label}`}
          >
            {caution && <span className="relationship-caution">⚠ </span>}
            {data.label}
          </button>
        </EdgeLabelRenderer>
      )}
    </g>
  )
})
