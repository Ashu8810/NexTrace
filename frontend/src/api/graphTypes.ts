// Derived from the actual Phase 2C.1 schema bundle. Identifiers stay strings.
import type { SignalFreshness } from './accountTypes'
export type { SignalFreshness } from './accountTypes'
export interface GraphResponse {
  company_id: string
  as_of: string
  reference_mode: 'current' | 'configured' | 'explicit'
  identity_semantics?: string
  temporal_semantics?: string
  root_node_id: string
  center_node_id: string
  depth: number
  max_nodes: number
  max_edges: number
  nodes: Array<GraphNode>
  edges: Array<GraphEdge>
  applied_filters: AppliedFilters
  returned_node_count: number
  returned_edge_count: number
  available_node_count: number
  available_edge_count: number
  truncation: Truncation
  metadata: GraphMetadata
}
export interface GraphNode {
  id: string
  entity_id: string
  entity_kind:
    | 'companies'
    | 'company_records'
    | 'contacts'
    | 'locations'
    | 'orders'
    | 'sessions'
    | 'activity_events'
    | 'business_signals'
    | 'project_requirements'
    | 'company_capabilities'
    | 'products'
    | 'product_categories'
  label: string
  description: string | null
  is_root: boolean
  verification_status: string | null
  status: string | null
  confidence: number | null
  evidence_ids: Array<string>
  unavailable_evidence_count: number
  evidence_note: string | null
  can_expand: boolean
  workspace_section: string | null
}
export interface GraphEdge {
  id: string
  source: string
  target: string
  relationship_type: string
  directed?: true
  relationship_kind: 'observed' | 'suggested' | null
  relationship_nature: 'observed' | 'inferred' | 'structural'
  origin:
    | 'stored_graph_edge'
    | 'stored_opportunity_projection'
    | 'foreign_key_projection'
  confidence: number | null
  confidence_status: 'verified' | 'probable' | 'uncertain' | 'rejected' | null
  status: string | null
  first_seen: string | null
  last_seen: string | null
  valid_to: string | null
  temporal_state: 'applicable' | 'historical' | 'future' | null
  freshness: SignalFreshness | null
  freshness_status: string | null
  eligible: boolean | null
  requirement_version_active: boolean | null
  explanation: string | null
  evidence_ids: Array<string>
  unavailable_evidence_count: number
  evidence_note: string | null
  evidence_source: GraphSource | null
  recommendation: EvaluationReference | null
}
export interface GraphSource {
  id: string
  name: string
  kind: string
  status: string
  reliability: number
  purpose: string
}
export interface EvaluationReference {
  id: string
  evaluation_id: string | null
  score: number
  rank: number | null
  as_of: string
  recorded_at: string
  supplier_scope: 'legacy_single_supplier_unattributed' | null
}
export interface AppliedFilters {
  node_types?: Array<
    | 'companies'
    | 'company_records'
    | 'contacts'
    | 'locations'
    | 'orders'
    | 'sessions'
    | 'activity_events'
    | 'business_signals'
    | 'project_requirements'
    | 'company_capabilities'
    | 'products'
    | 'product_categories'
  >
  relationship_types?: Array<string>
  relationship_natures?: Array<'observed' | 'inferred' | 'structural'>
  confidence_states?: Array<'verified' | 'probable' | 'uncertain' | 'rejected'>
  lifecycle_states?: Array<string>
  freshness_states?: Array<string>
  min_confidence?: number | null
  eligible?: boolean | null
}
export interface Truncation {
  nodes_omitted: number
  edges_omitted: number
  node_limit_reached: boolean
  edge_limit_reached: boolean
  depth_limited: boolean
  has_more: boolean
}
export interface GraphMetadata {
  graph_type?: 'MultiDiGraph'
  node_types: Array<EntityLegend>
  relationship_types: Array<RelationshipLegend>
  confidence_states: Array<'verified' | 'probable' | 'uncertain' | 'rejected'>
  lifecycle_states: Array<string>
  freshness_states: Array<string>
  filters: Array<FilterDefinition>
  limits?: GraphLimits
  scope_node_count: number
  scope_edge_count: number
  counts_are?: 'exact_within_permitted_account_projection'
  scope_note: string
  temporal_note: string
  confidence_note?: string
  unsupported_relationship_count: number
}
export interface EntityLegend {
  entity_kind:
    | 'companies'
    | 'company_records'
    | 'contacts'
    | 'locations'
    | 'orders'
    | 'sessions'
    | 'activity_events'
    | 'business_signals'
    | 'project_requirements'
    | 'company_capabilities'
    | 'products'
    | 'product_categories'
  label: string
  available_count: number
}
export interface RelationshipLegend {
  relationship_type: string
  label: string
  relationship_nature: 'observed' | 'inferred' | 'structural'
  origin:
    | 'stored_graph_edge'
    | 'stored_opportunity_projection'
    | 'foreign_key_projection'
  available_count: number
  interpretation: string
}
export interface FilterDefinition {
  parameter: string
  applies_to: string
  interpretation: string
}
export interface GraphLimits {
  default_depth?: number
  maximum_depth?: number
  default_max_nodes?: number
  maximum_nodes?: number
  default_max_edges?: number
  maximum_edges?: number
  account_collection_budget?: number
  stored_edge_scan_budget?: number
  evidence_budget?: number
}
export interface ErrorResponse {
  detail: string
}
export interface GraphValidationError {
  detail: string | Array<ValidationIssue>
}
export interface ValidationIssue {
  loc: Array<string | number>
  msg: string
  type: string
  input?: JsonValue | null
  ctx?: { [key: string]: JsonValue } | null
}
export type JsonValue = unknown
export interface MetadataResponse {
  company_id: string
  as_of: string
  reference_mode: 'current' | 'configured' | 'explicit'
  identity_semantics?: string
  temporal_semantics?: string
  root_node_id: string
  metadata: GraphMetadata
}
export interface NodeResponse {
  company_id: string
  as_of: string
  reference_mode: 'current' | 'configured' | 'explicit'
  identity_semantics?: string
  temporal_semantics?: string
  node: GraphNode
  details:
    | CompanyDetails
    | RecordDetails
    | ContactDetails
    | LocationDetails
    | ProductDetails
    | OrderDetails
    | SessionDetails
    | ActivityDetails
    | SignalDetails
    | RequirementDetails
    | CapabilityDetails
    | CategoryDetails
  source: GraphSource | null
}
export interface CompanyDetails {
  entity_kind?: 'companies'
  context: 'focal_company' | 'related_company_public_summary'
  industry: string | null
  company_size: string | null
  website: string | null
  updated_at: string
}
export interface RecordDetails {
  entity_kind?: 'company_records'
  gstin: string | null
  domain: string | null
  pin_code: string | null
  observed_at: string
  imported_at: string
  link_method: string | null
  link_confidence_status:
    'verified' | 'probable' | 'uncertain' | 'rejected' | null
  candidate_state: 'linked_source_record' | 'unresolved_candidate'
}
export interface ContactDetails {
  entity_kind?: 'contacts'
  designation: string | null
  purpose: string
}
export interface LocationDetails {
  entity_kind?: 'locations'
  address_type: string
  city: string | null
  district: string | null
  state: string | null
  country: string
  pin_code: string | null
  is_primary: boolean
  observed_at: string
}
export interface ProductDetails {
  entity_kind?: 'products'
  sku: string
  category: string
  subcategory: string | null
  brand: string | null
  stock_status: string
}
export interface OrderDetails {
  entity_kind?: 'orders'
  order_number: string
  order_date: string
  observed_at: string
  total_paise: string
  currency: string
  seller_company_id: string | null
}
export interface SessionDetails {
  entity_kind?: 'sessions'
  started_at: string
  ended_at: string
  resolution_status: string
}
export interface ActivityDetails {
  entity_kind?: 'activity_events'
  event_type:
    'view' | 'search' | 'enquiry' | 'add_to_cart' | 'download' | 'quote_request'
  event_time: string
  search_query: string | null
  product_id: string | null
}
export interface SignalDetails {
  entity_kind?: 'business_signals'
  signal_type: string
  category: string
  published_at: string
  discovered_at: string
  last_seen: string
  expires_at: string | null
  project_status: string
  source_url: string | null
  freshness: SignalFreshness
}
export interface RequirementDetails {
  entity_kind?: 'project_requirements'
  category: string
  extraction_method: string
  relevance: number
  valid_from: string
  valid_to: string | null
  version_active: boolean
}
export interface CapabilityDetails {
  entity_kind?: 'company_capabilities'
  kind: string
  state: string
  last_verified: string
}
export interface CategoryDetails {
  entity_kind?: 'product_categories'
  name: string
}
export interface EdgeResponse {
  company_id: string
  as_of: string
  reference_mode: 'current' | 'configured' | 'explicit'
  identity_semantics?: string
  temporal_semantics?: string
  edge: GraphEdge
}
export type EntityKind = GraphNode['entity_kind']
export type RelationshipNature = GraphEdge['relationship_nature']
export type ConfidenceState = NonNullable<GraphEdge['confidence_status']>
