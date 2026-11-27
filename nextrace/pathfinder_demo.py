"""Additive fictional fixtures. Existing input records are retained without reseeding."""
import json
from pathlib import Path
from sqlalchemy import select
from .models import *
from .db import add_entity
from .identity import normalize_name
from .provenance import observe
from .company_data import add_role,add_capability,offer_product,catalogue_categories
from .graph import materialize
from .projects import sync_project_requirements
from .pathfinder import create_request,evaluate_request,evaluation_results

AS_OF='2026-11-26T00:00:00+00:00'


def demo(s):
    legacy_source=s.get(Source,1)
    if legacy_source is None or legacy_source.kind!='synthetic':
        raise ValueError('The additive demo requires the original synthetic source registry')
    fixture=Path(__file__).resolve().parents[1]/'data'/'synthetic.json'
    legacy_keys={item['key'] for item in json.loads(fixture.read_text())['orders']}
    source=s.scalar(select(Source).where(Source.name=='Synthetic Opportunity Pathfinder demonstration'))
    if source is None:
        source=Source(name='Synthetic Opportunity Pathfinder demonstration',kind='synthetic',reference='https://pathfinder-demo.example',
            independence_group='pathfinder-demo-fixture',reliability=.85,collected_at=AS_OF,
            purpose='Fictional warehouse automation prospect-discovery validation')
        s.add(source)
        s.flush()
    supplier=_company(s,source,'Synthetic NexTrace Component Supply','Robotics','Bengaluru','Karnataka','560001')
    fact=_fact(s,supplier,source,'business_role','supplier','Fictional robotics component supplier')
    add_role(s,supplier.id,'supplier',fact.id,.95,AS_OF)
    add_role(s,supplier.id,'distributor',fact.id,.9,AS_OF)
    for product in s.scalars(select(Product)):
        evidence=_fact(s,supplier,source,'offered_sku',product.sku,'Synthetic supplier carries the existing demo catalogue')
        offer_product(s,supplier.id,product.id,evidence.id,AS_OF)
    # Version 1/2 represented one implicit supplier. Attribute only the preserved legacy order IDs.
    # Later unowned imported orders stay unresolved and cannot establish a never-ordered claim.
    legacy=s.scalars(select(Order).where(Order.external_key.in_(legacy_keys),Order.source_id==1,Order.seller_company_id.is_(None)))
    for order in legacy:
        order.seller_company_id=supplier.id
        _fact(s,supplier,source,'legacy_order_seller',str(order.id),
              'Synthetic fixture assigns the original single-supplier demo order to this business')
    definitions=[
        ('Synthetic Bayline Integration Works','Industrial automation','Bengaluru','Karnataka','560001','system_integrator',True),
        ('Synthetic Coromandel Warehouse Systems','Warehousing and logistics','Chennai','Tamil Nadu','600001','industrial_service_provider',True),
        ('Synthetic Deccan Industrial Devices','Electronics manufacturing','Hyderabad','Telangana','500001','manufacturer',False)]
    for index,(name,industry,city,state,pin,role,active) in enumerate(definitions):
        company=_company(s,source,name,industry,city,state,pin)
        fact=_fact(s,company,source,'business_role',role,'Fictional business classification')
        add_role(s,company.id,role,fact.id,.9,AS_OF)
        add_role(s,company.id,'customer',fact.id,.8,AS_OF)
        if active:
            capability=_fact(s,company,source,'technical_capability','warehouse automation',
                'Fictional company integrates conveyor control and warehouse automation systems')
            add_capability(s,company.id,'technical','warehouse automation',capability.id,.9,AS_OF)
        coverage=_fact(s,company,source,'coverage','South India','Fictional regional service coverage')
        add_capability(s,company.id,'coverage','South India',coverage.id,.85,AS_OF)
        if index==0:
            certificate=_fact(s,company,source,'certification','SYNTH-QUALITY-9001','Fictional certification label, unverified outside the demonstration')
            add_capability(s,company.id,'certification','SYNTH-QUALITY-9001',certificate.id,.75,AS_OF)
        location=s.scalar(select(Location).where(Location.company_id==company.id,Location.is_primary==True))
        key=f'PATHFINDER-PROJECT-{index}'
        signal=s.scalar(select(BusinessSignal).where(BusinessSignal.source_id==source.id,BusinessSignal.external_key==key))
        if signal is None:
            signal=add_entity(s,BusinessSignal,company_id=company.id,source_id=source.id,external_key=key,
                signal_type='project' if index!=1 else 'tender',
                title='SYNTHETIC warehouse automation deployment',
                description='Fictional warehouse automation project considering sensors, motors and PLC controllers.',
                category='Sensors',source_url=f'https://pathfinder-demo.example/projects/{index}',
                published_at='2026-11-20T00:00:00+00:00',discovered_at='2026-11-21T00:00:00+00:00',
                last_seen=AS_OF,confidence=.9,relevance=.95,project_status='active' if active else 'completed',
                location_id=location.id)
        # A completed project remains historical. A separate fresh component signal supplies optional demand evidence.
        if index==2:
            key='PATHFINDER-ANNOUNCEMENT-2'
            if s.scalar(select(BusinessSignal.id).where(BusinessSignal.source_id==source.id,BusinessSignal.external_key==key)) is None:
                add_entity(s,BusinessSignal,company_id=company.id,source_id=source.id,external_key=key,signal_type='news',
                    title='SYNTHETIC industrial sensor production announcement',description='Fictional electronics company is considering sensor assemblies.',
                    category='Sensors',source_url='https://pathfinder-demo.example/announcements/2',
                    published_at='2026-11-22T00:00:00+00:00',discovered_at='2026-11-23T00:00:00+00:00',last_seen=AS_OF,
                    confidence=.75,relevance=.8)
    # Enrich an existing prospect using additive capability/role facts.
    existing=s.scalar(select(Company).where(Company.legal_name=='Stratavale Printing Pvt Ltd'))
    if existing:
        fact=_fact(s,existing,source,'business_role','system_integrator','Fictional additional business role supplied for the demo')
        add_role(s,existing.id,'system_integrator',fact.id,.8,AS_OF)
    catalogue_categories(s)
    s.flush()
    materialize(s)
    sync_project_requirements(s)
    request=create_request(s,supplier.id,'warehouse-south-india-v1',
        'Enter the warehouse automation market in South India with robotics components',
        target_industries=['Industrial automation','Warehousing and logistics','Robotics'],target_regions=['South India'],
        product_categories=['Sensors','Motors','Controllers','Industrial automation'],
        desired_profiles={'roles':['system_integrator','industrial_service_provider','oem']},
        required_criteria=['warehouse automation'],search_filters={'limit':10})
    evaluation=evaluate_request(s,request.id,'demo-evaluation-v3','2026-11-27T00:00:00+00:00')
    return evaluation_results(s,evaluation.id)


