import json
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import *
from .db import add_entity
from .identity import normalize_name, normalize_phone, resolve
from .ingest import upsert


def seed(engine, path):
    data=json.loads(open(path).read())
    with Session(engine) as s, s.begin():
        if s.scalar(select(Company.id).limit(1)) is not None:
            raise ValueError('Seed requires an empty database. Use ingest_batch for incremental imports.')
        for i,name,group,reliability in [(1,'Synthetic ERP','erp',.95),(2,'Synthetic website export','web',.85),
                                        (3,'Synthetic company announcements','announcements',.8),
                                        (4,'Synthetic trade bulletin','bulletin',.6)]:
            s.add(Source(id=i,name=name,kind='synthetic',reference=f'https://source-{i}.example',
                independence_group=group,reliability=reliability,collected_at=data['as_of']))
        s.flush()
        companies={}; locations={}; contacts={}; records={}; products=[]
        for c in data['companies']:
            company=add_entity(s,Company,legal_name=c['legal_name'],normalized_name=normalize_name(c['legal_name']),
                industry=c['industry'],description=c['description'],website=c['website'],company_size=c['company_size'],
                identity_confidence=.95)
            companies[c['code']]=company
            locations[c['code']]=[]
            for kind in ['registered','warehouse']:
                loc=add_entity(s,Location,company_id=company.id,source_id=1,address_type=kind,
                    address_line=f'Synthetic {kind} unit {c["code"]}',city=c['city'],district=c['district'],
                    state=c['state'],pin_code=c['pin_code'],is_primary=(kind=='registered'),confidence=.95,observed_at=data['as_of'])
                locations[c['code']].append(loc)
            contact=add_entity(s,Contact,company_id=company.id,source_id=1,
                full_name=f'Synthetic Procurement Contact {c["code"]}',designation='Procurement manager',
                work_email=f'contact@{c["code"].lower()}.example',phone=f'SYNTH-CONTACT-{c["code"]}',
                confidence=.95,purpose='Synthetic B2B sales demonstration',retain_until='2027-01-31T00:00:00+00:00')
            contacts[c['code']]=contact
        for p in data['products']:
            products.append(add_entity(s,Product,**p))
        for r in data['records']:
            row=add_entity(s,CompanyRecord,source_id=r['source_id'],external_key=r['key'],
                raw_name=r['raw_name'],normalized_name=normalize_name(r['raw_name']),
                raw_gstin=r['raw_gstin'],gstin=r['raw_gstin'],raw_email=r['raw_email'],
                domain=r['raw_email'].rpartition('@')[2],raw_phone=r['raw_phone'],phone=normalize_phone(r['raw_phone']) or None,
                raw_address=r['raw_address'],pin_code=r['pin_code'],observed_at=r['observed_at'])
            records[r['key']]=row
            if r['company']:
                company=companies[r['company']]
                s.add(RecordLink(record_id=row.id,company_id=company.id,confidence=.95,
                    method='synthetic_source_account_key',explanation='Explicit synthetic ERP account association, independent of name similarity'))
                for kind,value in [('gstin',row.gstin),('domain',row.domain),('phone',row.phone)]:
                    if value:
                        s.add(Identifier(company_id=company.id,source_id=1,kind=kind,original_value=value,
                            normalized_value=value,verified=False,first_seen=row.observed_at,last_seen=row.observed_at))
        s.flush()
        resolve(s)
        for o in data['orders']:
            total=sum(x['quantity']*x['unit_price_paise']-x['discount_paise'] for x in o['items'])
            locs=locations[o['company']]
            row,created=upsert(s,Order,{'source_id':1,'external_key':o['key']},dict(record_id=records[o['record']].id,
                order_number=o['key'],order_date=o['order_date'],observed_at=o['order_date'],status=o['status'],
                total_paise=total,invoice_gstin=records[o['record']].gstin if o['key'].endswith('0') else None,
                billing_location_id=locs[0].id,shipping_location_id=locs[1].id))
            if created:
                for i,item in enumerate(o['items']):
                    values={k:v for k,v in item.items() if k!='product'}
                    s.add(OrderItem(order_id=row.id,product_id=products[item['product']].id,line_number=i+1,
                        subtotal_paise=item['quantity']*item['unit_price_paise']-item['discount_paise'],**values))
        for web in data['sessions']:
            company=companies.get(web['company'])
            contact=contacts.get(web['company'])
            row,_=upsert(s,WebSession,{'source_id':2,'external_key':web['key']},dict(
                company_id=company.id if company else None,contact_id=contact.id if contact else None,
                domain='generic-mail.example',device_identifier='SYNTH-SHARED-DEVICE',source_ip='192.0.2.10',
                device_type='mobile',user_agent='SyntheticDemo/1.0',started_at=web['started_at'],ended_at=web['ended_at'],
                resolution_status='resolved' if company else 'unresolved',confidence=.95 if company else 0,
                resolution_reason='Explicit synthetic authenticated account association' if company else None,
                retain_until='2027-01-31T00:00:00+00:00'))
            for event in web['events']:
                upsert(s,ActivityEvent,{'session_id':row.id,'external_key':event['key']},dict(
                    product_id=products[event['product']].id,event_type=event['event_type'],
                    search_query=event.get('search_query'),event_time=event['event_time'],details={'synthetic':True}))
        for sig in data['signals']:
            values={k:v for k,v in sig.items() if k not in ('key','company','source_id')}
            upsert(s,BusinessSignal,{'source_id':sig['source_id'],'external_key':sig['key']},dict(
                company_id=companies[sig['company']].id,source_url=f'https://signals.example/{sig["key"]}',**values))
        s.flush()
        from .graph import materialize
        materialize(s)
        s.add(IngestionRun(source_id=1,status='completed',processed=len(records),completed_at=now()))
    return data
