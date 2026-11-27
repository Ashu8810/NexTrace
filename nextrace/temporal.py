"""Small mutation services preserving canonical profile history and source attribution."""
from sqlalchemy import select
from .models import Company,CompanyRecord,RecordLink,ChangeLog,Source,now
from .identity import normalize_name
from .provenance import observe
from .freshness import utc


def update_company_profile(s,company_id,changes,source_id,observed_at):
    company=s.get(Company,company_id)
    if company is None or s.get(Source,source_id) is None:
        raise ValueError('Known company and source are required')
    utc(observed_at)
    allowed={'legal_name','industry','description','website','company_size','status'}
    if set(changes)-allowed:
        raise ValueError('Unsupported canonical profile field')
    collected=now()
    for field,value in changes.items():
        old=getattr(company,field)
        if old==value:
            continue
        if value is None and field in ('legal_name','status'):
            raise ValueError('Company name and status are required')
        s.add(ChangeLog(entity_id=company.id,field_name=field,old_value=old,new_value=value))
        setattr(company,field,value)
        observe(s,company.id,source_id,field,str(value),'Profile observation supplied by registered source',
                .9,observed_at,collected,collected)
    if 'legal_name' in changes:
        company.normalized_name=normalize_name(company.legal_name)
    company.updated_at=collected
    s.flush()
    return company


def set_source_status(s,source_id,status,as_of,policy=None):
    if status not in ('available','unreachable','retired'):
        raise ValueError('Unsupported source status')
    source=s.get(Source,source_id)
    if source is None:
        raise ValueError('Unknown source')
    source.status=status
    from .analytics import refresh_opportunities
    refresh_opportunities(s,as_of,policy)
