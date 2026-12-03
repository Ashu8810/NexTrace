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
  companies: { color: 'var(--nx-kind-companies, #0f172a)', icon: Building2 },
  company_records: { color: 'var(--nx-kind-records, #475569)', icon: Fingerprint },
  contacts: { color: 'var(--nx-kind-contacts, #334155)', icon: UserRound },
  locations: { color: 'var(--nx-kind-locations, #4f46e5)', icon: MapPin },
  orders: { color: 'var(--nx-kind-orders, #0d9488)', icon: ShoppingBag },
  sessions: { color: 'var(--nx-kind-sessions, #6366f1)', icon: Globe },
  activity_events: { color: 'var(--nx-kind-activity, #db2777)', icon: MousePointer2 },
  business_signals: { color: 'var(--nx-kind-signals, #d97706)', icon: Radar },
  project_requirements: { color: 'var(--nx-kind-requirements, #ea580c)', icon: ListChecks },
  company_capabilities: { color: 'var(--nx-kind-capabilities, #65a30d)', icon: Wrench },
  products: { color: 'var(--nx-kind-products, #0284c7)', icon: Box },
  product_categories: { color: 'var(--nx-kind-categories, #9333ea)', icon: Layers3 },
}
export function entityVisual(kind: string) {
  const visuals: Partial<
    Record<string, { color: string; icon: typeof Building2 }>
  > = ENTITY_VISUALS
  return visuals[kind] ?? { color: 'var(--nx-kind-records, #64748b)', icon: CircleHelp }
}
export const NATURE_VISUALS = {
  observed: { color: '#ea8c3e', dash: undefined, label: 'Observed' },
  inferred: { color: '#a855f7', dash: '6 5', label: 'Inferred' },
  structural: { color: '#60a5fa', dash: '2 5', label: 'Structural' },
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
