"""Supplier catalogue discovery: real enhanced data and independent SQL truth."""
from contextlib import closing
from pathlib import Path
import hashlib
import shutil
import sqlite3
import pytest
from fastapi.testclient import TestClient
from app import PROJECT_ROOT
from app.config import Settings
from app.main import create_app

REF = '2026-11-28T00:00:00+00:00'


@pytest.fixture
def lead_db(tmp_path):
    path = tmp_path / 'demo.sqlite'
    shutil.copyfile(PROJECT_ROOT / 'data/nextrace_demo.sqlite', path)
    return path


@pytest.fixture
def leads(lead_db):
    with TestClient(create_app(Settings(lead_db, reference_time=REF))) as client:
        yield client


def read(client, path='', **query):
    response = client.get('/api/leads' + path, params={'supplier_id': '677', **query})
    assert response.status_code == 200, response.text
    return response.json()


def sql(path, statement, params=()):
    with closing(sqlite3.connect(path)) as connection:
        return connection.execute(statement, params).fetchall()


def test_real_metadata_and_catalogue_scope(leads, lead_db):
    meta = read(leads, '/metadata')
    assert len(meta['suppliers']) == 10 and len(meta['products']) == 13
    truth = sql(lead_db, 'SELECT product_id FROM company_offerings WHERE company_id=677')
    assert {p['id'] for p in meta['products']} == {str(p[0]) for p in truth}
    assert len(meta['cities']) == 19 and len(meta['states']) == 11


def test_metadata_can_start_without_supplier_but_discovery_requires_it(leads):
    assert leads.get('/api/leads/metadata').json()['products'] == []
    assert leads.get('/api/leads').status_code == 422
    assert leads.get('/api/leads/overview').status_code == 422


@pytest.mark.parametrize('supplier', ['677', '680', '693'])
def test_completed_attribution_matches_independent_sql(leads, lead_db, supplier):
    result = read(leads, supplier_id=supplier, population='all', page_size=100)
    expected = dict(sql(lead_db, """SELECT l.company_id,COUNT(*) FROM orders o
        JOIN record_links l ON l.record_id=o.record_id WHERE o.seller_company_id=?
        AND o.status IN ('paid','fulfilled') AND l.confidence_status IN ('verified','probable')
        AND julianday(o.order_date)<=julianday(?) GROUP BY l.company_id""", (supplier, REF)))
    for row in result['items']:
        assert row['selected_supplier_completed_orders'] == expected.get(int(row['company_id']), 0)
    assert supplier not in {r['company_id'] for r in result['items']}


def test_supplier_and_products_change_results(leads):
    a = read(leads)
    b = read(leads, supplier_id='680')
    assert a['effective_product_ids'] != b['effective_product_ids']
    a = read(leads, product_ids='97', page_size=100)
    b = read(leads, product_ids='1083', page_size=100)
    assert [(r['company_id'], r['event_count']) for r in a['items']] != [(r['company_id'], r['event_count']) for r in b['items']]
    assert all(p['id'] == '97' for r in a['items'] for p in r['relevant_products'])


def test_missing_purchases_do_not_qualify_sparse_accounts(leads):
    result = read(leads, page_size=100)
    assert not {'29', '49'} & {r['company_id'] for r in result['items']}
    for cid in [29, 49]:
        row = read(leads, f'/{cid}', population='all')['company']
        assert row['relevance'] == 'insufficient_evidence'
        assert row['event_count'] == row['requirement_match_count'] == 0


def test_engagement_without_orders_is_observed_not_confirmed_demand(leads):
    detail = read(leads, '/17')
    row = detail['company']
    assert row['event_count'] > 0 and row['selected_supplier_completed_orders'] == 0
    assert {'engagement', 'project_requirement'} <= set(row['classifications'])
    assert all(r['nature'] == 'inferred' for r in detail['requirements'])


def test_customer_competitor_labels_overlap(leads):
    row = read(leads, '/65')['company']
    assert row['selected_supplier_completed_orders'] == 1
    assert row['competitor_completed_orders'] == 8
    assert {'completed_customer', 'competitor_customer'} <= set(row['classifications'])


def test_unknown_seller_stays_unconfirmed_and_conflicting_projects_ineligible(leads):
    detail = read(leads, '/41')
    assert detail['company']['unknown_seller_order_count'] == 1
    assert 'unconfirmed_customer' in detail['company']['classifications']
    assert detail['company']['requirement_match_count'] == 0
    assert all(not s['eligible'] for s in detail['signals'])


def test_cancelled_order_is_not_completed_customer(leads, lead_db):
    with closing(sqlite3.connect(lead_db)) as connection:
        connection.execute("UPDATE orders SET status='cancelled' WHERE seller_company_id=677 AND record_id IN (SELECT record_id FROM record_links WHERE company_id=65)")
        connection.commit()
    row = read(leads, '/65')['company']
    assert row['selected_supplier_completed_orders'] == 0
    assert 'completed_customer' not in row['classifications']
    assert 'recorded_order_only' in row['classifications']


def test_product_category_union_and_multiple_products(leads):
    meta = read(leads, '/metadata')
    category = meta['products'][0]['category']
    response = leads.get('/api/leads', params=[('supplier_id', '677'), ('product_ids', '97'), ('product_ids', '1083'), ('categories', category)])
    assert response.status_code == 200
    selected = set(response.json()['effective_product_ids'])
    assert selected == {'97', '1083'} | {p['id'] for p in meta['products'] if p['category'] == category}


