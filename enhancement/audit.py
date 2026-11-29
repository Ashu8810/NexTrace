"""Read-only descriptive audit shared by the original fixture and demo candidate."""
import argparse
from contextlib import contextmanager
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sqlite3
import statistics

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def readonly(path):
    connection = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA query_only=ON')
    try:
        yield connection
    finally:
        connection.close()


def stats(values):
    values = sorted(x for x in values if x is not None)
    if not values:
        return {'count': 0}
    return {'count': len(values), 'distinct': len(set(values)), 'min': values[0],
            'p50': statistics.median(values), 'p90': values[int((len(values)-1)*.9)],
            'max': values[-1], 'mean': round(statistics.mean(values), 4)}


def distribution(values):
    return dict(sorted(Counter(str(v) if v is not None else '<NULL>' for v in values).items()))


def schema(connection):
    return [list(r) for r in connection.execute("SELECT type,name,tbl_name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name")]


def logical_hash(connection):
    digest = hashlib.sha256()
    for table, in connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
        digest.update((table + '\n').encode())
        rows = sorted(json.dumps(list(r), sort_keys=True, ensure_ascii=True, separators=(',', ':'))
                      for r in connection.execute('SELECT * FROM "' + table + '"'))
        for row in rows:
            digest.update((row + '\n').encode())
    return digest.hexdigest()


