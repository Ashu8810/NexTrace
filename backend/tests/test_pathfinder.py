"""Original ranking fidelity, isolation, scope, resource bounds and public contracts."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from nextrace import models as m, pathfinder
from app import PROJECT_ROOT
from app.main import create_app
from app.config import Settings
from app.services import pathfinder_service as service
from app.services.pathfinder_worker import execute, identity

REF='2026-11-28T00:00:00Z'
DATABASE=PROJECT_ROOT/'data/nextrace_demo.sqlite'


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(scope='module')
def pf():
    fingerprints={p:digest(PROJECT_ROOT/p) for p in ['data/nextrace.sqlite','data/nextrace_demo.sqlite']}
    with TestClient(create_app(Settings(DATABASE,reference_time=REF))) as client:yield client
    assert all(digest(PROJECT_ROOT/p)==value for p,value in fingerprints.items())


@pytest.fixture(scope='module')
def live(pf):
    response=pf.post('/api/pathfinder/evaluate',json={'supplier_id':'677'})
    assert response.status_code==200,response.text
    return response.json()


def test_metadata_actual_suppliers_capabilities_and_single_method(pf):
    data=pf.get('/api/pathfinder/metadata').json()
    assert len(data['businesses'])==10 and len(data['products'])==52
    assert data['method']==pathfinder.METHOD and data['weights']==pathfinder.DEFAULT_WEIGHTS
    supplier=next(r for r in data['businesses'] if r['id']=='677')
    assert len(supplier['products'])==13 and supplier['capabilities']
    assert 'one' in ' '.join(data['interpretation']).lower()


def test_live_session_identity_and_original_factor_contributions(live):
    assert live['origin']=='session' and live['id'].startswith('session:')
    assert live['executed_at']>live['as_of'] and live['recorded_after_reference']
    assert live['method']==pathfinder.METHOD and live['candidates']
    scores=[(r['score'],r['confidence']) for r in live['candidates']]
    assert scores==sorted(scores,reverse=True)
    for row in live['candidates']:
        parts=row['factors'];known=[x for x in parts if x['value'] is not None and x['weight']>0]
        expected=round(100*sum(x['weight']*x['value'] for x in known)/sum(x['weight'] for x in known),2)
        assert row['score']==expected
        assert round(sum(x['score_contribution'] or 0 for x in parts),2)==expected
        assert all(x['score_contribution'] is None for x in parts if x['value'] is None)
        assert 'recommendation_id' not in row and 'evaluation_id' not in row


def test_results_match_unmodified_engine_independent_session(pf,live,tmp_path):
    target=tmp_path/'independent.sqlite'
    with sqlite3.connect(DATABASE.as_uri()+'?mode=ro',uri=True) as source:
        with sqlite3.connect(target) as copy:source.backup(copy)
    engine=create_engine('sqlite:///'+str(target))
    try:
        with Session(engine) as s:
            products=list(s.scalars(select(m.CompanyOffering.product_id).where(m.CompanyOffering.company_id==677)))
            request=pathfinder.create_request(s,677,'independent','Find potential industrial customers',product_ids=products,
                search_filters={'limit':100,'min_score':0,'strict_required':False})
            evaluation=pathfinder.evaluate_request(s,request.id,'independent',datetime.fromisoformat(REF).isoformat())
            rows=list(s.scalars(select(m.ProspectRecommendation).where(m.ProspectRecommendation.evaluation_id==evaluation.id).order_by(m.ProspectRecommendation.rank)))[:20]
            assert [(r.company_id,r.rank,r.score,r.confidence,r.factors) for r in rows]==[
                (int(r['company_id']),r['original_rank'],r['score'],r['confidence'],{f['name']:f['value'] for f in r['factors']}) for r in live['candidates']]
    finally:engine.dispose()


def test_supplier_and_product_selections_materially_change_results(pf,live):
    other=pf.post('/api/pathfinder/evaluate',json={'supplier_id':'680'}).json()
    restricted=pf.post('/api/pathfinder/evaluate',json={'supplier_id':'677','product_ids':['97']}).json()
    assert other['supplier']['id']=='680' and other['effective_product_ids']!=live['effective_product_ids']
    assert [(r['company_id'],r['score']) for r in other['candidates']]!=[(r['company_id'],r['score']) for r in live['candidates']]
    assert restricted['effective_product_ids']==['97'] and restricted['candidates']!=live['candidates']


def test_engine_exclusions_keep_any_order_policy_and_unknown_sellers(live):
    reasons={x['company_id']:x['reason'] for x in live['exclusions']}
    assert reasons['1']=='has already ordered from requesting business'
    with sqlite3.connect(DATABASE.as_uri()+'?mode=ro',uri=True) as db:
        blocked={str(r[0]) for r in db.execute("SELECT DISTINCT l.company_id FROM orders o JOIN record_links l ON l.record_id=o.record_id WHERE (o.seller_company_id=677 OR o.seller_company_id IS NULL) AND julianday(o.order_date)<=julianday(?)",(REF,))}
    assert not blocked&{r['company_id'] for r in live['candidates']}


def test_unknown_seller_exclusion_when_no_known_supplier_order_exists(tmp_path):
    target=tmp_path/'unknown-sellers.sqlite'
    with sqlite3.connect(DATABASE.as_uri()+'?mode=ro',uri=True) as source:
        with sqlite3.connect(target) as copy:
            source.backup(copy)
            copy.execute('UPDATE orders SET seller_company_id=NULL WHERE record_id IN (SELECT record_id FROM record_links WHERE company_id=1)')
            copy.commit()
    with TestClient(create_app(Settings(target,reference_time=REF))) as client:
        response=client.post('/api/pathfinder/evaluate',json={'supplier_id':'677'})
        assert response.status_code==200,response.text
        assert next(x['reason'] for x in response.json()['exclusions'] if x['company_id']=='1')=='historical seller attribution is unresolved'
        assert all(x['company_id']!='1' for x in response.json()['candidates'])


def test_geo_filter_is_post_filter_retains_original_ranks(pf,live):
    state=live['candidates'][0]['locations'][0]['state_id']
    filtered=pf.post('/api/pathfinder/evaluate',json={'supplier_id':'677','result_state_id':state,'limit':50}).json()
    assert all(any(p['state_id']==state for p in r['locations']) for r in filtered['candidates'])
    original={r['company_id']:r for r in live['candidates']}
    for row in filtered['candidates']:
        if row['company_id'] in original:assert (row['original_rank'],row['score'])==(original[row['company_id']]['original_rank'],original[row['company_id']]['score'])


def test_historical_empty_and_custom_profile_no_borrowed_identity(pf):
    empty=pf.post('/api/pathfinder/evaluate',json={'supplier_id':'677','as_of':'2020-01-01T00:00:00Z'})
    assert empty.status_code==200 and empty.json()['returned_count']==0
    custom=pf.post('/api/pathfinder/evaluate',json={'mode':'custom','business_name':'Hypothetical supply lab','product_ids':['1083']})
    assert custom.status_code==200,custom.text
    data=custom.json();assert data['supplier']['hypothetical'] and data['supplier']['id'] is None
    assert data['supplier']['capabilities']==[] and data['effective_product_ids']==['1083']
    assert data['candidates'] and all('supplier_id=' not in r['navigation']['leads'] for r in data['candidates'])


def test_focal_evidence_and_identity_guard(pf,live):
    row=live['candidates'][0];detail=pf.get('/api'+row['inspection_href'])
    assert detail.status_code==200,detail.text
    data=detail.json();assert data['evidence_ids']
    for eid in data['evidence_ids'][:4]:
        evidence=pf.get(f"/api/companies/{row['company_id']}/evidence",params={'as_of':live['as_of'],'evidence_id':eid})
        assert evidence.status_code==200 and str(evidence.json()['evidence']['items'][0]['id'])==eid
    assert data['unavailable_evidence_count']>0
    text=detail.text
    assert all(key not in text for key in ['source_reference','device_identifier','source_ip','contact_email','temporary_path'])
    assert 'next-need?' in row['navigation']['next_need']
    entry=pf.app.state.pathfinder_runtime.retrieve(live['id'].split(':')[1])
    record=next(r for r in entry['raw']['rows'] if r['company_id']==row['company_id'])
    eid=data['evidence_ids'][0];original=record['evidence'][eid]
    try:
        record['evidence'][eid]='wrong-entity-identity'
        assert eid not in pf.get('/api'+row['inspection_href']).json()['evidence_ids']
    finally:record['evidence'][eid]=original


def test_stored_history_preserves_original_scores_and_scope(pf):
    history=pf.get('/api/pathfinder/evaluations').json();assert history['total']==6
    early=pf.get('/api/pathfinder/evaluations',params={'as_of':'2026-10-01T00:00:00Z'}).json()
    assert early['total']==3 and all(x['recorded_after_reference'] for x in early['items'])
    eid=history['items'][0]['id'];result=pf.get('/api/pathfinder/evaluations/'+eid).json()
    assert result['origin']=='stored' and result['id']==eid
    with sqlite3.connect(DATABASE.as_uri()+'?mode=ro',uri=True) as db:
        expected=db.execute('SELECT company_id,rank,score,confidence FROM prospect_recommendations WHERE evaluation_id=? ORDER BY rank',(eid,)).fetchall()
    assert expected==[(int(r['company_id']),r['original_rank'],r['score'],r['confidence']) for r in result['candidates']]
    assert pf.get('/api'+result['candidates'][0]['inspection_href']).status_code==200


@pytest.mark.parametrize('patch',[{'supplier_id':'99999'},{'supplier_id':'680','product_ids':['1083']},{'product_ids':['97','97']},
    {'product_ids':['97'],'categories':['Sensors']},{'required_capabilities':['nonexistent']},{'objective':' '},
    {'method':'expansion'},{'database_path':'data/nextrace.sqlite'},{'weights':{'project':1}},{'limit':51},
    {'as_of':'2026-01-01'},{'as_of':'2200-01-01T00:00:00Z'},{'target_regions':['Mars']},{'result_city_id':'invalid'},
    {'mode':'custom','business_name':'Example','supplier_id':'677'}])
def test_invalid_untrusted_inputs_fail_before_worker(pf,patch,monkeypatch):
    def forbidden(*args,**kwargs):raise AssertionError('Invalid request reached worker')
    monkeypatch.setattr('app.routes.pathfinder.isolated',forbidden)
    r=pf.post('/api/pathfinder/evaluate',json={'supplier_id':'677',**patch})
    assert r.status_code==422,r.text


def test_body_budget_cors_post_and_authoritative_engine_read_only(pf):
    assert pf.post('/api/pathfinder/evaluate',content='x'*32769,headers={'content-type':'application/json'}).status_code==422
    assert pf.options('/api/pathfinder/evaluate',headers={'Origin':'http://localhost:5173','Access-Control-Request-Method':'POST'}).status_code==200
    with pf.app.state.engine.connect() as db:
        with pytest.raises(Exception):db.exec_driver_sql("UPDATE companies SET legal_name='not allowed' WHERE id=1")


def test_runtime_concurrency_cache_and_expiry(pf,live,monkeypatch):
    runtime=pf.app.state.pathfinder_runtime
    runtime.slots.acquire();runtime.slots.acquire()
    try:assert pf.post('/api/pathfinder/evaluate',json={'supplier_id':'677'}).status_code==503
    finally:runtime.slots.release();runtime.slots.release()
    isolated_runtime=service.EvaluationRuntime()
    tokens=[isolated_runtime.remember({'value':i}) for i in range(9)]
    with pytest.raises(HTTPException):isolated_runtime.retrieve(tokens[0])
    assert isolated_runtime.retrieve(tokens[-1])['value']==8
    before=service.time.monotonic();monkeypatch.setattr(service.time,'monotonic',lambda:before+901)
    with pytest.raises(HTTPException):isolated_runtime.retrieve(tokens[-1])


@pytest.mark.parametrize('failure',[None,'failed','timeout'])
def test_temporary_cleanup_and_no_configuration_redirect(tmp_path,monkeypatch,failure):
    paths=[]
    def fake_run(*args,**kwargs):
        payload=json.loads(kwargs['input']);target=Path(payload['destination']);paths.append(target)
        assert Path(payload['source'])==DATABASE.resolve() and target.parent.is_dir() and not target.exists()
        target.write_bytes(b'temporary-only')
        if failure=='timeout':raise subprocess.TimeoutExpired(args[0],45)
        return SimpleNamespace(returncode=1 if failure else 0,stdout='{"rows":[]}')
    monkeypatch.setattr(service.subprocess,'run',fake_run)
    runtime=service.EvaluationRuntime()
    if failure:
        with pytest.raises(HTTPException):service.isolated(runtime,DATABASE,{},REF)
    else:assert service.isolated(runtime,DATABASE,{},REF)=={'rows':[]}
    assert paths and not paths[0].parent.exists()
    assert runtime.slots.acquire(blocking=False);runtime.slots.release()


def test_concurrent_evaluations_are_separate_and_clean(pf):
    before={p for p in Path(tempfile.gettempdir()).glob('nextrace-evaluation-*')}
    def run(supplier):return pf.post('/api/pathfinder/evaluate',json={'supplier_id':supplier,'limit':10})
    with ThreadPoolExecutor(max_workers=2) as pool:responses=list(pool.map(run,['677','693']))
    assert all(r.status_code==200 for r in responses),[r.text[:100] for r in responses]
    a,b=[r.json() for r in responses]
    assert a['id']!=b['id'] and a['supplier']['id']=='677' and b['supplier']['id']=='693'
    assert a['effective_product_ids']!=b['effective_product_ids']
    assert {p for p in Path(tempfile.gettempdir()).glob('nextrace-evaluation-*')}==before


def test_worker_refuses_authoritative_destination():
    with pytest.raises(ValueError):execute(DATABASE,DATABASE,{},REF)


def test_missing_and_expired_evaluation_contexts(pf):
    assert pf.get('/api/pathfinder/evaluations/99999').status_code==404
    assert pf.get('/api/pathfinder/sessions/'+'a'*32+'/companies/17').status_code==404
    assert pf.get('/api/pathfinder/metadata?as_of=2026-01-01').status_code==422


def test_unknown_retained_method_scope_and_snapshot_budget(tmp_path):
    target=tmp_path/'retained-scope.sqlite'
    with sqlite3.connect(DATABASE.as_uri()+'?mode=ro',uri=True) as source:
        with sqlite3.connect(target) as copy:
            source.backup(copy)
            eid,snapshot=copy.execute('SELECT id,request_snapshot FROM prospect_evaluations LIMIT 1').fetchone()
            snapshot=json.loads(snapshot);snapshot['desired_profiles']={'roles':['oem'],'company_size':['small']}
            snapshot['excluded_criteria']=[{'field':'city','value':'Chennai'}]
            snapshot['search_filters']={**snapshot.get('search_filters',{}),'strict_required':True,'min_score':17}
            copy.execute('UPDATE prospect_evaluations SET scoring_method=?,request_snapshot=? WHERE id=?',('other_method',json.dumps(snapshot),eid));copy.commit()
    with TestClient(create_app(Settings(target,reference_time=REF))) as client:
        result=client.get('/api/pathfinder/evaluations/'+str(eid))
        assert result.status_code==200,result.text
        data=result.json();assert not data['score_formula_available']
        assert all(f['score_contribution'] is None for c in data['candidates'] for f in c['factors'])
        assert data['request_scope']['desired_roles']==['oem'] and data['request_scope']['minimum_score']==17
        assert data['request_scope']['strict_required'] and data['request_scope']['excluded_criteria']==[{'field':'city','value':'Chennai'}]
        with sqlite3.connect(target) as db:
            snapshot['unexposed_padding']='x'*65000
            db.execute('UPDATE prospect_evaluations SET request_snapshot=? WHERE id=?',(json.dumps(snapshot),eid));db.commit()
        assert client.get('/api/pathfinder/evaluations/'+str(eid)).status_code==503
        assert client.get('/api/pathfinder/evaluations').status_code==503
