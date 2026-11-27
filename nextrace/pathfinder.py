"""Stored objective-led prospect discovery over the existing company knowledge graph."""
import json
import math
from dataclasses import asdict
from collections import defaultdict
from sqlalchemy import select
from .models import *
from .db import add_entity
from .freshness import FreshnessPolicy,signal_state,utc
from .projects import project_matches,sync_project_requirements
from .provenance import observe

METHOD='objective_rules_v1'
DEFAULT_WEIGHTS={'industry':.15,'product':.25,'project':.20,'geography':.15,'similarity':.10,'profile':.05,'capabilities':.10}
SOUTH={'karnataka','tamil nadu','telangana','andhra pradesh','kerala','puducherry'}


def text_key(value):
    return ' '.join(str(value or '').casefold().split())


def _string_list(value,name):
    if not isinstance(value,list) or any(not isinstance(x,str) or not x.strip() for x in value):
        raise ValueError(f'{name} must be a list of nonempty strings')
    return value


def create_request(s,requesting_company_id,external_key,objective,target_industries=None,target_regions=None,
                   product_categories=None,product_ids=None,desired_profiles=None,required_criteria=None,
                   excluded_company_ids=None,reference_customer_ids=None,excluded_criteria=None,search_filters=None):
    if s.get(Company,requesting_company_id) is None or not objective.strip() or not external_key.strip():
        raise ValueError('A requesting company, objective and stable request key are required')
    config=dict(target_industries=_string_list(target_industries or [],'target_industries'),
        target_regions=_string_list(target_regions or [],'target_regions'),
        product_categories=_string_list(product_categories or [],'product_categories'),
        desired_profiles=desired_profiles or {},required_criteria=required_criteria or [],
        excluded_criteria=excluded_criteria or [],search_filters=search_filters or {})
    if not isinstance(config['desired_profiles'],dict) or set(config['desired_profiles'])-{'roles','company_size'}:
        raise ValueError('desired_profiles supports roles and company_size lists')
    for key,value in config['desired_profiles'].items():
        _string_list(value,key)
    _string_list(config['required_criteria'],'required_criteria')
    allowed_filters={'min_score','limit','strict_required','candidate_company_ids'}
    if not isinstance(config['search_filters'],dict) or set(config['search_filters'])-allowed_filters:
        raise ValueError('Unsupported search filters')
    filters=config['search_filters']
    if 'min_score' in filters and (not isinstance(filters['min_score'],(int,float)) or not math.isfinite(filters['min_score']) or not 0<=filters['min_score']<=100):
        raise ValueError('min_score must be between 0 and 100')
    if 'limit' in filters and (type(filters['limit']) is not int or not 1<=filters['limit']<=100):
        raise ValueError('limit must be an integer from 1 to 100')
    if 'strict_required' in filters and type(filters['strict_required']) is not bool:
        raise ValueError('strict_required must be boolean')
    if not isinstance(config['excluded_criteria'],list):
        raise ValueError('excluded_criteria must be a list')
    for criterion in config['excluded_criteria']:
        if not isinstance(criterion,dict) or set(criterion)!={'field','value'} or criterion['field'] not in ('industry','role','capability','state','city'):
            raise ValueError('Exclusions support field/value for industry, role, capability, state or city')
    product_ids=sorted(set(product_ids or []))
    offers=list(s.scalars(select(CompanyOffering).where(CompanyOffering.company_id==requesting_company_id)))
    offered={x.product_id for x in offers}
    if not offered:
        raise ValueError('Register the requesting company catalogue with source evidence first')
    if set(product_ids)-offered:
        raise ValueError('Requested products must belong to the requesting company catalogue')
    categories={s.get(Product,x).category for x in offered}
    if set(config['product_categories'])-categories:
        raise ValueError('Requested categories must belong to the requesting company catalogue')
    if config['product_categories'] and any(s.get(Product,x).category not in config['product_categories'] for x in product_ids):
        raise ValueError('Specific products conflict with the requested category filter')
    references=sorted(set(reference_customer_ids or []))
    exclusions=sorted(set(excluded_company_ids or []))
    candidate_ids=config['search_filters'].get('candidate_company_ids',[])
    if not isinstance(candidate_ids,list) or any(type(x) is not int for x in product_ids+references+exclusions+candidate_ids):
        raise ValueError('Company and product filters must contain integer IDs')
    for company_id in references+exclusions+candidate_ids:
        if s.get(Company,company_id) is None:
            raise ValueError('Unknown company in request filters')
    existing=s.scalar(select(ProspectRequest).filter_by(requesting_company_id=requesting_company_id,external_key=external_key))
    if existing:
        actual_products=sorted(s.scalars(select(ProspectRequestProduct.product_id).where(ProspectRequestProduct.request_id==existing.id)))
        actual_refs=sorted(s.scalars(select(ProspectRequestCompany.company_id).where(ProspectRequestCompany.request_id==existing.id,ProspectRequestCompany.purpose=='reference_customer')))
        actual_exclusions=sorted(s.scalars(select(ProspectRequestCompany.company_id).where(ProspectRequestCompany.request_id==existing.id,ProspectRequestCompany.purpose=='excluded')))
        if existing.objective!=objective or any(getattr(existing,k)!=v for k,v in config.items()) or actual_products!=product_ids or actual_refs!=references or actual_exclusions!=exclusions:
            raise ValueError('Request key already exists with different criteria; create a new request key')
        return existing
    request=add_entity(s,ProspectRequest,requesting_company_id=requesting_company_id,external_key=external_key,objective=objective,**config)
    for product_id in product_ids:
        s.add(ProspectRequestProduct(request_id=request.id,product_id=product_id))
    for purpose,ids in [('excluded',exclusions),('reference_customer',references)]:
        for company_id in ids:
            s.add(ProspectRequestCompany(request_id=request.id,company_id=company_id,purpose=purpose))
    s.flush()
    return request


