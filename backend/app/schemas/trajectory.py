"""Typed public temporal allowlists; identifiers and paise are lossless strings."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from .account_intelligence import UTC, ActivitySummary, EventType, Page, Reference, Score, SignalFreshness, Weight
from .knowledge_graph import ConfidenceState, GraphEdge, GraphSource, Nature

DecimalID = Annotated[str, Field(pattern=r"^[1-9][0-9]{0,18}$")]
Paise = Annotated[str, Field(pattern=r"^-?[0-9]+$")]
EvaluationTiming = Literal["before_reference", "at_reference", "after_reference"]
EvaluationState = Literal["at_evaluation_cutoff", "historical_evaluation", "future_evaluation", "inactive", "unknown"]
EventKind = Literal[
    "purchase", "session_started", "view", "search", "enquiry", "add_to_cart", "download", "quote_request",
    "source_record_observed", "signal_published", "signal_discovered", "relationship_first_seen",
    "requirement_version_started", "requirement_version_closed", "opportunity_evaluation",
    "opportunity_revision", "suggested_customer_evaluation",
]
TimestampMeaning = Literal[
    "order_date", "started_at", "event_time", "observed_at", "published_at", "discovered_at",
    "first_seen", "valid_from", "valid_to", "evaluation_as_of", "recorded_at",
]


class TrajectoryReference(Reference):
    company_id: DecimalID


class TrajectoryCompany(BaseModel):
    id: DecimalID
    legal_name: str
    industry: str | None
    company_size: str | None
    status: str
    verification_status: str
    identity_confidence: Weight


class TrajectoryProduct(BaseModel):
    id: DecimalID
    sku: str
    name: str
    category: str


class TimeRange(BaseModel):
    minimum: UTC | None
    maximum: UTC | None


class EventTimes(BaseModel):
    business_event_at: UTC | None = None
    observed_at: UTC | None = None
    published_at: UTC | None = None
    discovered_at: UTC | None = None
    expires_at: UTC | None = None
    imported_at: UTC | None = None
    generated_at: UTC | None = None
    recorded_at: UTC | None = None
    evaluation_as_of: UTC | None = None
    first_seen: UTC | None = None
    last_seen: UTC | None = None
    valid_from: UTC | None = None
    valid_to: UTC | None = None
    started_at: UTC | None = None
    ended_at: UTC | None = None


class EvidenceAvailability(BaseModel):
    evidence_ids: list[DecimalID]
    inspectable_count: int
    unavailable_count: int
    omitted_inspectable_count: int
    note: str | None


class TrajectoryGraphReference(BaseModel):
    node_id: str | None
    edge_id: str | None
    interpretation: str = "Resolves in the existing account graph at this same company/reference; not a historical graph snapshot."


class EntityReference(BaseModel):
    kind: Literal["orders", "sessions", "activity_events", "company_records", "business_signals",
                  "project_requirements", "graph_edges", "opportunities", "opportunity_revisions"]
    id: DecimalID


class PurchaseEventDetails(BaseModel):
    kind: Literal["purchase"] = "purchase"
    order_number: str
    total_paise: Paise
    currency: str
    seller_company_id: DecimalID | None


class SessionEventDetails(BaseModel):
    kind: Literal["session"] = "session"
    resolution_status: str


class ActivityEventDetails(BaseModel):
    kind: Literal["activity"] = "activity"
    event_type: EventType
    product: TrajectoryProduct | None


class SourceRecordEventDetails(BaseModel):
    kind: Literal["source_record"] = "source_record"
    link_confidence_status: ConfidenceState
    link_method: str


class SignalEventDetails(BaseModel):
    kind: Literal["signal"] = "signal"
    signal_type: str
    project_status: str
    freshness: SignalFreshness


class RelationshipEventDetails(BaseModel):
    kind: Literal["relationship"] = "relationship"
    relationship_type: str
    source_node_id: str
    target_node_id: str
    relationship_kind: Literal["observed", "suggested"] | None
    confidence_status: ConfidenceState | None
    temporal_state: Literal["applicable", "historical", "future"] | None
    freshness_status: str | None
    eligible: bool | None


class RequirementEventDetails(BaseModel):
    kind: Literal["requirement"] = "requirement"
    signal_id: DecimalID
    category: str
    extraction_method: str
    relevance: Weight
    version_active_at_reference: bool


class EvaluationEventDetails(BaseModel):
    kind: Literal["product_opportunity"] = "product_opportunity"
    product: TrajectoryProduct
    score: Score
    evaluation_state: EvaluationState
    evaluation_timing: EvaluationTiming | None = None
    supplier_scope: Literal["legacy_single_supplier_unattributed"] = "legacy_single_supplier_unattributed"


class RevisionEventDetails(BaseModel):
    kind: Literal["opportunity_revision"] = "opportunity_revision"
    opportunity_id: DecimalID
    product: TrajectoryProduct | None
    score: Score | None
    evaluation_state: EvaluationState
    evaluation_timing: EvaluationTiming | None = None


class SuggestionEventDetails(BaseModel):
    kind: Literal["suggested_customer"] = "suggested_customer"
    evaluation_id: DecimalID | None
    recommendation_id: DecimalID | None
    source_node_id: str
    target_node_id: str
    score: Score | None
    rank: int | None
    evaluation_state: EvaluationState
    evaluation_timing: EvaluationTiming | None = None


EventDetails = Annotated[
    PurchaseEventDetails | SessionEventDetails | ActivityEventDetails | SourceRecordEventDetails |
    SignalEventDetails | RelationshipEventDetails | RequirementEventDetails | EvaluationEventDetails |
    RevisionEventDetails | SuggestionEventDetails,
    Field(discriminator="kind"),
]


class TimelineItem(BaseModel):
    id: str
    event_kind: EventKind
    title: str
    entity: EntityReference
    occurred_at: UTC
    timestamp_meaning: TimestampMeaning
    times: EventTimes
    nature: Nature
    stored_status: str | None
    verification_status: str | None
    confidence: Weight | None
    confidence_basis: Literal["record", "session_resolution", "stored_relationship", "stored_evaluation"] | None
    source: GraphSource | None
    evidence: EvidenceAvailability
    graph: TrajectoryGraphReference | None
    workspace_section: Literal["brief", "purchases", "activity", "signals", "identity", "opportunities", "evidence"] | None
    details: EventDetails


class TimelineFilters(BaseModel):
    from_time: UTC | None
    to_time: UTC
    event_kinds: list[EventKind]


class TimelineResponse(TrajectoryReference):
    timeline: Page[TimelineItem]
    applied_filters: TimelineFilters
    ordering: Literal["occurred_at_desc_event_kind_asc_id_asc"] = "occurred_at_desc_event_kind_asc_id_asc"
    interpretation: str = "Primary timestamps are cut off at as_of. Evaluation cutoffs and recording times are labelled separately. Related records can describe overlapping observations; this is not a count of distinct business actions."


class StateCount(BaseModel):
    state: str
    count: int


class TrajectoryPurchaseBucket(BaseModel):
    currency: str
    seller_company_id: DecimalID | None
    completed_order_count: int
    completed_value_paise: Paise


class TrajectoryPurchaseSummary(BaseModel):
    order_count: int
    completed_order_count: int
    completed_value_paise: Paise | None
    currency: str | None
    most_recent_completed_purchase: UTC | None
    by_supplier_and_currency: list[TrajectoryPurchaseBucket]
    monetary_unit: Literal["paise"] = "paise"
    interpretation: str = "Only paid/fulfilled orders contribute completed value. Unknown sellers remain null; mixed currencies are never summed. Latest trusted identity links determine attribution."


class RecentActivity(BaseModel):
    window_days: int
    window_from: UTC
    window_to: UTC
    summary: ActivitySummary
    interpretation: str = "An inclusive caller-selected observation window, not a policy defining current demand or purchase intent."


class TemporalCoverage(BaseModel):
    timeline_primary_time_range: TimeRange
    observed_event_time_range: TimeRange
    recording_time_range: TimeRange
    evaluation_time_range: TimeRange
    recording_note: str = "Recording range uses source-record imports, retained opportunity revision recordings, and stored suggestion evaluation recording times. Generation time remains separately labelled. Latest stored evaluation history can extend beyond as_of."


class PastPerspective(BaseModel):
    purchases: TrajectoryPurchaseSummary
    activity: ActivitySummary
    timeline_item_count: int
    retained_revision_recording_events: int


class PresentPerspective(BaseModel):
    recent_activity: RecentActivity
    signal_count: int
    signal_freshness_counts: list[StateCount]
    eligible_signal_count: int
    requirement_version_count: int
    active_requirement_version_count: int
    relationship_nature_counts: list[StateCount]


class FuturePerspective(BaseModel):
    stored_product_opportunity_count: int
    product_opportunity_evaluation_states: list[StateCount]
    stored_revision_count: int
    stored_suggested_customer_count: int
    suggested_customer_evaluation_states: list[StateCount]
    stored_project_product_match_count: int
    eligible_project_product_match_count: int
    interpretation: str = "Stored prospective inferences, not verified future events, forecasts, purchase probabilities or projected revenue. No evaluations were generated or refreshed."


class TrajectoryOverviewResponse(TrajectoryReference):
    company: TrajectoryCompany
    coverage: TemporalCoverage
    past: PastPerspective
    present: PresentPerspective
    future: FuturePerspective
    evidence: EvidenceAvailability
    interpretation: str = "Past, Present and Future are complementary perspectives. The same order, signal or stored inference can contribute to several views; do not add their counts as independent business actions. Present means the selected reference."
    limitations: list[str]


class ObservationStamp(BaseModel):
    evidence_id: DecimalID
    observed_at: UTC
    first_seen: UTC
    last_seen: UTC
    verification_status: str
    source: GraphSource


class SignalLifecycleItem(BaseModel):
    id: DecimalID
    title: str
    signal_type: str
    category: str
    association: Literal["direct", "observed_project_relationship"]
    published_at: UTC
    discovered_at: UTC
    last_seen: UTC
    expires_at: UTC | None
    stored_status: str
    project_status: str
    confidence: Weight
    relevance: Weight
    verification_status: str | None
    freshness: SignalFreshness
    source: GraphSource
    evidence: EvidenceAvailability
    observations: list[ObservationStamp]
    observations_omitted: int
    requirement_version_count: int
    graph: TrajectoryGraphReference | None
    lifecycle_transition_history_available: Literal[False] = False
    lifecycle_note: str = "Latest stored lifecycle and observation stamps only. Observation dates are not proven status-transition dates; no complete lifecycle transition history is persisted."


class TrajectoryRequirementMatch(BaseModel):
    id: DecimalID
    product: TrajectoryProduct
    relevance: Weight
    created_at: UTC
    stored_explanation: str | None
    relationship_confidence_status: ConfidenceState | None
    eligible: bool
    evidence: EvidenceAvailability
    graph: TrajectoryGraphReference | None


class RequirementVersionItem(BaseModel):
    id: DecimalID
    signal_id: DecimalID
    category: str
    extraction_method: str
    relevance: Weight
    valid_from: UTC
    valid_to: UTC | None
    version_active_at_reference: bool
    closed_in_latest_store: bool
    evidence: EvidenceAvailability
    graph: TrajectoryGraphReference | None
    matches: list[TrajectoryRequirementMatch]
    matches_total: int
    matches_omitted: int
    interpretation: str = "Stored extracted version and category matches, not confirmed technical compatibility. Validity endpoints describe the persisted extraction version, not invented project lifecycle transitions."


class SignalLifecycleResponse(TrajectoryReference):
    signals: Page[SignalLifecycleItem]
    requirements: Page[RequirementVersionItem]
    signal_id: DecimalID | None


class StoredAction(BaseModel):
    id: DecimalID
    action: str
    status: str


class StoredComponents(BaseModel):
    history: Weight | None = None
    browsing: Weight | None = None
    external: Weight | None = None
    peers: Weight | None = None
    project: Weight | None = None


class OpportunityEvolutionItem(BaseModel):
    id: DecimalID
    product: TrajectoryProduct
    evaluation_as_of: UTC
    generated_at: UTC
    generated_after_reference: bool
    score: Score
    confidence: Weight
    category: str
    stored_status: str
    evaluation_state: EvaluationState
    evaluation_timing: EvaluationTiming | None = None
    is_product_gap: bool
    reasons: list[str]
    reasons_omitted: int
    components: StoredComponents
    sales_action: StoredAction | None
    evidence: EvidenceAvailability
    revision_count: int
    graph: TrajectoryGraphReference | None
    supplier_company_id: None = None
    supplier_scope: Literal["legacy_single_supplier_unattributed"] = "legacy_single_supplier_unattributed"
    header_semantics: str = "Latest stored header, not the header as known at the selected reference. Catalogue ownership does not establish its historical supplier attribution."


class TrajectoryOpportunityRevision(BaseModel):
    id: DecimalID
    opportunity_id: DecimalID
    product: TrajectoryProduct | None
    current_product: TrajectoryProduct
    product_note: str = "Product identity comes from the retained payload only when available within the permitted catalogue. Product attributes are latest stored values. Missing/inaccessible historical identity remains null; current_product separately describes the latest header."
    evaluation_as_of: UTC
    recorded_at: UTC
    recorded_after_reference: bool
    generated_at: UTC | None
    score: Score | None
    confidence: Weight | None
    category: str | None
    stored_status: str | None
    evaluation_state: EvaluationState
    evaluation_timing: EvaluationTiming | None = None
    is_product_gap: bool | None
    reasons: list[str] | None
    reasons_omitted: int | None
    components: StoredComponents
    sales_action: StoredAction | None
    evidence: EvidenceAvailability
    supplier_company_id: None = None
    supplier_scope: Literal["legacy_single_supplier_unattributed"] = "legacy_single_supplier_unattributed"
    snapshot_note: str = "A retained snapshot. Several recordings can share one evaluation cutoff. Missing historical fields stay null. No score delta, interpolation or forecasting is inferred."


class SuggestedCustomerEvaluation(BaseModel):
    relationship: GraphEdge
    related_company: TrajectoryCompany
    interpretation: str = "An existing stored Pathfinder suggestion in this account's permitted graph, never an observed customer. Restricted provenance is not widened."


class OpportunityEvolutionResponse(TrajectoryReference):
    opportunities: Page[OpportunityEvolutionItem]
    revisions: Page[TrajectoryOpportunityRevision]
    suggested_customers: Page[SuggestedCustomerEvaluation]
    opportunity_id: DecimalID | None
    evaluation_states: list[EvaluationState]
    revision_order: Literal["evaluation_as_of_desc_recorded_at_desc_id_desc"] = "evaluation_as_of_desc_recorded_at_desc_id_desc"
    interpretation: str = "These are independently paginated latest stored headers, retained recordings and supplier-scoped stored suggestions. They may include evaluations or recording dates after as_of, explicitly classified; this is not an as-known-then reconstruction. Scores rank stored inferences and are not probabilities."


class TimelineKindMetadata(BaseModel):
    event_kind: EventKind
    label: str
    timestamp_meaning: TimestampMeaning
    applicable_count: int


class TrajectoryLimits(BaseModel):
    default_page_size: int = 20
    maximum_page_size: int = 100
    maximum_page: int = 2_147_483_647
    default_recent_days: int = 30
    minimum_recent_days: int = 1
    maximum_recent_days: int = 365
    minimum_query_time: UTC = Field(default="1990-01-01T00:00:00Z", validate_default=True)
    maximum_query_time: UTC = Field(default="2100-12-31T23:59:59Z", validate_default=True)
    maximum_account_collection: int = 1000
    maximum_relevant_edges: int = 10000
    maximum_evidence_work: int = 10000
    maximum_timeline_items: int = 20000
    maximum_revision_payload_bytes: int = 64000
    maximum_account_revision_payload_bytes: int = 2000000
    maximum_evidence_preview: int = 50
    maximum_observation_preview: int = 20
    maximum_match_preview: int = 20
    maximum_reason_preview: int = 20


class TemporalFilterMetadata(BaseModel):
    parameter: str
    applies_to: str
    interpretation: str


class TrajectoryMetadataResponse(TrajectoryReference):
    coverage: TemporalCoverage
    event_kinds: list[TimelineKindMetadata]
    evaluation_states: list[EvaluationState]
    filters: list[TemporalFilterMetadata]
    limits: TrajectoryLimits
    graph_api: str
    graph_note: str
    evidence_api: str
    evidence_note: str
    as_known_then_reconstruction: Literal[False] = False
    comparison_supported: Literal[False] = False
    comparison_note: str = "A cross-reference comparison endpoint is deferred. Event availability could be compared, but complete historical states and uniform historical scoring-method versions are not persisted. No score change is advertised as a probability change."
    limitations: list[str]
