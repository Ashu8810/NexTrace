"""Conservative, explainable record matching. Scores are rule weights, not probabilities."""
import re
from difflib import SequenceMatcher
from sqlalchemy import select
from .models import (CompanyRecord, RecordLink, IdentityMatch, Company, ChangeLog,
                     IdentityMatchEvidence, Evidence, GraphEdge, now)
from .provenance import observe

THRESHOLDS = {'accept': .85, 'review': .35}
GENERIC_DOMAINS = {'gmail.com','yahoo.com','outlook.com','generic-mail.example'}

def normalize_name(value):
    value = re.sub(r'\b(private|pvt|limited|ltd)\b', '', (value or '').lower())
    return re.sub(r'[^a-z0-9]', '', value)

def normalize_phone(value):
    normalized=re.sub(r'[^a-z0-9]', '', (value or '').lower())
    if normalized.isdigit() and len(normalized)==12 and normalized.startswith('91'):
        return normalized[2:]
    return normalized

def compare(a, b):
    similarity = SequenceMatcher(None, a.normalized_name, b.normalized_name).ratio() if a.normalized_name and b.normalized_name else 0
    same_gst = bool(a.gstin and b.gstin and a.gstin == b.gstin)
    conflict = bool(a.gstin and b.gstin and a.gstin != b.gstin)
    phone = bool(a.phone and a.phone == b.phone)
    domain = bool(a.domain and a.domain == b.domain and a.domain not in GENERIC_DOMAINS)
    address = bool(a.raw_address and b.raw_address and normalize_name(a.raw_address) == normalize_name(b.raw_address))
    pin = bool(a.pin_code and a.pin_code == b.pin_code)
    components = {'name': round(.25 * similarity, 4), 'gstin': .60 * same_gst,
                  'phone': .20 * phone, 'domain': .10 * domain,
                  'address': .10 * address, 'pin': .03 * pin}
    score = min(1.0, sum(components.values()))
    # Names, domain, PIN, IP or device never establish identity on their own.
    strong = same_gst or (phone and address and similarity >= .9)
    status = 'rejected'
    if conflict:
        status = 'needs_review' if similarity >= .8 or phone or domain else 'rejected'
    elif strong and (score >= THRESHOLDS['accept'] or (not same_gst and score >= .60)):
        status = 'accepted'
    elif score >= THRESHOLDS['review']:
        status = 'needs_review'
    return round(score, 4), status, {'components': components, 'gstin_conflict': conflict,
            'name_similarity': round(similarity, 4), 'strong_anchor': strong,
            'rule': 'GSTIN anchor requires 0.85; name+phone+address anchor requires 0.60; conflicting GSTIN requires review'}

def resolve(session):
    """Compare unresolved records with linked records. Never replace a reviewed decision."""
    records = list(session.scalars(select(CompanyRecord).order_by(CompanyRecord.id)))
    linked = {x.record_id: x for x in session.scalars(select(RecordLink))}
    for record in records:
        if record.id in linked:
            continue
        choices = []
        for anchor in records:
            if anchor.id not in linked:
                continue
            a, b = sorted((record.id, anchor.id))
            match = session.scalar(select(IdentityMatch).where(IdentityMatch.record_a == a, IdentityMatch.record_b == b))
            if match is None:
                score, status, reasons = compare(record, anchor)
                match = IdentityMatch(record_a=a, record_b=b, score=score, status=status, reasons=reasons)
                session.add(match)
            attach_match_evidence(session, match, record, anchor)
            if match.status == 'accepted':
                choices.append((match, linked[anchor.id].company_id))
        companies = {company_id for _, company_id in choices}
        if len(companies) != 1:
            continue
        match, company_id = max(choices, key=lambda pair: pair[0].score)
        # Check every cluster member, preventing a transitive merge across conflicting GSTINs.
        cluster = [r for r in records if r.id in linked and linked[r.id].company_id == company_id]
        if any(record.gstin and r.gstin and record.gstin != r.gstin for r in cluster):
            match.status = 'needs_review'
            continue
        link = RecordLink(record_id=record.id, company_id=company_id, confidence=match.score,
                          method='weighted_rules_v2', explanation=str(match.reasons),
                          confidence_status='verified' if match.reviewed_at else 'probable')
        session.add(link)
        linked[record.id] = link
    session.flush()

def review_match(session, match_id, decision, explanation):
    """Manual pair decision. Conflicting GSTINs need upstream correction before a link."""
    if decision not in ('accepted','rejected') or not explanation.strip():
        raise ValueError('A decision and explanation are required')
    match=session.get(IdentityMatch,match_id)
    if match is None:
        raise ValueError('Unknown match')
    a=session.get(CompanyRecord,match.record_a)
    b=session.get(CompanyRecord,match.record_b)
    if decision=='accepted' and a.gstin and b.gstin and a.gstin!=b.gstin:
        raise ValueError('Reconcile conflicting GSTINs in the source before accepting')
    if decision=='accepted':
        la=session.get(RecordLink,a.id)
        lb=session.get(RecordLink,b.id)
        if la and lb and la.company_id!=lb.company_id:
            raise ValueError('Established canonical companies require explicit reassignment before accepting')
        company_id=la.company_id if la else lb.company_id if lb else None
        if company_id:
            cluster=list(session.scalars(select(CompanyRecord).join(RecordLink,RecordLink.record_id==CompanyRecord.id)
                .where(RecordLink.company_id==company_id)))
            identifiers={r.gstin for r in cluster+[a,b] if r.gstin}
            if len(identifiers)>1:
                raise ValueError('Reconcile all conflicting cluster identifiers before accepting')
            for link in (la,lb):
                if link and link.confidence_status=='uncertain':
                    session.add(ChangeLog(entity_id=link.record_id,field_name='canonical_link_confidence_status',
                        old_value=link.confidence_status,new_value='verified'))
                    link.confidence_status='verified'
    if decision=='rejected':
        la=session.get(RecordLink,a.id)
        lb=session.get(RecordLink,b.id)
        if la and lb and la.company_id==lb.company_id:
            raise ValueError('Already-linked records require an explicit unlink operation before rejection')
    audit_decision(session,match)
    match.status=decision
    match.reviewed_at=now()
    match.reasons={**match.reasons,'review_explanation':explanation}
    session.flush()
    attach_match_evidence(session,match,a,b)
    resolve(session)
    from .graph import materialize
    materialize(session,[a.id,b.id])


