import json
from sqlalchemy import select, text
from .models import *
from .analytics import search,brief,territory,leads
from .graph import build_graph,neighborhood

def validate(s,dataset):
    checks={}
    checks['sqlite_integrity']=s.execute(text('PRAGMA integrity_check')).scalar()=='ok'
    checks['foreign_keys']=not s.execute(text('PRAGMA foreign_key_check')).all()
    checks['order_totals']=s.execute(text('''SELECT COUNT(*) FROM orders o WHERE o.total_paise !=
        COALESCE((SELECT SUM(subtotal_paise) FROM order_items i WHERE i.order_id=o.id),0)''')).scalar()==0
    checks['location_ownership']=s.execute(text('''SELECT COUNT(*) FROM orders o JOIN record_links r ON r.record_id=o.record_id
        JOIN locations l ON l.id=o.shipping_location_id WHERE r.company_id!=l.company_id''')).scalar()==0
    checks['event_windows']=s.execute(text('''SELECT COUNT(*) FROM activity_events e JOIN sessions w ON w.id=e.session_id
        WHERE e.event_time<w.started_at OR e.event_time>w.ended_at''')).scalar()==0
    checks['companies_have_locations']=s.execute(text('''SELECT COUNT(*) FROM companies c WHERE NOT EXISTS
        (SELECT 1 FROM locations l WHERE l.company_id=c.id)''')).scalar()==0
    checks['links_explained']=all(x.explanation and 0<=x.confidence<=1 for x in s.scalars(select(RecordLink)))
    records={r.external_key:r for r in s.scalars(select(CompanyRecord))}
    links={r.record_id:r.company_id for r in s.scalars(select(RecordLink))}
    cases=[]
    for label in dataset['labels']:
        a,b=records[label['a']].id,records[label['b']].id
        merged=a in links and b in links and links[a]==links[b]
        cases.append(dict(**label,merged=merged,passed=(merged==label['same'])))
    positives=[x for x in cases if x['same']]
    negatives=[x for x in cases if not x['same']]
    checks['identity_benchmark']=all(x['passed'] for x in cases)
    checks['ambiguous_records_unresolved']=all(records[key].id not in links for key in ['thin','conflict','similar-false','shared-pin'])
    graph=build_graph(s)
    checks['graph_built']=graph.number_of_edges()>0
    account=brief(s,min(links.values()),dataset['as_of'])
    checks['temporal_order']=all(a['order_date']>=b['order_date'] for a,b in zip(account['past'],account['past'][1:]))
    samples=dict(search=search(s,'RoboTech'),account=account,territory=territory(s,dataset['as_of'],city='Bengaluru'),
                 lead_discovery=leads(s,dataset['as_of']))
    checks['four_workflows']=bool(samples['search'] and account['past'] and account['future'] and samples['territory'] and samples['lead_discovery'])
    checks['opportunities_have_evidence']=s.execute(text('''SELECT COUNT(*) FROM opportunities o WHERE NOT EXISTS
        (SELECT 1 FROM opportunity_evidence e WHERE e.opportunity_id=o.id)''')).scalar()==0
    counts={table:s.execute(text(f'SELECT COUNT(*) FROM "{table}"')).scalar() for table in Base.metadata.tables}
    return dict(checks=checks,counts=counts,identity=dict(cases=cases,
        match_rate=sum(x['merged'] for x in positives)/len(positives),false_merge_rate=sum(x['merged'] for x in negatives)/len(negatives),
        positive_pairs=len(positives),negative_pairs=len(negatives),unresolved_records=counts['company_records']-counts['record_links'],
        decisions={status:s.query(IdentityMatch).filter_by(status=status).count() for status in ['accepted','rejected','needs_review']}),
        graph=dict(nodes=graph.number_of_nodes(),edges=graph.number_of_edges(),account_neighborhood_nodes=neighborhood(s,min(links.values())).number_of_nodes()),samples=samples)
