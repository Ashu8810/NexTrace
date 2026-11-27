"""Persist evidence-backed relationships and project them into NetworkX."""
from sqlalchemy import select, delete
import networkx as nx
from .models import *
from .provenance import observe
from .freshness import signal_state

MODELS=[Company,CompanyRecord,Contact,Location,Product,Order,WebSession,ActivityEvent,BusinessSignal]

def materialize(s, entity_ids=None):
    """Refresh only requested entities. Full projection is useful after first seed."""
    selected=set(entity_ids) if entity_ids is not None else None
    if selected is not None:
        selected.update(s.scalars(select(ActivityEvent.id).where(ActivityEvent.session_id.in_(list(selected)))))
        selected.update(s.scalars(select(Order.id).where(Order.record_id.in_(list(selected)))))
    for model in MODELS:
        query=select(model)
        if selected is not None:
            query=query.where(model.id.in_(selected))
        for row in s.scalars(query):
            source_id=getattr(row,'source_id',1)
            observed=getattr(row,'observed_at',None) or getattr(row,'published_at',None) or getattr(row,'event_time',None) or getattr(row,'started_at',None) or s.get(Entity,row.id).created_at
            if isinstance(row,ActivityEvent):
                source_id=s.get(WebSession,row.session_id).source_id
            evidence=s.scalar(select(Evidence).where(Evidence.entity_id==row.id,
                Evidence.attribute_name=='record',Evidence.observed_value==str(row.id)))
            if evidence is None:
                evidence=Evidence(entity_id=row.id,source_id=source_id,attribute_name='record',
                    observed_value=str(row.id),supporting_text=f'Source row {row.id} in {model.__tablename__} supporting this relationship',
                    confidence=getattr(row,'confidence',.95),observed_at=observed,first_seen=now(),last_seen=now(),
                    verification_status='synthetic' if s.get(Source,source_id).kind=='synthetic' else 'unverified')
                s.add(evidence)
                s.flush()
            relations=[]
            if isinstance(row,CompanyRecord):
                link=s.get(RecordLink,row.id)
                if link:
                    relations.append((link.company_id,row.id,'COMPANY_HAS_RECORD',link.confidence))
            elif isinstance(row,Contact) and row.company_id:
                relations.append((row.company_id,row.id,'COMPANY_HAS_CONTACT',row.confidence))
            elif isinstance(row,Location):
                relations.append((row.company_id,row.id,'COMPANY_LOCATED_AT',row.confidence))
            elif isinstance(row,Order):
                link=s.get(RecordLink,row.record_id)
                if link:
                    relations.append((link.company_id,row.id,'COMPANY_PLACED_ORDER',link.confidence))
                    if row.seller_company_id:
                        relations.append((link.company_id,row.seller_company_id,'CUSTOMER_OF',link.confidence))
                for item in s.scalars(select(OrderItem).where(OrderItem.order_id==row.id)):
                    relations.append((row.id,item.product_id,'ORDER_CONTAINS_PRODUCT',.95))
            elif isinstance(row,WebSession) and row.company_id:
                relations.append((row.company_id,row.id,'COMPANY_HAS_SESSION',row.confidence))
            elif isinstance(row,ActivityEvent):
                relations.append((row.session_id,row.id,'SESSION_HAS_EVENT',.95))
                web=s.get(WebSession,row.session_id)
                if row.product_id and web.company_id:
                    relations.append((web.company_id,row.product_id,'COMPANY_INTERESTED_IN_PRODUCT',web.confidence))
            elif isinstance(row,BusinessSignal) and row.company_id:
                relations.append((row.company_id,row.id,'COMPANY_HAS_SIGNAL',row.confidence))
            existing=list(s.scalars(select(GraphEdge).where(GraphEdge.evidence_id==evidence.id)))
            wanted={(a,b,kind) for a,b,kind,_ in relations}
            for edge in existing:
                if (edge.source_entity_id,edge.target_entity_id,edge.relationship_type) not in wanted:
                    edge.status='superseded'
                    edge.valid_to=now()
            for a,b,kind,confidence in relations:
                edge=next((e for e in existing if (e.source_entity_id,e.target_entity_id,e.relationship_type)==(a,b,kind)),None)
                if edge is None:
                    s.add(GraphEdge(source_entity_id=a,target_entity_id=b,relationship_type=kind,
                        evidence_id=evidence.id,confidence=confidence,confidence_status='probable' if confidence>=.75 else 'uncertain',
                        first_seen=observed,last_seen=observed))
                else:
                    new_last_seen=max(edge.last_seen,observed)
                    if edge.confidence!=confidence or edge.last_seen!=new_last_seen:
                        s.add(ChangeLog(entity_id=edge.source_entity_id,field_name=f'graph_edge:{edge.id}:refresh',
                            old_value={'confidence':edge.confidence,'last_seen':edge.last_seen},
                            new_value={'confidence':confidence,'last_seen':new_last_seen}))
                    edge.confidence=confidence
                    edge.last_seen=new_last_seen
                    edge.status='active'
                    edge.valid_to=None
            if isinstance(row,(CompanyRecord,Order)):
                record_id=row.id if isinstance(row,CompanyRecord) else row.record_id
                link=s.get(RecordLink,record_id)
                if link and link.confidence_status in ('uncertain','rejected'):
                    s.flush()
                    for edge in s.scalars(select(GraphEdge).where(GraphEdge.evidence_id==evidence.id)):
                        edge.confidence_status=link.confidence_status
            if isinstance(row,BusinessSignal):
                for field in ('title','description','category','status','expires_at'):
                    value=getattr(row,field)
                    if value is not None:
                        observe(s,row.id,row.source_id,field,str(value),row.title+' — '+row.description,
                            row.confidence,row.published_at,row.discovered_at,row.last_seen)
            if isinstance(row,CompanyRecord):
                for field in ('raw_name','gstin','domain','raw_address','pin_code'):
                    value=getattr(row,field)
                    if value:
                        observe(s,row.id,row.source_id,field,str(value),'Business field supplied in the original source record',
                            .9,row.observed_at,row.imported_at,row.imported_at)
            if isinstance(row,Company):
                fact=s.scalar(select(Evidence).where(Evidence.entity_id==row.id,Evidence.attribute_name=='industry',
                                                     Evidence.observed_value==row.industry))
                if fact is None:
                    s.add(Evidence(entity_id=row.id,source_id=1,attribute_name='industry',observed_value=row.industry or 'unknown',
                        supporting_text='Synthetic ERP company classification',confidence=.9,observed_at=observed,
                        first_seen=observed,last_seen=observed))
            if isinstance(row,BusinessSignal):
                fact=s.scalar(select(Evidence).where(Evidence.entity_id==row.id,Evidence.attribute_name=='business_activity',
                                                     Evidence.observed_value==row.description))
                if fact is None:
                    s.add(Evidence(entity_id=row.id,source_id=row.source_id,attribute_name='business_activity',
                        observed_value=row.description,supporting_text=row.title+' — '+row.description,
                        confidence=row.confidence,observed_at=row.published_at,first_seen=row.discovered_at,last_seen=row.last_seen,
                        verification_status='synthetic' if s.get(Source,row.source_id).kind=='synthetic' else 'unverified'))
    s.flush()

