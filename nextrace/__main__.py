import argparse
import json
from pathlib import Path
from sqlalchemy.orm import Session
from .db import connect
from .generate import generate,AS_OF
from .seed import seed
from .analytics import search,brief,territory,leads,refresh_opportunities,product_gaps,customer_timeline
from .projects import project_matches
from .freshness import FreshnessPolicy
from .validate import validate
from .graph import build_graph
from .privacy import locate,delete_individual

def main():
    p=argparse.ArgumentParser(description='NexTrace database MVP')
    p.add_argument('command',choices=['init','generate','seed','report','search','brief','territory','leads','score','graph','find-contact','delete-contact','upgrade','projects','gaps','timeline','pathfinder-demo','pathfinder','prospect-results','sales-routes'])
    p.add_argument('--db',default='data/nextrace.sqlite')
    p.add_argument('--dataset',default='data/synthetic.json')
    p.add_argument('--query',default='RoboTech')
    p.add_argument('--request-file',help='JSON arguments for create_request, including requesting_company_id')
    p.add_argument('--request-id',type=int)
    p.add_argument('--evaluation-id',type=int)
    p.add_argument('--evaluation-key',default='cli-evaluation-v1')
    p.add_argument('--requesting-business-id',type=int)
    p.add_argument('--company-id',type=int,default=1)
    p.add_argument('--contact-id',type=int)
    p.add_argument('--city')
    p.add_argument('--pin')
    p.add_argument('--as-of',default=AS_OF)
    p.add_argument('--output')
    p.add_argument('--freshness-policy',help='JSON with FreshnessPolicy configuration')
    args=p.parse_args()
    policy=FreshnessPolicy(**json.loads(Path(args.freshness_policy).read_text())) if args.freshness_policy else None
    if args.command=='generate':
        result={'dataset':args.dataset,'companies':len(generate(args.dataset)['companies'])}
    else:
        engine=connect(args.db)
        if args.command=='seed': seed(engine,args.dataset)
        with Session(engine) as s, s.begin():
            if args.command in ('seed','score','upgrade'):
                if args.command=='upgrade':
                    from .identity import enrich_identity_provenance
                    from .graph import materialize
                    enrich_identity_provenance(s)
                    materialize(s)
                refresh_opportunities(s,args.as_of,policy)
                result={'status':'populated' if args.command=='seed' else 'scored','database':args.db}
            elif args.command=='pathfinder-demo':
                from .pathfinder_demo import demo
                result=demo(s)
            elif args.command=='pathfinder':
                from .pathfinder import create_request,evaluate_request,evaluation_results
                request_id=args.request_id
                if args.request_file:
                    request=create_request(s,**json.loads(Path(args.request_file).read_text()))
                    request_id=request.id
                if request_id is None:
                    p.error('--request-file or --request-id is required')
                evaluation=evaluate_request(s,request_id,args.evaluation_key,args.as_of,policy=policy)
                result=evaluation_results(s,evaluation.id)
            elif args.command=='prospect-results':
                from .pathfinder import evaluation_results
                if args.evaluation_id is None: p.error('--evaluation-id is required')
                result=evaluation_results(s,args.evaluation_id)
            elif args.command=='sales-routes':
                from .graph import sales_route_graph
                if args.evaluation_id is None: p.error('--evaluation-id is required')
                graph=sales_route_graph(s,args.evaluation_id)
                result={'nodes':[dict(id=i,**data) for i,data in graph.nodes(data=True)],
                    'edges':[dict(source=a,target=b,key=key,**data) for a,b,key,data in graph.edges(keys=True,data=True)]}
            elif args.command=='projects': result=project_matches(s,args.company_id,args.as_of,policy)
            elif args.command=='gaps': result=product_gaps(s,args.company_id,args.as_of)
            elif args.command=='timeline': result=customer_timeline(s,args.company_id,args.as_of,policy)
            elif args.command=='init': result={'status':'initialized','database':args.db}
            elif args.command=='report': result=validate(s,json.loads(Path(args.dataset).read_text()))
            elif args.command=='search': result=search(s,args.query)
            elif args.command=='brief': result=brief(s,args.company_id,args.as_of,policy,args.requesting_business_id)
            elif args.command=='territory':
                filters={k:v for k,v in [('city',args.city),('pin_code',args.pin)] if v}
                result=territory(s,args.as_of,requesting_business_id=args.requesting_business_id,**filters)
            elif args.command=='leads': result=leads(s,args.as_of,policy,args.requesting_business_id)
            elif args.command=='graph':
                g=build_graph(s)
                result={'nodes':g.number_of_nodes(),'edges':g.number_of_edges(),
                    'example_edges':[dict(source=a,target=b,**d) for a,b,d in list(g.edges(data=True))[:5]]}
            elif args.command=='find-contact': result=locate(s,args.query)
            elif args.command=='delete-contact':
                if args.contact_id is None: p.error('--contact-id is required')
                result=delete_individual(s,args.contact_id)
        engine.dispose()
    content=json.dumps(result,indent=2,default=str)
    if args.output: Path(args.output).write_text(content+'\n')
    else: print(content)

if __name__=='__main__': main()
