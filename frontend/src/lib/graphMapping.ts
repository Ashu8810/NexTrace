import {
  Building2,
  Fingerprint,
  UserRound,
  MapPin,
  ShoppingBag,
  Globe,
  MousePointer2,
  Radar,
  ListChecks,
  Wrench,
  Box,
  Layers3,
  CircleHelp,
} from 'lucide-react'
import type { GraphEdge, GraphMetadata, GraphLimits } from '../api/graphTypes'

export const ENTITY_VISUALS = {
  companies: { color: '#F1F5FF', icon: Building2 },
  company_records: { color: '#94A3B8', icon: Fingerprint },
  contacts: { color: '#CBD5E1', icon: UserRound },
  locations: { color: '#A5B4FC', icon: MapPin },
  orders: { color: '#2DD4BF', icon: ShoppingBag },
  sessions: { color: '#818CF8', icon: Globe },
  activity_events: { color: '#F472B6', icon: MousePointer2 },
  business_signals: { color: '#FBBF24', icon: Radar },
  project_requirements: { color: '#FB923C', icon: ListChecks },
  company_capabilities: { color: '#A3E635', icon: Wrench },
  products: { color: '#38BDF8', icon: Box },
  product_categories: { color: '#C084FC', icon: Layers3 },
}
export function entityVisual(kind: string) {
  const visuals: Partial<
    Record<string, { color: string; icon: typeof Building2 }>
  > = ENTITY_VISUALS
  return visuals[kind] ?? { color: '#94A3B8', icon: CircleHelp }
}
export const NATURE_VISUALS = {
  observed: { color: '#7DD3FC', dash: undefined, label: 'Observed' },
  inferred: { color: '#C084FC', dash: '7 5', label: 'Inferred' },
  structural: { color: '#94A3B8', dash: '2 5', label: 'Structural' },
}
// One fallback contract, derived from the backend schema defaults. Responses
// override these values; they are not duplicated in controls or merge code.
const DEFAULT_LIMITS: Required<GraphLimits> = {
  default_depth: 1,
  maximum_depth: 3,
  default_max_nodes: 60,
  maximum_nodes: 200,
  default_max_edges: 120,
  maximum_edges: 400,
  account_collection_budget: 1000,
  stored_edge_scan_budget: 10000,
  evidence_budget: 10000,
}
export function graphLimits(metadata?: GraphMetadata): Required<GraphLimits> {
  return { ...DEFAULT_LIMITS, ...metadata?.limits }
}
export function edgeCaution(edge: GraphEdge) {
  return (
    edge.confidence_status === 'uncertain' ||
    edge.confidence_status === 'rejected' ||
    edge.eligible === false ||
    /conflict|historical|future|inactive|expired|stale/.test(
      `${edge.status} ${edge.temporal_state} ${edge.freshness_status}`,
    )
  )
}