def build_graph(s, as_of=None, include_uncertain=True, include_rejected=False, policy=None):
    explicit_cutoff=as_of is not None
    as_of=as_of or now()
    graph=nx.MultiDiGraph()
    for entity in s.scalars(select(Entity)):
        graph.add_node(entity.id,entity_type=entity.kind,created_at=entity.created_at)
    lifecycle=['active','superseded'] if explicit_cutoff else ['active']
    query=select(GraphEdge).where(GraphEdge.status.in_(lifecycle))
    if not include_uncertain:
        query=query.where(GraphEdge.confidence_status.in_(['verified','probable']))
    elif not include_rejected:
        query=query.where(GraphEdge.confidence_status!='rejected')
    signals={row.id:row for row in s.scalars(select(BusinessSignal))}
    requirements={row.id:row for row in s.scalars(select(ProjectRequirement))}
    for edge in s.scalars(query):
        if as_of and (edge.first_seen>as_of or (edge.valid_to and edge.valid_to<=as_of)):
            continue
        requirement=requirements.get(edge.source_entity_id) or requirements.get(edge.target_entity_id)
        signal=signals.get(edge.source_entity_id) or signals.get(edge.target_entity_id)
        if requirement:
            signal=signals[requirement.signal_id]
            if as_of and (requirement.valid_from>as_of or (requirement.valid_to and requirement.valid_to<=as_of)):
                continue
        if as_of and signal and not signal_state(signal,s.get(Source,signal.source_id),as_of,policy)['eligible']:
            continue
        graph.add_edge(edge.source_entity_id,edge.target_entity_id,key=edge.id,
            relationship_type=edge.relationship_type,confidence_score=edge.confidence,
            evidence_reference=edge.evidence_id,first_seen=edge.first_seen,last_seen=edge.last_seen,
            relationship_status=edge.status,confidence_status=edge.confidence_status,
            relationship_kind=edge.relationship_kind,recommendation_id=edge.recommendation_id)
    for company in s.scalars(select(Company)):
        graph.nodes[company.id]['name']=company.legal_name
        graph.nodes[company.id]['roles']=list(s.scalars(select(CompanyRole.role).where(CompanyRole.company_id==company.id)))
    for product in s.scalars(select(Product)):
        graph.nodes[product.id].update(name=product.name,category=product.category)
    for category in s.scalars(select(ProductCategory)):
        graph.nodes[category.id]['name']=category.name
    return graph

