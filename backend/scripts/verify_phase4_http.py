"""Measure real read-only HTTP examples on both preserved datasets."""
from datetime import datetime, timezone
import json
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.request import urlopen
from urllib.parse import urlencode

ROOT=Path(__file__).resolve().parents[2]
pin=urlencode({'as_of':'2026-11-28T00:00:00+00:00'})
results=[];examples={}
for dataset,port,expected in [('original',8003,28),('enhanced',8002,110)]:
    base=f'http://127.0.0.1:{port}'
    paths=[f'/api/territories/{name}?{pin}' for name in ['overview','regions','companies','products','metadata']]
    paths += [f'/api/territories/overview?{pin}&supplier_id={cid}' for cid in ([677] if dataset=='original' else [677,680,693])]
    paths += [f'/api/territories/regions?{pin}&group_by={level}' for level in ['country','state']]
    paths += [f'/api/territories/companies?{pin}&city_id=IN-CITY-Q1538&page_size=2',f'/api/territories/companies?{pin}&q=no-such-fictional-account',f'/api/territories/products?{pin}&category=Sensors']
    for cid in [1,13,17,29,41,45,65,677]+([1018] if dataset=='enhanced' else []):
        for scope in ['locations','graph','trajectory']:paths.append(f'/api/companies/{cid}/geography?{pin}&scope={scope}')
    # Repeat core aggregates after warm-up to distinguish actual ranges from one sample.
    paths += [f'/api/territories/overview?{pin}',f'/api/territories/regions?{pin}']*2
    for path in paths:
        started=perf_counter()
        try:
            with urlopen(base+path,timeout=45) as r:raw=r.read();status=r.status
            body=json.loads(raw)
            results.append({'dataset':dataset,'path':path,'status':status,'bytes':len(raw),'latency_ms':round((perf_counter()-started)*1000,2)})
            if path.startswith('/api/territories/') and path not in examples.setdefault(dataset,{}):examples[dataset][path]=body
            if '/geography?' in path:examples[dataset][path]=body
        except Exception as e:results.append({'dataset':dataset,'path':path,'status':getattr(e,'code',0),'error':str(e),'latency_ms':round((perf_counter()-started)*1000,2)})
    first=examples[dataset]['/api/territories/overview?'+pin]
    assert first['metrics']['company_count']==expected
summary={}
for dataset in ['original','enhanced']:
    rows=[r for r in results if r['dataset']==dataset];times=sorted(r['latency_ms'] for r in rows)
    summary[dataset]={'requests':len(rows),'successful':sum(r['status']==200 for r in rows),'latency_ms':{'median':median(times),'p95':times[int((len(times)-1)*.95)],'max':max(times)},'max_response_bytes':max(r.get('bytes',0) for r in rows)}
out={'captured_at':datetime.now(timezone.utc).isoformat(),'transport':'Sequential actual localhost HTTP, includes response download/JSON; concurrent browser checks may contend for CPU.',
    'summary':summary,'requests':results}
(ROOT/'docs/PHASE_4_HTTP_VERIFICATION.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf8')
(ROOT/'docs/TERRITORY_INTELLIGENCE_HTTP_EXAMPLES.json').write_text(json.dumps(examples,indent=2)+'\n',encoding='utf8')
print(json.dumps(summary))
assert all(r['status']==200 for r in results),[r for r in results if r['status']!=200]
