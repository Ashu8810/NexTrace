"""Source-attributed observations shared by matching, projects and the graph."""
import json
from sqlalchemy import select
from .models import Evidence,Source,ChangeLog


def observe(s, entity_id, source_id, attribute, value, supporting_text, confidence,
            observed_at, first_seen, last_seen, inferred=False):
    source=s.get(Source,source_id)
    if source is None:
        raise ValueError('Observation requires a registered source')
    verification='synthetic' if source.kind=='synthetic' else 'inferred' if inferred else 'unverified'
    row=s.scalar(select(Evidence).where(Evidence.entity_id==entity_id,Evidence.source_id==source_id,
        Evidence.attribute_name==attribute,Evidence.observed_value==value,Evidence.observed_at==observed_at))
    if row is None:
        row=Evidence(entity_id=entity_id,source_id=source_id,attribute_name=attribute,
            observed_value=value,supporting_text=supporting_text,confidence=confidence,
            verification_status=verification,observed_at=observed_at,first_seen=first_seen,last_seen=last_seen)
        s.add(row)
        s.flush()
    elif last_seen>row.last_seen:
        s.add(ChangeLog(entity_id=entity_id,field_name=f'evidence:{row.id}:last_seen',
                        old_value=row.last_seen,new_value=last_seen))
        row.last_seen=last_seen
    return row


def snapshot_opportunity(s, opportunity):
    """Retain source-linked recommendation versions before refreshing current fields."""
    import hashlib
    from .models import OpportunityRevision,OpportunityEvidence,SalesAction
    payload={c.name:getattr(opportunity,c.name) for c in opportunity.__table__.columns}
    payload['evidence']=[{c.name:getattr(e,c.name) for c in e.__table__.columns}
        for e in s.scalars(select(OpportunityEvidence).where(OpportunityEvidence.opportunity_id==opportunity.id).order_by(OpportunityEvidence.evidence_id))]
    action=s.scalar(select(SalesAction).where(SalesAction.opportunity_id==opportunity.id))
    payload['action']={c.name:getattr(action,c.name) for c in action.__table__.columns} if action else None
    stable={k:v for k,v in payload.items() if k!='generated_at'}
    fingerprint=hashlib.sha256(json.dumps(stable,sort_keys=True).encode()).hexdigest()
    existing=s.scalar(select(OpportunityRevision).where(OpportunityRevision.opportunity_id==opportunity.id,
                                                       OpportunityRevision.fingerprint==fingerprint))
    if existing is not None and existing.payload.get('generated_at')!=payload.get('generated_at'):
        fingerprint=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
        existing=s.scalar(select(OpportunityRevision).where(OpportunityRevision.opportunity_id==opportunity.id,
                                                           OpportunityRevision.fingerprint==fingerprint))
    if existing is None:
        s.add(OpportunityRevision(opportunity_id=opportunity.id,as_of=opportunity.as_of,
                                  fingerprint=fingerprint,payload=payload))
        s.flush()
