"""Next-Need observed facts, retained semantics, attribution and read-only safety."""
from contextlib import closing
from datetime import datetime
import hashlib
import json
import shutil
import sqlite3
import pytest
from fastapi.testclient import TestClient
from app import PROJECT_ROOT
from app.config import Settings
from app.main import create_app

REF='2026-11-28T00:00:00+00:00'


@pytest.fixture
def need_db(tmp_path):
    path=tmp_path/'demo.sqlite';shutil.copyfile(PROJECT_ROOT/'data/nextrace_demo.sqlite',path);return path


@pytest.fixture
def needs(need_db):
    with TestClient(create_app(Settings(need_db,reference_time=REF))) as client:yield client


def read(c,cid=1,suffix='',**query):
    r=c.get(f'/api/companies/{cid}/next-needs'+suffix,params=query)
    assert r.status_code==200,r.text
    return r.json()


def sql(path,statement,params=()):
    with closing(sqlite3.connect(path)) as c:return c.execute(statement,params).fetchall()


def mutate(path,statement,params=()):
    with closing(sqlite3.connect(path)) as c:c.execute('PRAGMA foreign_keys=ON');c.execute(statement,params);c.commit()


def test_metadata_actual_options_and_selected_account(needs):
    r=needs.get('/api/next-needs/metadata',params={'company_id':'17','supplier_id':'677'})
    assert r.status_code==200
    m=r.json();assert len(m['companies'])==110 and len(m['suppliers'])==10
    assert len(m['products'])==13 and m['company']['id']=='17'
    assert needs.get('/api/next-needs/metadata').json()['company'] is None


@pytest.mark.parametrize('supplier',[677,680,693])
def test_current_catalogue_and_historical_attribution_are_independent(needs,need_db,supplier):
    rows=read(needs,65,supplier_id=str(supplier),population='all',page_size=100)['items']
    catalogue={str(x[0]) for x in sql(need_db,'SELECT product_id FROM company_offerings WHERE company_id=?',(supplier,))}
    assert {r['id'] for r in rows}==catalogue
    for r in rows:
        expected=sql(need_db,"""SELECT COUNT(DISTINCT o.id),SUM(i.quantity) FROM orders o JOIN order_items i ON i.order_id=o.id
            JOIN record_links l ON l.record_id=o.record_id WHERE l.company_id=65 AND l.confidence_status IN ('verified','probable')
            AND o.seller_company_id=? AND i.product_id=? AND o.status IN ('paid','fulfilled') AND julianday(o.order_date)<=julianday(?)""",(supplier,r['id'],REF))[0]
        assert r['purchases']['completed_order_count']==expected[0]
        assert r['purchases']['quantity']==str(expected[1] or 0)


def test_repeat_history_intervals_are_observed_not_predictions(needs,need_db):
    r=read(needs,1,'/97',population='all')['product']
    dates=[datetime.fromisoformat(x[0]) for x in sql(need_db,"""SELECT DISTINCT o.order_date,o.id FROM orders o JOIN order_items i ON i.order_id=o.id
        JOIN record_links l ON l.record_id=o.record_id WHERE l.company_id=1 AND l.confidence_status IN ('verified','probable')
        AND i.product_id=97 AND o.status IN ('paid','fulfilled') ORDER BY o.order_date,o.id""")]
    assert r['purchases']['completed_order_count']==len(dates)
    assert r['purchases']['intervals_days']==[round((b-a).total_seconds()/86400,6) for a,b in zip(dates,dates[1:])][-50:]
    assert 'repeat_purchase' in r['classifications']
    assert not any('predicted' in key or 'expected_reorder' in key for key in r['purchases'])


def test_relevant_gaps_have_support_and_absence_alone_never_qualifies(needs):
    rows=read(needs,17,page_size=100)['items']
    gaps=[r for r in rows if 'product_gap' in r['classifications']]
    assert gaps and all(r['engagement']['event_count'] or r['applicable_requirement_count'] or r['latest_applicable_evaluation'] for r in gaps)
    assert read(needs,49)['total']==0
    all_rows=read(needs,49,population='all',page_size=100)['items']
    assert len(all_rows)==52 and all(not r['supported'] for r in all_rows)


