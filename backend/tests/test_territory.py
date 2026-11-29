"""Phase 4 semantics on the enhanced fixture; existing fixture tests are unchanged."""
from contextlib import closing
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3

import pytest
from fastapi.testclient import TestClient
from app import PROJECT_ROOT
from app.config import Settings
from app.main import create_app

REF='2026-11-28T00:00:00+00:00'
DEMO=PROJECT_ROOT/'data/nextrace_demo.sqlite'


@pytest.fixture
def demo_path(tmp_path):
    path=tmp_path/'enhanced.sqlite';shutil.copyfile(DEMO,path);return path


@pytest.fixture
def demo(demo_path):
    with TestClient(create_app(Settings(demo_path,reference_time=REF))) as client:yield client


def query(path,sql,params=()):
    with closing(sqlite3.connect(path)) as c:
        c.row_factory=sqlite3.Row
        return [dict(r) for r in c.execute(sql,params)]


def change(path,sql,params=()):
    with closing(sqlite3.connect(path)) as c:
        c.execute('PRAGMA foreign_keys=ON');c.execute(sql,params);c.commit()


def response(client,path):
    r=client.get('/api/territories/'+path);assert r.status_code==200,r.text;return r.json()


def test_complete_counts_and_exact_country_dedup(demo):
    m=response(demo,'overview')['metrics']
    assert m['company_count']==110 and m['location_count']==139
    assert m['event_count']==2890 and m['unattributed_event_count']==48
    assert m['unattributed_session_count']==24
    countries=response(demo,'regions?group_by=country')['items']
    assert len(countries)==1 and countries[0]['metrics']['company_count']==110
    assert sum(x['metrics']['company_count'] for x in response(demo,'regions')['items'])>110


def test_multiple_locations_deduplicate_within_city(demo,demo_path):
    row=query(demo_path,'SELECT * FROM locations WHERE company_id=1 LIMIT 1')[0]
    before=response(demo,'regions')
    with closing(sqlite3.connect(demo_path)) as c:
        c.execute('PRAGMA foreign_keys=ON')
        identifier=c.execute('INSERT INTO entities(kind,created_at) VALUES (?,?)',('locations',REF)).lastrowid
        row.update(id=identifier,is_primary=0)
        c.execute('INSERT INTO locations('+','.join(row)+') VALUES('+','.join('?' for _ in row)+')',list(row.values()));c.commit()
    after=response(demo,'regions')
    old={x['region']['id']:x for x in before['items']}
    assert response(demo,'overview')['metrics']['location_count']==140
    for x in after['items']:assert x['metrics']['company_count']==old[x['region']['id']]['metrics']['company_count']


def test_unknown_company_geography_retained(demo,demo_path):
    with closing(sqlite3.connect(demo_path)) as c:
        identifier=c.execute('INSERT INTO entities(kind,created_at) VALUES (?,?)',('companies',REF)).lastrowid
        c.execute('INSERT INTO companies(id,legal_name,normalized_name,status,identity_confidence,verification_status,updated_at) VALUES(?,?,?,?,?,?,?)',(identifier,'Fictional unlocated','fictionalunlocated','active',.5,'synthetic',REF));c.commit()
    overview=response(demo,'overview')['metrics']
    assert overview['company_count']==111 and overview['unmapped_company_count']==1
    missing=[x for x in response(demo,'regions')['items'] if x['region']['id']=='unmapped:city']
    assert len(missing)==1 and missing[0]['metrics']['company_count']==1


def test_official_keys_city_coordinates_and_provenance(demo):
    refs=json.loads((PROJECT_ROOT/'data/geography/cities.json').read_text())['cities']
    meta=response(demo,'metadata')
    assert len(meta['suppliers'])==10 and len(meta['products'])==52
    for city in meta['cities']:
        source=next(x for x in refs if x['geo_id']==city['id'])
        assert city['latitude']==source['latitude'] and city['longitude']==source['longitude']
        assert city['lgd_state_code']==source['lgd_state_code']
        assert 'Wikidata' in city['coordinate_source']
        assert city['state_id']=='IN-STATE-LGD-'+source['lgd_state_code']


def test_city_filter_pagination_and_navigation_reference(demo,demo_path):
    city=next(x for x in response(demo,'metadata')['cities'] if x['name']=='Pune')
    result=response(demo,'companies?city_id='+city['id']+'&page_size=2')
    expected=query(demo_path,"SELECT COUNT(DISTINCT company_id) n FROM locations WHERE city='Pune' AND state='Maharashtra'")[0]['n']
    assert result['total']==expected and len(result['items'])==2
    next_page=response(demo,'companies?city_id='+city['id']+'&page_size=2&page=2')
    assert not {c['id'] for c in result['items']}&{c['id'] for c in next_page['items']}
    assert 'as_of=' in result['items'][0]['account_href']
    assert all(all(l['city']=='Pune' for l in c['locations']) for c in result['items'])


