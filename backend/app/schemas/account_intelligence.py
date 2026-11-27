"""Public allowlists for the read-only Account Intelligence API."""

from datetime import datetime, timezone
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import AfterValidator, AwareDatetime, BaseModel, Field

from .company import CompanyIdentifier, CompanyLocation, CompanySummary, DatabaseRow

UTC = Annotated[AwareDatetime, AfterValidator(lambda value: value.astimezone(timezone.utc))]
Weight = Annotated[float, Field(ge=0, le=1)]
Score = Annotated[float, Field(ge=0, le=100)]
T = TypeVar("T")


class ErrorResponse(BaseModel):
    detail: str


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int


class Reference(BaseModel):
    company_id: int
    as_of: UTC
    reference_mode: Literal["current", "configured", "explicit"]
    identity_semantics: str = "Latest stored canonical identity; as_of is an event-time cutoff, not a historical identity snapshot."
    temporal_semantics: str = "Event dates are filtered at as_of. Profile fields, lifecycle states and knowledge are the latest stored values; this is not an as-known-then reconstruction."


class AccountCompany(CompanySummary):
    updated_at: UTC


class Location(CompanyLocation):
    observed_at: UTC


class Identifier(CompanyIdentifier):
    first_seen: UTC
    last_seen: UTC


class CompanyRef(DatabaseRow):
    id: int
    legal_name: str


class ProductRef(DatabaseRow):
    id: int
    sku: str
    name: str
    category: str


class SourceInfo(DatabaseRow):
    id: int
    name: str
    kind: str
    status: str
    reliability: Weight
    purpose: str


class Role(DatabaseRow):
    id: int
    role: str
    evidence_id: int
    confidence: Weight
    last_verified: UTC


class Capability(DatabaseRow):
    id: int
    kind: str
    name: str
    details: str | None
    state: str
    evidence_id: int
    confidence: Weight
    last_verified: UTC


class PurchaseBucket(BaseModel):
    currency: str
    seller_company_id: int | None
    completed_order_count: int
    completed_value_paise: int


class PurchaseTrend(PurchaseBucket):
    month: str


class PurchaseSummary(BaseModel):
    order_count: int
    completed_order_count: int
    completed_value_paise: int | None
    currency: str | None
    most_recent_completed_purchase: UTC | None
    by_supplier_and_currency: list[PurchaseBucket]
    monthly_completed_purchases: list[PurchaseTrend]
    monetary_unit: Literal["paise"] = "paise"
    interpretation: str = "Paid/fulfilled orders only contribute to completed totals. Null sellers remain unattributed. Mixed currencies are never summed."


class OrderLine(DatabaseRow):
    id: int
    line_number: int
    quantity: int
    unit_price_paise: int
    discount_paise: int
    subtotal_paise: int
    product: ProductRef


class Purchase(DatabaseRow):
    id: int
    record_id: int
    source_id: int
    order_number: str
    order_date: UTC
    observed_at: UTC
    status: Literal["paid", "fulfilled", "cancelled", "draft"]
    total_paise: int
    currency: str
    seller: CompanyRef | None
    items: list[OrderLine]
    evidence_ids: list[int]


class PurchasesResponse(Reference):
    seller_company_id: int | None
    summary: PurchaseSummary
    orders: Page[Purchase]


EventType = Literal["view", "search", "enquiry", "add_to_cart", "download", "quote_request"]


class BrowsingSession(DatabaseRow):
    id: int
    source_id: int
    started_at: UTC
    ended_at: UTC
    resolution_status: str
    confidence: Weight
    evidence_ids: list[int]


class ActivityItem(DatabaseRow):
    id: int
    session_id: int
    source_id: int
    event_type: EventType
    event_time: UTC
    search_query: str | None
    product: ProductRef | None
    resolution_confidence: Weight
    evidence_ids: list[int]


class ProductInterest(BaseModel):
    product: ProductRef
    event_count: int
    most_recent_event: UTC


class ActivitySummary(BaseModel):
    session_count: int
    event_count: int
    events_by_type: dict[EventType, int]
    most_recent_event: UTC | None


class ActivityResponse(Reference):
    summary: ActivitySummary
    sessions: Page[BrowsingSession]
    events: Page[ActivityItem]
    product_interests: list[ProductInterest]
    interpretation: str = "Observed browsing and engagement, not completed transactions or guaranteed buying intent."


class SignalFreshness(BaseModel):
    effective_status: str
    age_days: float
    days_since_confirmation: float
    source_status: str
    effective_weight: Weight
    eligible: bool


class RequirementMatch(BaseModel):
    id: int
    product: ProductRef
    relevance: Weight
    explanation: str
    evidence_id: int
    relationship_confidence_status: str | None
    eligible: bool
    created_at: UTC


class Requirement(DatabaseRow):
    id: int
    category: str
    requirement_text: str
    extraction_method: str
    relevance: Weight
    evidence_id: int
    valid_from: UTC
    valid_to: UTC | None
    version_active: bool
    matches: list[RequirementMatch]