def audit_decision(s, match):
    s.add(ChangeLog(entity_id=match.record_a,field_name=f'identity_match:{match.id}',
        old_value={'status':match.status,'score':match.score,'reasons':match.reasons,'reviewed_at':match.reviewed_at},
        new_value={'operation':'re-evaluate or review','record_b':match.record_b}))


def attach_match_evidence(s, match, a, b):
    s.flush()
    import json
    signature=json.dumps({'match_id':match.id,'status':match.status,'score':match.score,'reasons':match.reasons},sort_keys=True)
    current_edges=[]
    for record in (a,b):
        evidence=observe(s,record.id,record.source_id,'identity_decision',signature,
            f'Compared source records {a.id} and {b.id}. '+signature,match.score,
            record.observed_at,record.imported_at,record.imported_at,inferred=True)
        if s.get(IdentityMatchEvidence,(match.id,evidence.id)) is None:
            s.add(IdentityMatchEvidence(match_id=match.id,evidence_id=evidence.id))
        confidence_status='rejected' if match.status=='rejected' else 'uncertain' if match.status!='accepted' else 'probable'
        edge=s.scalar(select(GraphEdge).where(GraphEdge.source_entity_id==a.id,GraphEdge.target_entity_id==b.id,
            GraphEdge.relationship_type=='IDENTITY_CANDIDATE',GraphEdge.evidence_id==evidence.id))
        if edge is None:
            s.add(GraphEdge(source_entity_id=a.id,target_entity_id=b.id,relationship_type='IDENTITY_CANDIDATE',
                evidence_id=evidence.id,confidence=match.score,confidence_status=confidence_status,
                first_seen=min(a.observed_at,b.observed_at),last_seen=max(a.observed_at,b.observed_at)))
        else:
            edge.confidence_status=confidence_status
            edge.confidence=match.score
        s.flush()
        current_edges.extend(s.scalars(select(GraphEdge.id).where(GraphEdge.source_entity_id==a.id,
            GraphEdge.target_entity_id==b.id,GraphEdge.relationship_type=='IDENTITY_CANDIDATE',
            GraphEdge.evidence_id==evidence.id)))
    for previous in s.scalars(select(GraphEdge).where(GraphEdge.source_entity_id==a.id,GraphEdge.target_entity_id==b.id,
        GraphEdge.relationship_type=='IDENTITY_CANDIDATE',GraphEdge.id.not_in(current_edges),GraphEdge.status=='active')):
        previous.status='superseded'
        previous.valid_to=now()
    s.flush()


def enrich_identity_provenance(s):
    for match in s.scalars(select(IdentityMatch)):
        attach_match_evidence(s,match,s.get(CompanyRecord,match.record_a),s.get(CompanyRecord,match.record_b))
    for link in s.scalars(select(RecordLink)):
        record=s.get(CompanyRecord,link.record_id)
        observe(s,record.id,record.source_id,'canonical_identity',str(link.company_id),
            link.explanation,link.confidence,record.observed_at,record.imported_at,record.imported_at,inferred=True)


def revalidate_changed_records(s, record_ids):
    """Keep original mappings, expose conflicts and remove uncertain links from current analytics."""
    for record_id in record_ids:
        record=s.get(CompanyRecord,record_id)
        for match in s.scalars(select(IdentityMatch).where((IdentityMatch.record_a==record_id)|(IdentityMatch.record_b==record_id))):
            a=s.get(CompanyRecord,match.record_a)
            b=s.get(CompanyRecord,match.record_b)
            audit_decision(s,match)
            score,status,reasons=compare(a,b)
            # A source change invalidates a prior human acceptance until reviewed again.
            if match.reviewed_at and match.status=='accepted':
                status='needs_review'
                reasons['previous_manual_review']='Source changed after the recorded review'
            elif match.reviewed_at and match.status=='rejected':
                status='rejected'
            match.score,match.status,match.reasons=score,status,reasons
            attach_match_evidence(s,match,a,b)
        link=s.get(RecordLink,record_id)
        if link:
            peers=list(s.scalars(select(CompanyRecord).join(RecordLink,RecordLink.record_id==CompanyRecord.id)
                .where(RecordLink.company_id==link.company_id,CompanyRecord.id!=record_id)))
            conflicts=[p.id for p in peers if record.gstin and p.gstin and record.gstin!=p.gstin]
            matches=[compare(record,p)[1] for p in peers]
            questionable=bool(conflicts) or (peers and 'accepted' not in matches)
            if questionable:
                s.add(ChangeLog(entity_id=record_id,field_name='canonical_link_confidence_status',
                    old_value=link.confidence_status,new_value='uncertain'))
                link.confidence_status='uncertain'
    s.flush()
