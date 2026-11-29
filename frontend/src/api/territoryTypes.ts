// Generated from actual Phase 4 OpenAPI; identifiers and paise remain strings.
// Source SHA-256: c0663a39a2251c331511cb8952d3bf775ea91e108fd0ddd38b53bcdde80e7864

export interface AccountGeography {
  as_of: string
  reference_mode: "explicit" | "configured" | "current"
  company_id: string
  scope: "locations" | "graph" | "trajectory"
  locations: Array<GeographicLocation>
  entities: Array<GeographicEntity>
  observations: Array<GeographicObservation>
  unavailable_entity_count: number
  interpretation: Array<string>
  map_asset: MapAsset
}

export interface Choice {
  id: string
  label: string
  category?: string | null
}

export interface Distribution {
  label: string
  count: number
}

export interface ErrorResponse {
  detail: string
}

export interface GeographicEntity {
  entity_id: string
  entity_kind: string
  graph_node_id: string
  company_id: string
  label: string
  places: Array<GeographicPlace>
  attribution: string
}

export interface GeographicLocation {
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
  location_id: string
  company_id: string
  address_type: string
  is_primary: boolean
  synthetic: boolean
}

export interface GeographicObservation {
  id: string
  entity_id: string
  kind: string
  title: string
  occurred_at: string | null
  nature: "observed" | "inferred" | "structural"
  status: string | null
  places: Array<GeographicPlace>
  attribution: string
  evidence_ids: Array<string>
  account_section: string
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

export interface MapAsset {
  available: boolean
  url: string | null
  attribution?: string
  terms?: string
  reason: string
  state_polygons?: boolean
}

export interface MoneyTotal {
  currency: string
  completed_order_count: number
  completed_value_paise: string
}

export interface TerritoryCompanies {
  as_of: string
  reference_mode: "explicit" | "configured" | "current"
  items: Array<TerritoryCompany>
  total: number
  page: number
  page_size: number
  total_pages: number
  interpretation: Array<string>
}

export interface TerritoryCompany {
  id: string
  legal_name: string
  industry: string | null
  verification_status: string
  locations: Array<GeographicLocation>
  relationship_states: Array<string>
  completed_order_count: number
  purchase_totals: Array<MoneyTotal>
  event_count: number
  eligible_signal_count: number
  stored_opportunity_count: number
  stored_suggestion_count: number
  account_href: string
}

export interface TerritoryMetadata {
  as_of: string
  reference_mode: "explicit" | "configured" | "current"
  suppliers: Array<Choice>
  products: Array<Choice>
  categories: Array<string>
  industries: Array<string>
  roles: Array<string>
  countries: Array<GeographicPlace>
  states: Array<GeographicPlace>
  cities: Array<GeographicPlace>
  map_asset: MapAsset
  limits: Record<string, number>
  interpretation: Array<string>
}

export interface TerritoryMetrics {
  company_count?: number
  location_count?: number
  mapped_company_count?: number
  unmapped_company_count?: number
  order_count?: number
  completed_order_count?: number
  unlocated_order_count?: number
  completed_customers?: number
  recorded_order_companies?: number
  recorded_only_customers?: number
  stored_suggestion_companies?: number
  other_supplier_customers?: number
  unattributed_order_companies?: number
  no_observed_relationship_companies?: number
  session_count?: number
  event_count?: number
  unattributed_session_count?: number
  unattributed_event_count?: number
  engaged_company_count?: number
  signal_count?: number
  eligible_signal_count?: number
  ineligible_signal_count?: number
  explicit_location_signal_count?: number
  company_context_signal_count?: number
  active_requirement_count?: number
  requirement_match_count?: number
  stored_opportunity_count?: number
  future_evaluation_count?: number
  purchase_totals?: Array<MoneyTotal>
}

export interface TerritoryOverview {
  as_of: string
  reference_mode: "explicit" | "configured" | "current"
  metrics: TerritoryMetrics
  country_count: number
  state_count: number
  city_count: number
  industries: Array<Distribution>
  roles: Array<Distribution>
  signal_states: Array<Distribution>
  interpretation: Array<string>
  filters: TerritoryQuery
}

export interface TerritoryProduct {
  id: string
  name: string
  sku: string
  category: string
  completed_order_count: number
  quantity: string
  purchase_totals: Array<MoneyTotal>
  event_count: number
  engaged_company_count: number
  requirement_match_count: number
  offering_supplier_count: number
  offered_by_selected_supplier: boolean | null
}

export interface TerritoryProducts {
  as_of: string
  reference_mode: "explicit" | "configured" | "current"
  items: Array<TerritoryProduct>
  total: number
  page: number
  page_size: number
  total_pages: number
  interpretation: Array<string>
}

export interface TerritoryQuery {
  as_of?: string | null
  supplier_id?: string | null
  country_id?: string | null
  state_id?: string | null
  city_id?: string | null
  industry?: string | null
  role?: string | null
  product_id?: string | null
  category?: string | null
  q?: string | null
  relationship?: "all" | "completed_customer" | "recorded_order_only" | "stored_suggestion" | "other_supplier_customer" | "unattributed_orders" | "no_observed_relationship"
  group_by?: "country" | "state" | "city"
  page?: number
  page_size?: number
}

export interface TerritoryRegion {
  region: GeographicPlace
  metrics: TerritoryMetrics
  industries: Array<Distribution>
  signal_states: Array<Distribution>
}

export interface TerritoryRegions {
  as_of: string
  reference_mode: "explicit" | "configured" | "current"
  group_by: "country" | "state" | "city"
  items: Array<TerritoryRegion>
  total: number
  interpretation: Array<string>
}

export interface ValidationError {
  loc: Array<string | number>
  msg: string
  type: string
  input?: unknown
  ctx?: Record<string, unknown>
}