def _orders(s,company_id,seller_id,as_of,uncertain=False):
    query=select(Order).join(RecordLink,RecordLink.record_id==Order.record_id).where(
        RecordLink.company_id==company_id,Order.order_date<=as_of)
    if seller_id is not None:
        query=query.where(Order.seller_company_id==seller_id)
    if not uncertain:
        query=query.where(RecordLink.confidence_status.in_(['verified','probable']))
    return list(s.scalars(query))


def _known_evidence(s,entity_ids,as_of):
    if not entity_ids:
        return []
    return list(s.scalars(select(Evidence).where(Evidence.entity_id.in_(entity_ids),Evidence.observed_at<=as_of)))


def _geographic_fit(locations,regions):
    if not regions or not locations:
        return None
    for location in locations:
        names={text_key(location.city),text_key(location.district),text_key(location.state),text_key(location.pin_code)}- {''}
        for region in regions:
            if text_key(region) in names or (text_key(region)=='south india' and text_key(location.state) in SOUTH):
                return 1.0
    return 0.0


def _candidate_context(s,company,request,as_of,policy,products,references):
    """Return measured factors. Missing attributes remain None throughout scoring."""
    factors={key:None for key in DEFAULT_WEIGHTS}
    support=defaultdict(set)
    strengths=[]
    limitations=[]
    locations=list(s.scalars(select(Location).where(Location.company_id==company.id)))
    capabilities=list(s.scalars(select(CompanyCapability).where(CompanyCapability.company_id==company.id,CompanyCapability.last_verified<=as_of)))
    roles=list(s.scalars(select(CompanyRole).where(CompanyRole.company_id==company.id,CompanyRole.last_verified<=as_of)))
    evidence=_known_evidence(s,[company.id],as_of)
    industry_evidence=[e for e in evidence if e.attribute_name=='industry']
    if request.target_industries and company.industry and industry_evidence:
        factors['industry']=float(text_key(company.industry) in {text_key(x) for x in request.target_industries})
        support['industry'].update(e.id for e in industry_evidence)
    for signal in s.scalars(select(BusinessSignal).where(BusinessSignal.company_id==company.id,BusinessSignal.location_id.is_not(None))):
        if signal_state(signal,s.get(Source,signal.source_id),as_of,policy)['eligible']:
            location=s.get(Location,signal.location_id)
            if location and location.id not in {x.id for x in locations}:
                locations.append(location)
    factors['geography']=_geographic_fit(locations,request.target_regions)
    if factors['geography'] is not None:
        support['geography'].update(e.id for e in _known_evidence(s,[x.id for x in locations],as_of))
        if not support['geography']:
            factors['geography']=None
    coverage=[x for x in capabilities if x.kind=='coverage' and x.state=='supported'
        and any(text_key(region) in text_key(x.name+' '+(x.details or '')) for region in request.target_regions)
        and (utc(as_of)-utc(x.last_verified)).days<policy.confirmation_ttl_days]
    if coverage:
        factors['geography']=max(factors['geography'] or 0,max(x.confidence for x in coverage))
        support['geography'].update(x.evidence_id for x in coverage)
    matches=[x for x in project_matches(s,company.id,as_of,policy) if x['product_id'] in products]
    # Objective terms refine project relevance independently of similarity to customers.
    objective_terms={x for x in text_key(request.objective).split() if len(x)>3}-{'wants','enter','market','products','south','india','supplier','component','companies'}
    project_values=[]
    for match in matches:
        signal=s.get(BusinessSignal,match['signal_id'])
        text=text_key(signal.title+' '+signal.description)
        overlap=sum(term in text for term in objective_terms)/len(objective_terms) if objective_terms else 1
        project_values.append(match['effective_weight']*(.5+.5*overlap))
        support['project'].add(match['evidence_id'])
        support['product'].add(match['evidence_id'])
    if project_values:
        factors['project']=max(project_values)
        factors['product']=max(m['effective_weight'] for m in matches)
    # Enquiries, browsing and business signals can show interest even without a formal project.
    for event,web in s.execute(select(ActivityEvent,WebSession).join(WebSession,WebSession.id==ActivityEvent.session_id)
        .where(WebSession.company_id==company.id,ActivityEvent.product_id.in_(products),ActivityEvent.event_time<=as_of)):
        evidence=_known_evidence(s,[event.id],as_of)
        if evidence:
            age=max(0,(utc(as_of)-utc(event.event_time)).total_seconds()/86400)
            intent={'view':.35,'search':.4,'enquiry':.8,'quote_request':1,'add_to_cart':.7,'download':.4}[event.event_type]
            factors['product']=max(factors['product'] or 0,intent*(.5**(age/60))*web.confidence)
            support['product'].update(e.id for e in evidence)
    catalogue_categories={s.get(Product,x).category for x in products}
    fresh_signals=[]
    for signal in s.scalars(select(BusinessSignal).where(BusinessSignal.company_id==company.id)):
        state=signal_state(signal,s.get(Source,signal.source_id),as_of,policy)
        if state['eligible']:
            fresh_signals.append((signal,state))
            if signal.category in catalogue_categories:
                evidence=_known_evidence(s,[signal.id],as_of)
                if evidence:
                    factors['product']=max(factors['product'] or 0,state['effective_weight'])
                    support['product'].update(e.id for e in evidence)
        elif state['effective_status']=='conflicting':
            limitations.append(f'Conflicting source information on {signal.title}')
    if request.desired_profiles:
        values=[]
        requested_roles=request.desired_profiles.get('roles',[])
        if requested_roles and roles:
            positive_roles=[x for x in roles if x.role in requested_roles]
            if positive_roles:
                values.append(1.0)
                support['profile'].update(x.evidence_id for x in positive_roles)
        sizes=request.desired_profiles.get('company_size',[])
        size_evidence=[e for e in evidence if e.attribute_name=='company_size']
        if sizes and company.company_size and size_evidence:
            values.append(float(company.company_size in sizes))
            support['profile'].update(e.id for e in size_evidence)
        if values:
            factors['profile']=sum(values)/len(values)
    criteria_results={}
    for criterion in request.required_criteria:
        known=[x for x in capabilities if text_key(criterion) in text_key(x.name+' '+(x.details or ''))
            and (utc(as_of)-utc(x.last_verified)).days<policy.confirmation_ttl_days]
        states={x.state for x in known}
        value=None
        if 'conflicting' in states or ('supported' in states and 'denied' in states):
            limitations.append(f'Conflicting capability evidence for {criterion}')
        elif 'supported' in states:
            value=max(x.confidence for x in known if x.state=='supported')
        elif 'denied' in states:
            value=0
        criteria_results[criterion]=value
        if value is not None:
            support['capabilities'].update(x.evidence_id for x in known)
    known_values=[x for x in criteria_results.values() if x is not None]
    if known_values:
        factors['capabilities']=sum(known_values)/len(known_values)
    if references and company.industry and industry_evidence:
        similarities=[]
        for reference in references:
            values=[float(text_key(company.industry)==text_key(reference.industry))] if reference.industry else []
            if reference.company_size and company.company_size:
                values.append(float(reference.company_size==company.company_size))
            if values:
                similarities.append(sum(values)/len(values))
                support['similarity'].update(e.id for e in industry_evidence)
                support['similarity'].update(e.id for e in _known_evidence(s,[reference.id],as_of))
                support['similarity'].update(e.id for e in _known_evidence(s,[o.id for o in _orders(s,reference.id,request.requesting_company_id,as_of)],as_of))
        if similarities:
            factors['similarity']=max(similarities)
    missing=[key for key,value in factors.items() if value is None]
    missing.extend('Capability confirmation: '+key for key,value in criteria_results.items() if value is None)
    for key,value in factors.items():
        if value is not None and value>=.5:
            strengths.append(f'{key} fit supported by available evidence')
        elif value is not None and value<.5:
            limitations.append(f'Available evidence indicates limited {key} fit')
    for key in list(support):
        if factors.get(key) is None:
            support[key].clear()
    if not fresh_signals:
        limitations.append('No fresh active external business signal found')
    return dict(factors=factors,support=support,strengths=strengths,limitations=limitations,
        missing=missing,criteria_results=criteria_results,locations=locations,roles=roles,capabilities=capabilities,
        fresh_signals=fresh_signals)


