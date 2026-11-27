"""Bounded account provenance and event-time context; no graph traversal or writes."""

from collections import defaultdict
from datetime import datetime, timezone
from functools import cached_property
from urllib.parse import urlsplit, urlunsplit

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from nextrace import models as m

from ..schemas.account_intelligence import Page, ProductRef, SourceInfo


def page_of(items, page: int, page_size: int):
    total = len(items)
    return Page(items=items[(page - 1) * page_size:page * page_size], total=total,
                page=page, page_size=page_size, total_pages=(total + page_size - 1) // page_size)


def public_url(value):
    if not value:
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
            return None
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))
    except ValueError:
        return None


class AccountContext:
    def __init__(self, session: Session, company_id: int, as_of: datetime, mode: str):
        self.s = session
        self.company = session.get(m.Company, company_id)
        if self.company is None:
            raise HTTPException(404, "Company not found")
        self.id = company_id
        self.time = as_of.astimezone(timezone.utc).replace(microsecond=0)
        self.cutoff = self.time.isoformat(timespec="seconds")
        self.mode = mode

    @property
    def reference(self):
        return dict(company_id=self.id, as_of=self.time, reference_mode=self.mode)

    def source(self, source_id):
        return SourceInfo.model_validate(self.s.get(m.Source, source_id))

    def product(self, product_id):
        return ProductRef.model_validate(self.s.get(m.Product, product_id)) if product_id is not None else None

    @cached_property
    def links(self):
        return {row.record_id: row for row in self.s.scalars(
            select(m.RecordLink).where(m.RecordLink.company_id == self.id))}

    @cached_property
    def matches(self):
        ids = list(self.links)
        return list(self.s.scalars(select(m.IdentityMatch).where(or_(
            m.IdentityMatch.record_a.in_(ids), m.IdentityMatch.record_b.in_(ids)
        )).order_by(m.IdentityMatch.created_at.desc(), m.IdentityMatch.id.desc())))

    @cached_property
    def orders(self):
        trusted = [key for key, link in self.links.items() if link.confidence_status in ("verified", "probable")]
        return list(self.s.scalars(select(m.Order).where(
            m.Order.record_id.in_(trusted), m.Order.order_date <= self.cutoff
        ).order_by(m.Order.order_date.desc(), m.Order.id.desc())))

    @cached_property
    def sessions(self):
        return list(self.s.scalars(select(m.WebSession).where(
            m.WebSession.company_id == self.id, m.WebSession.started_at <= self.cutoff
        ).order_by(m.WebSession.started_at.desc(), m.WebSession.id.desc())))

    @cached_property
    def events(self):
        return list(self.s.scalars(select(m.ActivityEvent).where(
            m.ActivityEvent.session_id.in_([row.id for row in self.sessions]),
            m.ActivityEvent.event_time <= self.cutoff,
        ).order_by(m.ActivityEvent.event_time.desc(), m.ActivityEvent.id.desc())))

    @cached_property
    def signals(self):
        associated = select(m.GraphEdge.target_entity_id).where(
            m.GraphEdge.source_entity_id == self.id,
            m.GraphEdge.relationship_type == "COMPANY_ASSOCIATED_WITH_PROJECT",
            m.GraphEdge.relationship_kind == "observed",
            m.GraphEdge.confidence_status.in_(("verified", "probable")),
            m.GraphEdge.first_seen <= self.cutoff,
            or_(m.GraphEdge.valid_to.is_(None), m.GraphEdge.valid_to > self.cutoff),
            m.GraphEdge.status.in_(("active", "superseded")),
        )
        return list(self.s.scalars(select(m.BusinessSignal).where(
            or_(m.BusinessSignal.company_id == self.id, m.BusinessSignal.id.in_(associated)),
            m.BusinessSignal.published_at <= self.cutoff,
            m.BusinessSignal.discovered_at <= self.cutoff,
        ).order_by(m.BusinessSignal.published_at.desc(), m.BusinessSignal.id.desc())))

    @cached_property
    def requirements(self):
        return list(self.s.scalars(select(m.ProjectRequirement).where(
            m.ProjectRequirement.signal_id.in_([row.id for row in self.signals]),
            m.ProjectRequirement.valid_from <= self.cutoff,
        ).order_by(m.ProjectRequirement.id)))

    @cached_property
    def opportunities(self):
        return list(self.s.scalars(select(m.Opportunity).where(
            m.Opportunity.company_id == self.id
        ).order_by(m.Opportunity.score.desc(), m.Opportunity.id)))

    @cached_property
    def revisions(self):
        return list(self.s.scalars(select(m.OpportunityRevision).where(
            m.OpportunityRevision.opportunity_id.in_([row.id for row in self.opportunities]),
            m.OpportunityRevision.as_of <= self.cutoff,
        ).order_by(m.OpportunityRevision.as_of.desc(), m.OpportunityRevision.id.desc())))

    @cached_property
    def owned_entities(self):
        ids = {self.id, *self.links}
        for model in (m.Location, m.CompanyCapability):
            ids.update(self.s.scalars(select(model.id).where(model.company_id == self.id)))
        for rows in (self.orders, self.sessions, self.events, self.signals, self.requirements):
            ids.update(row.id for row in rows)
        return ids

    @cached_property
    def evidence_contexts(self):
        contexts = defaultdict(set)
        for evidence_id in self.s.scalars(select(m.Evidence.id).where(m.Evidence.entity_id.in_(self.owned_entities))):
            contexts[evidence_id].add("account_entity")
        for model in (m.CompanyRole, m.CompanyCapability, m.CompanyOffering):
            for evidence_id in self.s.scalars(select(model.evidence_id).where(model.company_id == self.id)):
                contexts[evidence_id].add("company_profile")
        for link in self.s.scalars(select(m.IdentityMatchEvidence).where(
            m.IdentityMatchEvidence.match_id.in_([row.id for row in self.matches]))):
            contexts[link.evidence_id].add("identity_match")
        for requirement in self.requirements:
            contexts[requirement.evidence_id].add("project_requirement")
        for match in self.s.scalars(select(m.RequirementProductMatch).where(
            m.RequirementProductMatch.requirement_id.in_([row.id for row in self.requirements]))):
            contexts[match.evidence_id].add("requirement_product_match")
        for link in self.s.scalars(select(m.OpportunityEvidence).where(
            m.OpportunityEvidence.opportunity_id.in_([row.id for row in self.opportunities]))):
            contexts[link.evidence_id].add("stored_opportunity")
        for revision in self.revisions:
            for link in revision.payload.get("evidence", []):
                if isinstance(link, dict) and type(link.get("evidence_id")) is int:
                    contexts[link["evidence_id"]].add("recommendation_revision")
        # Read only direct, persisted relationships; never traverse the network.
        for edge in self.s.scalars(select(m.GraphEdge).where(
            or_(m.GraphEdge.source_entity_id.in_(self.owned_entities), m.GraphEdge.target_entity_id.in_(self.owned_entities)),
            m.GraphEdge.relationship_kind == "observed", m.GraphEdge.first_seen <= self.cutoff,
        )):
            contexts[edge.evidence_id].add("stored_relationship")
        return contexts

    @cached_property
    def evidence_rows(self):
        return {row.id: row for row in self.s.scalars(select(m.Evidence).where(
            m.Evidence.id.in_(list(self.evidence_contexts)), m.Evidence.observed_at <= self.cutoff
        ).order_by(m.Evidence.observed_at.desc(), m.Evidence.id.desc()))}

    def refs(self, evidence_ids):
        return sorted(set(evidence_ids) & self.evidence_rows.keys())

    def entity_refs(self, entity_id):
        return self.refs(row.id for row in self.evidence_rows.values() if row.entity_id == entity_id)