def test_unknown_seller_does_not_prove_a_gap_or_never_purchased(needs,need_db):
    mutate(need_db,"""UPDATE orders SET seller_company_id=NULL WHERE id IN (SELECT o.id FROM orders o JOIN order_items i ON i.order_id=o.id
        JOIN record_links l ON l.record_id=o.record_id WHERE l.company_id=1 AND i.product_id=97)""")
    row=read(needs,1,'/97',supplier_id='677',population='all')['product']
    assert row['purchases']['completed_order_count']==0
    assert row['purchases']['unknown_seller_completed_count']>0
    assert 'unattributed_purchase' in row['classifications'] and 'product_gap' not in row['classifications']


def test_cancelled_and_draft_orders_are_not_repeat_purchases(needs,need_db):
    mutate(need_db,"""UPDATE orders SET status='cancelled' WHERE id IN (SELECT o.id FROM orders o JOIN order_items i ON i.order_id=o.id
        JOIN record_links l ON l.record_id=o.record_id WHERE l.company_id=1 AND i.product_id=97)""")
    r=read(needs,1,'/97',population='all')['product']
    assert r['purchases']['completed_order_count']==0 and 'repeat_purchase' not in r['classifications']
    assert r['purchases']['recorded_only_order_count']>0


def test_event_types_counts_and_session_cutoffs_are_preserved(needs,need_db):
    pid,session=sql(need_db,'SELECT e.product_id,e.session_id FROM activity_events e JOIN sessions s ON s.id=e.session_id WHERE s.company_id=17 AND e.product_id IS NOT NULL LIMIT 1')[0]
    mutate(need_db,"UPDATE sessions SET started_at='2027-01-01T00:00:00+00:00',ended_at='2027-01-01T01:00:00+00:00' WHERE id=?",(session,))
    r=read(needs,17,f'/{pid}',population='all')['product']['engagement']
    expected=dict(sql(need_db,"""SELECT e.event_type,COUNT(*) FROM activity_events e JOIN sessions s ON s.id=e.session_id
        WHERE s.company_id=17 AND e.product_id=? AND julianday(e.event_time)<=julianday(?) AND julianday(s.started_at)<=julianday(?) GROUP BY e.event_type""",(pid,REF,REF)))
    assert r['event_types']==expected and r['event_count']==sum(expected.values())


def test_conflicting_and_expired_projects_do_not_support_current_requirements(needs,need_db):
    for cid in [21,41]:
        rows=read(needs,cid,page_size=100)['items']
        assert all(r['applicable_requirement_count']==0 for r in rows)
    pid=sql(need_db,'SELECT x.product_id FROM requirement_product_matches x JOIN project_requirements r ON r.id=x.requirement_id JOIN business_signals s ON s.id=r.signal_id WHERE s.company_id=41 LIMIT 1')[0][0]
    detail=read(needs,41,f'/{pid}',population='all')
    assert detail['requirements'] and all(not r['eligible'] for r in detail['requirements'])
    assert any(s['effective_status']=='conflicting' for s in detail['signals'])


def test_rejected_requirement_endpoint_evidence_is_not_eligible(needs,need_db):
    eid,req,pid=sql(need_db,"""SELECT g.id,r.id,x.product_id FROM requirement_product_matches x JOIN project_requirements r ON r.id=x.requirement_id
        JOIN business_signals s ON s.id=r.signal_id JOIN graph_edges g ON g.evidence_id=x.evidence_id
        AND g.source_entity_id=r.id AND g.target_entity_id=x.product_id WHERE s.company_id=17 LIMIT 1""")[0]
    mutate(need_db,"UPDATE graph_edges SET confidence_status='rejected' WHERE id=?",(eid,))
    rows=read(needs,17,f'/{pid}',population='all')['requirements']
    target=next(r for r in rows if r['id']==str(req))
    assert not target['eligible'] and target['relationship_status']=='rejected'


def test_latest_retained_score_and_components_are_exact(needs,need_db):
    row=sql(need_db,"""SELECT r.id,r.payload FROM opportunity_revisions r JOIN opportunities o ON o.id=r.opportunity_id
        WHERE o.company_id=1 AND o.product_id=97 AND julianday(r.as_of)<=julianday(?) ORDER BY r.as_of DESC,r.recorded_at DESC,r.id DESC LIMIT 1""",(REF,))[0]
    payload=json.loads(row[1]); detail=read(needs,1,'/97',population='all')
    current=detail['product']['latest_applicable_evaluation']
    assert current['id']==str(row[0]) and current['score']==payload['score']
    assert current['components']==payload['components'] and current['category']==payload['category']
    assert current['supplier_scope']=='legacy_single_supplier_unattributed' and current['scoring_method'] is None