def _fact(s,company,source,attribute,value,text):
    return observe(s,company.id,source.id,attribute,value,text,.9,AS_OF,AS_OF,AS_OF)


def _company(s,source,name,industry,city,state,pin):
    prior=s.scalar(select(CompanyRecord).where(CompanyRecord.source_id==source.id,CompanyRecord.external_key==normalize_name(name)))
    if prior is not None:
        link=s.get(RecordLink,prior.id)
        if link is None:
            raise ValueError('Synthetic fixture identity requires review')
        return s.get(Company,link.company_id)
    if s.scalar(select(Company.id).where(Company.normalized_name==normalize_name(name))) is not None:
        raise ValueError('A same-name company exists outside this fixture; review identity before adding')
    company=add_entity(s,Company,legal_name=name,normalized_name=normalize_name(name),industry=industry,
        description='Fictional industrial company for the Opportunity Pathfinder demonstration',
        website='https://'+normalize_name(name)+'.example',company_size='50-200',identity_confidence=.95)
    for field,value in [('industry',industry),('company_size','50-200'),('company_name',name)]:
        _fact(s,company,source,field,value,'Fictional company field supplied by the synthetic fixture')
    record=add_entity(s,CompanyRecord,source_id=source.id,external_key=normalize_name(name),raw_name=name,
        normalized_name=normalize_name(name),raw_gstin='SYNTH-'+str(company.id),gstin='SYNTH-'+str(company.id),
        raw_email=f'procurement@{normalize_name(name)}.example',domain=f'{normalize_name(name)}.example',observed_at=AS_OF)
    s.add(RecordLink(record_id=record.id,company_id=company.id,confidence=.95,method='explicit_synthetic_fixture_account',
        explanation='Fictional account identity supplied in the fixture, independent of shared attributes'))
    add_entity(s,Location,company_id=company.id,source_id=source.id,address_type='registered',
        address_line='Fictional industrial estate',city=city,district=city,state=state,pin_code=pin,is_primary=True,
        confidence=.9,observed_at=AS_OF)
    # Explicit registry-row provenance prevents generic graph materialization from selecting an unrelated source.
    created=s.get(Entity,company.id).created_at
    observe(s,company.id,source.id,'record',str(company.id),'Synthetic company record',.95,created,created,created)
    s.flush()
    return company