def test_complete_metrics_pagination_filter_and_stable_sort(leads):
    a = read(leads, page_size=2, sort='name')
    b = read(leads, page_size=2, page=2, sort='name')
    assert a['total'] == b['total']
    assert not {r['company_id'] for r in a['items']} & {r['company_id'] for r in b['items']}
    assert read(leads, '/overview', page_size=1)['metrics']['relevant_companies'] == a['total']
    assert read(leads, q='no-such-company')['items'] == []
    assert all(all(p['city'] == 'Chennai' for p in r['locations']) for r in read(leads, city_id='IN-CITY-Q1352')['items'])


def test_historical_cutoff_uses_no_future_observations_or_evaluations(leads):
    assert read(leads, as_of='2020-01-01T00:00:00Z')['total'] == 0
    assert read(leads, '/overview', as_of='2020-01-01T00:00:00Z')['metrics']['stored_suggestion_companies'] == 0


def test_stored_scores_are_exact_snapshot_scoped_inference(leads, lead_db):
    rows = read(leads, relationship='stored_suggestion', page_size=100)['items']
    assert rows
    for row in rows:
        for score in row['stored_scores']:
            expected = sql(lead_db, 'SELECT score,confidence,rank FROM prospect_recommendations WHERE id=?', (score['recommendation_id'],))[0]
            assert (score['score'], score['confidence'], score['rank']) == expected
            assert set(score['matching_product_ids']) <= set(score['request_product_ids'])
            assert 'full request snapshot' in score['qualification']


def test_matching_line_values_keep_currencies_and_large_integer_precision(leads, lead_db):
    with closing(sqlite3.connect(lead_db)) as connection:
        order_id, item_id = connection.execute("""SELECT o.id,i.id FROM orders o JOIN order_items i ON i.order_id=o.id
            JOIN record_links l ON l.record_id=o.record_id JOIN company_offerings f ON f.product_id=i.product_id
            WHERE o.seller_company_id=677 AND f.company_id=677 AND o.status='fulfilled'
            AND l.company_id=65 LIMIT 1""").fetchone()
        exact = 9007199254740993
        connection.execute("UPDATE orders SET currency='USD',total_paise=? WHERE id=?", (exact, order_id))
        connection.execute('UPDATE order_items SET quantity=1,unit_price_paise=?,discount_paise=0,subtotal_paise=? WHERE id=?', (exact, exact, item_id))
        connection.commit()
    totals = read(leads, '/65')['company']['purchase_totals']
    assert totals and totals[0]['currency'] == 'USD'
    assert int(totals[0]['completed_value_paise']) >= exact
    assert isinstance(totals[0]['completed_value_paise'], str)


def test_expired_signal_does_not_qualify_an_engaged_company_project(leads):
    detail = read(leads, '/21')
    assert detail['company']['event_count'] > 0
    assert detail['company']['requirement_match_count'] == 0
    assert all(not signal['eligible'] for signal in detail['signals'])


def test_exact_product_competitor_purchase_is_relevant_without_engagement(leads, lead_db):
    with closing(sqlite3.connect(lead_db)) as connection:
        connection.execute("DELETE FROM activity_events WHERE session_id IN (SELECT id FROM sessions WHERE company_id=65)")
        connection.execute("UPDATE orders SET status='cancelled' WHERE seller_company_id=677 AND record_id IN (SELECT record_id FROM record_links WHERE company_id=65)")
        connection.commit()
    row = read(leads, '/65')['company']
    assert row['event_count'] == row['selected_supplier_completed_orders'] == 0
    assert row['matching_competitor_orders'] > 0
    assert row['relevance'] == 'supported'
    assert 'competitor_customer' in row['classifications']


def test_detail_evidence_is_focal_and_private_payloads_absent(leads):
    detail = read(leads, '/17')
    assert detail['evidence_ids']
    for eid in detail['evidence_ids'][:10]:
        response = leads.get('/api/companies/17/evidence', params={'as_of': REF, 'evidence_id': eid})
        assert response.status_code == 200 and response.json()['evidence']['items'][0]['id'] == int(eid)
    serialized = str(detail)
    for field in ['source_ip', 'raw_payload', 'raw_gstin', 'device_identifier', 'contacts']:
        assert field not in serialized
    assert 'as_of=' in detail['company']['navigation']['territory']
    assert 'supplier_id=677' in detail['company']['navigation']['territory']


@pytest.mark.parametrize('query', ['supplier_id=999999', 'supplier_id=680&product_ids=1083', 'supplier_id=677&product_ids=97&product_ids=97',
    'supplier_id=677&categories=nonexistent', 'supplier_id=677&page_size=101', 'supplier_id=677&as_of=2026-01-01',
    'supplier_id=677&as_of=2200-01-01T00:00:00Z', 'supplier_id=677&unknown=true', 'supplier_id=677&supplier_id=677'])
def test_invalid_queries_rejected(leads, query):
    assert leads.get('/api/leads?' + query).status_code == 422


def test_read_only_and_preserved_database(leads, lead_db):
    before = hashlib.sha256(Path(lead_db).read_bytes()).hexdigest()
    read(leads); read(leads, '/17'); read(leads, '/overview')
    assert leads.post('/api/leads').status_code == 405
    assert hashlib.sha256(Path(lead_db).read_bytes()).hexdigest() == before
