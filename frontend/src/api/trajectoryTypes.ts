// Generated from all 58 reachable Phase 3A schemas. Do not edit by hand.
// Source SHA-256: 62bc105fd284d9897207c9f0a2f2a72f2bb47ba48c31d267ad837d252f8eea4a
// JSON dates and domain IDs remain strings; optional/default and nullable fields are distinct.

export interface TrajectoryOverviewResponse {
  company_id: string
  as_of: string
  reference_mode: "current" | "configured" | "explicit"
  identity_semantics?: string
  temporal_semantics?: string
  company: TrajectoryCompany
  coverage: TemporalCoverage
  past: PastPerspective
  present: PresentPerspective
  future: FuturePerspective
  evidence: EvidenceAvailability
  interpretation?: string
  limitations: Array<string>
}

export interface TrajectoryCompany {
  id: string
  legal_name: string
  industry: string | null
  company_size: string | null
  status: string
  verification_status: string
  identity_confidence: number
}

export interface TemporalCoverage {
  timeline_primary_time_range: TimeRange
  observed_event_time_range: TimeRange
  recording_time_range: TimeRange
  evaluation_time_range: TimeRange
  recording_note?: string
}

export interface TimeRange {
  minimum: string | null
  maximum: string | null
}

export interface PastPerspective {
  purchases: TrajectoryPurchaseSummary
  activity: ActivitySummary
  timeline_item_count: number
  retained_revision_recording_events: number
}

export interface TrajectoryPurchaseSummary {
  order_count: number
  completed_order_count: number
  completed_value_paise: string | null
  currency: string | null
  most_recent_completed_purchase: string | null
  by_supplier_and_currency: Array<TrajectoryPurchaseBucket>
  monetary_unit?: "paise"
  interpretation?: string
}

export interface TrajectoryPurchaseBucket {
  currency: string
  seller_company_id: string | null
  completed_order_count: number
  completed_value_paise: string
}

export interface ActivitySummary {
  session_count: number
  event_count: number
  events_by_type: Record<string, number>
  most_recent_event: string | null
}

export interface PresentPerspective {
  recent_activity: RecentActivity
  signal_count: number
  signal_freshness_counts: Array<StateCount>
  eligible_signal_count: number
  requirement_version_count: number
  active_requirement_version_count: number
  relationship_nature_counts: Array<StateCount>
}

export interface RecentActivity {
  window_days: number
  window_from: string
  window_to: string
  summary: ActivitySummary
  interpretation?: string
}

export interface StateCount {
  state: string
  count: number
}

export interface FuturePerspective {
  stored_product_opportunity_count: number
  product_opportunity_evaluation_states: Array<StateCount>
  stored_revision_count: number
  stored_suggested_customer_count: number
  suggested_customer_evaluation_states: Array<StateCount>
  stored_project_product_match_count: number
  eligible_project_product_match_count: number
  interpretation?: string
}

export interface EvidenceAvailability {
  evidence_ids: Array<string>
  inspectable_count: number
  unavailable_count: number
  omitted_inspectable_count: number
  note: string | null
}

export interface GraphValidationError {
  detail: string | Array<ValidationIssue>
}

export interface ValidationIssue {
  loc: Array<string | number>
  msg: string
  type: string
  input?: JsonValue | null
  ctx?: Record<string, JsonValue> | null
}

export type JsonValue = unknown

export interface TimelineResponse {
  company_id: string
  as_of: string
  reference_mode: "current" | "configured" | "explicit"
  identity_semantics?: string
  temporal_semantics?: string
  timeline: Page_TimelineItem_
  applied_filters: TimelineFilters
  ordering?: "occurred_at_desc_event_kind_asc_id_asc"
  interpretation?: string
}

