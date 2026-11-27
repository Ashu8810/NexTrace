"""All four workflows query the same canonical links and evidence records."""
from collections import defaultdict
from datetime import datetime
from sqlalchemy import select, text, delete
from .models import *
from .identity import normalize_name, normalize_phone

WEIGHTS={'history':.15,'browsing':.25,'external':.15,'peers':.15,'project':.30}
from .freshness import signal_state
from .projects import sync_project_requirements, project_matches
from .provenance import snapshot_opportunity

def rows(s, sql, **params):
    return [dict(r) for r in s.execute(text(sql),params).mappings()]

def purchase_summary(s, as_of, requesting_business_id=None):
    return rows(s,'''SELECT c.id company_id,c.legal_name,c.industry,
        COUNT(o.id) order_count, COALESCE(SUM(o.total_paise),0) value_paise,
        MAX(o.order_date) last_purchase, MIN(o.order_date) first_purchase,
        COALESCE(AVG(o.total_paise),0) average_order_paise
        FROM companies c LEFT JOIN record_links l ON l.company_id=c.id AND l.confidence_status IN ('verified','probable')
        LEFT JOIN orders o ON o.record_id=l.record_id AND o.status IN ('paid','fulfilled') AND o.order_date<=:as_of AND (:seller IS NULL OR o.seller_company_id=:seller)
        GROUP BY c.id ORDER BY value_paise DESC,c.id''',as_of=as_of,seller=requesting_business_id)

def territory(s, as_of, **filters):
    requesting_business_id=filters.pop('requesting_business_id',None)
    allowed={'city','district','state','pin_code','industry','product_category','min_value_paise','purchased_since'}
    if set(filters)-allowed:
        raise ValueError('Unsupported territory filter')
    results=[]
    for account in purchase_summary(s,as_of,requesting_business_id):
        locations=rows(s,'SELECT city,district,state,pin_code FROM locations WHERE company_id=:id',id=account['company_id'])
        if any(k in filters for k in ('city','district','state','pin_code')):
            if not any(all(str(loc[k]).lower()==str(v).lower() for k,v in filters.items() if k in loc) for loc in locations):
                continue
        if filters.get('industry') and account['industry']!=filters['industry']:
            continue
        if account['value_paise']<filters.get('min_value_paise',0):
            continue
        if filters.get('purchased_since') and (not account['last_purchase'] or account['last_purchase']<filters['purchased_since']):
            continue
        categories=rows(s,'''SELECT DISTINCT p.category FROM products p JOIN order_items i ON i.product_id=p.id
            JOIN orders o ON o.id=i.order_id JOIN record_links l ON l.record_id=o.record_id
            WHERE l.company_id=:id AND l.confidence_status IN ('verified','probable') AND o.order_date<=:as_of AND o.status IN ('paid','fulfilled') AND (:seller IS NULL OR o.seller_company_id=:seller)''',id=account['company_id'],as_of=as_of,seller=requesting_business_id)
        if filters.get('product_category') and filters['product_category'] not in {x['category'] for x in categories}:
            continue
        account.update(locations=locations,product_categories=[x['category'] for x in categories])
        results.append(account)
    return sorted(results,key=lambda x:(-x['value_paise'], -(datetime.fromisoformat(x['last_purchase']).timestamp() if x['last_purchase'] else 0),x['company_id']))

def search(s, query):
    query=query.strip()
    name=normalize_name(query)
    return rows(s,'''SELECT DISTINCT c.id,c.legal_name,c.industry,c.identity_confidence
        FROM companies c LEFT JOIN record_links l ON l.company_id=c.id AND l.confidence_status IN ('verified','probable')
        LEFT JOIN company_records r ON r.id=l.record_id
        LEFT JOIN company_identifiers i ON i.company_id=c.id
        WHERE instr(c.normalized_name,:name)>0 OR instr(r.normalized_name,:name)>0
        OR r.gstin=:gst OR r.domain=:domain OR r.phone=:phone OR i.normalized_value IN (:gst,:domain,:phone)
        ORDER BY c.id''',name=name or '__empty__',gst=query.upper(),domain=query.lower(),phone=normalize_phone(query)) if query else []