@pytest.mark.parametrize('supplier',[677,680,693])
def test_supplier_purchase_value_and_completed_customer_truth(demo,demo_path,supplier):
    result=response(demo,'overview?supplier_id='+str(supplier))['metrics']
    truth=query(demo_path,"""SELECT o.currency,SUM(o.total_paise) amount,COUNT(*) n FROM orders o JOIN record_links l ON l.record_id=o.record_id WHERE o.seller_company_id=? AND o.status IN ('paid','fulfilled') AND l.confidence_status IN ('verified','probable') AND o.order_date<=? GROUP BY o.currency""",(supplier,REF))
    assert {x['currency']:x['completed_value_paise'] for x in result['purchase_totals']}=={x['currency']:str(x['amount']) for x in truth}
    assert result['completed_order_count']==sum(x['n'] for x in truth)
    customer=query(demo_path,"""SELECT COUNT(DISTINCT l.company_id) n FROM orders o JOIN record_links l ON l.record_id=o.record_id WHERE o.seller_company_id=? AND o.status IN ('paid','fulfilled') AND l.confidence_status IN ('verified','probable') AND o.order_date<=?""",(supplier,REF))[0]['n']
    assert result['completed_customers']==customer


def test_cancelled_and_draft_do_not_become_completed_sales(demo,demo_path):
    before=response(demo,'overview?supplier_id=677')['metrics']
    selected=query(demo_path,"SELECT id,total_paise FROM orders WHERE seller_company_id=677 AND status IN ('paid','fulfilled') LIMIT 1")[0]
    change(demo_path,"UPDATE orders SET status='cancelled' WHERE id=?",(selected['id'],))
    after=response(demo,'overview?supplier_id=677')['metrics']
    assert after['order_count']==before['order_count']
    assert after['completed_order_count']==before['completed_order_count']-1
    assert sum(int(x['completed_value_paise']) for x in before['purchase_totals'])-sum(int(x['completed_value_paise']) for x in after['purchase_totals'])==selected['total_paise']


def test_unknown_seller_never_counts_for_selected_supplier(demo,demo_path):
    before=response(demo,'overview?supplier_id=677')['metrics']
    row=query(demo_path,"SELECT id FROM orders WHERE seller_company_id=677 AND status='fulfilled' LIMIT 1")[0]
    change(demo_path,'UPDATE orders SET seller_company_id=NULL WHERE id=?',(row['id'],))
    after=response(demo,'overview?supplier_id=677')['metrics']
    assert after['completed_order_count']==before['completed_order_count']-1
    assert after['unattributed_order_companies']>=before['unattributed_order_companies']


def test_mixed_currency_integer_strings_keep_large_paise(demo,demo_path):
    row=query(demo_path,"SELECT id FROM orders WHERE status='fulfilled' LIMIT 1")[0]
    exact=9007199254740993
    change(demo_path,"UPDATE orders SET currency='USD',total_paise=? WHERE id=?",(exact,row['id']))
    totals=response(demo,'overview')['metrics']['purchase_totals']
    assert next(x for x in totals if x['currency']=='USD')['completed_value_paise']==str(exact)
    assert any(x['currency']=='INR' for x in totals)


def test_product_value_uses_matching_lines_not_whole_basket(demo,demo_path):
    pid=query(demo_path,'SELECT product_id FROM order_items GROUP BY product_id ORDER BY COUNT(*) DESC LIMIT 1')[0]['product_id']
    result=response(demo,'overview?product_id='+str(pid))['metrics']
    truth=query(demo_path,"""SELECT o.currency,SUM(i.subtotal_paise) total FROM order_items i JOIN orders o ON o.id=i.order_id JOIN record_links l ON l.record_id=o.record_id WHERE i.product_id=? AND o.status IN ('paid','fulfilled') AND l.confidence_status IN ('verified','probable') AND o.order_date<=? GROUP BY o.currency""",(pid,REF))
    assert {x['currency']:x['completed_value_paise'] for x in result['purchase_totals']}=={x['currency']:str(x['total']) for x in truth}


def test_order_geography_uses_shipping_and_never_company_fallback(demo,demo_path):
    row=query(demo_path,'SELECT id FROM orders LIMIT 1')[0]
    change(demo_path,'UPDATE orders SET shipping_location_id=NULL,billing_location_id=NULL WHERE id=?',(row['id'],))
    m=response(demo,'overview')['metrics'];assert m['unlocated_order_count']==1
    unknown=next(x for x in response(demo,'regions')['items'] if x['region']['id']=='unmapped:city')
    assert unknown['metrics']['order_count']==1 and unknown['metrics']['company_count']==0


