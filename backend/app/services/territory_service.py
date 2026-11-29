"""Bounded bulk, read-only territory aggregation. No scoring or graph traversal."""
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
from urllib.parse import urlencode

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import load_only
from nextrace import models as m
from nextrace.freshness import signal_state
from .. import PROJECT_ROOT
from ..schemas import territory as t

LIMITS={'maximum_companies':2000,'maximum_locations':10000,'maximum_orders':20000,
    'maximum_events':100000,'maximum_page_size':100,'maximum_regions':12000,'maximum_account_observations':1000}
NOTES=[
    'Counts describe this stored demonstration dataset, not the Indian industrial economy.',
    'Companies are deduplicated within each region. Presence across several regions overlaps; regional company counts must not be summed as a national unique total.',
    'Company markers are current stored location context, not verified premises or historical transaction/project sites. Shared city coordinates are grouped without offsets.',
    'Order geography uses shipping location first, then billing, otherwise an explicit unmapped bucket. Billing/shipping are not counted twice. Customer coverage describes current company presence, independently of order destination.',
    'Only paid/fulfilled orders on trusted canonical record links contribute completed transactions. Unknown sellers stay unattributed; other sellers are separate from the selected supplier.',
    'Engagement has company-location context, never supplier attribution. Offering a product does not identify the supplier behind a browsing event.',
    'Signals use explicit location references when present, otherwise labelled company-location context. Freshness and requirement validity follow the existing rules; inferred category matches are not confirmed procurement.',
    'Stored customer suggestions use the latest retained evaluation per request at or before the reference. Recording may be later. Suggestions are not observed customers. Legacy product headers remain supplier-unattributed; future evaluation counts are separate.',
    'Event cutoffs use latest stored identity, location, catalogue, source and lifecycle knowledge; this is not exact historical geographic reconstruction.',
]
DISPLAY_MAP=PROJECT_ROOT/'data/geography/restricted-soi/local-display/india-outline-display.geojson'


def map_asset():
    enabled=os.environ.get('NEXTRACE_LOCAL_MAP')=='1'
    available=enabled and DISPLAY_MAP.is_file()
    return t.MapAsset(available=available,url='/territories/map' if available else None,
        reason='Opted-in local noncommercial SOI display reference.' if available else
        'Local restricted map is not enabled or is missing. City and regional exploration remains available.')


def key(kind,*values):
    return kind+':'+hashlib.sha256(json.dumps(values,ensure_ascii=True).encode()).hexdigest()[:16]


def norm(value):
    return ' '.join(str(value or '').casefold().split())


@lru_cache(maxsize=1)
def references():
    root=PROJECT_ROOT/'data/geography'
    try:
        cities=json.loads((root/'cities.json').read_text(encoding='utf8'))['cities']
        states=json.loads((root/'states-ut.json').read_text(encoding='utf8'))['states']
    except (OSError,ValueError,KeyError):
        return {},{}
    return {(norm(x['city']),norm(x['state'])):x for x in cities},{norm(x['name']):x for x in states}


