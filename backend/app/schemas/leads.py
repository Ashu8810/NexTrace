"""Explicit public Lead Discovery contracts; no private source payloads."""
from datetime import datetime
from typing import Literal
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from .territory import ID, Choice, GeographicPlace, MoneyTotal, TerritoryReference

Relationship = Literal['all', 'completed_customer', 'recorded_order_only', 'competitor_customer',
                       'engagement', 'project_requirement', 'stored_suggestion', 'unconfirmed_customer', 'insufficient_evidence']


class LeadQuery(BaseModel):
    model_config = ConfigDict(extra='forbid')
    as_of: AwareDatetime | None = None
    supplier_id: ID | None = None
    product_ids: list[ID] = Field(default_factory=list, max_length=50)
    categories: list[str] = Field(default_factory=list, max_length=20)
    industry: str | None = Field(default=None, max_length=200)
    state_id: str | None = Field(default=None, max_length=200)
    city_id: str | None = Field(default=None, max_length=200)
    q: str | None = Field(default=None, max_length=200)
    relationship: Relationship = 'all'
    population: Literal['relevant', 'all'] = 'relevant'
    sort: Literal['relevance', 'name', 'engagement', 'stored_score'] = 'relevance'
    page: int = Field(default=1, ge=1, le=2147483647)
    page_size: int = Field(default=20, ge=1, le=100)


class LeadScope(TerritoryReference):
    supplier_id: str | None
    effective_product_ids: list[str]


class LeadMetadata(LeadScope):
    suppliers: list[Choice]
    products: list[Choice]
    categories: list[str]
    industries: list[str]
    states: list[GeographicPlace]
    cities: list[GeographicPlace]
    relationships: list[str]
    interpretation: list[str]


class StoredLeadScore(BaseModel):
    recommendation_id: str
    request_id: str
    evaluation_id: str
    rank: int
    score: float
    confidence: float
    evaluated_as_of: datetime
    recorded_at: datetime
    scoring_method: str
    request_product_ids: list[str]
    matching_product_ids: list[str]
    qualification: str


class LeadProduct(BaseModel):
    id: str
    name: str
    category: str
    event_count: int
    completed_order_count: int
    competitor_completed_order_count: int
    requirement_match_count: int


class LeadNavigation(BaseModel):
    account: str
    graph: str
    trajectory: str
    territory: str


class LeadSummary(BaseModel):
    company_id: str
    legal_name: str
    industry: str | None
    verification_status: str
    locations: list[GeographicPlace]
    classifications: list[str]
    relevance: Literal['supported', 'relationship_only', 'insufficient_evidence']
    reasons: list[str]
    relevant_products: list[LeadProduct]
    event_count: int
    eligible_signal_count: int
    requirement_match_count: int
    selected_supplier_completed_orders: int
    competitor_completed_orders: int
    unknown_seller_order_count: int
    matching_completed_orders: int
    matching_competitor_orders: int
    purchase_totals: list[MoneyTotal]
    stored_scores: list[StoredLeadScore]
    ranking_method: str = 'Evidence groups and deterministic ordering; no new numerical lead score'
    navigation: LeadNavigation


class LeadMetrics(BaseModel):
    companies_considered: int
    relevant_companies: int
    relationship_only_companies: int
    insufficient_evidence_companies: int
    completed_customers: int
    competitor_customers: int
    engaged_companies: int
    applicable_requirement_companies: int
    stored_suggestion_companies: int
    unconfirmed_customers: int


class LeadOverview(LeadScope):
    filters: LeadQuery
    metrics: LeadMetrics
    interpretation: list[str]


class LeadPage(LeadScope):
    items: list[LeadSummary]
    total: int
    page: int
    page_size: int
    total_pages: int


class LeadReason(BaseModel):
    kind: str
    text: str
    nature: Literal['observed', 'inferred']
    evidence_ids: list[str]


class LeadSignal(BaseModel):
    id: str
    title: str
    category: str | None
    published_at: datetime
    effective_status: str
    eligible: bool
    confidence: float
    source_status: str
    evidence_ids: list[str]


class LeadRequirement(BaseModel):
    id: str
    signal_id: str
    product_id: str
    category: str
    reason: str
    relevance: float
    nature: Literal['inferred'] = 'inferred'
    evidence_ids: list[str]


class LeadDetail(LeadScope):
    company: LeadSummary
    supporting_reasons: list[LeadReason]
    signals: list[LeadSignal]
    requirements: list[LeadRequirement]
    evidence_ids: list[str]
    interpretation: list[str]
