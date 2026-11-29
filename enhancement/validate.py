"""Independent read-only candidate validation, including existing API work budgets."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import statistics
import sys
from time import perf_counter
from urllib.parse import quote
from urllib.request import urlopen

from .audit import ROOT, readonly, schema, logical_hash
from .generate import ORIGINAL, AUTHORITATIVE_SHA


def validate(database, api_url=None, all_accounts=True):
    manifest=json.loads(database.with_suffix('.manifest.json').read_text())
    reference=manifest['reference']
    checks={}
    detail={}
    def check(name,value):
        checks[name]=bool(value)
    with readonly(database) as c, readonly(ORIGINAL) as original:
        check('sqlite_integrity',c.execute('PRAGMA integrity_check').fetchall()[0][0]=='ok')
        check('foreign_keys',not c.execute('PRAGMA foreign_key_check').fetchall())
        check('same_v3_schema',c.execute('PRAGMA user_version').fetchone()[0]==3 and schema(c)==schema(original))
        check('original_hash',hashlib.sha256(ORIGINAL.read_bytes()).hexdigest()==AUTHORITATIVE_SHA)
        check('manifest_logical_hash',logical_hash(c)==manifest['logical_sha256'])
        checks_sql={
            'order_totals':'''SELECT COUNT(*) FROM orders o WHERE o.total_paise!=COALESCE((SELECT SUM(subtotal_paise) FROM order_items i WHERE i.order_id=o.id),0)''',
            'order_item_arithmetic':'''SELECT COUNT(*) FROM order_items WHERE quantity<=0 OR unit_price_paise<0 OR discount_paise<0 OR subtotal_paise!=quantity*unit_price_paise-discount_paise OR subtotal_paise<0''',
            'order_currency':'SELECT COUNT(*) FROM orders WHERE currency!="INR"',
            'seller_catalogue':'''SELECT COUNT(*) FROM orders o JOIN order_items i ON i.order_id=o.id LEFT JOIN company_offerings f ON f.company_id=o.seller_company_id AND f.product_id=i.product_id WHERE o.seller_company_id IS NOT NULL AND f.company_id IS NULL''',
            'no_self_selling':'''SELECT COUNT(*) FROM orders o JOIN record_links l ON l.record_id=o.record_id WHERE o.seller_company_id=l.company_id''',
            'location_ownership':'''SELECT COUNT(*) FROM orders o JOIN record_links r ON r.record_id=o.record_id JOIN locations l ON l.id=o.shipping_location_id WHERE r.company_id!=l.company_id''',
            'event_windows':'''SELECT COUNT(*) FROM activity_events e JOIN sessions w ON w.id=e.session_id WHERE e.event_time<w.started_at OR e.event_time>w.ended_at''',
            'graph_endpoints':'''SELECT COUNT(*) FROM graph_edges g LEFT JOIN entities a ON a.id=g.source_entity_id LEFT JOIN entities b ON b.id=g.target_entity_id LEFT JOIN evidence e ON e.id=g.evidence_id WHERE a.id IS NULL OR b.id IS NULL OR e.id IS NULL''',
            'graph_time_order':'SELECT COUNT(*) FROM graph_edges WHERE last_seen<first_seen OR (valid_to IS NOT NULL AND valid_to<first_seen)',
            'evidence_time_order':'SELECT COUNT(*) FROM evidence WHERE last_seen<first_seen',
            'requirement_versions':'SELECT COUNT(*) FROM project_requirements WHERE valid_to IS NOT NULL AND valid_to<valid_from',
            'identity_link_explanation':'SELECT COUNT(*) FROM record_links WHERE explanation="" OR confidence<0 OR confidence>1',
            'synthetic_commercial_sources':'''SELECT COUNT(*) FROM sources WHERE kind!="synthetic" AND NOT (kind="internal" AND name="NexTrace Pathfinder rule output" AND reference="internal://nextrace/pathfinder/objective_rules_v1")''',
            'synthetic_names':'SELECT COUNT(*) FROM companies WHERE legal_name NOT LIKE "Fictional Demo %" OR verification_status!="synthetic"',
            'no_real_person_phone':'SELECT COUNT(*) FROM contacts WHERE phone IS NOT NULL',
            'reserved_company_domains':'SELECT COUNT(*) FROM companies WHERE website IS NOT NULL AND website NOT LIKE "https://%.example"',
            'reserved_contact_domains':'SELECT COUNT(*) FROM contacts WHERE work_email NOT LIKE "%@%.example"',
            'synthetic_identifiers':'SELECT COUNT(*) FROM company_records WHERE gstin IS NOT NULL AND gstin NOT LIKE "SYNTH-%"',
            'no_invented_street_addresses':'SELECT COUNT(*) FROM locations WHERE address_line IS NOT NULL OR pin_code IS NOT NULL',
            'suggested_relationship_semantics':'''SELECT COUNT(*) FROM graph_edges WHERE relationship_kind="suggested" AND (recommendation_id IS NULL OR confidence_status="verified")''',
            'record_links_have_entity':'SELECT COUNT(*) FROM record_links l LEFT JOIN entities e ON e.id=l.record_id WHERE e.id IS NULL',
            'opportunities_have_evidence':'''SELECT COUNT(*) FROM opportunities o WHERE NOT EXISTS(SELECT 1 FROM opportunity_evidence e WHERE e.opportunity_id=o.id)''',
        }
        for name,sql in checks_sql.items():
            n=c.execute(sql).fetchone()[0]
            check(name,n==0)
            if n:detail[name+'_violations']=n
        # Every registered subtype has its correct entity registry entry, and vice versa.
        entity_tables=[]
        for table in [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]:
            if any(r['table']=='entities' and r['from']=='id' for r in c.execute('PRAGMA foreign_key_list("'+table+'")')):
                entity_tables.append(table)
        registry_errors=[]
        for table in entity_tables:
            for r in c.execute('SELECT t.id,e.kind FROM "'+table+'" t LEFT JOIN entities e ON e.id=t.id WHERE e.kind IS NULL OR e.kind!=?',(table,)):
                registry_errors.append([table,list(r)])
        for r in c.execute('SELECT id,kind FROM entities'):
            if r['kind'] not in entity_tables or not c.execute('SELECT 1 FROM "'+r['kind']+'" WHERE id=?',(r['id'],)).fetchone():registry_errors.append(list(r))
        check('entity_registry',not registry_errors)
        detail['registry_errors']=registry_errors[:10]
        for table in entity_tables+['sources','record_links','identity_matches','graph_edges','company_roles','requirement_product_matches','prospect_recommendations']:
            columns={r['name'] for r in c.execute('PRAGMA table_info("'+table+'")')}
            for field in ('confidence','reliability','relevance','identity_confidence','score'):
                if field in columns:
                    maximum=100 if field=='score' and table in ('opportunities','prospect_recommendations') else 1
                    check(table+'.'+field+'_range',c.execute('SELECT COUNT(*) FROM "'+table+'" WHERE '+field+'<0 OR '+field+'>?',(maximum,)).fetchone()[0]==0)
        for table,column in [('orders','order_date'),('activity_events','event_time'),('sessions','ended_at'),('business_signals','published_at'),('business_signals','discovered_at'),('business_signals','last_seen')]:
            check(table+'.'+column+'_not_future',c.execute('SELECT COUNT(*) FROM '+table+' WHERE '+column+'>?',(reference,)).fetchone()[0]==0)
        for table in entity_tables+['sources','record_links','evidence','graph_edges','opportunity_revisions','prospect_evaluations']:
            columns=[r['name'] for r in c.execute('PRAGMA table_info("'+table+'")') if r['name'].endswith(('_at','_time','_date','_seen','_until','_from','_to'))]
            for field in columns:
                for r in c.execute('SELECT "'+field+'" FROM "'+table+'" WHERE "'+field+'" IS NOT NULL'):
                    try:
                        d=datetime.fromisoformat(r[0]);valid=d.tzinfo is not None and d.utcoffset()==timedelta(0)
                    except (ValueError,TypeError):valid=False
                    if not valid:detail.setdefault('invalid_utc',[]).append([table,field,r[0]])
        check('all_stored_dates_aware_utc',not detail.get('invalid_utc'))
        links=dict(c.execute('SELECT record_id,company_id FROM record_links'))
        labels=[]
        for pair in manifest['identity_labels']:
            same=pair['a'] in links and pair['b'] in links and links[pair['a']]==links[pair['b']]
            labels.append(same==pair['same'])
        check('identity_label_cases',all(labels))
        detail['identity_labels']={'count':len(labels),'passed':sum(labels)}
        cities={x['geo_id']:x for x in json.loads((ROOT/'data/geography/cities.json').read_text())['cities']}
        states={r['lgd_state_code']:r['name'] for r in json.loads((ROOT/'data/geography/states-ut.json').read_text())['states']}
        geo_ok=True
        for assignment in manifest['location_assignments']:
            location=c.execute('SELECT * FROM locations WHERE id=?',(assignment['location_id'],)).fetchone()
            city=cities[assignment['geo_id']]
            geo_ok &= bool(location and location['company_id']==assignment['company_id'] and
                all(location[k]==city[k] for k in ('city','district','state','latitude','longitude')) and
                states[city['lgd_state_code']]==city['state'] and 6<=city['latitude']<=38 and 68<=city['longitude']<=98)
        check('geographic_assignments',geo_ok and len(manifest['location_assignments'])==c.execute('SELECT COUNT(*) FROM locations').fetchone()[0])
        # Industry/product consistency uses declared scenario needs rather than random variation.
        mismatch=[]
        for case in manifest['scenarios']:
            categories={r[0] for r in c.execute('''SELECT DISTINCT p.category FROM orders o JOIN order_items i ON i.order_id=o.id JOIN products p ON p.id=i.product_id JOIN record_links l ON l.record_id=o.record_id WHERE l.company_id=?''',(case['company_id'],))}
            if categories-set(case['preferred_categories']):mismatch.append(case['company_id'])
            if case['scenario']=='no_actionable_evidence':
                check('nonactionable_'+str(case['company_id']),not c.execute('SELECT 1 FROM opportunities WHERE company_id=? AND status="inferred"',(case['company_id'],)).fetchone())
        check('sector_purchase_consistency',not mismatch)
        detail['scenario_counts']=dict(Counter(x['scenario'] for x in manifest['scenarios']))
        detail['table_counts']={r[0]:c.execute('SELECT COUNT(*) FROM "'+r[0]+'"').fetchone()[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        detail['source_availability_and_eligibility']=[]
    # Original algorithms, using a read-only engine rather than the migration connector.
    sys.path.insert(0,str(ROOT/'backend'))
    from sqlalchemy.orm import Session
    from backend.app.database import create_readonly_engine
    from backend.app.services.account_context import AccountContext
    from backend.app.services.graph_projection import GraphProjection
    from backend.app.services.trajectory_context import TrajectoryData
    from backend.app.services.timeline_service import items as timeline_items
    from nextrace import analytics, graph
    from nextrace.models import BusinessSignal, Source
    from nextrace.freshness import signal_state
    from nextrace.pathfinder import evaluation_results, next_need_for_business
    from sqlalchemy import select, text
    engine=create_readonly_engine(database)
    budget_rows=[]
    with Session(engine) as s:
        ids=[x['company_id'] for x in manifest['scenarios']]
        if not all_accounts:ids=ids[:3]
        for cid in ids:
            started=perf_counter()
            try:
                context=AccountContext(s,cid,datetime.fromisoformat(reference),'explicit')
                projection=GraphProjection(context)
                trajectory=TrajectoryData(context)
                # Force guarded properties that account APIs use.
                timeline=timeline_items(trajectory)
                budget_rows.append({'company_id':cid,'passed':True,'projection_nodes':len(projection.graph),
                    'projection_edges':projection.graph.number_of_edges(),'timeline_events':len(timeline),'elapsed_ms':round((perf_counter()-started)*1000,2)})
            except Exception as exc:
                budget_rows.append({'company_id':cid,'passed':False,'error':str(exc),'error_type':type(exc).__name__})
        check('all_account_work_budgets',all(x['passed'] for x in budget_rows))
        detail['account_work_budgets']=budget_rows
        eligible=Counter()
        for signal in s.scalars(select(BusinessSignal)):
            eligible[signal_state(signal,s.get(Source,signal.source_id),reference)['effective_status']]+=1
        detail['source_availability_and_eligibility']=dict(eligible)
        workflow={}
        for name,fn in [
            ('search',lambda:analytics.search(s,'RoboTech')),
            ('brief',lambda:analytics.brief(s,1,reference)),
            ('territory_existing_function',lambda:analytics.territory(s,reference)),
            ('lead_existing_function',lambda:analytics.leads(s,reference)),
            ('product_gaps',lambda:analytics.product_gaps(s,1,reference)),
            ('customer_timeline',lambda:analytics.customer_timeline(s,1,reference)),
            ('build_graph',lambda:graph.build_graph(s,as_of=reference)),
            ('pathfinder_results',lambda:[evaluation_results(s,r[0]) for r in s.execute(text('SELECT id FROM prospect_evaluations'))]),
            ('next_need_existing_function',lambda:next_need_for_business(s,1,manifest['supplier_ids'][0],reference)),
        ]:
            started=perf_counter()
            try:
                result=fn();workflow[name]={'passed':True,'elapsed_ms':round((perf_counter()-started)*1000,2),'result_type':type(result).__name__}
            except Exception as exc:workflow[name]={'passed':False,'error':str(exc),'error_type':type(exc).__name__}
        detail['original_workflows']=workflow
        check('original_workflows_readonly',all(x['passed'] for x in workflow.values()))
        try:s.execute(text('DELETE FROM sources WHERE id=-1'));writable=True
        except Exception:writable=False
        check('read_only_engine_enforced',not writable)
    engine.dispose()
    if api_url:
        detail['http']=validate_http(api_url,manifest)
        check('all_http_requests',all(x['status']==200 for x in detail['http']['requests']))
    check('candidate_unchanged_after_reads',hashlib.sha256(database.read_bytes()).hexdigest()==manifest['sha256'])
    return {'database':str(database),'reference':reference,'passed':all(checks.values()),'checks':checks,'details':detail}


def validate_http(base,manifest):
    requests=[]
    def get(path):
        started=perf_counter()
        try:
            with urlopen(base+path,timeout=90) as response:
                raw=response.read();status=response.status
            payload=json.loads(raw)
        except Exception as exc:
            requests.append({'path':path,'status':getattr(exc,'code',0),'error':str(exc),'latency_ms':round((perf_counter()-started)*1000,2)})
            return {}
        requests.append({'path':path,'status':status,'response_bytes':len(raw),'latency_ms':round((perf_counter()-started)*1000,2)})
        return payload
    get('/api/health')
    get('/api/companies?page_size=100')
    get('/api/companies?page_size=100&page=2')
    get('/api/companies?q=RoboTech')
    cases={}
    for case in manifest['scenarios']:cases.setdefault(case['scenario'],case['company_id'])
    suffixes=['','/brief','/purchases','/activity','/signals','/identity','/opportunities','/evidence',
        '/graph','/graph/metadata','/trajectory','/trajectory/timeline','/trajectory/signals','/trajectory/opportunities','/trajectory/metadata']
    for scenario,cid in cases.items():
        prefix=f'/api/companies/{cid}'
        responses={}
        for suffix in suffixes:responses[suffix]=get(prefix+suffix+'?as_of='+quote(manifest['reference']))
        graph_response=responses.get('/graph',{})
        nodes=graph_response.get('nodes',[])
        edges=graph_response.get('edges',[])
        if nodes:
            node_id=nodes[0]['id']
            get(prefix+'/graph/nodes/'+quote(node_id,safe='')+'?as_of='+quote(manifest['reference']))
            get(prefix+'/graph/nodes/'+quote(node_id,safe='')+'/neighbors?depth=2&max_nodes=200&max_edges=400&as_of='+quote(manifest['reference']))
        if edges:get(prefix+'/graph/edges/'+quote(edges[0]['id'],safe='')+'?as_of='+quote(manifest['reference']))
        evidence=responses.get('/evidence',{}).get('evidence',{})
        if isinstance(evidence,dict) and evidence.get('items'):
            get(prefix+'/evidence?evidence_id='+str(evidence['items'][0]['id'])+'&as_of='+quote(manifest['reference']))
    times=[r['latency_ms'] for r in requests]
    sizes=[r.get('response_bytes',0) for r in requests]
    ordered=sorted(times)
    return {'transport':'actual local HTTP, sequential; includes JSON download, no frontend rendering',
        'account_cases':cases,'request_count':len(requests),'requests':requests,
        'latency_ms':{'median':statistics.median(times),'p95':ordered[int((len(ordered)-1)*.95)],'max':max(times)},
        'max_response_bytes':max(sizes),'slow_requests_over_1000ms':sum(x>1000 for x in times)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--api-url')
    args=parser.parse_args()
    result=validate(args.database.resolve(),args.api_url)
    args.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf8')
    print(json.dumps({'passed':result['passed'],'failed':[k for k,v in result['checks'].items() if not v],'output':str(args.output)}))
    raise SystemExit(0 if result['passed'] else 1)


if __name__=='__main__':main()
