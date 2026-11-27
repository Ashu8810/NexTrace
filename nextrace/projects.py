"""Explainable project/tender requirement extraction and catalogue matching."""
import hashlib
import json
from sqlalchemy import select
from .models import (BusinessSignal, Source,Product,ProjectRequirement,RequirementProductMatch,
                     GraphEdge,ChangeLog,now)
from .db import add_entity
from .provenance import observe
from .freshness import signal_state

# Rules infer possible categories. They never assert a procurement commitment.
PROJECT_RULES={
    'warehouse automation':{'Sensors','Motors','Controllers','Industrial automation'},
    'robotics':{'Robotics','Sensors','Motors','Controllers'},
    'drone':{'Drones','Controllers','Power systems'},
    '3d printing':{'3D printing','Motors','Power systems'},
}
CATEGORY_TERMS={
    'Sensors':('sensor','proximity','lidar'), 'Motors':('motor','stepper','servo'),
    'Controllers':('controller','motor driver'), 'Industrial automation':('plc','industrial automation'),
    'Robotics':('robot arm','robotics'), 'Drones':('drone','flight controller'),
    '3D printing':('3d printing','extrusion','filament'), 'Power systems':('power supply','power system'),
    'Electronic components':('electronic component','development board','circuit board')}


def extract_categories(signal):
    text=(signal.title+' '+signal.description).lower()
    found={}
    if signal.category in CATEGORY_TERMS:
        found[signal.category]=(.95,f'Source classifies the requirement as {signal.category}')
    for category,terms in CATEGORY_TERMS.items():
        matched=[term for term in terms if term in text]
        if matched:
            found[category]=(.9,'Product terms in the source text: '+', '.join(matched))
    for phrase,categories in PROJECT_RULES.items():
        if phrase in text:
            for category in categories:
                found.setdefault(category,(.75,f'Rule infers possible {category} requirements from "{phrase}"'))
    return found


def sync_project_requirements(s, signal_ids=None):
    query=select(BusinessSignal).where(BusinessSignal.signal_type.in_(['project','tender']))
    if signal_ids is not None:
        query=query.where(BusinessSignal.id.in_(signal_ids))
    products=list(s.scalars(select(Product)))
    for signal in s.scalars(query):
        content=json.dumps([signal.title,signal.description,signal.category,signal.published_at,signal.company_id])
        digest=hashlib.sha256(content.encode()).hexdigest()
        categories=extract_categories(signal)
        versions=list(s.scalars(select(ProjectRequirement).where(ProjectRequirement.signal_id==signal.id)))
        version_time=signal.discovered_at if not versions else max(signal.discovered_at,signal.last_seen)
        for previous in [row for row in versions if row.valid_to is None]:
            if previous.content_hash!=digest:
                previous.valid_to=version_time
                for edge in s.scalars(select(GraphEdge).where(
                    (GraphEdge.source_entity_id==previous.id)|(GraphEdge.target_entity_id==previous.id))):
                    edge.status='superseded'
                    edge.valid_to=previous.valid_to
        for category,(relevance,reason) in sorted(categories.items()):
            requirement=s.scalar(select(ProjectRequirement).where(ProjectRequirement.signal_id==signal.id,
                ProjectRequirement.category==category,ProjectRequirement.content_hash==digest))
            evidence=observe(s,signal.id,signal.source_id,'project_requirement',category,
                f'{signal.title}. {reason}. Source text: {signal.description}',signal.confidence*relevance,
                signal.published_at,signal.discovered_at,signal.last_seen,inferred=True)
            if requirement is None:
                requirement=add_entity(s,ProjectRequirement,signal_id=signal.id,category=category,
                    requirement_text=reason,extraction_method='catalogue_rules_v1',content_hash=digest,
                    relevance=relevance,evidence_id=evidence.id,valid_from=version_time)
            link_graph(s,signal.id,requirement.id,'SIGNAL_HAS_REQUIREMENT',evidence,signal.confidence*relevance,signal)
            for product in products:
                if product.category!=category:
                    continue
                match=s.scalar(select(RequirementProductMatch).where(RequirementProductMatch.requirement_id==requirement.id,
                                                                     RequirementProductMatch.product_id==product.id))
                if match is None:
                    explanation=(f'{product.name} belongs to {category}. {reason}. '
                        f'Catalogue specifications: {json.dumps(product.specifications,sort_keys=True)}. '
                        'Confirm technical suitability, quantity and budget with the customer.')
                    match=RequirementProductMatch(requirement_id=requirement.id,product_id=product.id,
                        relevance=relevance,explanation=explanation,evidence_id=evidence.id)
                    s.add(match)
                link_graph(s,requirement.id,product.id,'REQUIREMENT_MATCHES_PRODUCT',evidence,
                           signal.confidence*relevance,signal)
    s.flush()


