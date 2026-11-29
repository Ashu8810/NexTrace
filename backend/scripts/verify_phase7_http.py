"""Actual live/stored Pathfinder examples, measured HTTP timing and observed scenarios."""
from datetime import datetime, timezone
import json
from pathlib import Path
from statistics import median
from math import ceil
from time import perf_counter
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT=Path(__file__).resolve().parents[2]
REF='2026-11-28T00:00:00Z'
requests=[];examples=[];demonstrations=[]


def read(port,dataset,path,body=None):
    method='POST' if body is not None else 'GET'
    req=Request(f'http://127.0.0.1:{port}'+path,data=json.dumps(body).encode() if body is not None else None,
        headers={'Content-Type':'application/json'},method=method)
    started=perf_counter()
    with urlopen(req,timeout=60) as response:raw=response.read();status=response.status
    data=json.loads(raw)
    record={'dataset':dataset,'method':method,'path':path,'status':status,'response_bytes':len(raw),'latency_ms':round((perf_counter()-started)*1000,2)}
    requests.append(record);examples.append({**record,'request':body,'response':data})
    return data


meta=read(8002,'enhanced','/api/pathfinder/metadata?'+urlencode({'as_of':REF}))
state=next(s['id'] for s in meta['states'] if s['name']=='Tamil Nadu')
scenarios=[('existing_677',{'supplier_id':'677'}),('product_97',{'supplier_id':'677','product_ids':['97']}),
    ('product_1083',{'supplier_id':'677','product_ids':['1083']}),('supplier_680',{'supplier_id':'680'}),
    ('supplier_693',{'supplier_id':'693'}),('objective_preferences',{'supplier_id':'677','objective':'Investigate drone and warehouse automation requirements',
        'target_industries':['Drones'],'target_regions':['Tamil Nadu'],'required_capabilities':['Machine metrology']}),
    ('regional_results',{'supplier_id':'677','result_state_id':state}),
    ('custom_business',{'mode':'custom','business_name':'Hypothetical component workshop','product_ids':['1083']}),
    ('historical_empty',{'supplier_id':'677','as_of':'2020-01-01T00:00:00Z'})]
for label,body in scenarios:
    data=read(8002,'enhanced','/api/pathfinder/evaluate',{'as_of':REF,'limit':50,**body})
    familiar=[]
    for cid in ['1','13','17','21','29','41','49','65']:
        candidate=next((r for r in data['candidates'] if r['company_id']==cid),None)
        exclusion=next((r for r in data['exclusions'] if r['company_id']==cid),None)
        familiar.append({'company_id':cid,'rank':candidate['original_rank'] if candidate else None,'score':candidate['score'] if candidate else None,
            'explicit_exclusion':exclusion['reason'] if exclusion else None,'interpretation':'Returned ranked result' if candidate else 'Explicit original-engine exclusion' if exclusion else 'Not in returned pool; no additional exclusion inferred'})
    demonstration={'scenario':label,'supplier':data['supplier']['name'],'hypothetical':data['supplier']['hypothetical'],
        'effective_products':data['effective_product_ids'],'objective':data['objective'],'ranked_pool_count':data['ranked_pool_count'],
        'returned_count':data['returned_count'],'post_filter_excluded_count':data['post_filter_excluded_count'],
        'engine_elapsed_ms':data['elapsed_ms'],'top_results':[{'company_id':r['company_id'],'name':r['name'],'rank':r['original_rank'],'score':r['score'],'confidence':r['confidence'],
            'factors':r['factors'],'classifications':r['classifications']} for r in data['candidates'][:3]],'familiar_accounts':familiar}
    if data['candidates']:
        row=data['candidates'][0];detail=read(8002,'enhanced','/api'+row['inspection_href'])
        demonstration['selected_detail']={'company_id':row['company_id'],'signals':detail['signals'],'requirements':detail['requirements'],
            'inspectable_evidence_count':len(detail['evidence_ids']),'unavailable_evidence_count':detail['unavailable_evidence_count']}
        if detail['evidence_ids']:
            read(8002,'enhanced',f"/api/companies/{row['company_id']}/evidence?"+urlencode({'as_of':data['as_of'],'evidence_id':detail['evidence_ids'][0]}))
    demonstrations.append(demonstration)
history=read(8002,'enhanced','/api/pathfinder/evaluations?'+urlencode({'as_of':REF}))
for item in [history['items'][0],history['items'][-1]]:
    stored=read(8002,'enhanced','/api/pathfinder/evaluations/'+item['id'])
    if stored['candidates']:read(8002,'enhanced','/api'+stored['candidates'][0]['inspection_href'])
original=read(8003,'original','/api/pathfinder/metadata?'+urlencode({'as_of':REF}))
read(8003,'original','/api/pathfinder/evaluations?'+urlencode({'as_of':REF}))
read(8003,'original','/api/pathfinder/evaluate',{'supplier_id':original['businesses'][0]['id'],'as_of':REF,'limit':10})
summary={}
for dataset in ['original','enhanced']:
    records=[r for r in requests if r['dataset']==dataset]
    summary[dataset]={}
    for method in ['GET','POST']:
        rows=[r for r in records if r['method']==method];times=sorted(r['latency_ms'] for r in rows)
        summary[dataset][method]={'requests':len(rows),'successful':sum(r['status']==200 for r in rows),
            'latency_ms':{'median':median(times),'p95':times[ceil(len(times)*.95)-1],'max':max(times)},
            'max_response_bytes':max(r['response_bytes'] for r in rows)}
verification={'captured_at':datetime.now(timezone.utc).isoformat(),'reference':REF,'requests':requests,'summary':summary,
    'transport':'Actual sequential localhost HTTP including original-engine startup, consistent backup, evaluation, public adaptation and response transfer. Local measurements, not a scalability guarantee.',
    'suppliers':[{'id':s['id'],'name':s['name'],'products':len(s['products']),'capabilities':s['capabilities']} for s in meta['businesses'] if s['id'] in ['677','680','693']],
    'demonstrations':demonstrations,'stored_evaluations':history['items']}
(ROOT/'docs/OPPORTUNITY_PATHFINDER_HTTP_EXAMPLES.json').write_text(json.dumps(examples,indent=2)+'\n',encoding='utf8')
(ROOT/'docs/PHASE_7_HTTP_VERIFICATION.json').write_text(json.dumps(verification,indent=2)+'\n',encoding='utf8')
assert all(r['status']==200 for r in requests)
print(json.dumps(summary,indent=2))
for row in demonstrations:print('Scenario',row['scenario'],'pool',row['ranked_pool_count'],'returned',row['returned_count'],'top',[(x['company_id'],x['score']) for x in row['top_results']])