def location_place(row):
    cities,states=references()
    country=row.country.strip() if row.country and row.country.strip() else 'Unknown country'
    india=norm(country) in ('india','in')
    country_id='IN' if india else key('country',norm(country)) if row.country and row.country.strip() else 'unmapped:country'
    state=states.get(norm(row.state)) if india else None
    state_id='IN-STATE-LGD-'+state['lgd_state_code'] if state else key('state',country_id,norm(row.state))
    city=cities.get((norm(row.city),norm(row.state))) if india else None
    city_id=city['geo_id'] if city else key('city',country_id,state_id,norm(row.city))
    lat,lon=row.latitude,row.longitude
    valid=all(type(v) in (int,float) and math.isfinite(v) for v in (lat,lon)) and -90<=lat<=90 and -180<=lon<=180
    basis='stored_location_coordinates' if valid else 'unavailable'
    source='Stored location; precision not verified' if valid else None
    precision=None
    if city:
        if not valid:
            lat,lon=city['latitude'],city['longitude']
            basis='public_city_reference_from_stored_name'
        elif lat==city['latitude'] and lon==city['longitude']:
            basis='stored_city_reference_marker'
        if basis!='stored_location_coordinates':
            source=city['coordinate_source']+' (Wikidata CC0)'
            precision=city['coordinate_precision_degrees']
    elif not valid:lat,lon=None,None
    return t.GeographicPlace(id=city_id,level='city',name=row.city or 'Unknown city',
        country_id=country_id,country='India' if india else country,state_id=state_id,state=row.state,
        city_id=city_id,city=row.city,lgd_state_code=state['lgd_state_code'] if state else None,
        latitude=lat,longitude=lon,coordinate_basis=basis,coordinate_source=source,coordinate_precision_degrees=precision,
        qualification='City-level representative context, not a real factory or verified premises. Source precision is not positional accuracy.' if city else
        'Stored location context; coordinate precision and premises verification are not established.')


UNKNOWN=t.GeographicPlace(id='unmapped:city',level='city',name='No stored location',country_id='unmapped:country',
    country='Unknown country',state_id='unmapped:state',state=None,city_id='unmapped:city')


def region_of(place,level):
    if level=='city':return place
    values={'level':level,'latitude':None,'longitude':None,'coordinate_basis':'not_applicable',
        'coordinate_source':None,'coordinate_precision_degrees':None,'city_id':None,'city':None}
    if level=='country':values.update(id=place.country_id,name=place.country,state_id=None,state=None,lgd_state_code=None)
    else:values.update(id=place.state_id or 'unmapped:state',name=place.state or 'Unknown state')
    return place.model_copy(update=values)


def distribution(values):
    return [t.Distribution(label=k,count=n) for k,n in sorted(Counter(v or 'Unknown' for v in values).items(),key=lambda x:(-x[1],x[0]))]


def money(orders,amount=None):
    buckets=defaultdict(lambda:[0,0])
    for row in orders:
        if row.status in ('paid','fulfilled'):
            buckets[row.currency][0]+=1
            buckets[row.currency][1]+=row.total_paise if amount is None else amount[row.id]
    return [t.MoneyTotal(currency=k,completed_order_count=v[0],completed_value_paise=str(v[1])) for k,v in sorted(buckets.items())]


def bounded(s,model,limit,condition=None):
    query=select(model)
    # Avoid deserializing private activity payloads or large unused scoring JSON.
    fields={
        m.Company:['id','legal_name','industry','verification_status'],
        m.Product:['id','name','sku','category'],
        m.ActivityEvent:['id','session_id','product_id','event_time'],
        m.WebSession:['id','company_id','started_at'],
        m.Opportunity:['id','company_id','product_id','status','as_of'],
        m.BusinessSignal:['id','company_id','source_id','signal_type','category','published_at','discovered_at','last_seen','confidence','relevance','status','expires_at','location_id','project_status'],
    }.get(model)
    if fields:query=query.options(load_only(*(getattr(model,f) for f in fields)))
    if condition is not None:query=query.where(condition)
    if len(result:=list(s.scalars(query.limit(limit+1))))>limit:
        raise HTTPException(503,'Territory exceeds the supported data work budget')
    return result


