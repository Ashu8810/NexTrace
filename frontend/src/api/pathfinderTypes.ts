// Generated from actual Phase 7 OpenAPI; identifiers and paise remain strings.
// Source SHA-256: e5497fd413f5a9a2599024e34467fb78e5a6a2db4558a5f0d04deecdb6442293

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

export interface LeadProduct {
  id: string
  name: string
  category: string
  event_count: number
  completed_order_count: number
  competitor_completed_order_count: number
  requirement_match_count: number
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

export interface MapAsset {
  available: boolean
  url: string | null
  attribution?: string
  terms?: string
  reason: string
  state_polygons?: boolean
}

export interface PathfinderBusiness {
  id: string | null
  name: string
  industry: string | null
  hypothetical: boolean
  products: Array<Choice>
  capabilities: Array<PathfinderCapability>
}

export interface PathfinderCandidate {
  company_id: string
  name: string
  industry: string | null
  original_rank: number
  score: number
  confidence: number
  factors: Array<PathfinderFactor>
  explanation: string
  strengths: Array<string>
  limitations: Array<string>
  missing_information: Array<string>
  locations: Array<GeographicPlace>
  classifications: Array<string>
  completed_customer_orders: number
  recorded_only_orders: number
  competitor_completed_orders: number
  unknown_seller_orders: number
  products: Array<LeadProduct>
  evidence_total: number
  inspection_href: string
  navigation: Record<string, string>
}

export interface PathfinderCapability {
  name: string
  kind: string
  state: string
  confidence: number
  last_verified: string
}

export interface PathfinderCriterion {
  field: "industry" | "role" | "capability" | "state" | "city"
  value: string
}

export interface PathfinderDetail {
  evaluation_id: string
  origin: "session" | "stored"
  as_of: string
  candidate: PathfinderCandidate
  signals: Array<LeadSignal>
  requirements: Array<LeadRequirement>
  capabilities: Array<PathfinderCapability>
  sources: Array<PathfinderSource>
  evidence_ids: Array<string>
  unavailable_evidence_count: number
  omitted_evidence_count: number
  review_action: string
  action_origin?: "evidence_based_review"
  interpretation: Array<string>
}

export interface PathfinderEvaluation {
  id: string
  origin: "session" | "stored"
  as_of: string
  executed_at: string
  recorded_after_reference: boolean
  reference_mode: "explicit" | "configured" | "current" | "stored"
  supplier: PathfinderBusiness
  objective: string
  method: string
  effective_product_ids: Array<string>
  target_industries: Array<string>
  target_regions: Array<string>
  required_capabilities: Array<string>
  weights: Record<string, number>
  request_scope: PathfinderRequestScope
  score_formula_available: boolean
  companies_in_dataset: number
  ranked_pool_count: number
  returned_count: number
  post_filter_excluded_count: number
  exclusions: Array<PathfinderExclusion>
  candidates: Array<PathfinderCandidate>
  elapsed_ms: number | null
  interpretation: Array<string>
}

export interface PathfinderExclusion {
  company_id: string
  company_name: string
  reason: string
}

export interface PathfinderFactor {
  name: string
  value: number | null
  weight: number
  score_contribution: number | null
}

export interface PathfinderFreshnessPolicy {
  max_age_days: Record<string, number>
  half_life_days: Record<string, number>
  confirmation_ttl_days: number
  default_max_age_days: number
  default_half_life_days: number
}

export interface PathfinderHistory {
  as_of: string
  reference_mode: "explicit" | "configured" | "current"
  items: Array<PathfinderStoredItem>
  total: number
  page: number
  page_size: number
}

export interface PathfinderInput {
  mode?: "existing" | "custom"
  supplier_id?: string | null
  business_name?: string | null
  business_industry?: string | null
  objective?: string
  as_of?: string | null
  product_ids?: Array<string>
  categories?: Array<string>
  required_capabilities?: Array<string>
  target_industries?: Array<string>
  target_regions?: Array<string>
  strict_required?: boolean
  min_score?: number
  limit?: number
  result_state_id?: string | null
  result_city_id?: string | null
}

export interface PathfinderMetadata {
  as_of: string
  reference_mode: "explicit" | "configured" | "current"
  businesses: Array<PathfinderBusiness>
  products: Array<Choice>
  categories: Array<string>
  capabilities: Array<string>
  industries: Array<string>
  regions: Array<string>
  states: Array<GeographicPlace>
  cities: Array<GeographicPlace>
  map_asset: MapAsset
  method: string
  weights: Record<string, number>
  interpretation: Array<string>
}

export interface PathfinderRequestScope {
  strict_required: boolean
  minimum_score: number
  engine_result_limit: number
  desired_roles: Array<string>
  desired_company_sizes: Array<string>
  excluded_criteria: Array<PathfinderCriterion>
  explicitly_excluded_company_ids: Array<string>
  reference_customer_count: number
  candidate_restriction_count: number | null
  freshness_policy: PathfinderFreshnessPolicy
}

export interface PathfinderSource {
  id: string
  name: string
  kind: string
  status: string
  reliability: number
}

export interface PathfinderStoredItem {
  id: string
  supplier: string
  supplier_id: string
  objective: string
  as_of: string
  recorded_at: string
  recorded_after_reference: boolean
  method: string
  recommendation_count: number
}

export interface ValidationError {
  loc: Array<string | number>
  msg: string
  type: string
  input?: unknown
  ctx?: Record<string, unknown>
}
