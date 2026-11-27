from sqlalchemy import select

from nextrace import models as m
from nextrace.freshness import signal_state
from nextrace.projects import project_matches

from ..schemas import account_intelligence as a
from .account_context import page_of, public_url


def signals(context, page=1, page_size=20):
    s = context.s
    existing_matches = {}
    for row in project_matches(s, context.id, context.cutoff, include_inactive=True):
        existing_matches.setdefault(row["requirement_id"], {})[row["product_id"]] = row
    items = []
    for signal in context.signals:
        requirements = []
        state = signal_state(signal, s.get(m.Source, signal.source_id), context.cutoff)
        verification = {row.verification_status for row in context.evidence_rows.values() if row.entity_id == signal.id}
        for requirement in context.requirements:
            if requirement.signal_id != signal.id or requirement.evidence_id not in context.evidence_rows:
                continue
            version_active = requirement.valid_to is None or requirement.valid_to > context.cutoff
            matches = []
            for match in s.scalars(select(m.RequirementProductMatch).where(
                m.RequirementProductMatch.requirement_id == requirement.id,
            ).order_by(m.RequirementProductMatch.id)):
                if match.evidence_id not in context.evidence_rows:
                    continue
                evaluated = existing_matches.get(requirement.id, {}).get(match.product_id)
                matches.append(a.RequirementMatch(
                    id=match.id, product=context.product(match.product_id), relevance=match.relevance,
                    explanation=match.explanation, evidence_id=match.evidence_id,
                    relationship_confidence_status=evaluated["relationship_confidence_status"] if evaluated else None,
                    eligible=bool(evaluated and evaluated["eligible"] and version_active),
                    created_at=match.created_at,
                ))
            requirements.append(a.Requirement.model_validate(dict(
                **{column.name: getattr(requirement, column.name) for column in requirement.__table__.columns},
                version_active=version_active, matches=matches,
            )))
        items.append(a.Signal.model_validate(dict(
            **{column.name: getattr(signal, column.name) for column in signal.__table__.columns if column.name != "source_url"},
            source_url=public_url(signal.source_url), source=context.source(signal.source_id),
            association="direct" if signal.company_id == context.id else "observed_project_relationship",
            freshness=state, evidence_ids=context.entity_refs(signal.id), requirements=requirements,
            verification_status=next(iter(verification)) if len(verification) == 1 else "mixed" if verification else None,
        )))
    return a.SignalsResponse(**context.reference, signals=page_of(items, page, page_size))