def evidence_details(s, entity_ids):
    if not entity_ids:
        return []
    evidence=list(s.scalars(select(Evidence).where(Evidence.entity_id.in_(entity_ids))))
    return [dict(id=e.id,entity_id=e.entity_id,attribute=e.attribute_name,value=e.observed_value,
            supporting_text=e.supporting_text,confidence=e.confidence,observed_at=e.observed_at,
            first_seen=e.first_seen,last_seen=e.last_seen,verification=e.verification_status,
            source=dict(id=e.source_id,name=s.get(Source,e.source_id).name,
                        kind=s.get(Source,e.source_id).kind,status=s.get(Source,e.source_id).status,
                        reference=s.get(Source,e.source_id).reference)) for e in evidence]

def brief(s, company_id, as_of, policy=None, requesting_business_id=None):
    company=s.get(Company,company_id)
    if company is None:
        raise ValueError('Unknown company')
    history=rows(s,'''SELECT o.* FROM orders o JOIN record_links l ON l.record_id=o.record_id
        WHERE l.company_id=:id AND l.confidence_status IN ('verified','probable') AND o.order_date<=:as_of AND (:seller IS NULL OR o.seller_company_id=:seller) ORDER BY o.order_date DESC,o.id DESC''',id=company_id,as_of=as_of,seller=requesting_business_id)
    activities=rows(s,'''SELECT e.*,w.confidence resolution_confidence FROM activity_events e JOIN sessions w ON w.id=e.session_id
        WHERE w.company_id=:id AND e.event_time<=:as_of ORDER BY e.event_time DESC,e.id DESC LIMIT 30''',id=company_id,as_of=as_of)
    signals=rows(s,'''SELECT b.*,s.name source_name,s.status source_status FROM business_signals b JOIN sources s ON s.id=b.source_id
        WHERE b.company_id=:id AND b.published_at<=:as_of AND b.discovered_at<=:as_of ORDER BY b.published_at DESC''',id=company_id,as_of=as_of)
    for signal in signals:
        record=s.get(BusinessSignal,signal['id'])
        signal.update(signal_state(record,s.get(Source,record.source_id),as_of,policy))
        signal['freshness']=signal['effective_status']
    raw=rows(s,'''SELECT r.*,l.confidence,l.method,l.explanation,l.confidence_status FROM company_records r JOIN record_links l ON l.record_id=r.id
        WHERE l.company_id=:id''',id=company_id)
    opportunities=rows(s,'''SELECT o.*,p.name product,a.action FROM opportunities o JOIN products p ON p.id=o.product_id
        LEFT JOIN sales_actions a ON a.opportunity_id=o.id WHERE o.company_id=:id AND o.as_of=:as_of AND o.status='inferred'
        ORDER BY score DESC LIMIT 5''',id=company_id,as_of=as_of)
    for opportunity in opportunities:
        opportunity['supporting_evidence']=rows(s,'''SELECT e.*,oe.contribution,oe.explanation,s.name source_name,s.reference source_reference
            FROM opportunity_evidence oe JOIN evidence e ON e.id=oe.evidence_id JOIN sources s ON s.id=e.source_id
            WHERE oe.opportunity_id=:id AND oe.is_current=1''',id=opportunity['id'])
        opportunity['interpretation']='Inferred opportunity rank, not a purchase probability'
    scoped_gaps=None
    if requesting_business_id is not None:
        from .pathfinder import next_need_for_business
        opportunities=next_need_for_business(s,company_id,requesting_business_id,as_of,policy)
        scoped_gaps=[x for x in opportunities if x['is_product_gap']]
    ids=[company_id]+[x['id'] for x in signals]+[x['id'] for x in raw]+[x['id'] for x in history]+[x['id'] for x in activities]
    return dict(company_id=company.id,name=company.legal_name,industry=company.industry,
        identity_confidence=company.identity_confidence,raw_records=raw,
        locations=rows(s,'SELECT * FROM locations WHERE company_id=:id',id=company_id),
        contacts=rows(s,'SELECT * FROM contacts WHERE company_id=:id',id=company_id),
        past=history,present=dict(activity=activities,signals=signals),future=opportunities,
        evidence=evidence_details(s,ids),as_of=as_of,
        project_product_matches=project_matches(s,company_id,as_of,policy),
        product_gaps=scoped_gaps if scoped_gaps is not None else product_gaps(s,company_id,as_of),
        company_roles=rows(s,'SELECT * FROM company_roles WHERE company_id=:id',id=company_id),
        company_capabilities=rows(s,'SELECT * FROM company_capabilities WHERE company_id=:id',id=company_id),
        requesting_business_id=requesting_business_id,
        label='Evidence-backed account brief. Future items are inferred recommendations. Source kind identifies synthetic data.')

