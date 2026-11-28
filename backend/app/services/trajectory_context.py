"""Bounded request-local access to existing account, graph and temporal records."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
from functools import cached_property
from math import isfinite

from fastapi import HTTPException
from sqlalchemy import LargeBinary, cast, func, select

from nextrace import models as m
from nextrace.projects import project_matches

from ..schemas import trajectory as t
from .account_context import AccountContext
from .graph_nodes import source_info
from .graph_projection import GraphProjection, evaluation_state

LIMITS = t.TrajectoryLimits()
LIMITATIONS = [
    "Event cutoffs do not reconstruct what was known then. Canonical identity, catalogue, profile, signal content, lifecycle and source availability are latest stored knowledge.",
    "Additional observation/import/recording/confirmation/validity timestamps can be later than the reference. They are not substituted for business event dates.",
    "Signal lifecycle transitions are not fully versioned. Requirement validity and retained recommendation snapshots are the historical versions actually persisted.",
    "Current stored opportunity headers and retained evaluation history can include future cutoffs or recordings; these are labelled, not forecasts.",
    "Zero or missing stored observations do not establish absence of business activity. Category matches are not verified technical compatibility.",
    "Weights and stored ranking scores are not calibrated probabilities. Legacy product recommendations remain supplier unattributed.",
]
EVENTS = {
    "purchase": ("Order recorded", "order_date"),
    "session_started": ("Browsing session started", "started_at"),
    "view": ("Product view", "event_time"),
    "search": ("Search", "event_time"),
    "enquiry": ("Enquiry", "event_time"),
    "add_to_cart": ("Added to cart", "event_time"),
    "download": ("Download", "event_time"),
    "quote_request": ("Quote request", "event_time"),
    "source_record_observed": ("Source identity record observed", "observed_at"),
    "signal_published": ("Signal publication", "published_at"),
    "signal_discovered": ("Signal discovery", "discovered_at"),
    "relationship_first_seen": ("Stored relationship first observation", "first_seen"),
    "requirement_version_started": ("Extracted requirement version begins", "valid_from"),
    "requirement_version_closed": ("Extracted requirement version closes", "valid_to"),
    "opportunity_evaluation": ("Latest stored product evaluation cutoff", "evaluation_as_of"),
    "opportunity_revision": ("Opportunity snapshot retained", "recorded_at"),
    "suggested_customer_evaluation": ("Stored suggested-customer evaluation cutoff", "evaluation_as_of"),
}
EVALUATION_STATES = ["at_evaluation_cutoff", "historical_evaluation", "future_evaluation", "inactive", "unknown"]


def date(value: str | datetime | None) -> datetime | None:
    if value is None:
        return None
    try:
        result = datetime.fromisoformat(value) if isinstance(value, str) else value
        if result.tzinfo is None or result.utcoffset() is None:
            raise ValueError()
        return result.astimezone(timezone.utc)
    except (ValueError, OverflowError, TypeError):
        raise HTTPException(503, "Stored trajectory dates cannot be read safely") from None


def number(value, maximum=1):
    return value if type(value) in (int, float) and isfinite(value) and 0 <= value <= maximum else None


def text(value):
    return value if isinstance(value, str) else None


def reason_preview(value):
    reasons = [item for item in value if isinstance(item, str)] if isinstance(value, list) else []
    return reasons[:LIMITS.maximum_reason_preview], max(0, len(reasons) - LIMITS.maximum_reason_preview)


def components(value):
    value = value if isinstance(value, dict) else {}
    return t.StoredComponents(**{key: number(value.get(key)) for key in t.StoredComponents.model_fields})


def state(as_of, reference, status):
    return "unknown" if status is None else evaluation_state(as_of, reference, status == "inferred")


def timing(value, reference):
    value = date(value)
    return "before_reference" if value < reference else "after_reference" if value > reference else "at_reference"


def counts(values):
    return [t.StateCount(state=key, count=count) for key, count in sorted(Counter(values).items())]


def time_range(values):
    values = [date(value) for value in values if value is not None]
    return t.TimeRange(minimum=min(values, default=None), maximum=max(values, default=None))


def descending(items, *keys):
    # Stable multi-pass ordering avoids floating timestamp conversion or ID rounding.
    result = list(items)
    for key in reversed(keys):
        result.sort(key=key, reverse=True)
    return result


class TrajectoryData:
    def __init__(self, context: AccountContext):
        self.c = context
        self.s = context.s
        # Reuses the graph's account collection/evidence/work guards and exact
        # root-connected inspection membership; it does not build another graph API.
        condition = m.OpportunityRevision.opportunity_id.in_(select(m.Opportunity.id).where(m.Opportunity.company_id == context.id))
        size = func.length(cast(m.OpportunityRevision.payload, LargeBinary))
        largest, total = self.s.execute(select(func.max(size), func.sum(size)).where(condition)).one()
        if (largest or 0) > LIMITS.maximum_revision_payload_bytes or (total or 0) > LIMITS.maximum_account_revision_payload_bytes:
            raise HTTPException(503, "Account trajectory exceeds the supported revision payload budget")
        self.projection = GraphProjection(context)

    @property
    def reference(self):
        return {**self.c.reference, "company_id": str(self.c.id)}

    def source(self, identifier):
        return source_info(self.projection.sources.get(identifier))

    def company(self, row=None):
        row = self.c.company if row is None else row
        return t.TrajectoryCompany(id=str(row.id), legal_name=row.legal_name, industry=row.industry,
            company_size=row.company_size, status=row.status, verification_status=row.verification_status,
            identity_confidence=row.identity_confidence)

    def product(self, identifier):
        if identifier is None:
            return None
        entry = self.projection.rows.get(identifier)
        if entry is None or entry[0] != "products":
            raise HTTPException(503, "Stored trajectory product cannot be read safely")
        row = entry[1]
        return t.TrajectoryProduct(id=str(row.id), sku=row.sku, name=row.name, category=row.category)

    def graph(self, node=None, edge=None):
        node_id = f"entity:{node}" if node in self.projection.graph else None
        edge_id = edge if edge in self.projection.edges else None
        return t.TrajectoryGraphReference(node_id=node_id, edge_id=edge_id) if node_id or edge_id else None

    def evidence(self, identifiers, additional_unavailable=0):
        identifiers = set(identifiers)
        visible = self.c.refs(identifiers)
        unavailable = len(identifiers - set(visible)) + additional_unavailable
        omitted = max(0, len(visible) - LIMITS.maximum_evidence_preview)
        notes = []
        if unavailable:
            notes.append("Some stored evidence is unavailable in this account/reference provenance scope.")
        if omitted:
            notes.append("Inspectable references are a bounded preview; use the existing account evidence interface.")
        return t.EvidenceAvailability(evidence_ids=[str(key) for key in visible[:LIMITS.maximum_evidence_preview]],
            inspectable_count=len(visible), unavailable_count=unavailable, omitted_inspectable_count=omitted,
            note=" ".join(notes) or None)

    def edge_evidence(self, edge):
        return self.evidence([int(key) for key in edge.evidence_ids], edge.unavailable_evidence_count)

    def entity_evidence(self, identifier):
        return self.evidence(self.projection.entity_evidence.get(identifier, []))

    def verification(self, evidence):
        if evidence.omitted_inspectable_count:
            return None
        values = {self.c.evidence_rows[int(key)].verification_status for key in evidence.evidence_ids}
        return next(iter(values)) if len(values) == 1 else "mixed" if values else None

    @cached_property
    def record_rows(self):
        return [self.projection.rows[key][1] for key in sorted(self.c.links)]

    @cached_property
    def revisions(self):
        ids = [row.id for row in self.c.opportunities]
        condition = m.OpportunityRevision.opportunity_id.in_(ids)
        return list(self.s.scalars(select(m.OpportunityRevision).where(condition).order_by(m.OpportunityRevision.id)))

    @cached_property
    def opportunity_links(self):
        result = defaultdict(list)
        for row in self.s.scalars(select(m.OpportunityEvidence).where(
            m.OpportunityEvidence.opportunity_id.in_([row.id for row in self.c.opportunities]))):
            result[row.opportunity_id].append(row.evidence_id)
        return result

    @cached_property
    def actions(self):
        return {row.opportunity_id: row for row in self.s.scalars(select(m.SalesAction).where(
            m.SalesAction.opportunity_id.in_([row.id for row in self.c.opportunities])))}

    @cached_property
    def matches(self):
        return list(self.s.scalars(select(m.RequirementProductMatch).where(
            m.RequirementProductMatch.requirement_id.in_([row.id for row in self.c.requirements])
        ).order_by(m.RequirementProductMatch.id)))

    @cached_property
    def project_evaluations(self):
        return {(row["requirement_id"], row["product_id"]): row
            for row in project_matches(self.s, self.c.id, self.c.cutoff, include_inactive=True)}

    @cached_property
    def suggestions(self):
        return [edge for edge in self.projection.edges.values() if edge.relationship_type == "SUGGESTED_CUSTOMER"]

    def requirement_active(self, row):
        return date(row.valid_from) <= self.c.time and (row.valid_to is None or date(row.valid_to) > self.c.time)
