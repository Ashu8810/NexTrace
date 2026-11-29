"""Private child process. Writes only a unique, pre-created temporary SQLite copy."""
import hashlib
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import time
from sqlalchemy import create_engine, event, select, func, cast, LargeBinary
from sqlalchemy.orm import Session
from nextrace import models as m, pathfinder
from nextrace.db import add_entity
from nextrace.provenance import observe
from nextrace.company_data import offer_product

MAX_BYTES = 128 * 1024 * 1024


def identity(e):
    return hashlib.sha256(json.dumps([e.entity_id,e.source_id,e.attribute_name,e.observed_value,e.observed_at],ensure_ascii=True).encode()).hexdigest()


def public_scope(snapshot,policy):
    filters=snapshot.get('search_filters',{});profiles=snapshot.get('desired_profiles',{})
    return {'strict_required':filters.get('strict_required',False),'minimum_score':filters.get('min_score',0),
        'engine_result_limit':filters.get('limit',20),'desired_roles':profiles.get('roles',[])[:20],
        'desired_company_sizes':profiles.get('company_size',[])[:20],
        'excluded_criteria':[{'field':r['field'],'value':str(r['value'])[:200]} for r in snapshot.get('excluded_criteria',[])[:50] if isinstance(r,dict) and r.get('field') in ('industry','role','capability','state','city')],
        'explicitly_excluded_company_ids':[str(x) for x in snapshot.get('excluded_company_ids',[])[:200]],
        'reference_customer_count':len(snapshot.get('reference_customer_ids',[])),
        'candidate_restriction_count':len(filters['candidate_company_ids']) if 'candidate_company_ids' in filters else None,
        'freshness_policy':{k:policy[k] for k in ['max_age_days','half_life_days','confirmation_ttl_days','default_max_age_days','default_half_life_days']}}


def evidence_fingerprints(s,recommendation_id):
    ids=list(s.scalars(select(m.ProspectRecommendationEvidence.evidence_id).where(m.ProspectRecommendationEvidence.recommendation_id==recommendation_id).distinct().limit(5001)))
    if len(ids)>5000:raise ValueError('Candidate evidence exceeds work budget')
    size=s.scalar(select(func.sum(func.length(cast(m.Evidence.observed_value,LargeBinary))+func.length(cast(m.Evidence.attribute_name,LargeBinary)))).where(m.Evidence.id.in_(ids)))
    if size and size>2000000:raise ValueError('Candidate evidence exceeds byte budget')
    rows=s.execute(select(m.Evidence.id,m.Evidence.entity_id,m.Evidence.source_id,m.Evidence.attribute_name,m.Evidence.observed_value,m.Evidence.observed_at).where(m.Evidence.id.in_(ids)))
    return {str(e.id):identity(e) for e in rows}


def execute(source, destination, body, reference):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if source==destination or destination.exists() or destination.name!='evaluation.sqlite':
        raise ValueError('Unsafe evaluation destination')
    if source.stat().st_size>MAX_BYTES: raise ValueError('Evaluation database exceeds size budget')
    deadline=time.monotonic()+40
    def progress(*args):
        if time.monotonic()>deadline: raise TimeoutError('Evaluation budget exceeded')
    # Source is always read-only; no initializer, migrations or global reconfiguration.
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as original:
        original.execute('PRAGMA query_only=ON')
        with closing(sqlite3.connect(destination)) as copy: original.backup(copy,pages=512,progress=progress)
    engine=create_engine('sqlite:///'+str(destination))
    @event.listens_for(engine,'connect')
    def configure(connection, _):
        connection.execute('PRAGMA foreign_keys=ON')
        page_size=connection.execute('PRAGMA page_size').fetchone()[0]
        connection.execute('PRAGMA max_page_count='+str(MAX_BYTES//page_size))
        connection.set_progress_handler(lambda:int(time.monotonic()>deadline),10000)
    try:
        with Session(engine) as s:
            for model,limit in [(m.Company,200),(m.ActivityEvent,100000),(m.Evidence,200000),(m.GraphEdge,500000),(m.BusinessSignal,5000),(m.ProjectRequirement,20000),
                (m.Order,20000),(m.WebSession,20000),(m.RecordLink,10000),(m.CompanyCapability,20000),(m.Product,5000),(m.CompanyOffering,50000),(m.RequirementProductMatch,50000)]:
                if s.scalar(select(func.count()).select_from(model))>limit: raise ValueError('Evaluation table exceeds work budget')
            supplier=int(body['supplier_id']) if body['mode']=='existing' else None
            if supplier is None:
                company=add_entity(s,m.Company,legal_name=body['business_name'],normalized_name=body['business_name'].casefold(),
                    industry=body.get('business_industry'),identity_confidence=0,verification_status='unverified',description='Hypothetical user-declared profile; no historical identity or transactions')
                supplier=company.id
                source_row=m.Source(name='Session hypothetical catalogue',kind='internal',reference=None,independence_group='session-declaration',reliability=0)
                s.add(source_row);s.flush()
                declared_at=m.now()
                e=observe(s,supplier,source_row.id,'hypothetical_catalogue','user declaration','Unverified current session declaration only',0,declared_at,declared_at,declared_at)
                for pid in body['effective_product_ids']: offer_product(s,supplier,int(pid),e.id,declared_at)
            request=pathfinder.create_request(s,supplier,'session-request',body['objective'],
                target_industries=body['target_industries'],target_regions=body['target_regions'],
                product_ids=[int(p) for p in body['effective_product_ids']],required_criteria=body['required_capabilities'],
                search_filters={'limit':100,'min_score':body['min_score'],'strict_required':body['strict_required']})
            evaluation=pathfinder.evaluate_request(s,request.id,'session-evaluation',reference)
            rows=[];support_count=0
            for row in s.scalars(select(m.ProspectRecommendation).where(m.ProspectRecommendation.evaluation_id==evaluation.id).order_by(m.ProspectRecommendation.rank)):
                refs=evidence_fingerprints(s,row.id);support_count+=len(refs)
                if support_count>15000:raise ValueError('Evaluation support exceeds work budget')
                rows.append({'company_id':str(row.company_id),'rank':row.rank,'score':row.score,'confidence':row.confidence,
                    'factors':row.factors,'strengths':row.strengths,'limitations':row.limitations,'missing_information':row.missing_information,
                    'explanation':row.explanation,'evidence':refs})
            return {'executed_at':evaluation.evaluated_at,'method':evaluation.scoring_method,'weights':evaluation.weights,
                'exclusions':evaluation.exclusions,'rows':rows,'scope':public_scope(evaluation.request_snapshot,evaluation.freshness_policy)}
    finally: engine.dispose()


if __name__=='__main__':
    try:
        payload=json.load(sys.stdin)
        output=json.dumps(execute(**payload),allow_nan=False)
        if len(output.encode())>4000000:raise ValueError('Evaluation output exceeds byte budget')
        print(output)
    except Exception:
        # Never leak temporary paths, raw records or private source text to the parent response.
        print(json.dumps({'error':'Isolated evaluation failed or exceeded its work budget'}))
        sys.exit(1)
