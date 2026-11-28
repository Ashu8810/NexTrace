"""Request-local, account-scoped MultiDiGraph over stored rows. No mutations."""

from collections import defaultdict
from datetime import datetime

import networkx as nx
from fastapi import HTTPException
from sqlalchemy import func, or_, select

from nextrace import models as m
from nextrace.freshness import signal_state

from ..schemas import knowledge_graph as g
from .account_context import AccountContext
from .account_service import PUBLIC_EVIDENCE_ATTRIBUTES
from .graph_nodes import node_id, source_info
from .graph_semantics import RELATIONSHIPS

COLLECTION_BUDGET = 1000
EDGE_BUDGET = 10000
EVIDENCE_BUDGET = 10000


class GraphProjection:
    def __init__(self, context: AccountContext):
        self.context = context
        self.s = context.s
        self.rows: dict[int, tuple[str, object]] = {}
        self.edges: dict[str, g.GraphEdge] = {}
        self.graph = nx.MultiDiGraph()
        self.unsupported_count = 0
        self._guard_account()
        self._collect_rows()
        self._collect_evidence()
        self._collect_edges()
        # Membership is independent of requested depth/filters, but never extends
        # beyond the fixed account allowlist. Disconnected records are not guessed.
        component = nx.node_connected_component(self.graph.to_undirected(as_view=True), context.id)
        self.graph = self.graph.subgraph(component).copy()
        self.edges = {key: value for key, value in self.edges.items()
                      if int(value.source.split(":")[1]) in component and int(value.target.split(":")[1]) in component}

    def _guard(self, model, condition, budget=COLLECTION_BUDGET):
        count = self.s.scalar(select(func.count()).select_from(model).where(condition))
        if count > budget:
            raise HTTPException(503, "Account graph exceeds the supported projection budget")

    def _load(self, model, condition):
        self._guard(model, condition)
        return list(self.s.scalars(select(model).where(condition).order_by(model.id)))

    def _guard_account(self):
        cid = self.context.id
        records = select(m.RecordLink.record_id).where(m.RecordLink.company_id == cid)
        sessions = select(m.WebSession.id).where(m.WebSession.company_id == cid)
        opportunities = select(m.Opportunity.id).where(m.Opportunity.company_id == cid)
        for model in (m.RecordLink, m.Contact, m.Location, m.CompanyCapability, m.WebSession,
                      m.BusinessSignal, m.Opportunity, m.CompanyRole, m.CompanyOffering):
            self._guard(model, model.company_id == cid)
        self._guard(m.Order, m.Order.record_id.in_(records))
        self._guard(m.ActivityEvent, m.ActivityEvent.session_id.in_(sessions))
        self._guard(m.IdentityMatch, or_(m.IdentityMatch.record_a.in_(records), m.IdentityMatch.record_b.in_(records)))
        self._guard(m.OpportunityRevision, m.OpportunityRevision.opportunity_id.in_(opportunities))
        self._guard(m.GraphEdge, or_(m.GraphEdge.source_entity_id == cid, m.GraphEdge.target_entity_id == cid), EDGE_BUDGET)

    def _add_rows(self, model, rows):
        if len(rows) > COLLECTION_BUDGET:
            raise HTTPException(503, "Account graph exceeds the supported projection budget")
        for row in rows:
            self.rows[row.id] = (model.__tablename__, row)

    def _collect_rows(self):
        c = self.context
        self._add_rows(m.Company, [c.company])
        self._add_rows(m.CompanyRecord, self._load(m.CompanyRecord, m.CompanyRecord.id.in_(c.links)))
        candidates = {key for match in c.matches if match.status != "rejected"
                      for key in (match.record_a, match.record_b) if key not in c.links}
        # A match with another account's linked record does not authorize its identity.
        self._add_rows(m.CompanyRecord, self._load(m.CompanyRecord,
            m.CompanyRecord.id.in_(candidates) & ~m.CompanyRecord.id.in_(select(m.RecordLink.record_id))))
        self._add_rows(m.Contact, self._load(m.Contact, m.Contact.company_id == c.id))
        self._add_rows(m.Location, self._load(m.Location, (m.Location.company_id == c.id) & (m.Location.observed_at <= c.cutoff)))
        self._add_rows(m.CompanyCapability, self._load(m.CompanyCapability,
            (m.CompanyCapability.company_id == c.id) & (m.CompanyCapability.last_verified <= c.cutoff)))
        self._add_rows(m.Order, c.orders)
        self._add_rows(m.WebSession, c.sessions)
        self._add_rows(m.ActivityEvent, c.events)
        self._add_rows(m.BusinessSignal, c.signals)
        self._guard(m.ProjectRequirement, m.ProjectRequirement.signal_id.in_([row.id for row in c.signals]))
        self._add_rows(m.ProjectRequirement, c.requirements)
        requirement_ids = [row.id for row in c.requirements]
        self._guard(m.RequirementProductMatch, m.RequirementProductMatch.requirement_id.in_(requirement_ids))
        matches = list(self.s.scalars(select(m.RequirementProductMatch).where(
            m.RequirementProductMatch.requirement_id.in_(requirement_ids))))
        self._guard(m.OrderItem, m.OrderItem.order_id.in_([row.id for row in c.orders]))
        products = set(self.s.scalars(select(m.OrderItem.product_id).where(m.OrderItem.order_id.in_([row.id for row in c.orders]))))
        products.update(row.product_id for row in c.events if row.product_id is not None)
        products.update(row.product_id for row in matches)
        products.update(row.product_id for row in c.opportunities)
        products.update(self.s.scalars(select(m.CompanyOffering.product_id).where(m.CompanyOffering.company_id == c.id)))
        product_rows = self._load(m.Product, m.Product.id.in_(products))
        self._add_rows(m.Product, product_rows)
        self._add_rows(m.ProductCategory, self._load(m.ProductCategory,
            m.ProductCategory.id.in_([row.category_id for row in product_rows if row.category_id is not None])))
        # Only explicitly connected companies are recruited, and remain leaves.
        direct = list(self.s.scalars(select(m.GraphEdge).where(
            or_(m.GraphEdge.source_entity_id == c.id, m.GraphEdge.target_entity_id == c.id),
            m.GraphEdge.relationship_type.in_(("CUSTOMER_OF", "SUGGESTED_CUSTOMER")),
            or_(m.GraphEdge.relationship_kind == "suggested", func.julianday(m.GraphEdge.first_seen) <= func.julianday(c.cutoff)))))
        peers = {key for edge in direct for key in (edge.source_entity_id, edge.target_entity_id) if key != c.id}
        self._add_rows(m.Company, self._load(m.Company, m.Company.id.in_(peers)))

    def _collect_evidence(self):
        c = self.context
        owned = c.owned_entities
        self._guard(m.Evidence, m.Evidence.entity_id.in_(owned), EVIDENCE_BUDGET)
        self._guard(m.GraphEdge, or_(m.GraphEdge.source_entity_id.in_(owned), m.GraphEdge.target_entity_id.in_(owned)), EDGE_BUDGET)
        self._guard(m.IdentityMatchEvidence, m.IdentityMatchEvidence.match_id.in_([row.id for row in c.matches]), EVIDENCE_BUDGET)
        self._guard(m.OpportunityEvidence, m.OpportunityEvidence.opportunity_id.in_([row.id for row in c.opportunities]), EVIDENCE_BUDGET)
        if len(c.evidence_contexts) > EVIDENCE_BUDGET:
            raise HTTPException(503, "Account graph exceeds the supported projection budget")
        self.entity_evidence = defaultdict(list)
        for evidence in sorted(c.evidence_rows.values(), key=lambda row: row.id):
            self.entity_evidence[evidence.entity_id].append(evidence.id)
        source_ids = {row.source_id for row in c.evidence_rows.values()}
        source_ids.update(getattr(row, "source_id", None) for _, row in self.rows.values())
        self.sources = {row.id: row for row in self.s.scalars(select(m.Source).where(m.Source.id.in_(source_ids - {None})))}
        self.evidence_kinds = dict(self.s.execute(select(m.Entity.id, m.Entity.kind).where(
            m.Entity.id.in_(self.entity_evidence))).all())
        self.signal_states = {row.id: signal_state(row, self.sources[row.source_id], c.cutoff) for row in c.signals}

    def _evidence(self, ids):
        visible = self.context.refs(ids)
        unavailable = len(set(ids) - set(visible))
        explanation = None
        source = None
        if len(visible) == 1:
            evidence = self.context.evidence_rows[visible[0]]
            source = source_info(self.sources.get(evidence.source_id))
            # Reuse Phase 2A's exact public attribute/kind redaction allowlist.
            if evidence.attribute_name in PUBLIC_EVIDENCE_ATTRIBUTES and self.evidence_kinds[evidence.entity_id] not in ("contacts", "sessions"):
                explanation = evidence.supporting_text
        return dict(evidence_ids=[str(key) for key in visible], unavailable_evidence_count=unavailable,
                    evidence_note="Some stored evidence is unavailable in this account/reference provenance scope." if unavailable else None,
                    explanation=explanation, evidence_source=source)

    def _signal_for(self, a, b):
        requirement = None
        signal = None
        for key in (a, b):
            kind, row = self.rows[key]
            if kind == "project_requirements":
                requirement = row
                signal = self.rows[row.signal_id][1]
            elif kind == "business_signals":
                signal = row
        return signal, requirement

    def _insert(self, a: int, b: int, edge: g.GraphEdge):
        self.edges[edge.id] = edge
        self.graph.add_edge(a, b, key=edge.id, relationship_type=edge.relationship_type,
                            relationship_kind=edge.relationship_kind, origin=edge.origin)

    def _collect_edges(self):
        c = self.context
        for key, (kind, _) in self.rows.items():
            self.graph.add_node(key, entity_type=kind)
        ids = set(self.rows)
        condition = m.GraphEdge.source_entity_id.in_(ids) & m.GraphEdge.target_entity_id.in_(ids)
        self._guard(m.GraphEdge, condition, EDGE_BUDGET)
        recommendation_rows = {}
        stored = list(self.s.scalars(select(m.GraphEdge).where(condition).order_by(m.GraphEdge.id)))
        rec_ids = {row.recommendation_id for row in stored if row.recommendation_id is not None}
        if rec_ids:
            recommendation_rows = {row.id: (row, evaluation) for row, evaluation in self.s.execute(
                select(m.ProspectRecommendation, m.ProspectEvaluation).join(m.ProspectEvaluation,
                    m.ProspectEvaluation.id == m.ProspectRecommendation.evaluation_id).where(m.ProspectRecommendation.id.in_(rec_ids)))}
        for row in stored:
            a, b = row.source_entity_id, row.target_entity_id
            if row.relationship_type not in RELATIONSHIPS or row.relationship_type in ("STORED_OPPORTUNITY", "ACTIVITY_REFERENCES_PRODUCT"):
                self.unsupported_count += 1
                continue
            if any(self.rows[key][0] == "companies" and key != c.id for key in (a, b)) and c.id not in (a, b):
                continue
            first_is_future = datetime.fromisoformat(row.first_seen) > c.time
            if row.relationship_kind != "suggested" and first_is_future:
                continue
            # Even edges added to a test/third-party DB cannot make stored session
            # or product nodes recruit other accounts' private records.
            temporal = "future" if first_is_future else "historical" if row.valid_to and datetime.fromisoformat(row.valid_to) <= c.time else "applicable"
            signal, requirement = self._signal_for(a, b)
            freshness = self.signal_states[signal.id] if signal else None
            version_active = requirement.valid_to is None or datetime.fromisoformat(requirement.valid_to) > c.time if requirement else None
            eligible = bool(
                freshness["eligible"] and temporal == "applicable"
                and row.status in ("active", "superseded")
                and version_active is not False and row.confidence_status != "rejected"
            ) if freshness else None
            evaluation = None
            freshness_status = freshness["effective_status"] if freshness else None
            if row.relationship_kind == "suggested" and row.recommendation_id in recommendation_rows:
                rec, evaluated = recommendation_rows[row.recommendation_id]
                evaluation = g.EvaluationReference(id=str(rec.id), evaluation_id=str(evaluated.id), score=rec.score,
                    rank=rec.rank, as_of=evaluated.as_of, recorded_at=evaluated.evaluated_at, supplier_scope=None)
                freshness_status = evaluation_state(evaluated.as_of, c.cutoff, row.status in ("active", "superseded"))
            self._insert(a, b, g.GraphEdge(id=f"edge:{row.id}", source=node_id(a), target=node_id(b),
                relationship_type=row.relationship_type, relationship_kind=row.relationship_kind,
                relationship_nature="inferred" if row.relationship_kind == "suggested" else RELATIONSHIPS[row.relationship_type][1],
                origin="stored_graph_edge", confidence=row.confidence, confidence_status=row.confidence_status,
                status=row.status, first_seen=row.first_seen, last_seen=row.last_seen, valid_to=row.valid_to,
                temporal_state=temporal, freshness=freshness, freshness_status=freshness_status,
                eligible=eligible, requirement_version_active=version_active, recommendation=evaluation,
                **self._evidence([row.evidence_id])))
        # A foreign key is an explicit structural projection, never a new stored
        # or inferred commercial relationship. There is no invented weight.
        for event in c.events:
            if event.product_id is None or event.product_id not in ids:
                continue
            self._insert(event.id, event.product_id, g.GraphEdge(
                id=f"activity_product:{event.id}", source=node_id(event.id), target=node_id(event.product_id),
                relationship_type="ACTIVITY_REFERENCES_PRODUCT", relationship_kind=None,
                relationship_nature="structural", origin="foreign_key_projection", confidence=None,
                confidence_status=None, status=None, first_seen=None, last_seen=None, valid_to=None,
                temporal_state=None, freshness=None, freshness_status=None, eligible=None,
                requirement_version_active=None, explanation=None, evidence_ids=[], unavailable_evidence_count=0,
                evidence_note="Structural activity_events.product_id connection; no relationship evidence assigned.",
                evidence_source=None, recommendation=None))
        links = defaultdict(list)
        for row in self.s.scalars(select(m.OpportunityEvidence).where(m.OpportunityEvidence.opportunity_id.in_([row.id for row in c.opportunities]))):
            links[row.opportunity_id].append(row.evidence_id)
        for row in c.opportunities:
            if row.product_id not in ids:
                continue
            self._insert(c.id, row.product_id, g.GraphEdge(
                id=f"opportunity:{row.id}", source=node_id(c.id), target=node_id(row.product_id),
                relationship_type="STORED_OPPORTUNITY", relationship_kind=None, relationship_nature="inferred",
                origin="stored_opportunity_projection", confidence=row.confidence, confidence_status=None,
                status=row.status, first_seen=None, last_seen=None, valid_to=None, temporal_state=None,
                freshness=None, freshness_status=evaluation_state(row.as_of, c.cutoff, row.status == "inferred"),
                eligible=None, requirement_version_active=None,
                recommendation=g.EvaluationReference(id=str(row.id), evaluation_id=None, score=row.score, rank=None,
                    as_of=row.as_of, recorded_at=row.generated_at, supplier_scope="legacy_single_supplier_unattributed"),
                **self._evidence(links[row.id])))


def evaluation_state(evaluated_at: str, cutoff: str, active: bool) -> str:
    """Existing stored evaluation cutoff semantics, never a general entity TTL."""
    if not active:
        return "inactive"
    evaluated = datetime.fromisoformat(evaluated_at)
    reference = datetime.fromisoformat(cutoff)
    return "future_evaluation" if evaluated > reference else "historical_evaluation" if evaluated < reference else "at_evaluation_cutoff"
