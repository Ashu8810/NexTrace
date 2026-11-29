"""Build an isolated V3 demo using existing NexTrace ingestion and intelligence rules.

Offline; explicit output only; never replaces a file. Run as a module in a fresh
process. Fixed PYTHONHASHSEED and an isolated simulation clock make retained records
reproducible. See docs/DATASET_ENHANCEMENT.md for limitations and commands.
"""
import argparse
from contextlib import contextmanager, closing
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
import tempfile

from .audit import ROOT, readonly, schema, logical_hash

AUTHORITATIVE_SHA='2488bc58ac93d70becd260e31f5b24c9b6a6ce0109cfb46e94f1e65e0af48172'
ORIGINAL=ROOT/'data/nextrace.sqlite'
DEFAULT_REFERENCE='2026-11-28T00:00:00+00:00'
SCENARIOS=('recurring','new_customer','dormant','competitor_customer','relevant_prospect',
           'engagement_only','orders_only','sparse','expanding','completed_project',
           'conflicting_project','uncertain_identity','no_actionable_evidence')
PROFILES=[
    ('Robotics',('Robotics','Sensors','Motors','Controllers'),('manufacturer','oem'),'Robot cell integration'),
    ('Automotive',('Motors','Sensors','Industrial automation'),('manufacturer','oem'),'Assembly line instrumentation'),
    ('Electronics',('Electronic components','Controllers','Power systems'),('manufacturer',),'Embedded board assembly'),
    ('Industrial distribution',('Sensors','Motors','Controllers'),('distributor','supplier'),'Component distribution'),
    ('Automation',('Industrial automation','Controllers','Sensors'),('system_integrator',),'PLC integration'),
    ('Aerospace',('Sensors','Electronic components','3D printing'),('manufacturer','supplier'),'Precision component prototyping'),
    ('Logistics',('Sensors','Industrial automation','Motors'),('customer',),'Warehouse instrumentation'),
    ('Precision engineering',('Motors','Sensors','Controllers'),('manufacturer',),'Machine metrology'),
    ('Machine manufacturing',('Motors','Controllers','Power systems'),('manufacturer','oem'),'Machine assembly'),
    ('Industrial services',('Sensors','Controllers','Industrial automation'),('industrial_service_provider',),'Equipment maintenance'),
    ('Drones',('Drones','Controllers','Power systems'),('manufacturer',),'Flight electronics integration'),
    ('3D printing',('3D printing','Motors','Power systems'),('manufacturer',),'Additive prototyping'),
]
# Region-specific scenario biases, informed by the modest public contexts in cities.json.
CITY_PROFILES=[[0,2,4,5],[2,7,9],[1,4,7],[4,8,9],[1,2,8],[8,7,9],[1,8,7],
               [5,2,4],[3,7,4],[4,8,9],[8,7,9],[7,4,9],[2,3,4],[6,3,1],
               [8,7,4],[8,7,9],[7,9,3],[6,3,9],[9,3,8]]


def iso(value):
    return value.isoformat(timespec='seconds')


def safe_output(path):
    path=Path(path).absolute()
    if path.is_symlink() or any(p.is_symlink() or p.is_junction() for p in path.parents):
        raise ValueError('Output paths through symlinks are refused')
    resolved=path.resolve()
    protected={ORIGINAL.resolve()}
    preservation=ROOT/'docs/PHASE_3B_PRESERVATION.json'
    if preservation.exists():
        data=json.loads(preservation.read_text())
        for key in ('before','after','protected','protected_files'):
            if isinstance(data.get(key),dict):
                protected.update((ROOT/name).resolve() for name in data[key])
    if resolved in protected or (ROOT/'nextrace').resolve() in resolved.parents:
        raise ValueError('Refusing an authoritative or protected output path')
    if path.suffix!='.sqlite':
        raise ValueError('Explicit .sqlite output required')
    if path.exists() or any(Path(str(path)+suffix).exists() for suffix in ('-wal','-shm','-journal')):
        raise FileExistsError('Output or SQLite sidecar already exists; choose a new candidate filename')
    if path.with_suffix('.manifest.json').exists():
        raise FileExistsError('Candidate manifest already exists')
    return resolved


@contextmanager
def simulation_clock(initial):
    from nextrace import models
    original_datetime=models.datetime
    class Clock(datetime):
        current=initial
        @classmethod
        def now(cls,tz=None):
            return cls.current.astimezone(tz) if tz else cls.current.replace(tzinfo=None)
    models.datetime=Clock
    try:
        yield Clock
    finally:
        models.datetime=original_datetime