def _excluded(criterion,company,context):
    value=text_key(criterion['value'])
    field=criterion['field']
    if field=='industry':
        return value==text_key(company.industry)
    if field=='role':
        return value in {text_key(x.role) for x in context['roles']}
    if field=='capability':
        return any(x.state=='supported' and value in text_key(x.name) for x in context['capabilities'])
    return value in {text_key(getattr(x,field)) for x in context['locations']}


def evaluate_request(s,request_id,evaluation_key,as_of,weights=None,policy=None):
    request=s.get(ProspectRequest,request_id)
    if request is None or not evaluation_key.strip():
        raise ValueError('A known request and stable evaluation key are required')
    utc(as_of)
    policy=policy or FreshnessPolicy()
    weights=dict(DEFAULT_WEIGHTS if weights is None else weights)
    if set(weights)!=set(DEFAULT_WEIGHTS) or any(not isinstance(x,(int,float)) or not math.isfinite(x) or x<0 for x in weights.values()) or not sum(weights.values()):
        raise ValueError('Supply finite nonnegative weights for all factors with a positive sum')
    previous=s.scalar(select(ProspectEvaluation).filter_by(request_id=request_id,evaluation_key=evaluation_key))
    if previous:
        if previous.as_of!=as_of or previous.weights!=weights or previous.freshness_policy!=asdict(policy):
            raise ValueError('Evaluation key already has different parameters; create a new key')
        return previous
    sync_project_requirements(s)
    offers=set(s.scalars(select(CompanyOffering.product_id).where(CompanyOffering.company_id==request.requesting_company_id)))
    chosen=set(s.scalars(select(ProspectRequestProduct.product_id).where(ProspectRequestProduct.request_id==request.id)))
    products=chosen or {x for x in offers if not request.product_categories or s.get(Product,x).category in request.product_categories}
    if not products or not products<=offers:
        raise ValueError('The requested supplier catalogue is unavailable')
    excluded=set(s.scalars(select(ProspectRequestCompany.company_id).where(ProspectRequestCompany.request_id==request_id,
                                                                       ProspectRequestCompany.purpose=='excluded')))
    ref_ids=list(s.scalars(select(ProspectRequestCompany.company_id).where(ProspectRequestCompany.request_id==request_id,
                                                                        ProspectRequestCompany.purpose=='reference_customer')))
    if ref_ids:
        references=[s.get(Company,x) for x in ref_ids]
        if any(not any(o.status in ('paid','fulfilled') for o in _orders(s,c.id,request.requesting_company_id,as_of)) for c in references):
            raise ValueError('Reference customers need completed purchases from the requesting business')
    else:
        customer_values=[]
        for company in s.scalars(select(Company)):
            orders=[x for x in _orders(s,company.id,request.requesting_company_id,as_of) if x.status in ('paid','fulfilled')]
            if orders:
                customer_values.append((sum(x.total_paise for x in orders),company))
        references=[c for _,c in sorted(customer_values,key=lambda x:(-x[0],x[1].id))[:5]]
    evaluation=ProspectEvaluation(request_id=request_id,evaluation_key=evaluation_key,as_of=as_of,
        scoring_method=METHOD,weights=weights,freshness_policy=asdict(policy),
        request_snapshot={**{c.name:getattr(request,c.name) for c in request.__table__.columns},
            'effective_product_ids':sorted(products),'reference_customer_ids':[x.id for x in references],
            'excluded_company_ids':sorted(excluded)},exclusions=[])
    s.add(evaluation)
    s.flush()
    candidates=[]
    exclusions=[]
    candidate_filter=request.search_filters.get('candidate_company_ids')
    for company in s.scalars(select(Company).order_by(Company.id)):
        if company.id==request.requesting_company_id or company.id in excluded or company.status!='active':
            exclusions.append({'company_id':company.id,'reason':'requester, explicitly excluded, or inactive'})
            continue
        if candidate_filter is not None and company.id not in candidate_filter:
            continue
        if _orders(s,company.id,request.requesting_company_id,as_of,uncertain=True):
            exclusions.append({'company_id':company.id,'reason':'has already ordered from requesting business'})
            continue
        unknown_orders=[o for o in _orders(s,company.id,None,as_of,uncertain=True) if o.seller_company_id is None]
        if unknown_orders:
            exclusions.append({'company_id':company.id,'reason':'historical seller attribution is unresolved'})
            continue
        context=_candidate_context(s,company,request,as_of,policy,products,references)
        if any(_excluded(criterion,company,context) for criterion in request.excluded_criteria):
            exclusions.append({'company_id':company.id,'reason':'excluded criterion matches observed information'})
            continue
        if any(v==0 for v in context['criteria_results'].values()):
            exclusions.append({'company_id':company.id,'reason':'source evidence denies a required capability'})
            continue
        if request.search_filters.get('strict_required') and any(v is None for v in context['criteria_results'].values()):
            exclusions.append({'company_id':company.id,'reason':'required capability is unconfirmed or denied under strict filtering'})
            continue
        factors=context['factors']
        known={key:value for key,value in factors.items() if value is not None and weights[key]>0}
        # At least one positive need signal is required. Industry and geography alone do not establish demand.
        if not any((factors[key] or 0)>0 for key in ('product','project')) or not known:
            exclusions.append({'company_id':company.id,'reason':'insufficient product or project demand evidence'})
            continue
        score=round(100*sum(weights[k]*v for k,v in known.items())/sum(weights[k] for k in known),2)
        if score<request.search_filters.get('min_score',0):
            continue
        coverage=sum(weights[k] for k in known)/sum(weights.values())
        evidence_ids=set().union(*context['support'].values())
        reliability=[]
        for evidence_id in evidence_ids:
            e=s.get(Evidence,evidence_id)
            source=s.get(Source,e.source_id)
            availability={'available':1,'unreachable':.5,'retired':.2}[source.status]
            reliability.append(e.confidence*source.reliability*availability)
        confidence=round(company.identity_confidence*coverage*(sum(reliability)/len(reliability) if reliability else 0),4)
        candidates.append((score,confidence,company,context))
    evaluation.exclusions=exclusions
    limit=request.search_filters.get('limit',20)
    for rank,(score,confidence,company,context) in enumerate(sorted(candidates,key=lambda x:(-x[0],-x[1],x[2].id))[:limit],1):
        source_states={}
        for evidence_id in set().union(*context['support'].values()):
            observation=s.get(Evidence,evidence_id)
            source=s.get(Source,observation.source_id)
            source_states[str(source.id)]={'status':source.status,'reliability':source.reliability}
        freshness={'source_states_at_evaluation':source_states,'as_of':as_of,'active_signal_ids':[x.id for x,_ in context['fresh_signals']],
            'latest_signal_seen':max((x.last_seen for x,_ in context['fresh_signals']),default=None),
            'known_factor_coverage':round(sum(weights[k] for k,v in context['factors'].items() if v is not None)/sum(weights.values()),4)}
        recommendation=add_entity(s,ProspectRecommendation,evaluation_id=evaluation.id,company_id=company.id,
            rank=rank,score=score,factors=context['factors'],strengths=context['strengths'],limitations=context['limitations'],
            missing_information=context['missing'],explanation=f'{company.legal_name} is a potential customer for "{request.objective}". '+
                '; '.join(context['strengths'])+'. Confirm needs, procurement authority and budget.',
            business_potential=None,confidence=confidence,freshness=freshness)
        for factor,ids in context['support'].items():
            for evidence_id in ids:
                s.add(ProspectRecommendationEvidence(recommendation_id=recommendation.id,evidence_id=evidence_id,factor=factor))
        _suggestion_edge(s,request,recommendation,evaluation,as_of)
    s.flush()
    return evaluation


