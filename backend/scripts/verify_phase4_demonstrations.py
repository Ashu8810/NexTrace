"""Capture additional real enhanced-account and filter demonstrations, read-only."""
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
BASE = 'http://127.0.0.1:8000/api/territories/'
REF = '2026-11-28T00:00:00+00:00'
requests = []


def get(endpoint, **query):
    path = endpoint + '?' + urlencode({'as_of': REF, **query})
    with urlopen(BASE + path, timeout=30) as response:
        body = json.load(response)
        requests.append({'path': '/api/territories/' + path, 'status': response.status})
    return body


all_companies = get('companies', page_size=100)['items'] + get('companies', page_size=100, page=2)['items']
assert len(all_companies) == 110
ids = ['1', '13', '17', '29', '41', '45', '65', '677', '1018']
accounts = [next(c for c in all_companies if c['id'] == cid) for cid in ids]
filters = []
for query in [
    {'city_id': 'IN-CITY-Q1538'}, {'city_id': 'IN-CITY-Q1352'}, {'city_id': 'IN-CITY-Q1361'},
    {'industry': 'Electronics'}, {'industry': 'Aerospace'},
    {'category': 'Sensors'}, {'category': 'Motors'},
    {'q': 'no-such-fictional-account'},
]:
    body = get('overview', **query)
    filters.append({'query': query, 'response': body})
assert all(f['response']['metrics']['company_count'] > 0 for f in filters[:-1])
assert filters[-1]['response']['metrics']['company_count'] == 0
suppliers = [{'supplier_id': cid, 'response': get('overview', supplier_id=cid)} for cid in ['677', '680', '693']]
out = {'captured_at': datetime.now(timezone.utc).isoformat(), 'dataset': 'data/nextrace_demo.sqlite',
       'reference_time': REF, 'transport': 'Actual localhost HTTP on restored enhanced port 8000',
       'requests': requests, 'accounts': accounts, 'filter_demonstrations': filters, 'supplier_demonstrations': suppliers}
(ROOT / 'docs/PHASE_4_DEMONSTRATIONS.json').write_text(json.dumps(out, indent=2) + '\n', encoding='utf8')
for a in accounts:
    print(a['id'], a['legal_name'], '|', ', '.join(l['city'] or 'Unmapped' for l in a['locations']),
          '| completed orders', a['completed_order_count'], '| events', a['event_count'],
          '| eligible signals', a['eligible_signal_count'], '| states', ', '.join(a['relationship_states']))
print('Actual filter counts:', [(f['query'], f['response']['metrics']['company_count']) for f in filters])
print('All', len(requests), 'demonstration requests returned 200')
