"""Allowlisted Next-Need contracts. No raw source or recommendation payloads."""
from datetime import datetime
from typing import Literal
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from .territory import ID, Choice, MoneyTotal, TerritoryReference
from .trajectory import StoredComponents, StoredAction
from .leads import LeadSignal


class NextNeedQuery(BaseModel):
    model_config = ConfigDict(extra='forbid')
    as_of: AwareDatetime | None = None
    company_id: ID | None = None
    supplier_id: ID | None = None
    product_ids: list[ID] = Field(default_factory=list, max_length=50)
    categories: list[str] = Field(default_factory=list, max_length=20)
    q: str | None = Field(default=None, max_length=200)
    classification: Literal['all', 'repeat_purchase', 'product_gap', 'engagement', 'project_requirement',
                            'stored_recommendation', 'competitor_purchase', 'unattributed_purchase', 'insufficient_support'] = 'all'
    population: Literal['supported', 'all'] = 'supported'
    sort: Literal['evidence', 'name', 'stored_score', 'recent_purchase'] = 'evidence'
    page: int = Field(default=1, ge=1, le=2147483647)
    page_size: int = Field(default=20, ge=1, le=100)
    revision_page: int = Field(default=1, ge=1, le=2147483647)
    revision_page_size: int = Field(default=20, ge=1, le=100)
    recording_scope: Literal['all', 'at_or_before_reference'] = 'all'


class NeedCompany(BaseModel):
    id: str
    legal_name: str
    industry: str | None


class NeedScope(TerritoryReference):
    company: NeedCompany | None
    supplier_id: str | None
    effective_product_ids: list[str]


class NextNeedMetadata(NeedScope):
    companies: list[NeedCompany]
    suppliers: list[Choice]
    products: list[Choice]
    categories: list[str]
    classifications: list[str]
    interpretation: list[str]


class PurchaseContext(BaseModel):
    completed_order_count: int
    quantity: str
    last_completed_at: datetime | None
    intervals_days: list[float]
    intervals_total: int
    other_supplier_completed_count: int
    unknown_seller_completed_count: int
    recorded_only_order_count: int
    known_supplier_ids: list[str]
    purchase_totals: list[MoneyTotal]
    interpretation: str = 'Completed selected-attribution purchases and descriptive order intervals; no expected reorder date. Other known and unknown sellers remain separate.'


class EngagementContext(BaseModel):
    event_count: int
    event_types: dict[str, int]
    last_event_at: datetime | None
    interpretation: str = 'Observed product interactions; not confirmed demand and never attributed to catalogue ownership.'


class NeedEvaluation(BaseModel):
    id: str
    opportunity_id: str
    origin: Literal['header', 'revision']
    product_id: str | None
    score: float | None
    confidence: float | None
    category: str | None
    evaluation_as_of: datetime
    generated_at: datetime | None
    recorded_at: datetime | None
    recorded_after_reference: bool | None
    evaluation_state: str
    stored_status: str | None
    scoring_method: str | None
    components: StoredComponents
    reasons: list[str]
    reasons_omitted: int
    action: StoredAction | None
    supplier_scope: Literal['legacy_single_supplier_unattributed'] = 'legacy_single_supplier_unattributed'
    interpretation: str = 'Unchanged retained inference, not a probability or newly calculated supplier score. Missing method identity prevents assuming comparable revisions; no deltas or interpolation are calculated.'


class ReviewAction(BaseModel):
    text: str
    origin: Literal['stored_recommendation', 'evidence_review_rule']
    evaluation_state: str | None = None
    interpretation: str = 'A suggestion to investigate, not an outreach event or customer commitment.'


class NeedNavigation(BaseModel):
    account: str
    graph: str
    trajectory: str
    leads: str
    territory: str


class NeedProduct(BaseModel):
    id: str
    name: str
    sku: str
    category: str
    classifications: list[str]
    supported: bool
    reasons: list[str]
    purchases: PurchaseContext
    engagement: EngagementContext
    applicable_requirement_count: int
    retained_revision_count: int
    future_evaluation_count: int
    latest_applicable_evaluation: NeedEvaluation | None
    current_header: NeedEvaluation | None
    review_action: ReviewAction
    navigation: NeedNavigation


class NeedMetrics(BaseModel):
    products_considered: int
    products_with_support: int
    engaged_products: int
    requirement_matched_products: int
    previously_purchased_products: int
    product_gaps: int
    retained_recommendation_products: int
    future_evaluation_products: int
    insufficient_support_products: int


class NextNeedOverview(NeedScope):
    filters: NextNeedQuery
    metrics: NeedMetrics
    interpretation: list[str]


class NextNeedPage(NeedScope):
    items: list[NeedProduct]
    total: int
    page: int
    page_size: int
    total_pages: int


class NeedEvent(BaseModel):
    id: str
    event_type: str
    occurred_at: datetime
    evidence_ids: list[str]


class NeedRequirement(BaseModel):
    id: str
    signal_id: str
    category: str
    reason: str
    valid_from: datetime
    valid_to: datetime | None
    version_active: bool
    eligible: bool
    relationship_status: str
    relevance: float
    evidence_ids: list[str]
    interpretation: str = 'Stored extracted version and inferred category match, not confirmed technical fit.'


class NextNeedDetail(NeedScope):
    product: NeedProduct
    specifications: dict[str, str | float | bool | None]
    current_catalogue_suppliers: list[Choice]
    signals: list[LeadSignal]
    requirements: list[NeedRequirement]
    events: list[NeedEvent]
    events_total: int
    revisions: list[NeedEvaluation]
    revisions_total: int
    revision_page: int
    revision_page_size: int
    evidence_ids: list[str]
    unavailable_evidence_count: int
    omitted_evidence_count: int
    stored_peer_component: float | None
    peer_count: None = None
    peer_interpretation: str = 'Only the retained peer component is available. Original same-industry/high-value-customer criteria do not prove technical need. Peer identities, private purchases and unrelated evidence are not exposed.'
    interpretation: list[str]