def test_missing_historical_product_stays_unavailable(needs,need_db):
    identifier,payload=sql(need_db,'SELECT r.id,r.payload FROM opportunity_revisions r JOIN opportunities o ON o.id=r.opportunity_id WHERE o.company_id=1 AND o.product_id=97 ORDER BY r.recorded_at DESC,r.id DESC LIMIT 1')[0]
    data=json.loads(payload);data.pop('product_id',None)
    mutate(need_db,'UPDATE opportunity_revisions SET payload=? WHERE id=?',(json.dumps(data),identifier))
    detail=read(needs,1,'/97',population='all',revision_page_size=100)
    assert next(r for r in detail['revisions'] if r['id']==str(identifier))['product_id'] is None
    assert detail['product']['latest_applicable_evaluation']['id']!=str(identifier)


def test_later_recordings_are_labelled_and_filterable(needs):
    all_rows=read(needs,1,'/97',population='all',revision_page_size=100)
    assert any(r['recorded_after_reference'] for r in all_rows['revisions'])
    early=read(needs,1,'/97',population='all',recording_scope='at_or_before_reference',revision_page_size=100)
    assert all(not r['recorded_after_reference'] for r in early['revisions'])
    assert early['revisions_total']<all_rows['revisions_total']


def test_future_headers_do_not_replace_applicable_snapshot_or_generate_forecast(needs,need_db):
    mutate(need_db,"UPDATE opportunities SET as_of='2030-01-01T00:00:00+00:00' WHERE company_id=1 AND product_id=97")
    detail=read(needs,1,'/97',population='all')['product']
    assert detail['current_header']['evaluation_state']=='future_evaluation'
    assert detail['latest_applicable_evaluation']['evaluation_state']!='future_evaluation'
    assert read(needs,1,as_of='2020-01-01T00:00:00Z')['total']==0


def test_stored_action_is_historical_not_rewritten_from_latest_action(needs,need_db):
    mutate(need_db,"UPDATE sales_actions SET action='Latest header-only suggestion' WHERE opportunity_id IN (SELECT id FROM opportunities WHERE company_id=1 AND product_id=97)")
    product=read(needs,1,'/97',population='all')['product']
    assert product['current_header']['action']['action']=='Latest header-only suggestion'
    assert product['review_action']['origin']=='stored_recommendation'
    assert product['review_action']['text']!=product['current_header']['action']['action']


def test_evidence_is_focal_and_peer_details_are_not_exposed(needs):
    row=read(needs,17,page_size=100)['items'][0]
    detail=read(needs,17,'/'+row['id'])
    assert detail['peer_count'] is None and 'private purchases' in detail['peer_interpretation']
    assert detail['evidence_ids']
    for eid in detail['evidence_ids'][:8]:
        r=needs.get('/api/companies/17/evidence',params={'as_of':REF,'evidence_id':eid})
        assert r.status_code==200 and str(r.json()['evidence']['items'][0]['id'])==eid
    assert not {'raw_payload','contacts','device_identifier','source_ip','peer_orders'} & set(detail)


def test_public_specs_do_not_expose_unlisted_keys(needs,need_db):
    mutate(need_db,'UPDATE products SET specifications=? WHERE id=97',(json.dumps({'axes':6,'private_contact':'DO NOT EXPOSE'}),))
    detail=read(needs,1,'/97',population='all')
    assert detail['specifications']=={'axes':6}
    assert 'DO NOT EXPOSE' not in str(detail)


def test_exact_large_money_and_separate_currency_context(needs,need_db):
    oid,iid=sql(need_db,"""SELECT o.id,i.id FROM orders o JOIN order_items i ON i.order_id=o.id JOIN record_links l ON l.record_id=o.record_id
        WHERE l.company_id=1 AND i.product_id=97 AND o.seller_company_id IS NOT NULL AND o.status='fulfilled' LIMIT 1""")[0]
    exact=9007199254740993
    mutate(need_db,"UPDATE orders SET currency='USD',total_paise=? WHERE id=?",(exact,oid))
    mutate(need_db,'UPDATE order_items SET quantity=1,unit_price_paise=?,discount_paise=0,subtotal_paise=? WHERE id=?',(exact,exact,iid))
    totals=read(needs,1,'/97',population='all')['product']['purchases']['purchase_totals']
    assert next(x['completed_value_paise'] for x in totals if x['currency']=='USD')==str(exact)
    assert any(x['currency']=='INR' for x in totals)


