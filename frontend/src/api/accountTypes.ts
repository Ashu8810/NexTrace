// Derived from the actual Phase 2A OpenAPI response models. Times are aware UTC strings.
export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  total_pages: number
}
export type ReferenceMode = 'current' | 'configured' | 'explicit'
export type EventType =
  'view' | 'search' | 'enquiry' | 'add_to_cart' | 'download' | 'quote_request'
export interface Reference {
  company_id: number
  as_of: string
  reference_mode: ReferenceMode
  identity_semantics: string
  temporal_semantics: string
}
export interface BriefResponse {
  company_id: number
  as_of: string
  reference_mode: 'current' | 'configured' | 'explicit'
  identity_semantics: string
  temporal_semantics: string
  company: AccountCompany
  roles: Array<Role>
  capabilities: Array<Capability>
  locations: Array<Location>
  purchase_summary: PurchaseSummary
  activity_summary: ActivitySummary
  business_signals: Page<SignalSummary>
  stored_opportunities: Page<OpportunitySummary>
  evidence_ids: Array<number>
  evidence_total: number
}
export interface AccountCompany {
  id: number
  legal_name: string
  normalized_name: string
  industry: string | null
  description: string | null
  website: string | null
  company_size: string | null
  status: string
  identity_confidence: number
  verification_status: string
  updated_at: string
}
export interface Role {
  id: number
  role: string
  evidence_id: number
  confidence: number
  last_verified: string
}
export interface Capability {
  id: number
  kind: string
  name: string
  details: string | null
  state: string
  evidence_id: number
  confidence: number
  last_verified: string
}
export interface Location {
  id: number
  company_id: number
  source_id: number
  address_type: string
  address_line: string | null
  city: string | null
  district: string | null
  state: string | null
  country: string
  pin_code: string | null
  latitude: number | null
  longitude: number | null
  is_primary: boolean
  confidence: number
  observed_at: string
}
export interface PurchaseSummary {
  order_count: number
  completed_order_count: number
  completed_value_paise: number | null
  currency: string | null
  most_recent_completed_purchase: string | null
  by_supplier_and_currency: Array<PurchaseBucket>
  monthly_completed_purchases: Array<PurchaseTrend>
  monetary_unit: 'paise'
  interpretation: string
}
export interface PurchaseBucket {
  currency: string
  seller_company_id: number | null
  completed_order_count: number
  completed_value_paise: number
}
export interface PurchaseTrend {
  currency: string
  seller_company_id: number | null
  completed_order_count: number
  completed_value_paise: number
  month: string
}
export interface ActivitySummary {
  session_count: number
  event_count: number
  events_by_type: Partial<Record<EventType, number>>
  most_recent_event: string | null
}
export interface SignalSummary {
  id: number
  title: string
  signal_type: string
  source: SourceInfo
  confidence: number
  verification_status: string | null
  freshness: SignalFreshness
  evidence_ids: Array<number>
}
export interface SourceInfo {
  id: number
  name: string
  kind: string
  status: string
  reliability: number
  purpose: string
}
export interface SignalFreshness {
  effective_status: string
  age_days: number
  days_since_confirmation: number
  source_status: string
  effective_weight: number
  eligible: boolean
}
export interface OpportunitySummary {
  id: number
  product: ProductRef
  score: number
  confidence: number
  status: string
  scope: string
  supplier_company_id: number | null
  freshness_status: string
  is_current: boolean
  as_of: string
  evidence_ids: Array<number>
}
export interface ProductRef {
  id: number
  sku: string
  name: string
  category: string
}
export interface PurchasesResponse {
  company_id: number
  as_of: string
  reference_mode: 'current' | 'configured' | 'explicit'
  identity_semantics: string
  temporal_semantics: string
  seller_company_id: number | null
  summary: PurchaseSummary
  orders: Page<Purchase>
}
export interface Purchase {
  id: number
  record_id: number
  source_id: number
  order_number: string
  order_date: string
  observed_at: string
  status: 'paid' | 'fulfilled' | 'cancelled' | 'draft'
  total_paise: number
  currency: string
  seller: CompanyRef | null
  items: Array<OrderLine>
  evidence_ids: Array<number>
}
export interface CompanyRef {
  id: number
  legal_name: string
}
export interface OrderLine {
  id: number
  line_number: number
  quantity: number
  unit_price_paise: number
  discount_paise: number
  subtotal_paise: number
  product: ProductRef
}
export interface ActivityResponse {
  company_id: number
  as_of: string
  reference_mode: 'current' | 'configured' | 'explicit'
  identity_semantics: string
  temporal_semantics: string
  summary: ActivitySummary
  sessions: Page<BrowsingSession>
  events: Page<ActivityItem>
  product_interests: Array<ProductInterest>
  interpretation: string
}
export interface BrowsingSession {
  id: number
  source_id: number
  started_at: string
  ended_at: string
  resolution_status: string
  confidence: number
  evidence_ids: Array<number>
}
export interface ActivityItem {
  id: number
  session_id: number
  source_id: number
  event_type:
    'view' | 'search' | 'enquiry' | 'add_to_cart' | 'download' | 'quote_request'
  event_time: string
  search_query: string | null
  product: ProductRef | null
  resolution_confidence: number
  evidence_ids: Array<number>
}
export interface ProductInterest {
  product: ProductRef
  event_count: number
  most_recent_event: string
}
export interface SignalsResponse {
  company_id: number
  as_of: string
  reference_mode: 'current' | 'configured' | 'explicit'
  identity_semantics: string
  temporal_semantics: string
  signals: Page<Signal>
}
export interface Signal {
  id: number
  company_id: number | null
  association: 'direct' | 'observed_project_relationship'
  signal_type: string
  title: string
  description: string
  category: string
  source_url: string | null
  published_at: string
  discovered_at: string
  last_seen: string
  expires_at: string | null
  status: string
  project_status: string
  location_id: number | null
  confidence: number
  relevance: number
  verification_status: string | null
  source: SourceInfo
  freshness: SignalFreshness
  evidence_ids: Array<number>
  requirements: Array<Requirement>
}
export interface Requirement {
  id: number
  category: string
  requirement_text: string
  extraction_method: string
  relevance: number
  evidence_id: number
  valid_from: string
  valid_to: string | null
  version_active: boolean
  matches: Array<RequirementMatch>
}
export interface RequirementMatch {
  id: number
  product: ProductRef
  relevance: number
  explanation: string
  evidence_id: number
  relationship_confidence_status: string | null
  eligible: boolean
  created_at: string
}
export interface IdentityResponse {
  company_id: number
  as_of: string
  reference_mode: 'current' | 'configured' | 'explicit'
  identity_semantics: string
  temporal_semantics: string
  company: AccountCompany
  identifiers: Array<Identifier>
  source_records: Array<SourceRecord>
  unresolved_candidates: Array<SourceRecord>
  matches: Page<IdentityMatchInfo>
  interpretation: string
}
export interface Identifier {
  id: number
  company_id: number
  source_id: number
  kind: string
  original_value: string
  normalized_value: string
  verified: boolean
  first_seen: string
  last_seen: string
}
export interface SourceRecord {
  id: number
  source_id: number
  name: string | null
  gstin: string | null
  domain: string | null
  pin_code: string | null
  observed_at: string
  imported_at: string
  link: IdentityLink | null
}
export interface IdentityLink {
  company_id: number
  confidence: number
  confidence_status: string
  method: string
  explanation: string
  decided_at: string
}
export interface IdentityMatchInfo {
  id: number
  record_a: number
  record_b: number
  score: number
  status: string
  reasons: MatchReasons
  created_at: string
  reviewed_at: string | null
  evidence_ids: Array<number>
}
export interface MatchReasons {
  components: Record<string, number>
  gstin_conflict: boolean | null
  name_similarity: number | null
  strong_anchor: boolean | null
  rule: string | null
  review_explanation: string | null
}
export interface OpportunitiesResponse {
  company_id: number
  as_of: string
  reference_mode: 'current' | 'configured' | 'explicit'
  identity_semantics: string
  temporal_semantics: string
  opportunities: Page<OpportunityItem>
  interpretation: string
}
export interface OpportunityItem {
  id: number
  product: ProductRef
  score: number
  category: string
  confidence: number
  reasons: Array<string>
  components: Record<string, number>
  generated_at: string
  as_of: string
  status: string
  is_product_gap: boolean
  supplier_company_id: number | null
  scope: 'legacy_single_supplier_unattributed'
  catalogue_owners: Array<CompanyRef>
  freshness_status:
    | 'at_evaluation_cutoff'
    | 'historical_evaluation'
    | 'future_evaluation'
    | 'inactive'
  is_current: boolean
  supporting_signal_statuses: Record<string, string>
  freshness_note: string
  supporting_evidence: Array<EvidenceSupport>
  related_signal_ids: Array<number>
  related_requirement_ids: Array<number>
  sales_action: Action | null
  revisions: Array<Revision>
}
export interface EvidenceSupport {
  evidence_id: number
  contribution: number
  component: string
  explanation: string
  is_current: boolean
}
export interface Action {
  id: number
  action: string
  status: string
}
export interface Revision {
  id: number
  as_of: string
  recorded_at: string
  score: number | null
  confidence: number | null
  status: string | null
  reasons: Array<string>
  evidence_ids: Array<number>
}
export interface EvidenceResponse {
  company_id: number
  as_of: string
  reference_mode: 'current' | 'configured' | 'explicit'
  identity_semantics: string
  temporal_semantics: string
  evidence: Page<EvidenceItem>
  interpretation: string
}
export interface EvidenceItem {
  id: number
  entity_id: number
  entity_kind: string
  source: SourceInfo
  attribute_name: string
  value: string | null
  explanation: string | null
  redacted: boolean
  confidence: number
  verification_status: string
  observed_at: string
  first_seen: string
  last_seen: string
  age_days: number
  freshness_status: string
  contexts: Array<string>
}