def clone_empty_schema(target):
    with readonly(ORIGINAL) as source, closing(sqlite3.connect(target)) as dest:
        definitions=schema(source)
        # Tables first; SQLite permits FKs to tables created later in the script.
        for kind in ('table','index','view','trigger'):
            for type_,name,table,sql in definitions:
                if type_==kind and sql:
                    dest.execute(sql)
        dest.execute('PRAGMA user_version='+str(source.execute('PRAGMA user_version').fetchone()[0]))
        assert schema(dest)==definitions
        dest.commit()


def build(target, seed, company_count, reference):
    if target.resolve()==ORIGINAL.resolve() or (target.exists() and target.stat().st_size):
        raise ValueError('Build requires an empty isolated staging file')
    from sqlalchemy import create_engine, event, select
    from sqlalchemy.orm import Session
    from nextrace import models as m
    from nextrace.db import add_entity
    from nextrace.ingest import upsert
    from nextrace.identity import normalize_name, normalize_phone, resolve
    from nextrace.graph import materialize
    from nextrace.provenance import observe
    from nextrace.company_data import add_role, add_capability, offer_product, catalogue_categories
    from nextrace.analytics import refresh_opportunities
    from nextrace.pathfinder import create_request, evaluate_request
    from nextrace.projects import sync_project_requirements
    rng=random.Random(seed)
    ref=datetime.fromisoformat(reference)
    cities=json.loads((ROOT/'data/geography/cities.json').read_text())['cities']
    clone_empty_schema(target)
    engine=create_engine('sqlite:///'+target.as_posix())
    @event.listens_for(engine,'connect')
    def foreign_keys(conn,record):
        conn.execute('PRAGMA foreign_keys=ON')
    # Offline build accelerators only. They are removed before publication so the
    # delivered schema is exactly V3. Original functions and their rules stay intact.
    with engine.begin() as connection:
        connection.exec_driver_sql('CREATE INDEX demo_build_evidence_lookup ON evidence(entity_id,source_id,attribute_name,observed_value,observed_at)')
        connection.exec_driver_sql('CREATE INDEX demo_build_edge_evidence ON graph_edges(evidence_id)')
    with readonly(ORIGINAL) as original:
        familiar=[dict(r) for r in original.execute('SELECT * FROM companies ORDER BY id')]
        original_products=[dict(r) for r in original.execute('SELECT * FROM products ORDER BY id')]
    assignments=[]
    identity_labels=[]
    suppliers=[]
    company_rows=[]
    products=[]
    records={}
    locations={}
    retained=[]
    with simulation_clock(ref-timedelta(days=550)) as clock, Session(engine) as s, s.begin():
        for i,(reliability,status,group) in enumerate([
            (.98,'available','erp-a'),(.88,'available','erp-b'),(.93,'available','web-a'),
            (.72,'available','web-b'),(.85,'available','announcements'),(.56,'available','trade'),
            (.41,'unreachable','uncertain-bulletin'),(.66,'retired','archived-bulletin'),
            (.91,'available','profiles'),(.76,'available','catalogue')],1):
            s.add(m.Source(id=i,name=f'Synthetic demo {group}',kind='synthetic',reference=f'https://{group}.example',
                independence_group=group,reliability=reliability,status=status,collected_at=iso(clock.current),
                purpose='Fictional scenario evidence only; no real company or private behaviour'))
        s.flush()
        for i in range(company_count):
            city_index=i%len(cities)
            city=cities[city_index]
            profile=PROFILES[CITY_PROFILES[city_index][rng.randrange(3)]]
            if i<24:
                # Keep the familiar sector association where it maps to an existing profile.
                old=familiar[i]
                old_sector={'Automotive components':'Automotive','Electronics manufacturing':'Electronics',
                    'Industrial automation':'Automation','Warehousing and logistics':'Logistics','Drone technology':'Drones'}.get(old['industry'],old['industry'])
                profile=next((p for p in PROFILES if p[0]==old_sector),profile)
            if i==45:
                # Guarantee the requested aerospace component-supplier case in
                # Hyderabad rather than relying on a chance regional draw.
                profile=PROFILES[5]
            supplier=i in (24,25,27) or (i>=28 and i%11==0)
            scenario='supplier' if supplier else SCENARIOS[i%len(SCENARIOS)]
            if i==3:scenario='expanding'
            if scenario=='no_actionable_evidence':
                # A deliberately out-of-scope sector has no purchases, signals or peers.
                industry='Out-of-scope services'
            else:industry=profile[0]
            cid=familiar[i]['id'] if i<len(familiar) else 1001+i-len(familiar)
            if i<len(familiar):
                base=familiar[i]['legal_name'].replace(' Pvt Ltd','').removeprefix('Synthetic ')
                name='Fictional Demo '+base
            else:
                prefixes=['Kestrel','Saffron','Cobalt','Marigold','Basalt','Juniper','Sundial','Orchard','Tamarind','Harbour']
                name=f'Fictional Demo {prefixes[(i-28)%10]} {profile[0]} {i-27:02d}'
            size=rng.choices(['1-10','11-50','51-200','201-500','501-1000','1000+'],[12,24,30,19,10,5])[0]
            if profile[0]=='Automotive':size=rng.choice(['201-500','501-1000','1000+'])
            if profile[0]=='Robotics':size=rng.choice(['1-10','11-50','51-200'])
            confidence={'uncertain_identity':.58,'sparse':.69,'new_customer':.86}.get(scenario,rng.choice([.82,.89,.94,.98]))
            s.add(m.Entity(id=cid,kind='companies',created_at=iso(clock.current)))
            s.flush()
            company=m.Company(id=cid,legal_name=name,normalized_name=normalize_name(name),industry=industry,
                description=f'Entirely fictional demonstration account; no legal registration claimed. Simulated {scenario.replace("_"," ")} scenario. {profile[3]}.',
                website=None if scenario=='sparse' else f'https://account-{cid}.example',company_size=None if scenario=='sparse' else size,
                identity_confidence=confidence,verification_status='synthetic',updated_at=iso(clock.current))
            s.add(company)
            company_rows.append((company,profile,scenario,city))
            if supplier:suppliers.append(cid)
        s.flush()
        # Preserve familiar catalogue IDs without importing any derived evidence.
        for p in original_products:
            s.add(m.Entity(id=p['id'],kind='products'))
            s.flush()
            values={k:v for k,v in p.items() if k not in ('id','category_id')}
            values['specifications']=json.loads(values['specifications'])
            values['brand']='Fictional Demo Components'
            values['description']='Synthetic catalogue item; illustrative specifications, no real vendor offer.'
            row=m.Product(id=p['id'],**values);s.add(row);products.append(row)
        s.flush()
        product_templates=[
            ('Sensors','Industrial sensors','Inductive proximity sensor',180000,{'voltage_v':24,'output':'PNP'}),
            ('Sensors','Machine vision','Machine vision sensor',1800000,{'interface':'GigE','resolution_mp':2}),
            ('Sensors','Industrial sensors','Temperature probe',96000,{'range_c':'-20 to 150','output':'4-20mA'}),
            ('Electronic components','Microcontrollers','Microcontroller development board',46000,{'architecture':'ARM','supply_v':3.3}),
            ('Electronic components','Embedded systems','Embedded compute module',365000,{'ram_gb':4,'interface':'Ethernet'}),
            ('Controllers','Motor drivers','Stepper motor driver',210000,{'current_a':4,'control':'pulse direction'}),
            ('Controllers','Embedded systems','Embedded motion controller',970000,{'axes':4,'interface':'CAN'}),
            ('Motors','Stepper motors','Hybrid stepper motor',195000,{'step_angle_deg':1.8,'torque_nm':2.2}),
            ('Motors','Servo motors','Industrial servo motor',1630000,{'power_w':750,'feedback':'encoder'}),
            ('Industrial automation','PLC controllers','Compact PLC controller',2450000,{'digital_io':24,'interface':'Ethernet'}),
            ('Industrial automation','Industrial communication','RS485 communication module',188000,{'protocol':'Modbus RTU','ports':2}),
            ('Industrial automation','Automation accessories','DIN rail interface unit',61000,{'channels':8,'voltage_v':24}),
            ('Robotics','Robotics components','Robot joint encoder',1480000,{'resolution_bits':17,'interface':'SSI'}),
            ('Power systems','Power supplies','Industrial power supply',430000,{'output_v':24,'power_w':240}),
            ('Drones','Flight electronics','Flight telemetry module',690000,{'protocol':'serial','voltage_v':5}),
            ('3D printing','Additive components','Extrusion control assembly',330000,{'diameter_mm':1.75,'supply_v':24}),
        ]
        for i in range(43):
            category,subcategory,name,price,spec=product_templates[i%len(product_templates)]
            variant=i//len(product_templates)+1
            row=add_entity(s,m.Product,sku=f'SYNTH-DEMO-{i+1:03d}',name=f'{name} - demo variant {variant}',
                category=category,subcategory=subcategory,brand='Fictional Demo Components',
                description='Illustrative synthetic catalogue, not a market price or real supplier specification.',
                specifications={**spec,'demo_variant':variant,'synthetic':True},hsn_code=None,
                unit_price_paise=price*(variant+1)//2,stock_status=rng.choices(['in_stock','backorder','discontinued'],[80,16,4])[0])
            products.append(row)
        catalogue={category:[p for p in products if p.category==category] for category in sorted({p.category for p in products})}
        for i,(company,profile,scenario,city) in enumerate(company_rows):
            cid=company.id
            loc_count=1+(1 if i%5==0 else 0)+(1 if i%17==0 else 0)
            locations[cid]=[]
            for j in range(loc_count):
                marker=city if j==0 else cities[(i+j*3)%len(cities)]
                loc=add_entity(s,m.Location,company_id=cid,source_id=9,address_type='demo_city_marker' if j==0 else 'demo_regional_coverage',
                    address_line=None,city=marker['city'],district=marker['district'],state=marker['state'],country='India',pin_code=None,
                    latitude=marker['latitude'],longitude=marker['longitude'],is_primary=j==0,
                    confidence=company.identity_confidence,observed_at=iso(clock.current))
                locations[cid].append(loc)
                assignments.append({'company_id':cid,'location_id':loc.id,'geo_id':marker['geo_id'],
                    'assignment':'synthetic city association, never a real facility','source_id':9})
            if scenario not in ('sparse','no_actionable_evidence') and i%4!=0:
                add_entity(s,m.Contact,company_id=cid,source_id=9,full_name=f'Synthetic Procurement Desk {cid}',
                    designation='Fictional role mailbox',work_email=f'procurement@account-{cid}.example',phone=None,
                    confidence=company.identity_confidence,purpose='Synthetic demonstration, no individual data',retain_until=iso(ref+timedelta(days=365)))
            row=add_entity(s,m.CompanyRecord,source_id=1 if i%3 else 2,external_key=f'SYNTH-ACCOUNT-{cid}',raw_name=company.legal_name,
                normalized_name=company.normalized_name,raw_gstin=f'SYNTH-GST-{cid}',gstin=f'SYNTH-GST-{cid}',
                raw_email=f'office@account-{cid}.example',domain=f'account-{cid}.example',
                raw_phone=f'SYNTH-PHONE-{cid}',phone=normalize_phone(f'SYNTH-PHONE-{cid}'),raw_address=None,pin_code=None,
                observed_at=iso(clock.current))
            records[cid]=row
            s.add(m.RecordLink(record_id=row.id,company_id=cid,confidence=company.identity_confidence,confidence_status='probable',
                method='synthetic_source_account_key',explanation='Explicit fictional account key; no claim of verified registration'))
            for kind,value in [('gstin',row.gstin),('domain',row.domain)]:
                s.add(m.Identifier(company_id=cid,source_id=row.source_id,kind=kind,original_value=value,
                    normalized_value=value,verified=False,first_seen=row.observed_at,last_seen=row.observed_at))
            ev=observe(s,cid,9,'synthetic_profile',scenario,'Fictional business profile and simulated commercial scenario.',
                company.identity_confidence,iso(clock.current),iso(clock.current),iso(clock.current))
            roles=('supplier','distributor') if scenario=='supplier' else profile[2]
            for role in roles:add_role(s,cid,role,ev.id,ev.confidence,iso(clock.current))
            for j in range(0 if scenario=='no_actionable_evidence' else 1 if scenario=='sparse' else rng.choice([1,2,3,4,5])):
                names=[profile[3],profile[1][j%len(profile[1])]+' integration',city['state']+' regional support','Low volume prototyping','Maintenance support']
                add_capability(s,cid,'technical' if j<2 else 'service' if j%2 else 'coverage',names[j],ev.id,
                    ev.confidence,iso(clock.current),details='Simulated capability, not a certification.',
                    state='unknown' if scenario=='uncertain_identity' and j==1 else 'supported')
            retained.append({'company_id':cid,'scenario':scenario,'industry':company.industry,'primary_geo_id':city['geo_id'],
                'preferred_categories':list(profile[1]),'familiar_original_id':cid if i<len(familiar) else None})
        s.flush()
        # Add one alias per non-sparse account. Engine decisions, not fabricated match scores.
        for i,(company,profile,scenario,city) in enumerate(company_rows):
            if scenario=='sparse':continue
            anchor=records[company.id]
            alias=add_entity(s,m.CompanyRecord,source_id=9,external_key=f'SYNTH-ALIAS-{company.id}',
                raw_name=company.legal_name.replace('Fictional Demo ','Demo '),normalized_name=normalize_name(company.legal_name.replace('Fictional Demo ','Demo ')),
                raw_gstin=anchor.gstin,gstin=anchor.gstin,raw_email=anchor.raw_email,domain=anchor.domain,
                raw_phone=anchor.raw_phone if i%3 else None,phone=anchor.phone if i%3 else None,
                raw_address=None,pin_code=None,observed_at=iso(clock.current))
            if i%7:
                # As in the original seed architecture, a supplied account key is
                # an explicit association, not a fuzzy identity inference. Leave
                # a representative alias subset plus all conflicting fragments
                # to the unmodified resolver; avoid quadratic redundant matching.
                s.add(m.RecordLink(record_id=alias.id,company_id=company.id,confidence=company.identity_confidence,
                    method='synthetic_source_account_key',confidence_status='probable',
                    explanation='Both synthetic exports supply the same explicit fictional account key; no real identity verification claimed'))
            identity_labels.append({'a':anchor.id,'b':alias.id,'same':True,'case':'synthetic alias with strong marker'})
        # Conflicting identifiers and insufficient evidence deliberately stay unresolved.
        for i in range(company_count//5):
            anchor=records[company_rows[i*5][0].id]
            conflict=i%2==0
            raw=anchor.raw_name if conflict else f'Incomplete synthetic fragment {i}'
            row=add_entity(s,m.CompanyRecord,source_id=6,external_key=f'SYNTH-FRAGMENT-{i}',raw_name=raw,normalized_name=normalize_name(raw),
                raw_gstin=f'SYNTH-CONFLICT-{i}' if conflict else None,gstin=f'SYNTH-CONFLICT-{i}' if conflict else None,
                domain=anchor.domain if conflict else None,raw_address=None,pin_code=None,observed_at=iso(clock.current))
            identity_labels.append({'a':anchor.id,'b':row.id,'same':False,'case':'conflicting marker' if conflict else 'insufficient identity'})
        print('Resolving synthetic identity records',flush=True)
        resolve(s)
        materialize(s)
        catalogue_categories(s)
        # Supplier catalogues overlap but remain distinct; every product has at least two sellers.
        supplier_offers={cid:[] for cid in suppliers}
        for i,p in enumerate(products):
            chosen={suppliers[i%len(suppliers)],suppliers[(i+1)%len(suppliers)]}
            if p.category in ('Sensors','Controllers'):chosen.add(suppliers[(i+3)%len(suppliers)])
            for cid in sorted(chosen):
                ev=observe(s,cid,10,'synthetic_catalogue',p.sku,'Fictional seller catalogue association; does not prove a sale.',
                    .86 if cid%2 else .77,iso(clock.current),iso(clock.current),iso(clock.current))
                offer_product(s,cid,p.id,ev.id,iso(clock.current));supplier_offers[cid].append(p)
        # Every order chooses products from the stored seller catalogue when attributed.
        print('Generating varied orders and engagement',flush=True)
        for i,(company,profile,scenario,city) in enumerate(company_rows):
            cid=company.id
            preferred=[p for p in products if p.category in profile[1]]
            if scenario in ('relevant_prospect','engagement_only','no_actionable_evidence','supplier','sparse'):order_count=0
            elif scenario=='new_customer':order_count=rng.randint(1,3)
            elif scenario=='uncertain_identity':order_count=rng.randint(1,3)
            elif scenario=='recurring':order_count=rng.randint(18,30)
            elif scenario=='expanding':order_count=rng.randint(12,20)
            elif scenario=='dormant':order_count=rng.randint(5,10)
            else:order_count=rng.randint(6,13)
            if scenario in ('orders_only','no_actionable_evidence','supplier'):session_count=0
            elif scenario=='sparse':session_count=rng.randint(0,1)
            elif scenario=='engagement_only':session_count=rng.randint(16,28)
            elif scenario=='expanding':session_count=rng.randint(14,24)
            elif scenario=='dormant':session_count=rng.randint(2,5)
            else:session_count=rng.randint(4,14)
            seller=(suppliers[0] if scenario!='competitor_customer' else suppliers[1])
            for j in range(order_count):
                if scenario=='dormant':age=220+j*rng.randint(12,20)
                elif scenario=='new_customer':age=5+j*11
                elif scenario=='recurring':age=8+j*rng.randint(14,18)
                elif scenario=='expanding':age=2+j*rng.randint(7,22)
                else:age=rng.randint(3,520)
                date=ref-timedelta(days=min(age,535),hours=rng.randint(0,22),minutes=rng.randint(0,59))
                seller_id=None if (i+j)%13==0 else (seller if (i+j)%3 else rng.choice(suppliers))
                if seller_id==cid:seller_id=next(x for x in suppliers if x!=cid)
                candidates=[p for p in preferred if seller_id is None or p in supplier_offers[seller_id]]
                if not candidates:
                    # Keep sector coherence, select a supported seller for a preferred product.
                    p=rng.choice(preferred)
                    seller_id=next(x for x in suppliers if p in supplier_offers[x] and x!=cid)
                    candidates=[p]
                chosen=rng.sample(candidates,min(len(candidates),rng.choices([1,2,3],[55,35,10])[0]))
                items=[]
                for k,p in enumerate(chosen,1):
                    qty=rng.choices([1,2,3,5,8,12,24,50,100],[20,18,14,18,10,8,6,4,2])[0]
                    if profile[0] in ('Automotive','Industrial distribution'):qty*=rng.choice([1,2,3])
                    discount=(p.unit_price_paise*qty*rng.choice([0,0,0,2,5,8]))//100
                    items.append(dict(product_id=p.id,line_number=k,quantity=qty,unit_price_paise=p.unit_price_paise,
                        discount_paise=discount,subtotal_paise=qty*p.unit_price_paise-discount))
                row,_=upsert(s,m.Order,{'source_id':1 if i%3 else 2,'external_key':f'SYNTH-O-{cid}-{j}'},
                    dict(record_id=records[cid].id,seller_company_id=seller_id,order_number=f'SYNTH-O-{cid}-{j}',invoice_gstin=None,
                        billing_location_id=locations[cid][0].id,shipping_location_id=rng.choice(locations[cid]).id,
                        order_date=iso(date),observed_at=iso(date+timedelta(hours=1)),
                        status=rng.choices(['fulfilled','paid','cancelled','draft'],[65,23,9,3])[0],
                        total_paise=sum(x['subtotal_paise'] for x in items),currency='INR'))
                s.add_all(m.OrderItem(order_id=row.id,**x) for x in items)
            for j in range(session_count):
                age=rng.randint(220,500) if scenario=='dormant' else rng.randint(1,25) if scenario in ('expanding','engagement_only') else rng.randint(2,390)
                start=ref-timedelta(days=age,hours=rng.randint(0,23),minutes=rng.randint(0,59))
                duration=rng.choice([35,90,180,420,780,1300,2200])+rng.randint(0,30)
                end=start+timedelta(seconds=duration)
                web=add_entity(s,m.WebSession,company_id=cid,source_id=3 if i%2 else 4,external_key=f'SYNTH-W-{cid}-{j}',
                    domain=f'account-{cid}.example',device_identifier=f'SYNTH-DEVICE-{cid}-{j%3}',source_ip=None,
                    device_type=rng.choices(['desktop','mobile','tablet',None],[65,24,8,3])[0],user_agent=None,
                    started_at=iso(start),ended_at=iso(end),resolution_status='resolved',
                    resolution_reason='Synthetic account-key association; no real tracking data.',
                    confidence=.48 if scenario=='uncertain_identity' else rng.choice([.70,.82,.91,.97]),
                    purpose='Simulated engagement, never observed private browsing',retain_until=iso(ref+timedelta(days=365)))
                n=rng.choices([1,2,3,4,5,6],[6,18,30,25,15,6])[0]
                for k in range(n):
                    kind=rng.choices(['view','search','download','add_to_cart','enquiry','quote_request'],[39,22,15,12,8,4])[0]
                    if scenario=='expanding' and j%4==0 and k==n-1:kind='quote_request'
                    p=rng.choice(preferred)
                    add_entity(s,m.ActivityEvent,session_id=web.id,product_id=None if kind=='search' and k%2 else p.id,
                        external_key=f'SYNTH-E-{k}',event_type=kind,search_query=p.subcategory or p.category if kind=='search' else None,
                        event_time=iso(start+timedelta(seconds=duration*(k+1)//(n+1))),details={'synthetic':True,'scenario':scenario})
            signal_count=0 if scenario in ('no_actionable_evidence','orders_only','supplier') else 1 if scenario in ('sparse','dormant','uncertain_identity') else rng.choices([1,2,3],[40,45,15])[0]
            for j in range(signal_count):
                kind=rng.choice(['hiring','news','website_update','import_export'])
                project=scenario in ('expanding','completed_project','conflicting_project') or (j==0 and i%4==0)
                if project:kind='project' if j%2==0 else 'tender'
                category=profile[1][j%len(profile[1])]
                age=rng.randint(3,35) if scenario in ('expanding','conflicting_project') else rng.randint(200,470) if scenario=='dormant' else rng.randint(15,200)
                published=ref-timedelta(days=age)
                status='conflicting' if scenario=='conflicting_project' else 'expired' if scenario=='dormant' or i%9==0 else 'active'
                source=7 if scenario=='uncertain_identity' else 8 if scenario=='dormant' else 5 if j%2==0 else 6
                description=f'Entirely simulated {kind} involving {category.lower()}; plausible {profile[3].lower()}. No real company project or confirmed procurement.'
                signal=add_entity(s,m.BusinessSignal,company_id=cid,source_id=source,external_key=f'SYNTH-S-{cid}-{j}',signal_type=kind,
                    title=f'Synthetic {scenario.replace("_"," ")} {kind} for account {cid}',description=description,category=category,
                    source_url=f'https://signals.example/{cid}/{j}',published_at=iso(published),discovered_at=iso(published+timedelta(hours=4)),
                    last_seen=iso(published+timedelta(days=min(age-1,rng.randint(0,8)),hours=4)),
                    confidence=.43 if scenario=='uncertain_identity' else rng.choice([.62,.74,.86,.95]),relevance=rng.choice([.52,.68,.83,.96]),
                    status=status,expires_at=iso(published+timedelta(days=45 if kind=='tender' else 180)) if i%3==0 else None,
                    location_id=locations[cid][0].id,project_status='completed' if scenario=='completed_project' else 'planned' if project else 'unknown')
                if scenario=='expanding' and j==0:retained[i]['versioned_signal_id']=signal.id
        # Unattributed simulated traffic stays unresolved; no fabricated company link.
        for i in range(24):
            start=ref-timedelta(days=10+i*9,hours=3)
            web=add_entity(s,m.WebSession,company_id=None,source_id=4,external_key=f'SYNTH-UNKNOWN-{i}',
                domain=None,device_type=None,started_at=iso(start),ended_at=iso(start+timedelta(minutes=2)),
                resolution_status='unresolved',resolution_reason=None,confidence=0,
                purpose='Synthetic unresolved traffic, no company attribution',retain_until=iso(ref+timedelta(days=365)))
            for j in range(2):
                add_entity(s,m.ActivityEvent,session_id=web.id,product_id=products[i%len(products)].id,
                    external_key=f'SYNTH-UNKNOWN-E-{j}',event_type='view' if j else 'search',
                    event_time=iso(start+timedelta(seconds=30*(j+1))),details={'synthetic':True,'unattributed':True})
        s.flush()
        clock.current=ref+timedelta(hours=1)
        materialize(s)
        catalogue_categories(s)
        sync_project_requirements(s)
        for recording,days in enumerate((180,60,0)):
            cutoff=ref-timedelta(days=days)
            clock.current=ref+timedelta(hours=6+recording)
            print('Evaluating original opportunity rules at '+iso(cutoff),flush=True)
            refresh_opportunities(s,iso(cutoff))
            s.flush()
        # A real simulated source revision, through protected ingestion/upsert and requirement versioning.
        clock.current=ref+timedelta(hours=12)
        for case in retained:
            if 'versioned_signal_id' not in case:continue
            signal=s.get(m.BusinessSignal,case['versioned_signal_id'])
            upsert(s,m.BusinessSignal,{'source_id':signal.source_id,'external_key':signal.external_key},
                {'description':signal.description+' Revised simulated scope adds power supply monitoring.', 'last_seen':iso(ref-timedelta(hours=1))})
        materialize(s,[x['versioned_signal_id'] for x in retained if 'versioned_signal_id' in x])
        sync_project_requirements(s)
        refresh_opportunities(s,iso(ref))
        for i,cid in enumerate(suppliers[:3]):
            offered=supplier_offers[cid]
            request=create_request(s,cid,f'SYNTH-REQUEST-{cid}','Synthetic component supply prospect evaluation',
                product_categories=sorted({p.category for p in offered}),target_regions=['Karnataka','Tamil Nadu','Maharashtra'],
                desired_profiles={'roles':['manufacturer','system_integrator']},search_filters={'limit':12})
            for days in (60,0):
                clock.current=ref+timedelta(hours=14)
                evaluate_request(s,request.id,f'SYNTH-EVAL-{cid}-{days}',iso(ref-timedelta(days=days)))
        s.flush()
        run=m.IngestionRun(source_id=1,started_at=iso(ref-timedelta(days=550)),completed_at=iso(ref+timedelta(hours=15)),
            status='completed',processed=sum(s.query(model).count() for model in [m.CompanyRecord,m.Order,m.WebSession,m.ActivityEvent,m.BusinessSignal]))
        s.add(run)
    with engine.begin() as connection:
        connection.exec_driver_sql('DROP INDEX demo_build_evidence_lookup')
        connection.exec_driver_sql('DROP INDEX demo_build_edge_evidence')
    engine.dispose()
    with readonly(target) as c:
        if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or c.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('Generated database integrity failure')
        content_hash=logical_hash(c)
        if c.execute('PRAGMA user_version').fetchone()[0]!=3:raise ValueError('Expected V3 schema')
    return {'generator_version':'phase3.5-v1','seed':seed,'company_count':company_count,'reference':reference,
        'synthetic':True,'original_sha256':AUTHORITATIVE_SHA,'logical_sha256':content_hash,
        'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
        'geography_sha256':hashlib.sha256((ROOT/'data/geography/cities.json').read_bytes()).hexdigest(),
        'scenarios':retained,'location_assignments':assignments,'identity_labels':identity_labels,'supplier_ids':suppliers,
        'evaluation_cutoffs':[iso(ref-timedelta(days=x)) for x in (180,60,0)],
        'recording_clock':'isolated process; models.datetime substituted for defaults only, restored after build',
        'engine_functions':['ingest.upsert','identity.resolve','graph.materialize','company_data.catalogue_categories',
            'company_data.add_role','company_data.add_capability','company_data.offer_product','projects.sync_project_requirements',
            'analytics.refresh_opportunities','pathfinder.create_request','pathfinder.evaluate_request','provenance.observe','provenance.snapshot_opportunity'],
        'historical_limit':'Current input status/reliability and profile state are not bitemporally versioned; retained evaluations are simulation cutoffs, not complete reconstruction.',
        'identity_strategy':'Explicit source account keys link primary records and most aliases; a representative alias subset plus every conflicting/insufficient fragment runs through original identity.resolve without changing its rules.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--seed',type=int,default=3501)
    parser.add_argument('--companies',type=int,default=110)
    parser.add_argument('--reference',default=DEFAULT_REFERENCE)
    args=parser.parse_args()
    output=safe_output(args.output)
    ref=datetime.fromisoformat(args.reference)
    if ref.tzinfo is None or ref.utcoffset()!=timedelta(0):parser.error('Reference must be timezone-aware UTC')
    if not 28<=args.companies<=120:parser.error('Supported bounded demo size: 28 to 120 companies')
    if hashlib.sha256(ORIGINAL.read_bytes()).hexdigest()!=AUTHORITATIVE_SHA:raise ValueError('Authoritative fixture differs from the agreed baseline')
    output.parent.mkdir(parents=True,exist_ok=True)
    fd,temp_name=tempfile.mkstemp(prefix=output.stem+'-building-',suffix='.sqlite',dir=output.parent)
    os.close(fd)
    temporary=Path(temp_name)
    try:
        manifest=build(temporary,args.seed,args.companies,iso(ref))
        # Staging is on the same filesystem. Exclusive hard-link publication also
        # refuses a concurrently created output on both Windows and POSIX.
        os.link(temporary,output)
        temporary.unlink()
        with output.with_suffix('.manifest.json').open('x',encoding='utf8') as f:json.dump(manifest,f,indent=2);f.write('\n')
        print(json.dumps({'output':str(output),'logical_sha256':manifest['logical_sha256'],'sha256':manifest['sha256']}),flush=True)
    finally:
        if temporary.exists():temporary.unlink()


if __name__=='__main__':
    if os.environ.get('PYTHONHASHSEED')!='0':
        raise SystemExit(subprocess.call([sys.executable,'-m','enhancement.generate',*sys.argv[1:]],
            env={**os.environ,'PYTHONHASHSEED':'0'}))
    main()
