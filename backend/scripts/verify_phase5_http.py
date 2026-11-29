"""Capture actual read-only Lead Discovery examples, timings and legacy-score audit."""
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
from statistics import median
import sqlite3
from time import perf_counter
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = '2026-11-28T00:00:00+00:00'
examples = {}; requests = []


def read(port, dataset, path, **query):
    url = path + '?' + urlencode({'as_of': REFERENCE, 'supplier_id': '677', **query}, doseq=True)
    start = perf_counter()
    with urlopen(f'http://127.0.0.1:{port}' + url, timeout=60) as response:
        raw = response.read(); status = response.status
    body = json.loads(raw)
    requests.append({'dataset': dataset, 'path': url, 'status': status, 'bytes': len(raw),
                     'latency_ms': round((perf_counter()-start)*1000, 2)})
    examples.setdefault(dataset, {})[url] = body
    return body


for supplier in ['677', '680', '693']:
    for endpoint in ['/api/leads/metadata', '/api/leads/overview', '/api/leads']:
        read(8002, 'enhanced', endpoint, supplier_id=supplier)
for cid in [1, 13, 17, 21, 29, 41, 49, 65]:
    read(8002, 'enhanced', f'/api/leads/{cid}', population='all')
for query in [{'product_ids': ['97']}, {'product_ids': ['1083']}, {'product_ids': ['97', '1083']},
              {'categories': ['Sensors']}, {'industry': 'Aerospace'},
              {'state_id': 'IN-STATE-LGD-33', 'city_id': 'IN-CITY-Q1352'},
              {'q': 'no-such-fictional-account'}, {'as_of': '2020-01-01T00:00:00Z'}]:
    read(8002, 'enhanced', '/api/leads', **query)
for endpoint in ['/api/leads/metadata', '/api/leads/overview', '/api/leads', '/api/leads/13']:
    read(8003, 'original', endpoint, population='all')
for dataset, port in [('original', 8003), ('enhanced', 8002)]:
    for _ in range(3): read(port, dataset, '/api/leads/overview')
summary = {}
for dataset in ['original', 'enhanced']:
    rows = [r for r in requests if r['dataset'] == dataset]
    timings = sorted(r['latency_ms'] for r in rows)
    summary[dataset] = {'requests': len(rows), 'successful': sum(r['status'] == 200 for r in rows),
                        'latency_ms': {'median': median(timings), 'p95': timings[int((len(timings)-1)*.95)], 'max': max(timings)},
                        'max_response_bytes': max(r['bytes'] for r in rows)}
with sqlite3.connect((ROOT/'data/nextrace_demo.sqlite').resolve().as_uri()+'?mode=ro', uri=True) as db:
    db.execute('PRAGMA query_only=ON')
    rows = db.execute("SELECT score,category,components FROM opportunities WHERE status='inferred'").fetchall()
scores = sorted(r[0] for r in rows)
audit = {'active_headers': len(rows), 'classifications': dict(Counter(r[1] for r in rows)), 'median': median(scores),
         'p95': scores[int((len(scores)-1)*.95)], 'maximum': max(scores),
         'positive_components': {name: sum(json.loads(r[2]).get(name, 0)>0 for r in rows)
                                 for name in ['history', 'browsing', 'external', 'peers', 'project']},
         'interpretation': 'Protected fixed-weight legacy formula multiplies identity confidence without renormalizing absent/decayed components. Scores remain supplier-unattributed and do not gate Lead Discovery.'}
out = {'captured_at': datetime.now(timezone.utc).isoformat(), 'reference': REFERENCE,
       'transport': 'Actual sequential localhost HTTP; includes download/JSON and concurrent regression CPU contention, not a performance guarantee.',
       'summary': summary, 'requests': requests, 'legacy_score_audit': audit}
(ROOT/'docs/PHASE_5_HTTP_VERIFICATION.json').write_text(json.dumps(out, indent=2)+'\n', encoding='utf8')
(ROOT/'docs/LEAD_DISCOVERY_HTTP_EXAMPLES.json').write_text(json.dumps(examples, indent=2)+'\n', encoding='utf8')
assert all(r['status'] == 200 for r in requests)
print(json.dumps({'http': summary, 'legacy_scores': audit}, indent=2))
for path, body in examples['enhanced'].items():
    if path.startswith('/api/leads/overview'):
        print('Supplier:', body['supplier_id'], 'metrics:', body['metrics'])
    if '/api/leads/' in path and path.split('?')[0].rsplit('/',1)[1].isdigit():
        row = body['company']
        print(row['company_id'], row['legal_name'], row['relevance'], row['classifications'],
              'events:', row['event_count'], 'requirements:', row['requirement_match_count'])