def test_unique_totals_pagination_stable_sort_and_empty_search(needs):
    a=read(needs,1,page_size=2,sort='name');b=read(needs,1,page_size=2,page=2,sort='name')
    assert a['total']==b['total'] and not {r['id'] for r in a['items']}&{r['id'] for r in b['items']}
    assert read(needs,1,'/overview',page_size=1)['metrics']['products_with_support']==a['total']
    assert read(needs,1,q='no-such-imaginary-product')['total']==0
    assert all(isinstance(r['id'],str) for r in a['items'])


def test_different_method_snapshots_remain_separate_no_deltas(needs,need_db):
    rows=sql(need_db,'SELECT r.id,r.payload FROM opportunity_revisions r JOIN opportunities o ON o.id=r.opportunity_id WHERE o.company_id=1 AND o.product_id=97 ORDER BY r.recorded_at DESC,r.id DESC LIMIT 2')
    for (identifier,raw),method in zip(rows,['method_A','method_B']):
        payload=json.loads(raw);payload['scoring_method']=method;mutate(need_db,'UPDATE opportunity_revisions SET payload=? WHERE id=?',(json.dumps(payload),identifier))
    history=read(needs,1,'/97',population='all',revision_page_size=100)['revisions']
    assert {'method_A','method_B'}<={r['scoring_method'] for r in history}
    assert all('score_delta' not in r for r in history)


@pytest.mark.parametrize('query',['supplier_id=99999','supplier_id=680&product_ids=1083','product_ids=97&product_ids=97','categories=not-real',
    'as_of=2026-01-01','as_of=2200-01-01T00:00:00Z','page_size=101','revision_page_size=101','unknown=true','supplier_id=677&supplier_id=680','company_id=17'])
def test_invalid_queries_are_rejected(needs,query):
    assert needs.get('/api/companies/1/next-needs?'+query).status_code==422


def test_unknown_account_product_and_get_only(needs):
    assert needs.get('/api/companies/9223372036854775807/next-needs').status_code==404
    assert needs.get('/api/companies/1/next-needs/999999').status_code==404
    assert needs.post('/api/companies/1/next-needs').status_code==405


def test_no_engine_refresh_or_persistence(needs,need_db,monkeypatch):
    from nextrace import analytics,pathfinder,projects,provenance,graph
    def forbidden(*args,**kwargs):raise AssertionError('A mutation/evaluation was called')
    for module,names in [(analytics,['refresh_opportunities']),(pathfinder,['evaluate_request','create_request','next_need_for_business']),
                         (projects,['sync_project_requirements']),(provenance,['observe','snapshot_opportunity']),(graph,['materialize'])]:
        for name in names:monkeypatch.setattr(module,name,forbidden)
    before=hashlib.sha256(need_db.read_bytes()).hexdigest()
    read(needs,1);read(needs,1,'/97',population='all');read(needs,17,'/overview')
    assert hashlib.sha256(need_db.read_bytes()).hexdigest()==before


def test_existing_revision_payload_budget_is_preserved(needs,need_db):
    identifier,raw=sql(need_db,'SELECT r.id,r.payload FROM opportunity_revisions r JOIN opportunities o ON o.id=r.opportunity_id WHERE o.company_id=1 LIMIT 1')[0]
    payload=json.loads(raw);payload['unsupported_large_blob']='x'*65000
    mutate(need_db,'UPDATE opportunity_revisions SET payload=? WHERE id=?',(json.dumps(payload),identifier))
    response=needs.get('/api/companies/1/next-needs')
    assert response.status_code==503 and 'revision payload budget' in response.json()['detail']


def test_peer_purchase_contribution_does_not_widen_evidence_scope(needs,need_db):
    opportunity=sql(need_db,'SELECT id FROM opportunities WHERE company_id=1 AND product_id=97')[0][0]
    peer=sql(need_db,"""SELECT e.id FROM evidence e JOIN orders o ON o.id=e.entity_id JOIN record_links l ON l.record_id=o.record_id
        WHERE l.company_id=65 AND julianday(e.observed_at)<=julianday(?) LIMIT 1""",(REF,))[0][0]
    mutate(need_db,"""INSERT OR IGNORE INTO opportunity_evidence(opportunity_id,evidence_id,contribution,is_current,component,explanation)
        VALUES(?,?,0.2,1,'peers','Stored peer contribution')""",(opportunity,peer))
    detail=read(needs,1,'/97',population='all')
    assert str(peer) not in detail['evidence_ids']
    assert detail['unavailable_evidence_count']>0