def _suggestion_edge(s,request,recommendation,evaluation,as_of):
    source=s.scalar(select(Source).where(Source.name=='NexTrace Pathfinder rule output',Source.kind=='internal'))
    if source is None:
        source=Source(name='NexTrace Pathfinder rule output',kind='internal',reference='internal://nextrace/pathfinder/objective_rules_v1',
            independence_group='nextrace-derived',reliability=1,purpose='Explainable prospect recommendation provenance')
        s.add(source)
        s.flush()
    evidence=observe(s,recommendation.id,source.id,'suggested_customer',str(recommendation.company_id),
        recommendation.explanation,recommendation.confidence,as_of,evaluation.evaluated_at,evaluation.evaluated_at,inferred=True)
    s.add(GraphEdge(source_entity_id=request.requesting_company_id,target_entity_id=recommendation.company_id,
        relationship_type='SUGGESTED_CUSTOMER',relationship_kind='suggested',recommendation_id=recommendation.id,
        evidence_id=evidence.id,confidence=recommendation.confidence,confidence_status='probable' if recommendation.confidence>=.6 else 'uncertain',
        first_seen=as_of,last_seen=as_of))


def evaluation_results(s,evaluation_id):
    evaluation=s.get(ProspectEvaluation,evaluation_id)
    if evaluation is None:
        raise ValueError('Unknown prospect evaluation')
    result=[]
    for recommendation in s.scalars(select(ProspectRecommendation).where(ProspectRecommendation.evaluation_id==evaluation_id).order_by(ProspectRecommendation.rank)):
        evidence=[]
        for link in s.scalars(select(ProspectRecommendationEvidence).where(ProspectRecommendationEvidence.recommendation_id==recommendation.id)):
            e=s.get(Evidence,link.evidence_id)
            source=s.get(Source,e.source_id)
            evidence.append(dict(evidence_id=e.id,factor=link.factor,source=source.name,source_type=source.kind,
                source_reference=source.reference,supporting_text=e.supporting_text,confidence=e.confidence,
                observed_at=e.observed_at,first_seen=e.first_seen,last_seen=e.last_seen,verification_status=e.verification_status))
        result.append(dict(id=recommendation.id,company_id=recommendation.company_id,
            company=s.get(Company,recommendation.company_id).legal_name,rank=recommendation.rank,score=recommendation.score,
            factors=recommendation.factors,confidence=recommendation.confidence,strengths=recommendation.strengths,
            limitations=recommendation.limitations,missing_information=recommendation.missing_information,
            business_potential=recommendation.business_potential,explanation=recommendation.explanation,
            freshness=recommendation.freshness,synthetic=any(x['source_type']=='synthetic' for x in evidence),supporting_evidence=evidence))
    return dict(evaluation_id=evaluation.id,request_id=evaluation.request_id,as_of=evaluation.as_of,
        evaluated_at=evaluation.evaluated_at,scoring_method=evaluation.scoring_method,weights=evaluation.weights,
        exclusions=evaluation.exclusions,score_interpretation='Weighted fit across known applicable factors. Unknown values stay null; confidence and coverage are reported separately. Scores are not purchase probabilities.',candidates=result)


