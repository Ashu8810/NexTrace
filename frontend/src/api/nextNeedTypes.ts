// Generated from actual Phase 6 OpenAPI; identifiers and paise remain strings.
// Source SHA-256: 124862c81b28c90b458de40ae1075290908f86b1c9b059828922260ea3c0b4cd

export interface Choice {
  id: string
  label: string
  category?: string | null
}

export interface EngagementContext {
  event_count: number
  event_types: Record<string, number>
  last_event_at: string | null
  interpretation?: string
}

export interface ErrorResponse {
  detail: string
}

export interface HTTPValidationError {
  detail?: Array<ValidationError>
}

export interface LeadSignal {
  id: string
  title: string
  category: string | null
  published_at: string
  effective_status: string
  eligible: boolean
  confidence: number
  source_status: string
  evidence_ids: Array<string>
}

export interface MoneyTotal {
  currency: string
  completed_order_count: number
  completed_value_paise: string
}

export interface NeedCompany {
  id: string
  legal_name: string
  industry: string | null
}

export interface NeedEvaluation {
  id: string
  opportunity_id: string
  origin: "header" | "revision"
  product_id: string | null
  score: number | null
  confidence: number | null
  category: string | null
  evaluation_as_of: string
  generated_at: string | null
  recorded_at: string | null
  recorded_after_reference: boolean | null
  evaluation_state: string
  stored_status: string | null
  scoring_method: string | null
  components: StoredComponents
  reasons: Array<string>
  reasons_omitted: number
  action: StoredAction | null
  supplier_scope?: "legacy_single_supplier_unattributed"
  interpretation?: string
}

export interface NeedEvent {
  id: string
  event_type: string
  occurred_at: string
  evidence_ids: Array<string>
}

export interface NeedMetrics {
  products_considered: number
  products_with_support: number
  engaged_products: number
  requirement_matched_products: number
  previously_purchased_products: number
  product_gaps: number
  retained_recommendation_products: number
  future_evaluation_products: number
  insufficient_support_products: number
}

export interface NeedNavigation {
  account: string
  graph: string
  trajectory: string
  leads: string
  territory: string
}

export interface NeedProduct {
  id: string
  name: string
  sku: string
  category: string
  classifications: Array<string>
  supported: boolean
  reasons: Array<string>
  purchases: PurchaseContext
  engagement: EngagementContext
  applicable_requirement_count: number
  retained_revision_count: number
  future_evaluation_count: number
  latest_applicable_evaluation: NeedEvaluation | null
  current_header: NeedEvaluation | null
  review_action: ReviewAction
  navigation: NeedNavigation
}

export interface NeedRequirement {
  id: string
  signal_id: string
  category: string
  reason: string
  valid_from: string
  valid_to: string | null
  version_active: boolean
  eligible: boolean
  relationship_status: string
  relevance: number
  evidence_ids: Array<string>
  interpretation?: string
}

export interface NextNeedDetail {
  as_of: string
  reference_mode: "explicit" | "configured" | "current"
  company: NeedCompany | null
  supplier_id: string | null
  effective_product_ids: Array<string>
  product: NeedProduct
  specifications: Record<string, string | number | boolean | null>
  current_catalogue_suppliers: Array<Choice>
  signals: Array<LeadSignal>
  requirements: Array<NeedRequirement>
  events: Array<NeedEvent>
  events_total: number
  revisions: Array<NeedEvaluation>
  revisions_total: number
  revision_page: number
  revision_page_size: number
  evidence_ids: Array<string>
  unavailable_evidence_count: number
  omitted_evidence_count: number
  stored_peer_component: number | null
  peer_count?: null
  peer_interpretation?: string
  interpretation: Array<string>
}

export interface NextNeedMetadata {
  as_of: string
  reference_mode: "explicit" | "configured" | "current"
  company: NeedCompany | null
  supplier_id: string | null
  effective_product_ids: Array<string>
  companies: Array<NeedCompany>
  suppliers: Array<Choice>
  products: Array<Choice>
  categories: Array<string>
  classifications: Array<string>
  interpretation: Array<string>
}

export interface NextNeedOverview {
  as_of: string
  reference_mode: "explicit" | "configured" | "current"
  company: NeedCompany | null
  supplier_id: string | null
  effective_product_ids: Array<string>
  filters: NextNeedQuery
  metrics: NeedMetrics
  interpretation: Array<string>
}

export interface NextNeedPage {
  as_of: string
  reference_mode: "explicit" | "configured" | "current"
  company: NeedCompany | null
  supplier_id: string | null
  effective_product_ids: Array<string>
  items: Array<NeedProduct>
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface NextNeedQuery {
  as_of?: string | null
  company_id?: string | null
  supplier_id?: string | null
  product_ids?: Array<string>
  categories?: Array<string>
  q?: string | null
  classification?: "all" | "repeat_purchase" | "product_gap" | "engagement" | "project_requirement" | "stored_recommendation" | "competitor_purchase" | "unattributed_purchase" | "insufficient_support"
  population?: "supported" | "all"
  sort?: "evidence" | "name" | "stored_score" | "recent_purchase"
  page?: number
  page_size?: number
  revision_page?: number
  revision_page_size?: number
  recording_scope?: "all" | "at_or_before_reference"
}

export interface PurchaseContext {
  completed_order_count: number
  quantity: string
  last_completed_at: string | null
  intervals_days: Array<number>
  intervals_total: number
  other_supplier_completed_count: number
  unknown_seller_completed_count: number
  recorded_only_order_count: number
  known_supplier_ids: Array<string>
  purchase_totals: Array<MoneyTotal>
  interpretation?: string
}

export interface ReviewAction {
  text: string
  origin: "stored_recommendation" | "evidence_review_rule"
  evaluation_state?: string | null
  interpretation?: string
}

export interface StoredAction {
  id: string
  action: string
  status: string
}

export interface StoredComponents {
  history?: number | null
  browsing?: number | null
  external?: number | null
  peers?: number | null
  project?: number | null
}

export interface ValidationError {
  loc: Array<string | number>
  msg: string
  type: string
  input?: unknown
  ctx?: Record<string, unknown>
}
