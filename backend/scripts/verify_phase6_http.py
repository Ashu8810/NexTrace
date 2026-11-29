"""Capture actual read-only Next-Need HTTP demonstrations on both preserved datasets."""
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
REFERENCE = '2026-11-28T00:00:00Z'
examples = {}; requests = []; demonstrations = []


def read(port, dataset, path, **query):
    path += '?' + urlencode({'as_of': REFERENCE, **query}, doseq=True)
    started = perf_counter()
    with urlopen(f'http://127.0.0.1:{port}' + path, timeout=60) as response:
        raw = response.read(); status = response.status
    body = json.loads(raw)
    requests.append({'dataset': dataset, 'path': path, 'status': status, 'bytes': len(raw),
                     'latency_ms': round((perf_counter()-started)*1000, 2)})
    examples.setdefault(dataset, {})[path] = body
    return body


for cid in [1, 13, 17, 21, 29, 41, 49, 65]:
    path = f'/api/companies/{cid}/next-needs'
    overview = read(8002, 'enhanced', path+'/overview')
    page = read(8002, 'enhanced', path, page_size=100)
    # Actual qualifying rows, not scenario names assigned in advance.
    selected = {r['id'] for r in page['items'][:1]}
    for classification in ['repeat_purchase', 'product_gap', 'engagement', 'project_requirement']:
        row = next((r for r in page['items'] if classification in r['classifications']), None)
        if row: selected.add(row['id'])
    if cid == 1: selected.add('97')
    details = [read(8002, 'enhanced', path+'/'+pid) for pid in sorted(selected, key=int)]
    demonstrations.append({'company_id': str(cid), 'company': overview['company']['legal_name'],
        'metrics': overview['metrics'], 'sample_products': [
            {'id': d['product']['id'], 'name': d['product']['name'], 'classifications': d['product']['classifications'],
             'purchases': d['product']['purchases'], 'engagement': d['product']['engagement'],
             'applicable_requirements': d['product']['applicable_requirement_count'],
             'revision_count': d['revisions_total'], 'signals': d['signals'],
             'score': d['product']['latest_applicable_evaluation']['score'] if d['product']['latest_applicable_evaluation'] else None,
             'category': d['product']['latest_applicable_evaluation']['category'] if d['product']['latest_applicable_evaluation'] else None,
             'action': d['product']['review_action']} for d in details]})

catalogues = {}
read(8002, 'enhanced', '/api/next-needs/metadata')
for supplier in ['677', '680', '693']:
    m = read(8002, 'enhanced', '/api/next-needs/metadata', supplier_id=supplier)
    p = read(8002, 'enhanced', '/api/companies/65/next-needs', supplier_id=supplier, population='all', page_size=100)
    assert set(r['id'] for r in p['items']) == set(r['id'] for r in m['products'])
    catalogues[supplier] = {'products': len(m['products']), 'company_65_product_count': p['total']}
for query in [{'as_of': '2020-01-01T00:00:00Z'}, {'recording_scope': 'at_or_before_reference'},
              {'population': 'all', 'product_ids': ['97']}, {'categories': ['Sensors']}]:
    read(8002, 'enhanced', '/api/companies/1/next-needs', **query)
read(8002, 'enhanced', '/api/companies/1/next-needs/97', recording_scope='at_or_before_reference')
read(8002, 'enhanced', '/api/companies/49/next-needs', population='all')
read(8003, 'original', '/api/next-needs/metadata')
read(8003, 'original', '/api/companies/1/next-needs/overview')
original_page = read(8003, 'original', '/api/companies/1/next-needs', population='all', page_size=100)
read(8003, 'original', '/api/companies/1/next-needs/'+original_page['items'][0]['id'], population='all')
for dataset, port in [('original', 8003), ('enhanced', 8002)]:
    for _ in range(3): read(port, dataset, '/api/companies/1/next-needs/overview')

summary = {}
for dataset in ['original', 'enhanced']:
    rows = [r for r in requests if r['dataset']==dataset]; times = sorted(r['latency_ms'] for r in rows)
    summary[dataset] = {'requests': len(rows), 'successful': sum(r['status']==200 for r in rows),
        'latency_ms': {'median': median(times), 'p95': times[int((len(times)-1)*.95)], 'max': max(times)},
        'max_response_bytes': max(r['bytes'] for r in rows)}
with sqlite3.connect((ROOT/'data/nextrace_demo.sqlite').resolve().as_uri()+'?mode=ro', uri=True) as db:
    db.execute('PRAGMA query_only=ON')
    rows = db.execute("SELECT score,category,components FROM opportunities WHERE status='inferred'").fetchall()
    revisions = db.execute('SELECT payload FROM opportunity_revisions').fetchall()
scores = sorted(r[0] for r in rows)
audit = {'active_headers': len(rows), 'classifications': dict(Counter(r[1] for r in rows)),
    'median': median(scores), 'p95': scores[int((len(scores)-1)*.95)], 'maximum': max(scores),
    'retained_revisions': len(revisions),
    'revisions_without_scoring_method': sum(not json.loads(r[0]).get('scoring_method') for r in revisions),
    'interpretation': 'Original fixed component weights and identity multiplier are unchanged. Missing/decayed components are not renormalized. Direct support is discoverable independently of low retained scores; no equivalent-method delta is inferred.'}
out = {'captured_at': datetime.now(timezone.utc).isoformat(), 'reference': REFERENCE,
    'transport': 'Actual sequential localhost HTTP including response transfer and JSON decode. Local samples, not throughput guarantees.',
    'summary': summary, 'requests': requests, 'demonstrations': demonstrations,
    'supplier_catalogues': catalogues, 'legacy_score_audit': audit}
(ROOT/'docs/PHASE_6_HTTP_VERIFICATION.json').write_text(json.dumps(out, indent=2)+'\n', encoding='utf8')
(ROOT/'docs/NEXT_NEED_INTELLIGENCE_HTTP_EXAMPLES.json').write_text(json.dumps(examples, indent=2)+'\n', encoding='utf8')
assert all(r['status']==200 for r in requests)
print(json.dumps({'http': summary, 'catalogues': catalogues, 'legacy_score_audit': audit}, indent=2))
for row in demonstrations: print('Company', row['company_id'], row['metrics'])
