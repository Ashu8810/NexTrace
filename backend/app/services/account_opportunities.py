from sqlalchemy import select

from nextrace import models as m
from nextrace.freshness import signal_state

from ..schemas import account_intelligence as a
from .account_context import page_of


def opportunities(context, page=1, page_size=20):
    s = context.s
    items = []
    for opportunity in context.opportunities:
        links = list(s.scalars(select(m.OpportunityEvidence).where(
            m.OpportunityEvidence.opportunity_id == opportunity.id).order_by(m.OpportunityEvidence.evidence_id)))
        visible = [link for link in links if link.evidence_id in context.evidence_rows]
        owners = list(s.scalars(select(m.Company).join(m.CompanyOffering,
            m.CompanyOffering.company_id == m.Company.id).where(
            m.CompanyOffering.product_id == opportunity.product_id).order_by(m.Company.id)))
        action = s.scalar(select(m.SalesAction).where(m.SalesAction.opportunity_id == opportunity.id))
        revisions = []
        for row in context.revisions:
            if row.opportunity_id != opportunity.id:
                continue
            payload = row.payload
            revisions.append(a.Revision(
                id=row.id, as_of=row.as_of, recorded_at=row.recorded_at,
                score=payload.get("score"), confidence=payload.get("confidence"), status=payload.get("status"),
                reasons=payload.get("reasons", []), evidence_ids=context.refs(
                    link["evidence_id"] for link in payload.get("evidence", [])
                    if isinstance(link, dict) and type(link.get("evidence_id")) is int),
            ))
        freshness = ("inactive" if opportunity.status != "inferred" else
                     "future_evaluation" if opportunity.as_of > context.cutoff else
                     "at_evaluation_cutoff" if opportunity.as_of == context.cutoff else "historical_evaluation")
        evidence_entities = {context.evidence_rows[link.evidence_id].entity_id for link in visible}
        related_requirements = [row for row in context.requirements
            if row.evidence_id in {link.evidence_id for link in visible}]
        related_signal_ids = {row.id for row in context.signals if row.id in evidence_entities}
        related_signal_ids.update(row.signal_id for row in related_requirements)
        signal_states = {row.id: signal_state(row, s.get(m.Source, row.source_id), context.cutoff)["effective_status"]
                         for row in context.signals if row.id in related_signal_ids}
        items.append(a.OpportunityItem.model_validate(dict(
            **{column.name: getattr(opportunity, column.name) for column in opportunity.__table__.columns},
            product=context.product(opportunity.product_id), catalogue_owners=owners,
            freshness_status=freshness,
            is_current=freshness == "at_evaluation_cutoff" and all(state == "active" for state in signal_states.values()),
            supporting_signal_statuses=signal_states,
            supporting_evidence=[a.EvidenceSupport.model_validate(link, from_attributes=True) for link in visible],
            related_signal_ids=sorted(related_signal_ids),
            related_requirement_ids=sorted(row.id for row in related_requirements),
            sales_action=action, revisions=revisions,
        )))
    return a.OpportunitiesResponse(**context.reference, opportunities=page_of(items, page, page_size))
