import type { Node, Edge } from '@xyflow/react'
import type { GraphNode, GraphEdge } from '../../api/graphTypes'
export type StarFlowNode = Node<
  {
    record: GraphNode
    typeLabel: string
    dimmed: boolean
    canExpand: boolean
    expand: (id: string) => void
  },
  'star'
>
export type RelationshipFlowEdge = Edge<
  {
    record: GraphEdge
    label: string
    interpretation: string
    offset: number
    dimmed: boolean
    showLabels: boolean
    inspect: (id: string) => void
  },
  'relationship'
>