def audit(path):
    with readonly(path) as c:
        tables = {r[0]: [dict(x) for x in c.execute('SELECT * FROM "' + r[0] + '"')]
                  for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")}
        def vals(table, field):
            return [r[field] for r in tables[table]]
        def dist(table, field):
            return distribution(vals(table, field))
        def per_company(sql):
            observed = dict(c.execute(sql).fetchall())
            return {str(x['id']): observed.get(x['id'], 0) for x in tables['companies']}
        per = {
            'orders': per_company('SELECT l.company_id,COUNT(*) FROM orders o JOIN record_links l ON l.record_id=o.record_id GROUP BY l.company_id'),
            'sessions': per_company('SELECT company_id,COUNT(*) FROM sessions GROUP BY company_id'),
            'events': per_company('SELECT s.company_id,COUNT(*) FROM activity_events e JOIN sessions s ON s.id=e.session_id GROUP BY s.company_id'),
            'signals': per_company('SELECT company_id,COUNT(*) FROM business_signals GROUP BY company_id'),
            'locations': per_company('SELECT company_id,COUNT(*) FROM locations GROUP BY company_id'),
            'capabilities': per_company('SELECT company_id,COUNT(*) FROM company_capabilities GROUP BY company_id'),
            'opportunities': per_company('SELECT company_id,COUNT(*) FROM opportunities WHERE status="inferred" GROUP BY company_id'),
        }
        profiles = Counter((r['industry'], r['company_size']) for r in tables['companies'])
        combos = []
        role_combinations=[]
        capability_combinations=[]
        for company in tables['companies']:
            cid = company['id']
            role_combinations.append(tuple(sorted(r['role'] for r in tables['company_roles'] if r['company_id']==cid)))
            capability_combinations.append(tuple(sorted((r['kind'],r['name'],r['state']) for r in tables['company_capabilities'] if r['company_id']==cid)))
            combos.append((company['industry'], company['company_size'],
                          tuple(sorted(r['role'] for r in tables['company_roles'] if r['company_id']==cid)),
                          tuple(sorted(r['name'] for r in tables['company_capabilities'] if r['company_id']==cid)),
                          tuple(sorted(r['city'] for r in tables['locations'] if r['company_id']==cid))))
        cadence = []
        for cid in vals('companies','id'):
            dates = sorted(datetime.fromisoformat(r[0]) for r in c.execute('SELECT o.order_date FROM orders o JOIN record_links l ON l.record_id=o.record_id WHERE l.company_id=? ORDER BY o.order_date', (cid,)))
            cadence.extend(round((b-a).total_seconds()/86400, 4) for a,b in zip(dates,dates[1:]))
        patterns = Counter()
        durations = []
        for session in tables['sessions']:
            patterns[tuple(r[0] for r in c.execute('SELECT event_type FROM activity_events WHERE session_id=? ORDER BY event_time,id',(session['id'],)))] += 1
            if session['ended_at']:
                durations.append((datetime.fromisoformat(session['ended_at'])-datetime.fromisoformat(session['started_at'])).total_seconds())
        degrees = Counter()
        for edge in tables['graph_edges']:
            degrees[edge['source_entity_id']] += 1
            degrees[edge['target_entity_id']] += 1
        temporal = {}
        for table, field in [('orders','order_date'),('sessions','started_at'),('activity_events','event_time'),('business_signals','published_at'),('opportunity_revisions','as_of'),('opportunity_revisions','recorded_at'),('prospect_evaluations','as_of')]:
            dates = sorted(x for x in vals(table,field) if x)
            temporal[table+'.'+field] = {'min': dates[0] if dates else None, 'max': dates[-1] if dates else None,
                'months': distribution(x[:7] for x in dates), 'distinct': len(set(dates))}
        missing = {table: {k: sum(r[k] is None or r[k]=='' for r in rows) for k in rows[0]} for table,rows in tables.items() if rows}
        relationships = {table: [dict(x) for x in c.execute('PRAGMA foreign_key_list("'+table+'")')] for table in tables}
        return {
            'database': Path(path).name, 'sha256': hashlib.sha256(Path(path).read_bytes()).hexdigest(),
            'logical_sha256': logical_hash(c), 'schema_sha256': hashlib.sha256(json.dumps(schema(c)).encode()).hexdigest(),
            'schema_version': c.execute('PRAGMA user_version').fetchone()[0],
            'integrity': [r[0] for r in c.execute('PRAGMA integrity_check')], 'foreign_key_violations': [list(r) for r in c.execute('PRAGMA foreign_key_check')],
            'table_counts': {k:len(v) for k,v in tables.items()}, 'foreign_keys': relationships,
            'companies': {'unique_names': len(set(vals('companies','legal_name'))), 'industries': dist('companies','industry'),
                'sizes': dist('companies','company_size'), 'identity_confidence': dist('companies','identity_confidence'),
                'industry_size_combinations': [{'industry': k[0], 'size':k[1], 'count':v} for k,v in sorted(profiles.items(), key=lambda x:str(x[0]))],
                'distinct_full_profiles': len(set(combos)), 'repeated_full_profiles': sum(n-1 for n in Counter(combos).values()),
                'distinct_role_combinations':len(set(role_combinations)), 'distinct_capability_combinations':len(set(capability_combinations)),
                'duplicate_normalized_names':sum(n-1 for n in Counter(vals('companies','normalized_name')).values()),
                'roles': dist('company_roles','role'), 'capabilities': dist('company_capabilities','name')},
            'geography': {key:dist('locations',key) for key in ('country','state','district','city','pin_code')},
            'catalogue': {'categories': dist('products','category'), 'subcategories':dist('products','subcategory'),
                'unique_skus':len(set(vals('products','sku'))),
                'unique_technical_specification_sets_ignoring_demo_metadata':len({json.dumps({k:v for k,v in json.loads(p['specifications']).items() if k not in ('synthetic','demo_variant')},sort_keys=True) for p in tables['products']}),
                'prices_paise':stats(vals('products','unit_price_paise')), 'stock':dist('products','stock_status'),
                'offerings_per_supplier': dict(c.execute('SELECT company_id,COUNT(*) FROM company_offerings GROUP BY company_id').fetchall()),
                'suppliers_per_product':dict(c.execute('SELECT product_id,COUNT(*) FROM company_offerings GROUP BY product_id').fetchall())},
            'orders': {'amounts_paise':stats(vals('orders','total_paise')), 'statuses':dist('orders','status'),
                'sellers':dist('orders','seller_company_id'), 'quantities':stats(vals('order_items','quantity')),
                'discounts_paise':stats(vals('order_items','discount_paise')), 'purchase_gaps_days':stats(cadence),
                'gap_distribution_days':distribution(cadence)},
            'engagement': {'session_duration_seconds':stats(durations), 'devices':dist('sessions','device_type'),
                'resolution':dist('sessions','resolution_status'), 'event_types':dist('activity_events','event_type'),
                'distinct_session_patterns':len(patterns), 'top_session_patterns':[{'events':list(k),'count':v} for k,v in patterns.most_common(12)]},
            'signals': {key:dist('business_signals',key) for key in ('signal_type','category','status','project_status','confidence','relevance')},
            'evidence': {'confidence':dist('evidence','confidence'), 'verification':dist('evidence','verification_status'),
                'source_reliability':dist('sources','reliability'), 'source_status':dist('sources','status'),
                'source_groups':dist('sources','independence_group')},
            'identity': {'links':dist('record_links','confidence_status'), 'methods':dist('record_links','method'),
                'candidates':dist('identity_matches','status'), 'scores':stats(vals('identity_matches','score')),
                'unlinked_records': c.execute('SELECT COUNT(*) FROM company_records r LEFT JOIN record_links l ON l.record_id=r.id WHERE l.record_id IS NULL').fetchone()[0]},
            'opportunities': {'scores':stats(vals('opportunities','score')), 'categories':dist('opportunities','category'),
                'active_scores':stats([r['score'] for r in tables['opportunities'] if r['status']=='inferred']),
                'active_categories':distribution(r['category'] for r in tables['opportunities'] if r['status']=='inferred'),
                'statuses':dist('opportunities','status'), 'confidence':dist('opportunities','confidence'),
                'revision_cutoffs':dist('opportunity_revisions','as_of'),
                'same_cutoff_multiple_recordings':c.execute('SELECT COUNT(*) FROM (SELECT opportunity_id,as_of FROM opportunity_revisions GROUP BY opportunity_id,as_of HAVING COUNT(DISTINCT recorded_at)>1)').fetchone()[0],
                'top_current':[dict(r) for r in c.execute('SELECT company_id,product_id,score,category,confidence FROM opportunities WHERE status="inferred" ORDER BY score DESC,company_id,product_id LIMIT 15')]},
            'pathfinder': {'evaluation_cutoffs':dist('prospect_evaluations','as_of'),
                'scores':stats(vals('prospect_recommendations','score')), 'confidence':stats(vals('prospect_recommendations','confidence'))},
            'per_company_counts':per, 'per_company_count_stats':{k:stats(list(v.values())) for k,v in per.items()},
            'per_company_count_distributions':{k:distribution(v.values()) for k,v in per.items()},
            'missing_or_empty':missing, 'temporal':temporal,
            'graph': {'relationships':dist('graph_edges','relationship_type'), 'semantics':dist('graph_edges','relationship_kind'),
                'confidence':dist('graph_edges','confidence'), 'degrees':stats([degrees[r['id']] for r in tables['entities']]),
                'company_degrees':stats([degrees[r['id']] for r in tables['companies']]),
                'directed_multigraph_density':round(len(tables['graph_edges'])/max(1,len(tables['entities'])*(len(tables['entities'])-1)),8)},
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    result=audit(args.database)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    print(json.dumps({'database':result['database'],'counts':result['table_counts'],'output':str(args.output)}))


if __name__ == '__main__':
    main()