export interface Page_TimelineItem_ {
  items: Array<TimelineItem>
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface TimelineItem {
  id: string
  event_kind: "purchase" | "session_started" | "view" | "search" | "enquiry" | "add_to_cart" | "download" | "quote_request" | "source_record_observed" | "signal_published" | "signal_discovered" | "relationship_first_seen" | "requirement_version_started" | "requirement_version_closed" | "opportunity_evaluation" | "opportunity_revision" | "suggested_customer_evaluation"
  title: string
  entity: EntityReference
  occurred_at: string
  timestamp_meaning: "order_date" | "started_at" | "event_time" | "observed_at" | "published_at" | "discovered_at" | "first_seen" | "valid_from" | "valid_to" | "evaluation_as_of" | "recorded_at"
  times: EventTimes
  nature: "observed" | "inferred" | "structural"
  stored_status: string | null
  verification_status: string | null
  confidence: number | null
  confidence_basis: "record" | "session_resolution" | "stored_relationship" | "stored_evaluation" | null
  source: GraphSource | null
  evidence: EvidenceAvailability
  graph: TrajectoryGraphReference | null
  workspace_section: "brief" | "purchases" | "activity" | "signals" | "identity" | "opportunities" | "evidence" | null
  details: PurchaseEventDetails | SessionEventDetails | ActivityEventDetails | SourceRecordEventDetails | SignalEventDetails | RelationshipEventDetails | RequirementEventDetails | EvaluationEventDetails | RevisionEventDetails | SuggestionEventDetails
}

export interface EntityReference {
  kind: "orders" | "sessions" | "activity_events" | "company_records" | "business_signals" | "project_requirements" | "graph_edges" | "opportunities" | "opportunity_revisions"
  id: string
}

export interface EventTimes {
  business_event_at?: string | null
  observed_at?: string | null
  published_at?: string | null
  discovered_at?: string | null
  expires_at?: string | null
  imported_at?: string | null
  generated_at?: string | null
  recorded_at?: string | null
  evaluation_as_of?: string | null
  first_seen?: string | null
  last_seen?: string | null
  valid_from?: string | null
  valid_to?: string | null
  started_at?: string | null
  ended_at?: string | null
}

export interface GraphSource {
  id: string
  name: string
  kind: string
  status: string
  reliability: number
  purpose: string
}

export interface TrajectoryGraphReference {
  node_id: string | null
  edge_id: string | null
  interpretation?: string
}

export interface PurchaseEventDetails {
  kind?: "purchase"
  order_number: string
  total_paise: string
  currency: string
  seller_company_id: string | null
}

export interface SessionEventDetails {
  kind?: "session"
  resolution_status: string
}

export interface ActivityEventDetails {
  kind?: "activity"
  event_type: "view" | "search" | "enquiry" | "add_to_cart" | "download" | "quote_request"
  product: TrajectoryProduct | null
}

export interface TrajectoryProduct {
  id: string
  sku: string
  name: string
  category: string
}

export interface SourceRecordEventDetails {
  kind?: "source_record"
  link_confidence_status: "verified" | "probable" | "uncertain" | "rejected"
  link_method: string
}

export interface SignalEventDetails {
  kind?: "signal"
  signal_type: string
  project_status: string
  freshness: SignalFreshness
}

export interface SignalFreshness {
  effective_status: string
  age_days: number
  days_since_confirmation: number
  source_status: string
  effective_weight: number
  eligible: boolean
}

export interface RelationshipEventDetails {
  kind?: "relationship"
  relationship_type: string
  source_node_id: string
  target_node_id: string
  relationship_kind: "observed" | "suggested" | null
  confidence_status: "verified" | "probable" | "uncertain" | "rejected" | null
  temporal_state: "applicable" | "historical" | "future" | null
  freshness_status: string | null
  eligible: boolean | null
}

export interface RequirementEventDetails {
  kind?: "requirement"
  signal_id: string
  category: string
  extraction_method: string
  relevance: number
  version_active_at_reference: boolean
}

export interface EvaluationEventDetails {
  kind?: "product_opportunity"
  product: TrajectoryProduct
  score: number
  evaluation_state: "at_evaluation_cutoff" | "historical_evaluation" | "future_evaluation" | "inactive" | "unknown"
  evaluation_timing?: "before_reference" | "at_reference" | "after_reference" | null
  supplier_scope?: "legacy_single_supplier_unattributed"
}

export interface RevisionEventDetails {
  kind?: "opportunity_revision"
  opportunity_id: string
  product: TrajectoryProduct | null
  score: number | null
  evaluation_state: "at_evaluation_cutoff" | "historical_evaluation" | "future_evaluation" | "inactive" | "unknown"
  evaluation_timing?: "before_reference" | "at_reference" | "after_reference" | null
}

export interface SuggestionEventDetails {
  kind?: "suggested_customer"
  evaluation_id: string | null
  recommendation_id: string | null
  source_node_id: string
  target_node_id: string
  score: number | null
  rank: number | null
  evaluation_state: "at_evaluation_cutoff" | "historical_evaluation" | "future_evaluation" | "inactive" | "unknown"
  evaluation_timing?: "before_reference" | "at_reference" | "after_reference" | null
}

export interface TimelineFilters {
  from_time: string | null
  to_time: string
  event_kinds: Array<"purchase" | "session_started" | "view" | "search" | "enquiry" | "add_to_cart" | "download" | "quote_request" | "source_record_observed" | "signal_published" | "signal_discovered" | "relationship_first_seen" | "requirement_version_started" | "requirement_version_closed" | "opportunity_evaluation" | "opportunity_revision" | "suggested_customer_evaluation">
}

export interface SignalLifecycleResponse {
  company_id: string
  as_of: string
  reference_mode: "current" | "configured" | "explicit"
  identity_semantics?: string
  temporal_semantics?: string
  signals: Page_SignalLifecycleItem_
  requirements: Page_RequirementVersionItem_
  signal_id: string | null
}

export interface Page_SignalLifecycleItem_ {
  items: Array<SignalLifecycleItem>
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface SignalLifecycleItem {
  id: string
  title: string
  signal_type: string
  category: string
  association: "direct" | "observed_project_relationship"
  published_at: string
  discovered_at: string
  last_seen: string
  expires_at: string | null
  stored_status: string
  project_status: string
  confidence: number
  relevance: number
  verification_status: string | null
  freshness: SignalFreshness
  source: GraphSource
  evidence: EvidenceAvailability
  observations: Array<ObservationStamp>
  observations_omitted: number
  requirement_version_count: number
  graph: TrajectoryGraphReference | null
  lifecycle_transition_history_available?: false
  lifecycle_note?: string
}

export interface ObservationStamp {
  evidence_id: string
  observed_at: string
  first_seen: string
  last_seen: string
  verification_status: string
  source: GraphSource
}

export interface Page_RequirementVersionItem_ {
  items: Array<RequirementVersionItem>
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface RequirementVersionItem {
  id: string
  signal_id: string
  category: string
  extraction_method: string
  relevance: number
  valid_from: string
  valid_to: string | null
  version_active_at_reference: boolean
  closed_in_latest_store: boolean
  evidence: EvidenceAvailability
  graph: TrajectoryGraphReference | null
  matches: Array<TrajectoryRequirementMatch>
  matches_total: number
  matches_omitted: number
  interpretation?: string
}

export interface TrajectoryRequirementMatch {
  id: string
  product: TrajectoryProduct
  relevance: number
  created_at: string
  stored_explanation: string | null
  relationship_confidence_status: "verified" | "probable" | "uncertain" | "rejected" | null
  eligible: boolean
  evidence: EvidenceAvailability
  graph: TrajectoryGraphReference | null
}

export interface OpportunityEvolutionResponse {
  company_id: string
  as_of: string
  reference_mode: "current" | "configured" | "explicit"
  identity_semantics?: string
  temporal_semantics?: string
  opportunities: Page_OpportunityEvolutionItem_
  revisions: Page_TrajectoryOpportunityRevision_
  suggested_customers: Page_SuggestedCustomerEvaluation_
  opportunity_id: string | null
  evaluation_states: Array<"at_evaluation_cutoff" | "historical_evaluation" | "future_evaluation" | "inactive" | "unknown">
  revision_order?: "evaluation_as_of_desc_recorded_at_desc_id_desc"
  interpretation?: string
}

export interface Page_OpportunityEvolutionItem_ {
  items: Array<OpportunityEvolutionItem>
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface OpportunityEvolutionItem {
  id: string
  product: TrajectoryProduct
  evaluation_as_of: string
  generated_at: string
  generated_after_reference: boolean
  score: number
  confidence: number
  category: string
  stored_status: string
  evaluation_state: "at_evaluation_cutoff" | "historical_evaluation" | "future_evaluation" | "inactive" | "unknown"
  evaluation_timing?: "before_reference" | "at_reference" | "after_reference" | null
  is_product_gap: boolean
  reasons: Array<string>
  reasons_omitted: number
  components: StoredComponents
  sales_action: StoredAction | null
  evidence: EvidenceAvailability
  revision_count: number
  graph: TrajectoryGraphReference | null
  supplier_company_id?: null
  supplier_scope?: "legacy_single_supplier_unattributed"
  header_semantics?: string
}

export interface StoredComponents {
  history?: number | null
  browsing?: number | null
  external?: number | null
  peers?: number | null
  project?: number | null
}

export interface StoredAction {
  id: string
  action: string
  status: string
}

export interface Page_TrajectoryOpportunityRevision_ {
  items: Array<TrajectoryOpportunityRevision>
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface TrajectoryOpportunityRevision {
  id: string
  opportunity_id: string
  product: TrajectoryProduct | null
  current_product: TrajectoryProduct
  product_note?: string
  evaluation_as_of: string
  recorded_at: string
  recorded_after_reference: boolean
  generated_at: string | null
  score: number | null
  confidence: number | null
  category: string | null
  stored_status: string | null
  evaluation_state: "at_evaluation_cutoff" | "historical_evaluation" | "future_evaluation" | "inactive" | "unknown"
  evaluation_timing?: "before_reference" | "at_reference" | "after_reference" | null
  is_product_gap: boolean | null
  reasons: Array<string> | null
  reasons_omitted: number | null
  components: StoredComponents
  sales_action: StoredAction | null
  evidence: EvidenceAvailability
  supplier_company_id?: null
  supplier_scope?: "legacy_single_supplier_unattributed"
  snapshot_note?: string
}

export interface Page_SuggestedCustomerEvaluation_ {
  items: Array<SuggestedCustomerEvaluation>
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface SuggestedCustomerEvaluation {
  relationship: GraphEdge
  related_company: TrajectoryCompany
  interpretation?: string
}

export interface GraphEdge {
  id: string
  source: string
  target: string
  relationship_type: string
  directed?: true
  relationship_kind: "observed" | "suggested" | null
  relationship_nature: "observed" | "inferred" | "structural"
  origin: "stored_graph_edge" | "stored_opportunity_projection" | "foreign_key_projection"
  confidence: number | null
  confidence_status: "verified" | "probable" | "uncertain" | "rejected" | null
  status: string | null
  first_seen: string | null
  last_seen: string | null
  valid_to: string | null
  temporal_state: "applicable" | "historical" | "future" | null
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

export interface EvaluationReference {
  id: string
  evaluation_id: string | null
  score: number
  rank: number | null
  as_of: string
  recorded_at: string
  supplier_scope: "legacy_single_supplier_unattributed" | null
}

export interface TrajectoryMetadataResponse {
  company_id: string
  as_of: string
  reference_mode: "current" | "configured" | "explicit"
  identity_semantics?: string
  temporal_semantics?: string
  coverage: TemporalCoverage
  event_kinds: Array<TimelineKindMetadata>
  evaluation_states: Array<"at_evaluation_cutoff" | "historical_evaluation" | "future_evaluation" | "inactive" | "unknown">
  filters: Array<TemporalFilterMetadata>
  limits: TrajectoryLimits
  graph_api: string
  graph_note: string
  evidence_api: string
  evidence_note: string
  as_known_then_reconstruction?: false
  comparison_supported?: false
  comparison_note?: string
  limitations: Array<string>
}

export interface TimelineKindMetadata {
  event_kind: "purchase" | "session_started" | "view" | "search" | "enquiry" | "add_to_cart" | "download" | "quote_request" | "source_record_observed" | "signal_published" | "signal_discovered" | "relationship_first_seen" | "requirement_version_started" | "requirement_version_closed" | "opportunity_evaluation" | "opportunity_revision" | "suggested_customer_evaluation"
  label: string
  timestamp_meaning: "order_date" | "started_at" | "event_time" | "observed_at" | "published_at" | "discovered_at" | "first_seen" | "valid_from" | "valid_to" | "evaluation_as_of" | "recorded_at"
  applicable_count: number
}

export interface TemporalFilterMetadata {
  parameter: string
  applies_to: string
  interpretation: string
}

export interface TrajectoryLimits {
  default_page_size?: number
  maximum_page_size?: number
  maximum_page?: number
  default_recent_days?: number
  minimum_recent_days?: number
  maximum_recent_days?: number
  minimum_query_time?: string
  maximum_query_time?: string
  maximum_account_collection?: number
  maximum_relevant_edges?: number
  maximum_evidence_work?: number
  maximum_timeline_items?: number
  maximum_revision_payload_bytes?: number
  maximum_account_revision_payload_bytes?: number
  maximum_evidence_preview?: number
  maximum_observation_preview?: number
  maximum_match_preview?: number
  maximum_reason_preview?: number
}

export type TrajectoryEventKind = TimelineItem['event_kind']

export type EvaluationState = OpportunityEvolutionItem['evaluation_state']

export const trajectoryEventKinds: ReadonlyArray<TrajectoryEventKind> = [
  "purchase",
  "session_started",
  "view",
  "search",
  "enquiry",
  "add_to_cart",
  "download",
  "quote_request",
  "source_record_observed",
  "signal_published",
  "signal_discovered",
  "relationship_first_seen",
  "requirement_version_started",
  "requirement_version_closed",
  "opportunity_evaluation",
  "opportunity_revision",
  "suggested_customer_evaluation"
]

export const evaluationStates: ReadonlyArray<EvaluationState> = [
  "at_evaluation_cutoff",
  "historical_evaluation",
  "future_evaluation",
  "inactive",
  "unknown"
]