def next_need_for_business(s,company_id,requesting_business_id,as_of,policy=None):
    """Supplier-scoped next needs reuse project, activity and order evidence without overwriting legacy scores."""
    company=s.get(Company,company_id)
    if company is None or s.get(Company,requesting_business_id) is None:
        raise ValueError('Known customer and requesting company are required')
    product_ids=set(s.scalars(select(CompanyOffering.product_id).where(CompanyOffering.company_id==requesting_business_id)))
    request=ProspectRequest(requesting_company_id=requesting_business_id,objective='Identify product needs',target_industries=[],
        target_regions=[],product_categories=[],desired_profiles={},required_criteria=[],excluded_criteria=[],search_filters={})
    result=[]
    projects=project_matches(s,company_id,as_of,policy)
    own_orders=[o for o in _orders(s,company_id,requesting_business_id,as_of) if o.status in ('paid','fulfilled')]
    order_ids=[o.id for o in own_orders]
    bought=set(s.scalars(select(OrderItem.product_id).where(OrderItem.order_id.in_(order_ids))))
    for product_id in product_ids:
        support=[x for x in projects if x['product_id']==product_id]
        events=list(s.scalars(select(ActivityEvent).join(WebSession,WebSession.id==ActivityEvent.session_id).where(
            WebSession.company_id==company_id,ActivityEvent.product_id==product_id,ActivityEvent.event_time<=as_of)))
        history=list(s.scalars(select(OrderItem).where(OrderItem.order_id.in_(order_ids),OrderItem.product_id==product_id)))
        if not support and not events and not history:
            continue
        reasons=[]
        evidence_ids={x['evidence_id'] for x in support}
        score=max((x['effective_weight'] for x in support),default=0)
        if support:
            reasons.append('Active project requirement matches the supplier catalogue')
        if events:
            weights=[]
            for event in events:
                web=s.get(WebSession,event.session_id)
                source=s.get(Source,web.source_id)
                age=max(0,(utc(as_of)-utc(event.event_time)).total_seconds()/86400)
                intent={'view':.35,'search':.4,'enquiry':.8,'quote_request':1,'add_to_cart':.7,'download':.4}[event.event_type]
                availability={'available':1,'unreachable':.5,'retired':.2}[source.status]
                weights.append(intent*(.5**(age/60))*web.confidence*source.reliability*availability)
            score=max(score,max(weights))
            reasons.append('Observed product browsing or enquiry')
            evidence_ids.update(e.id for e in _known_evidence(s,[x.id for x in events],as_of))
        if history:
            latest=max(o.order_date for o in own_orders)
            age=max(0,(utc(as_of)-utc(latest)).total_seconds()/86400)
            score=max(score,.35*(.5**(age/180)))
            reasons.append('Previous purchase from this supplier')
            evidence_ids.update(e.id for e in _known_evidence(s,[o.id for o in own_orders],as_of))
        if score<.05:
            continue
        result.append(dict(product_id=product_id,product=s.get(Product,product_id).name,score=round(100*score,2),
            is_product_gap=product_id not in bought,reasons=reasons,supporting_evidence_ids=sorted(evidence_ids),
            status='inferred',requesting_business_id=requesting_business_id))
    return sorted(result,key=lambda x:(-x['score'],x['product_id']))
