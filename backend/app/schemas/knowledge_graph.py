"""Public graph allowlists. Graph identifiers are strings, including SQLite IDs."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, JsonValue

from .account_intelligence import UTC, Reference, SignalFreshness, Weight

EntityKind = Literal[
    "companies", "company_records", "contacts", "locations", "orders", "sessions",
    "activity_events", "business_signals", "project_requirements", "company_capabilities",
    "products", "product_categories",
]
Nature = Literal["observed", "inferred", "structural"]
Origin = Literal["stored_graph_edge", "stored_opportunity_projection", "foreign_key_projection"]
ConfidenceState = Literal["verified", "probable", "uncertain", "rejected"]


class ValidationIssue(BaseModel):
    loc: list[str | int]
    msg: str
    type: str
    input: JsonValue | None = None
    ctx: dict[str, JsonValue] | None = None


class GraphValidationError(BaseModel):
    detail: str | list[ValidationIssue]


class GraphReference(Reference):
    company_id: str


class GraphSource(BaseModel):
    id: str
    name: str
    kind: str
    status: str
    reliability: Weight
    purpose: str


class GraphNode(BaseModel):
    id: str
    entity_id: str
    entity_kind: EntityKind
    label: str
    description: str | None
    is_root: bool
    verification_status: str | None
    status: str | None
    confidence: Weight | None
    evidence_ids: list[str]
    unavailable_evidence_count: int
    evidence_note: str | None
    can_expand: bool
    workspace_section: str | None


class CompanyDetails(BaseModel):
    entity_kind: Literal["companies"] = "companies"
    context: Literal["focal_company", "related_company_public_summary"]
    industry: str | None
    company_size: str | None
    website: str | None
    updated_at: UTC


class RecordDetails(BaseModel):
    entity_kind: Literal["company_records"] = "company_records"
    gstin: str | None
    domain: str | None
    pin_code: str | None
    observed_at: UTC
    imported_at: UTC
    link_method: str | None
    link_confidence_status: ConfidenceState | None
    candidate_state: Literal["linked_source_record", "unresolved_candidate"]


class ContactDetails(BaseModel):
    entity_kind: Literal["contacts"] = "contacts"
    designation: str | None
    purpose: str


class LocationDetails(BaseModel):
    entity_kind: Literal["locations"] = "locations"
    address_type: str
    city: str | None
    district: str | None
    state: str | None
    country: str
    pin_code: str | None
    is_primary: bool
    observed_at: UTC


class ProductDetails(BaseModel):
    entity_kind: Literal["products"] = "products"
    sku: str
    category: str
    subcategory: str | None
    brand: str | None
    stock_status: str


class OrderDetails(BaseModel):
    entity_kind: Literal["orders"] = "orders"
    order_number: str
    order_date: UTC
    observed_at: UTC
    total_paise: str
    currency: str
    seller_company_id: str | None


class SessionDetails(BaseModel):
    entity_kind: Literal["sessions"] = "sessions"
    started_at: UTC
    ended_at: UTC
    resolution_status: str


class ActivityDetails(BaseModel):
    entity_kind: Literal["activity_events"] = "activity_events"
    event_type: Literal["view", "search", "enquiry", "add_to_cart", "download", "quote_request"]
    event_time: UTC
    search_query: str | None
    product_id: str | None


class SignalDetails(BaseModel):
    entity_kind: Literal["business_signals"] = "business_signals"
    signal_type: str
    category: str
    published_at: UTC
    discovered_at: UTC
    last_seen: UTC
    expires_at: UTC | None
    project_status: str
    source_url: str | None
    freshness: SignalFreshness


class RequirementDetails(BaseModel):
    entity_kind: Literal["project_requirements"] = "project_requirements"
    category: str
    extraction_method: str
    relevance: Weight
    valid_from: UTC
    valid_to: UTC | None
    version_active: bool


class CapabilityDetails(BaseModel):
    entity_kind: Literal["company_capabilities"] = "company_capabilities"
    kind: str
    state: str
    last_verified: UTC


class CategoryDetails(BaseModel):
    entity_kind: Literal["product_categories"] = "product_categories"
    name: str


Details = Annotated[
    CompanyDetails | RecordDetails | ContactDetails | LocationDetails | ProductDetails |
    OrderDetails | SessionDetails | ActivityDetails | SignalDetails | RequirementDetails |
    CapabilityDetails | CategoryDetails,
    Field(discriminator="entity_kind"),
]


class NodeResponse(GraphReference):
    node: GraphNode
    details: Details
    source: GraphSource | None


class EvaluationReference(BaseModel):
    id: str
    evaluation_id: str | None
    score: float
    rank: int | None
    as_of: UTC
    recorded_at: UTC
    supplier_scope: Literal["legacy_single_supplier_unattributed"] | None


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    relationship_type: str
    directed: Literal[True] = True
    relationship_kind: Literal["observed", "suggested"] | None
    relationship_nature: Nature
    origin: Origin
    confidence: Weight | None
    confidence_status: ConfidenceState | None
    status: str | None
    first_seen: UTC | None
    last_seen: UTC | None
    valid_to: UTC | None
    temporal_state: Literal["applicable", "historical", "future"] | None
    freshness: SignalFreshness | None
    freshness_status: str | None
    eligible: bool | None
    requirement_version_active: bool | None
    explanation: str | None
    evidence_ids: list[str]
    unavailable_evidence_count: int
    evidence_note: str | None
    evidence_source: GraphSource | None
    recommendation: EvaluationReference | None


class EdgeResponse(GraphReference):
    edge: GraphEdge


class AppliedFilters(BaseModel):
    node_types: list[EntityKind] = Field(default_factory=list)
    relationship_types: list[str] = Field(default_factory=list)
    relationship_natures: list[Nature] = Field(default_factory=list)
    confidence_states: list[ConfidenceState] = Field(default_factory=list)
    lifecycle_states: list[str] = Field(default_factory=list)
    freshness_states: list[str] = Field(default_factory=list)
    min_confidence: Weight | None = None
    eligible: bool | None = None


class EntityLegend(BaseModel):
    entity_kind: EntityKind
    label: str
    available_count: int


class RelationshipLegend(BaseModel):
    relationship_type: str
    label: str
    relationship_nature: Nature
    origin: Origin
    available_count: int
    interpretation: str


class GraphLimits(BaseModel):
    default_depth: int = 1
    maximum_depth: int = 3
    default_max_nodes: int = 60
    maximum_nodes: int = 200
    default_max_edges: int = 120
    maximum_edges: int = 400
    account_collection_budget: int = 1000
    stored_edge_scan_budget: int = 10000
    evidence_budget: int = 10000


class FilterDefinition(BaseModel):
    parameter: str
    applies_to: str
    interpretation: str


class GraphMetadata(BaseModel):
    graph_type: Literal["MultiDiGraph"] = "MultiDiGraph"
    node_types: list[EntityLegend]
    relationship_types: list[RelationshipLegend]
    confidence_states: list[ConfidenceState]
    lifecycle_states: list[str]
    freshness_states: list[str]
    filters: list[FilterDefinition]
    limits: GraphLimits = Field(default_factory=GraphLimits)
    scope_node_count: int
    scope_edge_count: int
    counts_are: Literal["exact_within_permitted_account_projection"] = "exact_within_permitted_account_projection"
    scope_note: str
    temporal_note: str
    confidence_note: str = "Heuristic evidence weights, not calibrated probabilities. Unknown confidence remains null."
    unsupported_relationship_count: int


class MetadataResponse(GraphReference):
    root_node_id: str
    metadata: GraphMetadata


class Truncation(BaseModel):
    nodes_omitted: int
    edges_omitted: int
    node_limit_reached: bool
    edge_limit_reached: bool
    depth_limited: bool
    has_more: bool


class GraphResponse(GraphReference):
    root_node_id: str
    center_node_id: str
    depth: int
    max_nodes: int
    max_edges: int
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    applied_filters: AppliedFilters
    returned_node_count: int
    returned_edge_count: int
    available_node_count: int
    available_edge_count: int
    truncation: Truncation
    metadata: GraphMetadata
