// Generated from actual Phase 5 OpenAPI; identifiers and paise remain strings.
// Source SHA-256: d08af823673d8e31a87c1c0b22d14fa0f7160200c7bbc2155214edd9a3ea8d9a

export interface Choice {
  id: string
  label: string
  category?: string | null
}

export interface ErrorResponse {
  detail: string
}

export interface GeographicPlace {
  id: string
  level: "country" | "state" | "city"
  name: string
  country_id: string
  country: string
  state_id?: string | null
  state?: string | null
  city_id?: string | null
  city?: string | null
  lgd_state_code?: string | null
  latitude?: number | null
  longitude?: number | null
  coordinate_basis?: string
  coordinate_source?: string | null
  coordinate_precision_degrees?: number | null
  qualification?: string
}

export interface HTTPValidationError {
  detail?: Array<ValidationError>
}

export interface LeadDetail {
  as_of: string
  reference_mode: "explicit" | "configured" | "current"
  supplier_id: string | null
  effective_product_ids: Array<string>
  company: LeadSummary
  supporting_reasons: Array<LeadReason>
  signals: Array<LeadSignal>
  requirements: Array<LeadRequirement>
  evidence_ids: Array<string>
  interpretation: Array<string>
}

export interface LeadMetadata {
  as_of: string
  reference_mode: "explicit" | "configured" | "current"
  supplier_id: string | null
  effective_product_ids: Array<string>
  suppliers: Array<Choice>
  products: Array<Choice>
  categories: Array<string>
  industries: Array<string>
  states: Array<GeographicPlace>
  cities: Array<GeographicPlace>
  relationships: Array<string>
  interpretation: Array<string>
}

export interface LeadMetrics {
  companies_considered: number
  relevant_companies: number
  relationship_only_companies: number
  insufficient_evidence_companies: number
  completed_customers: number
  competitor_customers: number
  engaged_companies: number
  applicable_requirement_companies: number
  stored_suggestion_companies: number
  unconfirmed_customers: number
}

export interface LeadNavigation {
  account: string
  graph: string
  trajectory: string
  territory: string
}

export interface LeadOverview {
  as_of: string
  reference_mode: "explicit" | "configured" | "current"
  supplier_id: string | null
  effective_product_ids: Array<string>
  filters: LeadQuery
  metrics: LeadMetrics
  interpretation: Array<string>
}

export interface LeadPage {
  as_of: string
  reference_mode: "explicit" | "configured" | "current"
  supplier_id: string | null
  effective_product_ids: Array<string>
  items: Array<LeadSummary>
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface LeadProduct {
  id: string
  name: string
  category: string
  event_count: number
  completed_order_count: number
  competitor_completed_order_count: number
  requirement_match_count: number
}

export interface LeadQuery {
  as_of?: string | null
  supplier_id?: string | null
  product_ids?: Array<string>
  categories?: Array<string>
  industry?: string | null
  state_id?: string | null
  city_id?: string | null
  q?: string | null
  relationship?: "all" | "completed_customer" | "recorded_order_only" | "competitor_customer" | "engagement" | "project_requirement" | "stored_suggestion" | "unconfirmed_customer" | "insufficient_evidence"
  population?: "relevant" | "all"
  sort?: "relevance" | "name" | "engagement" | "stored_score"
  page?: number
  page_size?: number
}

export interface LeadReason {
  kind: string
  text: string
  nature: "observed" | "inferred"
  evidence_ids: Array<string>
}

export interface LeadRequirement {
  id: string
  signal_id: string
  product_id: string
  category: string
  reason: string
  relevance: number
  nature?: "inferred"
  evidence_ids: Array<string>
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

export interface LeadSummary {
  company_id: string
  legal_name: string
  industry: string | null
  verification_status: string
  locations: Array<GeographicPlace>
  classifications: Array<string>
  relevance: "supported" | "relationship_only" | "insufficient_evidence"
  reasons: Array<string>
  relevant_products: Array<LeadProduct>
  event_count: number
  eligible_signal_count: number
  requirement_match_count: number
  selected_supplier_completed_orders: number
  competitor_completed_orders: number
  unknown_seller_order_count: number
  matching_completed_orders: number
  matching_competitor_orders: number
  purchase_totals: Array<MoneyTotal>
  stored_scores: Array<StoredLeadScore>
  ranking_method?: string
  navigation: LeadNavigation
}

export interface MoneyTotal {
  currency: string
  completed_order_count: number
  completed_value_paise: string
}

export interface StoredLeadScore {
  recommendation_id: string
  request_id: string
  evaluation_id: string
  rank: number
  score: number
  confidence: number
  evaluated_as_of: string
  recorded_at: string
  scoring_method: string
  request_product_ids: Array<string>
  matching_product_ids: Array<string>
  qualification: string
}

export interface ValidationError {
  loc: Array<string | number>
  msg: string
  type: string
  input?: unknown
  ctx?: Record<string, unknown>
}