def decay(as_of, observed, half_life=60):
    days=max(0,(datetime.fromisoformat(as_of)-datetime.fromisoformat(observed)).total_seconds()/86400)
    return .5**(days/half_life)

def source_weight(source):
    return source.reliability * {'available':1,'unreachable':.5,'retired':.2}[source.status]

def refresh_opportunities(s,as_of,policy=None,company_ids=None):
    """Refresh current recommendations while retaining every previous version and link."""
    sync_project_requirements(s)
    summaries=purchase_summary(s,as_of)
    sources={x.id:x for x in s.scalars(select(Source))}
    products=list(s.scalars(select(Product)))
    purchases=rows(s,'''SELECT l.company_id,i.product_id,o.id order_id,o.order_date,p.category
        FROM order_items i JOIN orders o ON o.id=i.order_id JOIN record_links l ON l.record_id=o.record_id
        JOIN products p ON p.id=i.product_id WHERE o.status IN ('paid','fulfilled') AND o.order_date<=:as_of
        AND l.confidence_status IN ('verified','probable')''',as_of=as_of)
    events=rows(s,'''SELECT w.company_id,e.product_id,e.id,e.event_time,e.event_type,w.source_id
        FROM activity_events e JOIN sessions w ON w.id=e.session_id
        WHERE w.company_id IS NOT NULL AND e.event_time<=:as_of''',as_of=as_of)
    signals=list(s.scalars(select(BusinessSignal)))
    evidence_by_entity=defaultdict(list)
    for evidence in s.scalars(select(Evidence).order_by(Evidence.id)):
        evidence_by_entity[evidence.entity_id].append(evidence)
    high_values=sorted(x['value_paise'] for x in summaries if x['order_count'])
    cutoff=high_values[len(high_values)//2] if high_values else 0
    companies=select(Company)
    if company_ids is not None:
        companies=companies.where(Company.id.in_(company_ids))
    for company in s.scalars(companies):
        refreshed=set()
        peers=[x for x in summaries if x['industry']==company.industry and x['company_id']!=company.id
               and x['value_paise']>=cutoff and x['order_count']]
        projects=project_matches(s,company.id,as_of,policy)
        for product in products:
            own=[x for x in purchases if x['company_id']==company.id and x['product_id']==product.id]
            related=[x for x in purchases if x['company_id']==company.id and x['category']==product.category]
            browsing=[x for x in events if x['company_id']==company.id and x['product_id']==product.id]
            company_signals=[x for x in signals if x.company_id==company.id and x.category==product.category]
            relevant=[x for x in company_signals if signal_state(x,sources[x.source_id],as_of,policy)['eligible']]
            conflicts=[x for x in company_signals if signal_state(x,sources[x.source_id],as_of,policy)['effective_status']=='conflicting']
            peer_ids={x['company_id'] for x in peers}
            peer_orders=[x for x in purchases if x['company_id'] in peer_ids and x['product_id']==product.id]
            project_support=[x for x in projects if x['product_id']==product.id]
            history=max((decay(as_of,x['order_date'],180) for x in own),default=0)
            if not own:
                history=.3*max((decay(as_of,x['order_date'],180) for x in related),default=0)
            intent={'view':.3,'search':.35,'download':.4,'add_to_cart':.7,'enquiry':.8,'quote_request':1}
            interest=max((intent[x['event_type']]*decay(as_of,x['event_time'])*source_weight(sources[x['source_id']])
                          for x in browsing),default=0)
            groups={}
            for signal in relevant:
                group=sources[signal.source_id].independence_group
                weight=signal_state(signal,sources[signal.source_id],as_of,policy)['effective_weight']
                groups[group]=max(groups.get(group,0),weight)
            external=0
            for weight in groups.values():
                external=1-(1-external)*(1-weight)
            project_weight=max((x['effective_weight'] for x in project_support),default=0)
            if conflicts:
                external*=.5
                project_weight*=.5
            peer_fraction=len({x['company_id'] for x in peer_orders})/max(1,len(peer_ids))
            components=dict(history=history,browsing=interest,external=external,peers=peer_fraction,project=project_weight)
            score=round(100*company.identity_confidence*sum(WEIGHTS[k]*v for k,v in components.items()),2)
            # An absent purchase never contributes a positive scoring component.
            positive_demand=bool(interest or external or project_weight or peer_fraction)
            if score<5 or (not own and not positive_demand):
                continue
            reasons=[]
            supporting=[]
            for key,objects,label in [('history',own or related,'Historical purchase context'),
                ('browsing',browsing,'Product browsing or enquiry'),('external',relevant,'Fresh business signal'),
                ('peers',peer_orders,'Same-industry high-value customer purchase')]:
                if not objects or not components[key]:
                    continue
                reasons.append(label)
                for obj in objects:
                    entity_id=obj.id if isinstance(obj,BusinessSignal) else obj.get('order_id',obj.get('id'))
                    evidence=evidence_by_entity[entity_id]
                    if evidence:
                        supporting.append((evidence[-1],key))
            if project_support:
                reasons.append('Project requirements match this catalogue product')
                supporting.extend((s.get(Evidence,x['evidence_id']),'project') for x in project_support)
            if conflicts:
                reasons.append('Conflicting sources halve the project and external contributions')
            if not own:
                reasons.append('Potential product gap; no completed purchase found. Confirm the requirement with the customer.')
            opportunity=s.scalar(select(Opportunity).where(Opportunity.company_id==company.id,Opportunity.product_id==product.id))
            if opportunity is None:
                opportunity=Opportunity(company_id=company.id,product_id=product.id)
                s.add(opportunity)
            else:
                snapshot_opportunity(s,opportunity)
            values=dict(score=score,category='high' if score>=60 else 'medium' if score>=30 else 'low',
                confidence=round(company.identity_confidence*max(components.values()),4),reasons=reasons,
                components=components,as_of=as_of,status='inferred',is_product_gap=not bool(own))
            if any(getattr(opportunity,key)!=value for key,value in values.items()):
                opportunity.generated_at=now()
            for key,value in values.items():
                setattr(opportunity,key,value)
            s.flush()
            refreshed.add(opportunity.id)
            existing={e.evidence_id:e for e in s.scalars(select(OpportunityEvidence).where(
                OpportunityEvidence.opportunity_id==opportunity.id))}
            for evidence in existing.values():
                evidence.is_current=False
            # One source observation may support both a direct signal and an extracted project match.
            contributions=defaultdict(float)
            explanations=defaultdict(list)
            for key in WEIGHTS:
                ids={e.id for e,k in supporting if k==key}
                for evidence_id in ids:
                    contributions[evidence_id]+=100*company.identity_confidence*WEIGHTS[key]*components[key]/len(ids)
                    explanations[evidence_id].append(key)
            for evidence_id,contribution in contributions.items():
                link=existing.get(evidence_id)
                if link is None:
                    link=OpportunityEvidence(opportunity_id=opportunity.id,evidence_id=evidence_id)
                    s.add(link)
                link.is_current=True
                link.contribution=round(contribution,4)
                link.component=','.join(explanations[evidence_id])
                link.explanation='Allocated score contributions for '+link.component
            action=s.scalar(select(SalesAction).where(SalesAction.opportunity_id==opportunity.id))
            if action is None:
                action=SalesAction(opportunity_id=opportunity.id)
                s.add(action)
            action.action=f'Ask {company.legal_name} whether {product.name} fits its current requirements. '+'; '.join(reasons)
            s.flush()
            snapshot_opportunity(s,opportunity)
        for previous in s.scalars(select(Opportunity).where(Opportunity.company_id==company.id)):
            if previous.id not in refreshed and previous.status!='inactive':
                snapshot_opportunity(s,previous)
                previous.status='inactive'
                previous.generated_at=now()
                previous.as_of=as_of
                s.flush()
                snapshot_opportunity(s,previous)
    s.flush()


def product_gaps(s,company_id,as_of):
    gaps=rows(s,'''SELECT o.*,p.name product,p.category product_category FROM opportunities o
        JOIN products p ON p.id=o.product_id WHERE o.company_id=:id AND o.as_of=:as_of
        AND o.status='inferred' AND o.is_product_gap=1
        AND NOT EXISTS (SELECT 1 FROM order_items i JOIN orders x ON x.id=i.order_id
            JOIN record_links l ON l.record_id=x.record_id WHERE l.company_id=o.company_id
            AND l.confidence_status IN ('verified','probable') AND i.product_id=o.product_id
            AND x.status IN ('paid','fulfilled') AND x.order_date<=:as_of)
        ORDER BY o.score DESC,o.product_id''',id=company_id,as_of=as_of)
    for gap in gaps:
        gap['supporting_evidence']=rows(s,'''SELECT e.*,s.name source_name,s.kind source_kind,s.reference source_reference,
            oe.contribution,oe.component FROM opportunity_evidence oe JOIN evidence e ON e.id=oe.evidence_id
            JOIN sources s ON s.id=e.source_id WHERE oe.opportunity_id=:id AND oe.is_current=1''',id=gap['id'])
        gap['interpretation']='Potential need supported by positive signals; absence of a purchase does not establish demand.'
    return gaps


def customer_timeline(s,company_id,as_of,policy=None):
    if s.get(Company,company_id) is None:
        raise ValueError('Unknown company')
    past=rows(s,'''SELECT o.id,'purchase' kind,o.order_date occurred_at,o.status,o.total_paise
        FROM orders o JOIN record_links l ON l.record_id=o.record_id
        WHERE l.company_id=:id AND l.confidence_status IN ('verified','probable') AND o.order_date<=:as_of ORDER BY o.order_date''',id=company_id,as_of=as_of)
    activity=rows(s,'''SELECT e.id,e.event_type kind,e.event_time occurred_at,e.product_id
        FROM activity_events e JOIN sessions w ON w.id=e.session_id
        WHERE w.company_id=:id AND e.event_time<=:as_of''',id=company_id,as_of=as_of)
    relationships=rows(s,'''SELECT g.id,g.relationship_type kind,g.first_seen occurred_at,
        g.last_seen,g.valid_to,g.confidence,g.confidence_status,g.status FROM graph_edges g
        WHERE g.source_entity_id=:id AND g.first_seen<=:as_of''',id=company_id,as_of=as_of)
    signals=[]
    for signal in s.scalars(select(BusinessSignal).where(BusinessSignal.company_id==company_id)):
        state=signal_state(signal,s.get(Source,signal.source_id),as_of,policy)
        if state['effective_status']!='not_yet_observed':
            signals.append(dict(id=signal.id,title=signal.title,kind=signal.signal_type,occurred_at=signal.published_at,**state))
    revisions=rows(s,'''SELECT r.* FROM opportunity_revisions r JOIN opportunities o ON o.id=r.opportunity_id
        WHERE o.company_id=:id AND r.as_of<=:as_of ORDER BY r.as_of,r.id''',id=company_id,as_of=as_of)
    changes=rows(s,'''SELECT h.* FROM change_log h WHERE h.entity_id=:id OR h.entity_id IN
        (SELECT record_id FROM record_links WHERE company_id=:id) ORDER BY h.changed_at,h.id''',id=company_id)
    return dict(as_of=as_of,past=sorted(past+activity+signals+relationships,key=lambda x:(x['occurred_at'],x['kind'],x['id'])),
        present=dict(company=rows(s,'SELECT * FROM companies WHERE id=:id',id=company_id)[0],
                     active_signals=[x for x in signals if x['eligible']],
                     project_product_matches=project_matches(s,company_id,as_of,policy)),
        future=rows(s,'''SELECT * FROM opportunities WHERE company_id=:id AND as_of=:as_of
            AND status='inferred' ORDER BY score DESC''',id=company_id,as_of=as_of),
        recommendation_history=revisions,profile_and_relationship_changes=changes,
        interpretation='Future entries are recommendations. Historical source observations and recommendation versions are retained.')


def leads(s, as_of, policy=None, requesting_business_id=None):
    summaries=purchase_summary(s,as_of,requesting_business_id)
    customers=[x for x in summaries if x['order_count']>0]
    cutoff=sorted(x['value_paise'] for x in customers)[len(customers)//2] if customers else 0
    result=[]
    for candidate in summaries:
        has_order=s.scalar(select(Order.id).join(RecordLink,RecordLink.record_id==Order.record_id).where(
            RecordLink.company_id==candidate['company_id'],Order.order_date<=as_of).limit(1))
        if requesting_business_id is not None:
            has_order=s.scalar(select(Order.id).join(RecordLink,RecordLink.record_id==Order.record_id).where(
                RecordLink.company_id==candidate['company_id'],Order.seller_company_id==requesting_business_id,Order.order_date<=as_of).limit(1))
        if candidate['company_id']==requesting_business_id or has_order is not None:
            continue
        if requesting_business_id is not None and s.scalar(select(Order.id).join(RecordLink,RecordLink.record_id==Order.record_id).where(
            RecordLink.company_id==candidate['company_id'],Order.seller_company_id.is_(None),Order.order_date<=as_of).limit(1)) is not None:
            continue
        peers=[x for x in customers if x['industry']==candidate['industry'] and x['value_paise']>=cutoff]
        signals=rows(s,'''SELECT id,title,source_url FROM business_signals WHERE company_id=:id
            AND published_at<=:as_of AND discovered_at<=:as_of AND status='active' ''',id=candidate['company_id'],as_of=as_of)
        signals=[x for x in signals if signal_state(s.get(BusinessSignal,x['id']),
            s.get(Source,s.get(BusinessSignal,x['id']).source_id),as_of,policy)['eligible']]
        if not peers or not signals:
            continue
        best=s.scalar(select(Opportunity).where(Opportunity.company_id==candidate['company_id'],Opportunity.as_of==as_of,Opportunity.status=='inferred').order_by(Opportunity.score.desc()))
        result.append(dict(**candidate,score=best.score if best else 0,
            reasons=['No completed purchases','Same industry as high-value customers','Business activity supported by synthetic external records'],
            similar_customers=peers,signals=signals,evidence=evidence_details(s,[x['id'] for x in signals])))
    return sorted(result,key=lambda x:(-x['score'],x['company_id']))
