"""Territory public allowlists. Domain identifiers and monetary amounts are strings."""
from datetime import datetime
from typing import Annotated, Literal
from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field


def identifier(value: str):
    if not value.isascii() or not value.isdecimal() or value.startswith('0') or not 0<int(value)<=9223372036854775807:
        raise ValueError('Use a positive SQLite decimal identifier')
    return value


ID = Annotated[str, Field(max_length=19), AfterValidator(identifier)]


class TerritoryQuery(BaseModel):
    model_config=ConfigDict(extra='forbid')
    as_of: AwareDatetime | None = None
    supplier_id: ID | None = None
    country_id: str | None = Field(default=None,max_length=200)
    state_id: str | None = Field(default=None,max_length=200)
    city_id: str | None = Field(default=None,max_length=200)
    industry: str | None = Field(default=None,max_length=200)
    role: str | None = Field(default=None,max_length=100)
    product_id: ID | None = None
    category: str | None = Field(default=None,max_length=200)
    q: str | None = Field(default=None,max_length=200)
    relationship: Literal['all','completed_customer','recorded_order_only','stored_suggestion','other_supplier_customer','unattributed_orders','no_observed_relationship']='all'
    group_by: Literal['country','state','city']='city'
    page: int = Field(default=1,ge=1,le=2147483647)
    page_size: int = Field(default=20,ge=1,le=100)


class TerritoryReference(BaseModel):
    as_of: datetime
    reference_mode: Literal['explicit','configured','current']


class Choice(BaseModel):
    id: str
    label: str
    category: str | None = None


class Distribution(BaseModel):
    label: str
    count: int


class MoneyTotal(BaseModel):
    currency: str
    completed_order_count: int
    completed_value_paise: str


class GeographicPlace(BaseModel):
    id: str
    level: Literal['country','state','city']
    name: str
    country_id: str
    country: str
    state_id: str | None = None
    state: str | None = None
    city_id: str | None = None
    city: str | None = None
    lgd_state_code: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    coordinate_basis: str = 'unavailable'
    coordinate_source: str | None = None
    coordinate_precision_degrees: float | None = None
    qualification: str = 'Current stored presence; not verified event or premises geography.'


class GeographicLocation(GeographicPlace):
    location_id: str
    company_id: str
    address_type: str
    is_primary: bool
    synthetic: bool


class TerritoryMetrics(BaseModel):
    company_count: int = 0
    location_count: int = 0
    mapped_company_count: int = 0
    unmapped_company_count: int = 0
    order_count: int = 0
    completed_order_count: int = 0
    unlocated_order_count: int = 0
    completed_customers: int = 0
    recorded_order_companies: int = 0
    recorded_only_customers: int = 0
    stored_suggestion_companies: int = 0
    other_supplier_customers: int = 0
    unattributed_order_companies: int = 0
    no_observed_relationship_companies: int = 0
    session_count: int = 0
    event_count: int = 0
    unattributed_session_count: int = 0
    unattributed_event_count: int = 0
    engaged_company_count: int = 0
    signal_count: int = 0
    eligible_signal_count: int = 0
    ineligible_signal_count: int = 0
    explicit_location_signal_count: int = 0
    company_context_signal_count: int = 0
    active_requirement_count: int = 0
    requirement_match_count: int = 0
    stored_opportunity_count: int = 0
    future_evaluation_count: int = 0
    purchase_totals: list[MoneyTotal] = Field(default_factory=list)


class TerritoryOverview(TerritoryReference):
    metrics: TerritoryMetrics
    country_count: int
    state_count: int
    city_count: int
    industries: list[Distribution]
    roles: list[Distribution]
    signal_states: list[Distribution]
    interpretation: list[str]
    filters: TerritoryQuery


class TerritoryRegion(BaseModel):
    region: GeographicPlace
    metrics: TerritoryMetrics
    industries: list[Distribution]
    signal_states: list[Distribution]


class TerritoryRegions(TerritoryReference):
    group_by: Literal['country','state','city']
    items: list[TerritoryRegion]
    total: int
    interpretation: list[str]


class TerritoryCompany(BaseModel):
    id: str
    legal_name: str
    industry: str | None
    verification_status: str
    locations: list[GeographicLocation]
    relationship_states: list[str]
    completed_order_count: int
    purchase_totals: list[MoneyTotal]
    event_count: int
    eligible_signal_count: int
    stored_opportunity_count: int
    stored_suggestion_count: int
    account_href: str


class TerritoryCompanies(TerritoryReference):
    items: list[TerritoryCompany]
    total: int
    page: int
    page_size: int
    total_pages: int
    interpretation: list[str]


class TerritoryProduct(BaseModel):
    id: str
    name: str
    sku: str
    category: str
    completed_order_count: int
    quantity: str
    purchase_totals: list[MoneyTotal]
    event_count: int
    engaged_company_count: int
    requirement_match_count: int
    offering_supplier_count: int
    offered_by_selected_supplier: bool | None


class TerritoryProducts(TerritoryReference):
    items: list[TerritoryProduct]
    total: int
    page: int
    page_size: int
    total_pages: int
    interpretation: list[str]


class MapAsset(BaseModel):
    available: bool
    url: str | None
    attribution: str = 'Source: Survey of India, Government of India'
    terms: str = 'Local specified noncommercial use only. No public repository or commercial redistribution permission is asserted.'
    reason: str
    state_polygons: bool = False


class TerritoryMetadata(TerritoryReference):
    suppliers: list[Choice]
    products: list[Choice]
    categories: list[str]
    industries: list[str]
    roles: list[str]
    countries: list[GeographicPlace]
    states: list[GeographicPlace]
    cities: list[GeographicPlace]
    map_asset: MapAsset
    limits: dict[str,int]
    interpretation: list[str]


class GeographicEntity(BaseModel):
    entity_id: str
    entity_kind: str
    graph_node_id: str
    company_id: str
    label: str
    places: list[GeographicPlace]
    attribution: str


class GeographicObservation(BaseModel):
    id: str
    entity_id: str
    kind: str
    title: str
    occurred_at: datetime | None
    nature: Literal['observed','inferred','structural']
    status: str | None
    places: list[GeographicPlace]
    attribution: str
    evidence_ids: list[str]
    account_section: str


class AccountGeography(TerritoryReference):
    company_id: str
    scope: Literal['locations','graph','trajectory']
    locations: list[GeographicLocation]
    entities: list[GeographicEntity]
    observations: list[GeographicObservation]
    unavailable_entity_count: int
    interpretation: list[str]
    map_asset: MapAsset