class TerritoryData:
    def __init__(self,s,query,reference,mode):
        self.s=s;self.q=query;self.cutoff=reference.isoformat(timespec='seconds')
        self.reference={'as_of':reference,'reference_mode':mode}
        self.companies={r.id:r for r in bounded(s,m.Company,2000)}
        self.locations=bounded(s,m.Location,10000)
        self.locations_by_company=defaultdict(list)
        self.loc={r.id:r for r in self.locations}
        self.places={r.id:location_place(r) for r in self.locations}
        for r in self.locations:self.locations_by_company[r.company_id].append(r)
        self.presence={cid:[self.places[r.id] for r in self.locations_by_company[cid]] or [UNKNOWN] for cid in self.companies}
        self.roles=bounded(s,m.CompanyRole,10000)
        self.products={r.id:r for r in bounded(s,m.Product,5000)}
        self.offerings=bounded(s,m.CompanyOffering,50000)
        self.supplier_ids={r.company_id for r in self.offerings}
        self.links={r.record_id:r.company_id for r in bounded(s,m.RecordLink,10000) if r.confidence_status in ('verified','probable')}
        self.orders=bounded(s,m.Order,20000,func.julianday(m.Order.order_date)<=func.julianday(self.cutoff))
        self.orders=[r for r in self.orders if r.record_id in self.links]
        self.items=bounded(s,m.OrderItem,50000)
        self.items_by_order=defaultdict(list)
        for r in self.items:self.items_by_order[r.order_id].append(r)
        self.sessions={r.id:r for r in bounded(s,m.WebSession,20000,func.julianday(m.WebSession.started_at)<=func.julianday(self.cutoff))}
        self.events=[r for r in bounded(s,m.ActivityEvent,100000,func.julianday(m.ActivityEvent.event_time)<=func.julianday(self.cutoff)) if r.session_id in self.sessions]
        self.sources={r.id:r for r in bounded(s,m.Source,2000)}
        self.signals=bounded(s,m.BusinessSignal,20000,(func.julianday(m.BusinessSignal.published_at)<=func.julianday(self.cutoff)) & (func.julianday(m.BusinessSignal.discovered_at)<=func.julianday(self.cutoff)))
        self.signal_by_id={r.id:r for r in self.signals}
        self.signal_owners={r.id:{r.company_id} if r.company_id in self.companies else set() for r in self.signals}
        associations=bounded(s,m.GraphEdge,20000,(m.GraphEdge.relationship_type=='COMPANY_ASSOCIATED_WITH_PROJECT') & (m.GraphEdge.relationship_kind=='observed') & m.GraphEdge.confidence_status.in_(['verified','probable']) & m.GraphEdge.status.in_(['active','superseded']) & (func.julianday(m.GraphEdge.first_seen)<=func.julianday(self.cutoff)) & (m.GraphEdge.valid_to.is_(None) | (func.julianday(m.GraphEdge.valid_to)>func.julianday(self.cutoff))))
        for r in associations:
            if r.target_entity_id in self.signal_owners and r.source_entity_id in self.companies:self.signal_owners[r.target_entity_id].add(r.source_entity_id)
        self.signal_states={r.id:signal_state(r,self.sources[r.source_id],self.cutoff) for r in self.signals}
        self.requirements={r.id:r for r in bounded(s,m.ProjectRequirement,20000,(func.julianday(m.ProjectRequirement.valid_from)<=func.julianday(self.cutoff)) & (m.ProjectRequirement.valid_to.is_(None) | (func.julianday(m.ProjectRequirement.valid_to)>func.julianday(self.cutoff)))) if r.signal_id in self.signal_by_id and self.signal_states[r.signal_id]['eligible']}
        rejected=set(s.scalars(select(m.GraphEdge.evidence_id)
            .join(m.RequirementProductMatch,m.RequirementProductMatch.evidence_id==m.GraphEdge.evidence_id)
            .join(m.ProjectRequirement,m.ProjectRequirement.id==m.RequirementProductMatch.requirement_id)
            .where(m.GraphEdge.confidence_status=='rejected',
                ((m.GraphEdge.source_entity_id==m.RequirementProductMatch.requirement_id)&(m.GraphEdge.target_entity_id==m.RequirementProductMatch.product_id))|
                ((m.GraphEdge.source_entity_id==m.ProjectRequirement.signal_id)&(m.GraphEdge.target_entity_id==m.RequirementProductMatch.requirement_id)))))
        self.matches=[r for r in bounded(s,m.RequirementProductMatch,50000) if r.requirement_id in self.requirements and r.evidence_id not in rejected]
        self.opportunities=bounded(s,m.Opportunity,50000)
        requests={r.id:r for r in bounded(s,m.ProspectRequest,5000)}
        evaluations=bounded(s,m.ProspectEvaluation,20000,func.julianday(m.ProspectEvaluation.as_of)<=func.julianday(self.cutoff))
        latest={}
        for e in evaluations:
            if e.request_id not in latest or (e.as_of,e.evaluated_at,e.id)>(latest[e.request_id].as_of,latest[e.request_id].evaluated_at,latest[e.request_id].id):latest[e.request_id]=e
        evals={r.id:r for r in latest.values()}
        self.suggestions=[]
        for r in bounded(s,m.ProspectRecommendation,50000):
            e=evals.get(r.evaluation_id)
            if e is None:continue
            request=requests.get(e.request_id)
            if not request or query.supplier_id and request.requesting_company_id!=int(query.supplier_id):continue
            if query.product_id and int(query.product_id) not in e.request_snapshot.get('effective_product_ids',[]):continue
            if query.category and not any(self.products.get(p) and self.products[p].category==query.category for p in e.request_snapshot.get('effective_product_ids',[])):continue
            self.suggestions.append(r)
        self.validate_filters()
        self.product_ids={p.id for p in self.products.values() if (not query.product_id or p.id==int(query.product_id)) and (not query.category or p.category==query.category)}
        self.order_products={r.id:{i.product_id for i in self.items_by_order[r.id]} for r in self.orders}
        self.filtered_orders=[r for r in self.orders if not (query.product_id or query.category) or self.order_products[r.id]&self.product_ids]
        self.filtered_events=[r for r in self.events if not (query.product_id or query.category) or r.product_id in self.product_ids]
        matched_signals={self.requirements[r.requirement_id].signal_id for r in self.matches if r.product_id in self.product_ids}
        categories={self.products[x].category for x in self.product_ids}
        self.filtered_signals=[r for r in self.signals if not (query.product_id or query.category) or r.category in categories or r.id in matched_signals]
        self.filtered_matches=[r for r in self.matches if r.product_id in self.product_ids]
        self.filtered_opportunities=[r for r in self.opportunities if r.product_id in self.product_ids]
        affinity={self.links[r.record_id] for r in self.filtered_orders}
        affinity.update(self.sessions[r.session_id].company_id for r in self.filtered_events)
        affinity.update(cid for r in self.filtered_matches for cid in self.signal_owners[self.requirements[r.requirement_id].signal_id])
        affinity.update(r.company_id for r in self.filtered_opportunities)
        roles=defaultdict(set)
        for r in self.roles:roles[r.company_id].add(r.role)
        self.classifications={cid:self.classify(cid) for cid in self.companies}
        self.base_ids={cid for cid,c in self.companies.items() if
            (not query.industry or (c.industry or 'Unknown')==query.industry) and
            (not query.role or query.role in roles[cid]) and
            (not query.q or norm(query.q) in norm(c.legal_name+' '+(c.industry or ''))) and
            (not (query.product_id or query.category) or cid in affinity) and
            (query.relationship=='all' or query.relationship in self.classifications[cid])}
        self.visible_ids={cid for cid in self.base_ids if any(self.geo_matches(p) for p in self.presence[cid])}

    def validate_filters(self):
        q=self.q
        for value,available,name in [(q.supplier_id,{str(x) for x in self.supplier_ids},'supplier'),(q.product_id,{str(x) for x in self.products},'product'),
            (q.industry,{c.industry or 'Unknown' for c in self.companies.values()},'industry'),(q.role,{r.role for r in self.roles},'role'),(q.category,{p.category for p in self.products.values()},'category')]:
            if value is not None and value not in available:raise HTTPException(422,'Unknown territory '+name+' option')
        for field in ('country_id','state_id','city_id'):
            value=getattr(q,field)
            if value and value not in {getattr(p,field) for places in self.presence.values() for p in places}:raise HTTPException(422,'Unknown territory '+field)

    def geo_matches(self,place,region=None):
        q=self.q
        return all(not value or getattr(place,name)==value for name,value in [('country_id',q.country_id),('state_id',q.state_id),('city_id',q.city_id)]) and (region is None or region_of(place,region.level).id==region.id)

    def order_place(self,row):
        return self.places.get(row.shipping_location_id) or self.places.get(row.billing_location_id) or UNKNOWN

    def signal_places(self,row):
        if row.location_id in self.places:return [self.places[row.location_id]]
        return [p for cid in self.signal_owners[row.id] for p in self.presence[cid]] or [UNKNOWN]

    def selected_orders(self,cid=None):
        return [r for r in self.filtered_orders if (cid is None or self.links[r.record_id]==cid) and
            (not self.q.supplier_id or r.seller_company_id==int(self.q.supplier_id))]

    def purchase_money(self,orders):
        amounts={r.id:sum(i.subtotal_paise for i in self.items_by_order[r.id] if i.product_id in self.product_ids) for r in orders} if self.q.product_id or self.q.category else None
        return money(orders,amounts)

    def classify(self,cid):
        rows=[r for r in self.orders if self.links[r.record_id]==cid and
            (not (self.q.product_id or self.q.category) or any((not self.q.product_id or i.product_id==int(self.q.product_id)) and (not self.q.category or self.products[i.product_id].category==self.q.category) for i in self.items_by_order[r.id]))]
        supplier=int(self.q.supplier_id) if self.q.supplier_id else None
        selected=[r for r in rows if supplier is None or r.seller_company_id==supplier]
        completed=any(r.status in ('paid','fulfilled') and r.seller_company_id is not None for r in selected)
        states=[]
        if completed:states.append('completed_customer')
        if selected:states.append('recorded_order_relationship')
        if selected and not completed:states.append('recorded_order_only')
        if any(r.company_id==cid for r in self.suggestions):states.append('stored_suggestion')
        if supplier is not None and any(r.seller_company_id is not None and r.seller_company_id!=supplier and r.status in ('paid','fulfilled') for r in rows):states.append('other_supplier_customer')
        if any(r.seller_company_id is None for r in rows):states.append('unattributed_orders')
        if not rows:states.append('no_observed_relationship')
        return states

    def contributing(self,region=None):
        ids={cid for cid in self.visible_ids if any(self.geo_matches(p,region) for p in self.presence[cid])}
        orders=[r for r in self.selected_orders() if self.links[r.record_id] in self.base_ids and self.geo_matches(self.order_place(r),region)]
        events=[r for r in self.filtered_events if self.sessions[r.session_id].company_id in ids]
        signals=[r for r in self.filtered_signals if self.signal_owners[r.id]&self.base_ids and any(self.geo_matches(p,region) for p in self.signal_places(r))]
        return ids,orders,events,signals

    def metrics(self,region=None):
        ids,orders,events,signals=self.contributing(region)
        q=self.q
        locs=[r for r in self.locations if r.company_id in ids and self.geo_matches(self.places[r.id],region)]
        mapped={cid for cid in ids if any(p.latitude is not None and p.longitude is not None and self.geo_matches(p,region) for p in self.presence[cid])}
        completed=[r for r in orders if r.status in ('paid','fulfilled')]
        signal_ids={r.id for r in signals}
        reqs={r.id for r in self.requirements.values() if r.signal_id in signal_ids}
        opportunities=[r for r in self.filtered_opportunities if r.company_id in ids]
        sessions={r.session_id for r in events} if q.product_id or q.category else {r.id for r in self.sessions.values() if r.company_id in ids}
        count=lambda state:sum(state in self.classifications[cid] for cid in ids)
        unresolved=region is None and not any([q.country_id,q.state_id,q.city_id,q.industry,q.role,q.q,q.relationship!='all'])
        return t.TerritoryMetrics(company_count=len(ids),location_count=len(locs),mapped_company_count=len(mapped),unmapped_company_count=len(ids-mapped),
            order_count=len(orders),completed_order_count=len(completed),unlocated_order_count=sum(self.order_place(r).id==UNKNOWN.id for r in orders),
            completed_customers=count('completed_customer'),recorded_order_companies=count('recorded_order_relationship'),recorded_only_customers=count('recorded_order_only'),
            stored_suggestion_companies=count('stored_suggestion'),other_supplier_customers=count('other_supplier_customer'),unattributed_order_companies=count('unattributed_orders'),no_observed_relationship_companies=count('no_observed_relationship'),
            session_count=len(sessions),event_count=len(events),unattributed_session_count=sum(r.company_id is None for r in self.sessions.values()) if unresolved else 0,
            unattributed_event_count=sum(self.sessions[r.session_id].company_id is None for r in self.filtered_events) if unresolved else 0,engaged_company_count=len({self.sessions[r.session_id].company_id for r in events}),
            signal_count=len(signals),eligible_signal_count=sum(self.signal_states[r.id]['eligible'] for r in signals),ineligible_signal_count=sum(not self.signal_states[r.id]['eligible'] for r in signals),
            explicit_location_signal_count=sum(r.location_id in self.places for r in signals),company_context_signal_count=sum(r.location_id not in self.places for r in signals),
            active_requirement_count=len(reqs),requirement_match_count=sum(r.requirement_id in reqs for r in self.filtered_matches),stored_opportunity_count=len(opportunities),future_evaluation_count=sum(r.as_of>self.cutoff for r in opportunities),purchase_totals=self.purchase_money(orders))

    def mark(self,row):
        return t.GeographicLocation(**self.places[row.id].model_dump(),location_id=str(row.id),company_id=str(row.company_id),
            address_type=row.address_type,is_primary=row.is_primary,synthetic=self.companies[row.company_id].verification_status=='synthetic')

    def overview(self):
        ids,orders,events,signals=self.contributing()
        places=[p for cid in ids for p in self.presence[cid] if self.geo_matches(p)]
        return t.TerritoryOverview(**self.reference,metrics=self.metrics(),country_count=len({p.country_id for p in places if p.country_id!='unmapped:country'}),
            state_count=len({p.state_id for p in places if p.state}),city_count=len({p.city_id for p in places if p.city}),
            industries=distribution(self.companies[cid].industry for cid in ids),roles=distribution(role for cid,role in {(r.company_id,r.role) for r in self.roles if r.company_id in ids}),
            signal_states=distribution(self.signal_states[r.id]['effective_status'] for r in signals),interpretation=NOTES,filters=self.q)

    def regions(self):
        regions={region_of(p,self.q.group_by).id:region_of(p,self.q.group_by) for cid in self.base_ids for p in self.presence[cid] if self.geo_matches(p)}
        for row in self.selected_orders():
            p=self.order_place(row)
            if self.links[row.record_id] in self.base_ids and self.geo_matches(p):regions.setdefault(region_of(p,self.q.group_by).id,region_of(p,self.q.group_by))
        for row in self.filtered_signals:
            if self.signal_owners[row.id]&self.base_ids:
                for p in self.signal_places(row):
                    if self.geo_matches(p):regions.setdefault(region_of(p,self.q.group_by).id,region_of(p,self.q.group_by))
        if len(regions)>12000:raise HTTPException(503,'Too many territory regions')
        items=[]
        for region in regions.values():
            ids,orders,events,signals=self.contributing(region)
            items.append(t.TerritoryRegion(region=region,metrics=self.metrics(region),industries=distribution(self.companies[cid].industry for cid in ids),signal_states=distribution(self.signal_states[r.id]['effective_status'] for r in signals)))
        return t.TerritoryRegions(**self.reference,group_by=self.q.group_by,items=sorted(items,key=lambda r:(-r.metrics.company_count,r.region.name,r.region.id)),total=len(items),interpretation=NOTES)

    def company_page(self):
        ordered=sorted(self.visible_ids,key=lambda cid:(norm(self.companies[cid].legal_name),cid))
        items=[]
        for cid in ordered[(self.q.page-1)*self.q.page_size:self.q.page*self.q.page_size]:
            c=self.companies[cid];rows=self.selected_orders(cid)
            items.append(t.TerritoryCompany(id=str(cid),legal_name=c.legal_name,industry=c.industry,verification_status=c.verification_status,
                locations=[self.mark(r) for r in self.locations_by_company[cid] if self.geo_matches(self.places[r.id])],relationship_states=self.classifications[cid],
                completed_order_count=sum(r.status in ('paid','fulfilled') for r in rows),purchase_totals=self.purchase_money(rows),event_count=sum(self.sessions[r.session_id].company_id==cid for r in self.filtered_events),
                eligible_signal_count=sum(cid in self.signal_owners[r.id] and self.signal_states[r.id]['eligible'] for r in self.filtered_signals),
                stored_opportunity_count=sum(r.company_id==cid for r in self.filtered_opportunities),stored_suggestion_count=sum(r.company_id==cid for r in self.suggestions),
                account_href='/accounts/'+str(cid)+'?'+urlencode({'as_of':self.cutoff,'reference_mode':'explicit'})))
        return t.TerritoryCompanies(**self.reference,items=items,total=len(ordered),page=self.q.page,page_size=self.q.page_size,total_pages=(len(ordered)+self.q.page_size-1)//self.q.page_size,interpretation=NOTES)

    def product_page(self):
        ids,orders,events,signals=self.contributing()
        rows=[]
        for pid in self.product_ids:
            p=self.products[pid];o=[r for r in orders if r.status in ('paid','fulfilled') and pid in self.order_products[r.id]]
            lines=[i for r in o for i in self.items_by_order[r.id] if i.product_id==pid]
            amounts={r.id:sum(i.subtotal_paise for i in self.items_by_order[r.id] if i.product_id==pid) for r in o}
            e=[r for r in events if r.product_id==pid]
            req=sum(r.product_id==pid and self.requirements[r.requirement_id].signal_id in {x.id for x in signals} for r in self.filtered_matches)
            suppliers={r.company_id for r in self.offerings if r.product_id==pid}
            rows.append(t.TerritoryProduct(id=str(pid),name=p.name,sku=p.sku,category=p.category,completed_order_count=len(o),quantity=str(sum(i.quantity for i in lines)),
                purchase_totals=money(o,amounts),event_count=len(e),engaged_company_count=len({self.sessions[r.session_id].company_id for r in e}),requirement_match_count=req,
                offering_supplier_count=len(suppliers),offered_by_selected_supplier=int(self.q.supplier_id) in suppliers if self.q.supplier_id else None))
        rows.sort(key=lambda r:(-r.event_count,-r.completed_order_count,r.name,int(r.id)))
        return t.TerritoryProducts(**self.reference,items=rows[(self.q.page-1)*self.q.page_size:self.q.page*self.q.page_size],total=len(rows),page=self.q.page,page_size=self.q.page_size,total_pages=(len(rows)+self.q.page_size-1)//self.q.page_size,interpretation=NOTES)

    def metadata(self):
        regions={level:{region_of(p,level).id:region_of(p,level) for places in self.presence.values() for p in places} for level in ('country','state','city')}
        sort=lambda level:sorted(regions[level].values(),key=lambda r:(r.name,r.id))
        return t.TerritoryMetadata(**self.reference,suppliers=[t.Choice(id=str(cid),label=self.companies[cid].legal_name) for cid in sorted(self.supplier_ids)],
            products=[t.Choice(id=str(p.id),label=p.name,category=p.category) for p in sorted(self.products.values(),key=lambda p:(p.name,p.id))],
            categories=sorted({p.category for p in self.products.values()}),industries=sorted({c.industry or 'Unknown' for c in self.companies.values()}),roles=sorted({r.role for r in self.roles}),
            countries=sort('country'),states=sort('state'),cities=sort('city'),map_asset=map_asset(),limits=LIMITS,interpretation=NOTES)