def link_graph(s, source_id, target_id, kind, evidence, confidence, signal):
    edge=s.scalar(select(GraphEdge).where(GraphEdge.source_entity_id==source_id,GraphEdge.target_entity_id==target_id,
        GraphEdge.relationship_type==kind,GraphEdge.evidence_id==evidence.id))
    if edge is None:
        s.add(GraphEdge(source_entity_id=source_id,target_entity_id=target_id,relationship_type=kind,
            evidence_id=evidence.id,confidence=confidence,confidence_status='probable' if confidence>=.75 else 'uncertain',
            first_seen=signal.published_at,last_seen=signal.last_seen))
    elif edge.last_seen<signal.last_seen:
        edge.last_seen=signal.last_seen


def project_matches(s,company_id,as_of,policy=None,include_inactive=False):
    query=(select(RequirementProductMatch,ProjectRequirement,BusinessSignal,Product)
        .join(ProjectRequirement,ProjectRequirement.id==RequirementProductMatch.requirement_id)
        .join(BusinessSignal,BusinessSignal.id==ProjectRequirement.signal_id)
        .join(Product,Product.id==RequirementProductMatch.product_id)
        .where((BusinessSignal.company_id==company_id)|BusinessSignal.id.in_(
            select(GraphEdge.target_entity_id).where(GraphEdge.source_entity_id==company_id,
                GraphEdge.relationship_type=='COMPANY_ASSOCIATED_WITH_PROJECT',GraphEdge.relationship_kind=='observed',
                GraphEdge.confidence_status.in_(['verified','probable']),GraphEdge.status=='active')),
            ProjectRequirement.valid_from<=as_of))
    result=[]
    for match,requirement,signal,product in s.execute(query):
        state=signal_state(signal,s.get(Source,signal.source_id),as_of,policy)
        edges=list(s.scalars(select(GraphEdge).where(GraphEdge.evidence_id==match.evidence_id,
            ((GraphEdge.source_entity_id==requirement.id)&(GraphEdge.target_entity_id==product.id))|
            ((GraphEdge.source_entity_id==signal.id)&(GraphEdge.target_entity_id==requirement.id)))))
        rejected=any(edge.confidence_status=='rejected' for edge in edges)
        relationship_state='rejected' if rejected else 'uncertain' if any(edge.confidence_status=='uncertain' for edge in edges) else 'probable'
        if edges and all(edge.confidence_status=='verified' for edge in edges):
            relationship_state='verified'
        if rejected:
            state['eligible']=False
            state['effective_weight']=0
        version_active=requirement.valid_to is None or requirement.valid_to>as_of
        if not include_inactive and (not state['eligible'] or not version_active or rejected):
            continue
        result.append(dict(signal_id=signal.id,signal_title=signal.title,requirement_id=requirement.id,
            product_id=product.id,product=product.name,category=product.category,
            relevance_score=round(100*match.relevance,2),effective_weight=round(match.relevance*state['effective_weight'],6),
            explanation=match.explanation,evidence_id=match.evidence_id,source_id=signal.source_id,
            source_url=signal.source_url,synthetic=s.get(Source,signal.source_id).kind=='synthetic',
            requirement_version_active=version_active,relationship_confidence_status=relationship_state,**{k:v for k,v in state.items() if k!='effective_weight'}))
    return sorted(result,key=lambda x:(-x['effective_weight'],x['signal_id'],x['product_id']))
