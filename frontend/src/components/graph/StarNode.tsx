import { memo } from 'react'
import { Handle, Position } from '@xyflow/react'
import type { NodeProps } from '@xyflow/react'
import { entityVisual } from '../../lib/graphMapping'
import type { StarFlowNode } from './flowTypes'

export const StarNode = memo(function StarNode({
  id,
  data,
  selected,
}: NodeProps<StarFlowNode>) {
  const visual = entityVisual(data.record.entity_kind)
  const Icon = visual.icon
  return (
    <div
      data-entity-kind={data.record.entity_kind}
      className={`constellation-star ${data.record.is_root ? 'focal-star' : ''} ${selected ? 'star-selected' : ''} ${data.dimmed ? 'star-dimmed' : ''}`}
      style={{ color: visual.color }}
      title={`${data.record.label}\n${data.typeLabel} · ${id}`}
    >
      <Handle type="target" position={Position.Top} isConnectable={false} />
      <span className="star-halo" />
      <span className="star-selection-ring" />
      <svg className="star-core" viewBox="0 0 40 40" aria-hidden="true">
        <path
          d="M20 0 L24 14 L40 20 L24 25 L20 40 L15 25 L0 20 L15 14 Z"
          fill="currentColor"
        />
        <circle cx="20" cy="20" r="4" fill="#fff" />
      </svg>
      {data.record.status &&
        /conflict|inactive|reject/i.test(data.record.status) && (
          <span
            className="star-caution"
            role="img"
            aria-label={data.record.status}
            title={data.record.status}
          >
            ⚠
          </span>
        )}
      <span className="star-label">
        <span>{data.record.label}</span>
        <small>
          <Icon size={11} />
          {data.record.is_root ? 'FOCAL COMPANY' : data.typeLabel}
        </small>
      </span>
      {data.canExpand && (
        <button
          className="star-expand nodrag nopan"
          aria-label={`Expand ${data.record.label}`}
          onClick={(event) => {
            event.stopPropagation()
            data.expand(id)
          }}
        >
          +
        </button>
      )}
      <Handle type="source" position={Position.Bottom} isConnectable={false} />
    </div>
  )
})
