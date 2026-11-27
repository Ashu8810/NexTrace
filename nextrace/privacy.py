"""Local contact lookup and deletion, including browsing and derived evidence."""
from sqlalchemy import select, delete, or_
from .models import *

def locate(s, query):
    return [dict(contact_id=x.id,name=x.full_name,email=x.work_email,phone=x.phone)
            for x in s.scalars(select(Contact).where(or_(Contact.work_email==query,Contact.phone==query,Contact.full_name==query)))]

def delete_individual(s, contact_id):
    contact=s.get(Contact,contact_id)
    if contact is None:
        raise ValueError('Unknown contact')
    identifiers=[v for v in (contact.work_email,contact.phone,contact.full_name) if v]
    sessions=list(s.scalars(select(WebSession).where(WebSession.contact_id==contact_id)))
    for web in sessions:
        for event in list(s.scalars(select(ActivityEvent).where(ActivityEvent.session_id==web.id))):
            s.delete(event)
            s.flush()
            s.delete(s.get(Entity,event.id))
        s.flush()
        s.delete(web)
        s.flush()
        s.delete(s.get(Entity,web.id))
    for record in s.scalars(select(CompanyRecord)):
        if record.raw_email in identifiers:
            record.raw_email=None
        if record.raw_phone in identifiers:
            record.raw_phone=None
            record.phone=None
    for model,fields in [(Evidence,['observed_value','supporting_text']),
                         (ChangeLog,['old_value','new_value']),
                         (CompanyRecord,['raw_address','raw_name']),
                         (Identifier,['original_value','normalized_value'])]:
        for row in list(s.scalars(select(model))):
            if any(value in str(getattr(row,field) or '') for field in fields for value in identifiers):
                if isinstance(row,CompanyRecord):
                    row.raw_name='[redacted]'
                    row.normalized_name='redacted'
                    row.raw_address=None
                else:
                    s.delete(row)
    s.delete(contact)
    s.flush()
    s.delete(s.get(Entity,contact_id))
    s.execute(delete(Opportunity))
    s.add(PrivacyRequest(deleted_contacts=1,redacted_sessions=len(sessions)))
    s.flush()
    return {'deleted_contacts':1,'deleted_sessions':len(sessions),'recommendations':'cleared; regenerate from remaining evidence'}
