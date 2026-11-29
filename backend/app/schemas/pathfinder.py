"""Public Pathfinder contracts; temporary record identifiers never leave the worker."""
from datetime import datetime
from typing import Literal
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from .territory import ID, Choice, GeographicPlace, MapAsset
from .leads import LeadProduct, LeadSignal, LeadRequirement


class PathfinderInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    mode: Literal['existing', 'custom'] = 'existing'
    supplier_id: ID | None = None
    business_name: str | None = Field(default=None, min_length=2, max_length=120)
    business_industry: str | None = Field(default=None, max_length=120)
    objective: str = Field(default='Find potential industrial customers', min_length=4, max_length=500)
    as_of: AwareDatetime | None = None
    product_ids: list[ID] = Field(default_factory=list, max_length=50)
    categories: list[str] = Field(default_factory=list, max_length=20)
    required_capabilities: list[str] = Field(default_factory=list, max_length=10)
    target_industries: list[str] = Field(default_factory=list, max_length=13)
    target_regions: list[str] = Field(default_factory=list, max_length=20)
    strict_required: bool = False
    min_score: float = Field(default=0, ge=0, le=100, allow_inf_nan=False)
    limit: int = Field(default=20, ge=1, le=50)
    result_state_id: str | None = Field(default=None, max_length=100)
    result_city_id: str | None = Field(default=None, max_length=100)


class PathfinderCapability(BaseModel):
    name: str
    kind: str
    state: str
    confidence: float
    last_verified: datetime


class PathfinderBusiness(BaseModel):
    id: str | None
    name: str
    industry: str | None
    hypothetical: bool
    products: list[Choice]
    capabilities: list[PathfinderCapability]


class PathfinderMetadata(BaseModel):
    as_of: datetime
    reference_mode: Literal['explicit', 'configured', 'current']
    businesses: list[PathfinderBusiness]
    products: list[Choice]
    categories: list[str]
    capabilities: list[str]
    industries: list[str]
    regions: list[str]
    states: list[GeographicPlace]
    cities: list[GeographicPlace]
    map_asset: MapAsset
    method: str
    weights: dict[str, float]
    interpretation: list[str]


class PathfinderFactor(BaseModel):
    name: str
    value: float | None
    weight: float
    score_contribution: float | None


class PathfinderCandidate(BaseModel):
    company_id: str
    name: str
    industry: str | None
    original_rank: int
    score: float
    confidence: float
    factors: list[PathfinderFactor]
    explanation: str
    strengths: list[str]
    limitations: list[str]
    missing_information: list[str]
    locations: list[GeographicPlace]
    classifications: list[str]
    completed_customer_orders: int
    recorded_only_orders: int
    competitor_completed_orders: int
    unknown_seller_orders: int
    products: list[LeadProduct]
    evidence_total: int
    inspection_href: str
    navigation: dict[str, str]


class PathfinderExclusion(BaseModel):
    company_id: str
    company_name: str
    reason: str


class PathfinderCriterion(BaseModel):
    field: Literal['industry','role','capability','state','city']
    value: str


class PathfinderFreshnessPolicy(BaseModel):
    max_age_days: dict[str,float]
    half_life_days: dict[str,float]
    confirmation_ttl_days: float
    default_max_age_days: float
    default_half_life_days: float


class PathfinderRequestScope(BaseModel):
    strict_required: bool
    minimum_score: float
    engine_result_limit: int
    desired_roles: list[str]
    desired_company_sizes: list[str]
    excluded_criteria: list[PathfinderCriterion]
    explicitly_excluded_company_ids: list[str]
    reference_customer_count: int
    candidate_restriction_count: int | None
    freshness_policy: PathfinderFreshnessPolicy


class PathfinderEvaluation(BaseModel):
    id: str
    origin: Literal['session', 'stored']
    as_of: datetime
    executed_at: datetime
    recorded_after_reference: bool
    reference_mode: Literal['explicit', 'configured', 'current', 'stored']
    supplier: PathfinderBusiness
    objective: str
    method: str
    effective_product_ids: list[str]
    target_industries: list[str]
    target_regions: list[str]
    required_capabilities: list[str]
    weights: dict[str, float]
    request_scope: PathfinderRequestScope
    score_formula_available: bool
    companies_in_dataset: int
    ranked_pool_count: int
    returned_count: int
    post_filter_excluded_count: int
    exclusions: list[PathfinderExclusion]
    candidates: list[PathfinderCandidate]
    elapsed_ms: float | None
    interpretation: list[str]


class PathfinderStoredItem(BaseModel):
    id: str
    supplier: str
    supplier_id: str
    objective: str
    as_of: datetime
    recorded_at: datetime
    recorded_after_reference: bool
    method: str
    recommendation_count: int


class PathfinderHistory(BaseModel):
    as_of: datetime
    reference_mode: Literal['explicit', 'configured', 'current']
    items: list[PathfinderStoredItem]
    total: int
    page: int
    page_size: int


class PathfinderSource(BaseModel):
    id: str
    name: str
    kind: str
    status: str
    reliability: float


class PathfinderDetail(BaseModel):
    evaluation_id: str
    origin: Literal['session', 'stored']
    as_of: datetime
    candidate: PathfinderCandidate
    signals: list[LeadSignal]
    requirements: list[LeadRequirement]
    capabilities: list[PathfinderCapability]
    sources: list[PathfinderSource]
    evidence_ids: list[str]
    unavailable_evidence_count: int
    omitted_evidence_count: int
    review_action: str
    action_origin: Literal['evidence_based_review'] = 'evidence_based_review'
    interpretation: list[str]
