"""Legend semantics from existing graph writers; no layout or scoring policy."""

from ..schemas import knowledge_graph as g

ENTITY_LABELS = {
    "companies": "Company", "company_records": "Source identity record",
    "contacts": "Business contact (minimal)", "locations": "Business location",
    "orders": "Order", "sessions": "Browsing session (minimal)",
    "activity_events": "Observed activity", "business_signals": "Business signal / project",
    "project_requirements": "Extracted project requirement", "company_capabilities": "Company capability",
    "products": "Product", "product_categories": "Product category",
}

# Keep persisted relationship_kind separate: original rule writers store several
# inferred identity/project relations with relationship_kind='observed'.
RELATIONSHIPS = {
    "COMPANY_HAS_RECORD": ("Has source record", "observed", "Stored canonical/source link; not a fresh identity decision."),
    "COMPANY_HAS_CONTACT": ("Has business contact", "observed", "Minimal contact node; no email, phone or personal name."),
    "COMPANY_LOCATED_AT": ("Located at", "observed", "Stored source-attributed business location."),
    "COMPANY_PLACED_ORDER": ("Placed order", "observed", "Stored order attribution; order status remains separate from completion."),
    "CUSTOMER_OF": ("Customer of", "observed", "Stored directed commercial relationship; parallel order provenance remains distinct."),
    "ORDER_CONTAINS_PRODUCT": ("Order contains product", "observed", "Stored order/product relationship."),
    "COMPANY_HAS_SESSION": ("Has browsing session", "observed", "Observed session; no private device/network data."),
    "SESSION_HAS_EVENT": ("Session contains event", "observed", "Observed event within a scoped session."),
    "COMPANY_INTERESTED_IN_PRODUCT": ("Observed product engagement", "observed", "Observed engagement, not guaranteed buying intent."),
    "COMPANY_HAS_SIGNAL": ("Has business signal", "observed", "Observation of a signal; freshness and eligibility are independent."),
    "COMPANY_ASSOCIATED_WITH_PROJECT": ("Associated with project", "observed", "Explicit stored project association under the existing account policy."),
    "IDENTITY_CANDIDATE": ("Identity match candidate", "inferred", "Stored identity inference; rejected/uncertain candidates are not aliases."),
    "SIGNAL_HAS_REQUIREMENT": ("Has extracted requirement", "inferred", "Stored deterministic extraction, not a confirmed specification."),
    "REQUIREMENT_MATCHES_PRODUCT": ("Requirement matches product category", "inferred", "Stored category match; confirm technical suitability, quantity and budget."),
    "COMPANY_HAS_CAPABILITY": ("Has capability record", "observed", "Stored capability observation; denied/conflicting states remain visible."),
    "OFFERS_PRODUCT": ("Offers product", "observed", "Stored catalogue ownership; not historical recommendation supplier attribution."),
    "PRODUCT_IN_CATEGORY": ("Product in category", "observed", "Persisted category relationship, including its recorded lifecycle."),
    "SUGGESTED_CUSTOMER": ("Suggested customer", "inferred", "Stored Pathfinder suggestion; never an observed CUSTOMER_OF relationship."),
    "STORED_OPPORTUNITY": ("Stored product opportunity", "inferred", "Projection of an existing legacy opportunity row; supplier unattributed; score is not a probability."),
    "ACTIVITY_REFERENCES_PRODUCT": ("Activity references product", "structural", "Projection of activity_events.product_id; no invented confidence or relationship evidence."),
}

FRESHNESS_STATES = ["active", "conflicting", "expired", "stale", "completed", "not_yet_observed",
                    "at_evaluation_cutoff", "historical_evaluation", "future_evaluation", "inactive"]
SCOPE_NOTE = ("Fixed account allowlist, not global traversal. Related companies are public summary leaves. "
              "Shared products, categories and evidence never recruit other accounts or their private records. "
              "Only the root-connected permitted projection is inspectable. Local MVP: no production authentication or tenant authorization.")
TEMPORAL_NOTE = ("Observed edge first_seen and applicable entity event dates are cut off at as_of. Ended relationships "
                 "remain historical. Stored evaluation headers remain visible with their relative cutoff classification. "
                 "Identity, lifecycle and catalogue knowledge are latest stored values, not a historical graph snapshot.")
FILTERS = [
    g.FilterDefinition(parameter="node_types", applies_to="Nodes before traversal", interpretation="Only allowed kinds can connect paths; the focal company is always retained."),
    g.FilterDefinition(parameter="relationship_types", applies_to="Edges before traversal", interpretation="Exact persisted or explicitly documented projection types; repeated parameters form a union."),
    g.FilterDefinition(parameter="relationship_natures", applies_to="Edges before traversal", interpretation="Observed, inferred or structural semantics; does not overwrite stored relationship_kind."),
    g.FilterDefinition(parameter="min_confidence", applies_to="Edges before traversal", interpretation="Unknown weights are excluded when a threshold is supplied, even if zero. No unknown weight is assigned zero."),
    g.FilterDefinition(parameter="confidence_states", applies_to="Edges before traversal", interpretation="Exact stored states; unknown/null states are excluded when filtering."),
    g.FilterDefinition(parameter="lifecycle_states", applies_to="Edges before traversal", interpretation="Actual stored statuses present in this scoped projection; metadata lists valid values."),
    g.FilterDefinition(parameter="freshness_states", applies_to="Edges before traversal", interpretation="Only signal/requirement or evaluation rules have freshness. Null/undefined freshness is excluded."),
    g.FilterDefinition(parameter="eligible", applies_to="Signal/requirement edges before traversal", interpretation="Signal freshness, requirement version, edge validity/lifecycle and rejection state apply together; unknown eligibility is excluded."),
]
