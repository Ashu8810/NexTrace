"""Import reviewed public facts into a live-only database using existing V3 tables."""
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m
from .company_data import add_capability
from .db import add_entity
from .graph import materialize
from .identity import normalize_name
from .provenance import observe


def import_company(engine, draft):
    url = draft['url']
    host = urlsplit(url).hostname
    timestamp = draft['collected_at']
    facts = draft['facts']
    name = next(f['value'] for f in facts if f['field'] == 'name')
    with Session(engine) as s, s.begin():
        if s.scalar(select(m.Source.id).where(m.Source.kind == 'synthetic').limit(1)):
            raise ValueError('Public collection requires a separate live database without synthetic sources.')
        source = s.scalar(select(m.Source).where(m.Source.reference == url))
        if source is None:
            source = m.Source(name=f'Public website: {host}', kind='public', reference=url,
                independence_group=host, reliability=.6, collected_at=timestamp,
                purpose='Source-attributed B2B company research')
            s.add(source)
            s.flush()
        run = m.IngestionRun(source_id=source.id, status='running')
        s.add(run)
        record = s.scalar(select(m.CompanyRecord).where(m.CompanyRecord.source_id == source.id,
                                                       m.CompanyRecord.external_key == url))
        link = s.get(m.RecordLink, record.id) if record else None
        company = s.get(m.Company, link.company_id) if link else None
        if company is None:
            # Only exact website hosts are linked. No name-only or personal-email merging.
            company = next((c for c in s.scalars(select(m.Company))
                            if c.website and urlsplit(c.website).hostname == host), None)
        created = company is None
        if created:
            company = add_entity(s, m.Company, legal_name=name, normalized_name=normalize_name(name),
                website=f'https://{host}/', identity_confidence=.6, verification_status='unverified',
                updated_at=timestamp)
        fields = {'name': 'legal_name', 'description': 'description', 'industry': 'industry', 'company_size': 'company_size'}
        for fact in facts:
            if fact['field'] in fields:
                attr = fields[fact['field']]
                old = getattr(company, attr)
                if old != fact['value']:
                    s.add(m.ChangeLog(entity_id=company.id, field_name=attr, old_value=old, new_value=fact['value']))
                    setattr(company, attr, fact['value'])
            evidence = observe(s, company.id, source.id, fact['field'], fact['value'],
                fact['quote'], .6, timestamp, timestamp, timestamp)
            if fact['field'] == 'capability':
                add_capability(s, company.id, 'specialisation', fact['value'], evidence.id, .6,
                               timestamp, details=f"Unverified public website claim. Source: {url}; extractor: {draft['provider']}")
        company.normalized_name = normalize_name(company.legal_name)
        company.updated_at = timestamp
        if record is None:
            record = add_entity(s, m.CompanyRecord, source_id=source.id, external_key=url,
                raw_name=name, normalized_name=normalize_name(name), domain=host, observed_at=timestamp)
            s.add(m.RecordLink(record_id=record.id, company_id=company.id, confidence=.6,
                confidence_status='probable', method='reviewed_public_website',
                explanation='User reviewed this website import. The website claim is unverified; no legal identity verification.'))
        else:
            record.raw_name = name
            record.normalized_name = normalize_name(name)
            record.observed_at = timestamp
        observe(s, company.id, source.id, 'collection', draft['content_hash'],
                f"Collected {url}; extractor={draft['provider']}; timestamp is collection time, not publication time.",
                .6, timestamp, timestamp, timestamp)
        identifier = s.scalar(select(m.Identifier).where(m.Identifier.company_id == company.id,
            m.Identifier.kind == 'domain', m.Identifier.normalized_value == host))
        if identifier is None:
            s.add(m.Identifier(company_id=company.id, source_id=source.id, kind='domain',
                original_value=host, normalized_value=host, verified=False, first_seen=timestamp, last_seen=timestamp))
        else:
            identifier.last_seen = timestamp
        s.flush()
        materialize(s, [record.id])
        run.status = 'completed'
        run.processed = len(facts)
        run.completed_at = m.now()
        result = {'company_id': str(company.id), 'created': created, 'fact_count': len(facts)}
    return result