def test_business_signal_eligibility_and_completed_projects(demo):
    states={s['label']:s['count'] for s in response(demo,'overview')['signal_states']}
    assert states=={'active':52,'completed':12,'conflicting':16,'expired':56,'stale':4}
    m=response(demo,'overview')['metrics']
    assert m['eligible_signal_count']==52 and m['ineligible_signal_count']==88


def test_unrelated_rejected_edge_does_not_reject_requirement_match(demo,demo_path):
    before=response(demo,'overview')['metrics']['requirement_match_count']
    match=query(demo_path,'SELECT * FROM requirement_product_matches LIMIT 1')[0]
    change(demo_path,"""INSERT INTO graph_edges(source_entity_id,target_entity_id,relationship_type,evidence_id,confidence,first_seen,last_seen,status,confidence_status,relationship_kind)
        VALUES(1,?,'UNRELATED_DEMO_REFERENCE',?,0.1,?,?,'active','rejected','observed')""",(match['product_id'],match['evidence_id'],REF,REF))
    assert response(demo,'overview')['metrics']['requirement_match_count']==before


def test_historical_cutoff_and_stored_inference_separate(demo,demo_path):
    cutoff='2026-06-01T00:00:00+00:00'
    result=response(demo,'overview?as_of='+cutoff.replace('+','%2B'))
    expected=query(demo_path,'SELECT COUNT(*) n FROM orders WHERE order_date<=?',(cutoff,))[0]['n']
    assert result['metrics']['order_count']==expected
    assert result['metrics']['future_evaluation_count']>0
    assert result['metrics']['stored_suggestion_companies']==0
    assert result['reference_mode']=='explicit' and datetime.fromisoformat(result['as_of'])==datetime.fromisoformat(cutoff)


@pytest.mark.parametrize('query_string',['page=0','page_size=101','group_by=district','supplier_id=9007199254740993','supplier_id=1','as_of=2026-01-01','as_of=1800-01-01T00:00:00Z','state_id=not-a-state','unexpected=true','page=1&page=2'])
def test_validation(demo,query_string):
    assert demo.get('/api/territories/companies?'+query_string).status_code==422


def test_empty_search_and_full_pagination_totals(demo):
    assert response(demo,'companies?q=no-such-fictional-account')['total']==0
    out=response(demo,'companies?page=999&page_size=7');assert out['total']==110 and out['items']==[] and out['total_pages']==16


def test_graph_geography_stays_scoped_and_avoids_product_positions(demo):
    r=demo.get('/api/companies/13/geography?scope=graph').json()
    allowed=demo.get('/api/companies/13/graph?depth=3&max_nodes=200&max_edges=400').json()
    assert all(x['entity_kind'] in ('companies','locations','orders','business_signals') for x in r['entities'])
    assert not any(x['entity_kind'] in ('products','company_records','activity_events') for x in r['entities'])
    assert all(p['latitude'] is not None for e in r['entities'] for p in e['places'])
    assert allowed['company_id']==r['company_id']=='13'


def test_geographic_evidence_is_inspectable_under_same_focal_context(demo):
    r=demo.get('/api/companies/13/geography?scope=trajectory').json()
    assert r['observations']
    for item in r['observations'][:5]:
        assert item['attribution'] and datetime.fromisoformat(item['occurred_at'])<=datetime.fromisoformat(REF)
        for eid in item['evidence_ids'][:1]:assert demo.get('/api/companies/13/evidence',params={'as_of':REF,'evidence_id':eid}).status_code==200


def test_missing_coordinates_and_restricted_asset_fallback(demo,demo_path,monkeypatch):
    change(demo_path,"UPDATE locations SET latitude=NULL,longitude=NULL,city=NULL,state=NULL,country='' WHERE company_id=29")
    r=demo.get('/api/companies/29/geography').json()
    assert all(p['latitude'] is None for p in r['locations'])
    assert response(demo,'overview')['country_count']==1
    monkeypatch.delenv('NEXTRACE_LOCAL_MAP',raising=False)
    assert response(demo,'metadata')['map_asset']['available'] is False
    assert demo.get('/api/territories/map').status_code==404


def test_candidate_and_original_files_preserved():
    assert hashlib.sha256(DEMO.read_bytes()).hexdigest()=='a3e4eecbefa4a9977578e3a2c89157f125b76cfcb065c7741f78c6bbcbf0355a'
    assert hashlib.sha256((PROJECT_ROOT/'data/nextrace.sqlite').read_bytes()).hexdigest()=='2488bc58ac93d70becd260e31f5b24c9b6a6ce0109cfb46e94f1e65e0af48172'