def neighborhood(s, company_id):
    graph=build_graph(s)
    nodes={company_id} | nx.descendants(graph,company_id)
    return graph.subgraph(nodes).copy()


def review_relationship(s, edge_id, confidence_status, explanation, confidence=None):
    if confidence_status not in ('verified','probable','uncertain','rejected') or not explanation.strip():
        raise ValueError('A supported confidence state and explanation are required')
    edge=s.get(GraphEdge,edge_id)
    if edge is None:
        raise ValueError('Unknown relationship')
    if edge.relationship_kind=='suggested' and confidence_status=='verified':
        raise ValueError('Record an evidence-backed business relationship separately from a suggestion')
    old={'confidence_status':edge.confidence_status,'confidence':edge.confidence}
    if confidence is not None:
        if not 0<=confidence<=1:
            raise ValueError('Confidence must be between 0 and 1')
        edge.confidence=confidence
    edge.confidence_status=confidence_status
    s.add(ChangeLog(entity_id=edge.source_entity_id,field_name=f'graph_edge:{edge.id}',old_value=old,
        new_value={'confidence_status':confidence_status,'confidence':edge.confidence,
                   'review_explanation':explanation,'evidence_id':edge.evidence_id}))
    s.flush()


def sales_route_graph(s,evaluation_id):
    from .pathfinder import evaluation_results
    evaluation=s.get(ProspectEvaluation,evaluation_id)
    if evaluation is None:
        raise ValueError('Unknown evaluation')
    request=s.get(ProspectRequest,evaluation.request_id)
    graph=build_graph(s,as_of=evaluation.as_of)
    # Keep recommendations from this evaluation. Existing observed routes remain in the same graph.
    keep_ids=set(s.scalars(select(ProspectRecommendation.id).where(ProspectRecommendation.evaluation_id==evaluation_id)))
    graph.remove_edges_from([(a,b,key) for a,b,key,data in graph.edges(keys=True,data=True)
        if data['relationship_kind']=='suggested' and data['recommendation_id'] not in keep_ids])
    undirected=graph.to_undirected()
    if request.requesting_company_id not in undirected:
        return graph.subgraph([]).copy()
    nodes=nx.node_connected_component(undirected,request.requesting_company_id)
    return graph.subgraph(nodes).copy()