class Signal(DatabaseRow):
    id: int
    company_id: int | None
    association: Literal["direct", "observed_project_relationship"]
    signal_type: str
    title: str
    description: str
    category: str
    source_url: str | None
    published_at: UTC
    discovered_at: UTC
    last_seen: UTC
    expires_at: UTC | None
    status: str
    project_status: str
    location_id: int | None
    confidence: Weight
    relevance: Weight
    verification_status: str | None
    source: SourceInfo
    freshness: SignalFreshness
    evidence_ids: list[int]
    requirements: list[Requirement]


class SignalsResponse(Reference):
    signals: Page[Signal]


class IdentityLink(DatabaseRow):
    company_id: int
    confidence: Weight
    confidence_status: str
    method: str
    explanation: str
    decided_at: UTC


class SourceRecord(BaseModel):
    id: int
    source_id: int
    name: str | None
    gstin: str | None
    domain: str | None
    pin_code: str | None
    observed_at: UTC
    imported_at: UTC
    link: IdentityLink | None


class MatchReasons(BaseModel):
    components: dict[str, float] = Field(default_factory=dict)
    gstin_conflict: bool | None = None
    name_similarity: Weight | None = None
    strong_anchor: bool | None = None
    rule: str | None = None
    review_explanation: str | None = None


class IdentityMatchInfo(DatabaseRow):
    id: int
    record_a: int
    record_b: int
    score: Weight
    status: str
    reasons: MatchReasons
    created_at: UTC
    reviewed_at: UTC | None
    evidence_ids: list[int]


class IdentityResponse(Reference):
    company: AccountCompany
    identifiers: list[Identifier]
    source_records: list[SourceRecord]
    unresolved_candidates: list[SourceRecord]
    matches: Page[IdentityMatchInfo]
    interpretation: str = "Heuristic confidence/evidence weights, not calibrated identity probabilities. No matching, merging or reassignment is performed."


class EvidenceSupport(BaseModel):
    evidence_id: int
    contribution: float
    component: str
    explanation: str
    is_current: bool


class Action(DatabaseRow):
    id: int
    action: str
    status: str


class Revision(BaseModel):
    id: int
    as_of: UTC
    recorded_at: UTC
    score: Score | None
    confidence: Weight | None
    status: str | None
    reasons: list[str]
    evidence_ids: list[int]


class OpportunityItem(DatabaseRow):
    id: int
    product: ProductRef
    score: Score
    category: str
    confidence: Weight
    reasons: list[str]
    components: dict[str, float]
    generated_at: UTC
    as_of: UTC
    status: str
    is_product_gap: bool
    supplier_company_id: int | None = None
    scope: Literal["legacy_single_supplier_unattributed"] = "legacy_single_supplier_unattributed"
    catalogue_owners: list[CompanyRef]
    freshness_status: Literal["at_evaluation_cutoff", "historical_evaluation", "future_evaluation", "inactive"]
    is_current: bool
    supporting_signal_statuses: dict[int, str]
    freshness_note: str = "Current means the stored evaluation cutoff matches the reference time, not verified present demand. Supporting signal eligibility is reported separately."
    supporting_evidence: list[EvidenceSupport]
    related_signal_ids: list[int]
    related_requirement_ids: list[int]
    sales_action: Action | None
    revisions: list[Revision]


class OpportunitiesResponse(Reference):
    opportunities: Page[OpportunityItem]
    interpretation: str = "Stored inferred ranking/relevance measures, not purchase probabilities. Catalogue ownership does not establish attribution of legacy scores. Historical evaluations are not current recommendations. No scores are generated or refreshed."


class EvidenceItem(BaseModel):
    id: int
    entity_id: int
    entity_kind: str
    source: SourceInfo
    attribute_name: str
    value: str | None
    explanation: str | None
    redacted: bool
    confidence: Weight
    verification_status: str
    observed_at: UTC
    first_seen: UTC
    last_seen: UTC
    age_days: float
    freshness_status: str
    contexts: list[str]


class EvidenceResponse(Reference):
    evidence: Page[EvidenceItem]
    interpretation: str = "Evidence is bounded by explicit account provenance links, including cited peer evidence. Non-allowlisted observation values/text are redacted. Generic evidence age is descriptive, not a verification claim."


class SignalSummary(BaseModel):
    id: int
    title: str
    signal_type: str
    source: SourceInfo
    confidence: Weight
    verification_status: str | None
    freshness: SignalFreshness
    evidence_ids: list[int]


class OpportunitySummary(BaseModel):
    id: int
    product: ProductRef
    score: Score
    confidence: Weight
    status: str
    scope: str
    supplier_company_id: int | None
    freshness_status: str
    is_current: bool
    as_of: UTC
    evidence_ids: list[int]


class BriefResponse(Reference):
    company: AccountCompany
    roles: list[Role]
    capabilities: list[Capability]
    locations: list[Location]
    purchase_summary: PurchaseSummary
    activity_summary: ActivitySummary
    business_signals: Page[SignalSummary]
    stored_opportunities: Page[OpportunitySummary]
    evidence_ids: list[int]
    evidence_total: int
