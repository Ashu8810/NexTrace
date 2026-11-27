"""Scope, provenance, missing-data and recommendation regressions over temporary copies."""
import json
import sqlite3
import tempfile
from pathlib import Path
from sqlalchemy import select,text
from sqlalchemy.orm import Session
from nextrace.db import connect,add_entity
from nextrace.models import *
from nextrace.pathfinder import create_request,evaluate_request,evaluation_results,DEFAULT_WEIGHTS
from nextrace.pathfinder_demo import demo
from nextrace.graph import review_relationship,sales_route_graph
from nextrace.analytics import brief,territory,leads,purchase_summary
from nextrace.freshness import signal_state

AS_OF='2026-11-27T00:00:00+00:00'


def verify():
    checks={}
    with tempfile.TemporaryDirectory() as temp:
        target=Path(temp)/'pathfinder.sqlite'
        with sqlite3.connect('data/nextrace.sqlite') as src,sqlite3.connect(target) as dst:
            src.backup(dst)
        engine=connect(target)
        with Session(engine) as s,s.begin():
            request=s.scalar(select(ProspectRequest).where(ProspectRequest.external_key=='warehouse-south-india-v1'))
            supplier=request.requesting_company_id
            before={m.__tablename__:s.query(m).count() for m in (Company,Product,Order,CompanyRole,CompanyCapability,CompanyOffering,ProspectRequest)}
            demo(s)
            checks['additive_demo_repeatable']=all(s.query(m).count()==before[m.__tablename__] for m in (Company,Product,Order,CompanyRole,CompanyCapability,CompanyOffering,ProspectRequest))
            evaluation=evaluate_request(s,request.id,'test-evaluation-v3',AS_OF)
            output=evaluation_results(s,evaluation.id)
            checks['ranked_prospects_exist']=len(output['candidates'])>=3
            scores=[r['score'] for r in output['candidates']]
            checks['rank_order_and_unique_companies']=scores==sorted(scores,reverse=True) and len({r['company_id'] for r in output['candidates']})==len(scores)
            from nextrace.company_data import add_capability
            from nextrace.provenance import observe
            fixture_company=s.scalar(select(Company).where(Company.legal_name=='Synthetic Bayline Integration Works'))
            fixture_source=s.scalar(select(Source).where(Source.name=='Synthetic Opportunity Pathfinder demonstration'))
            denial=observe(s,fixture_company.id,fixture_source.id,'technical_capability','laser cutting denied',
                'Synthetic source explicitly denies laser cutting capability',.9,AS_OF,AS_OF,AS_OF)
            add_capability(s,fixture_company.id,'technical','laser cutting',denial.id,.9,AS_OF,state='denied')
            denied_request=create_request(s,supplier,'test-denied-capability','Find industrial customers',required_criteria=['laser cutting'],search_filters={'limit':100})
            denied_result=evaluation_results(s,evaluate_request(s,denied_request.id,'run',AS_OF).id)
            checks['explicit_denial_excludes_required_capability']=fixture_company.id not in {r['company_id'] for r in denied_result['candidates']}
            agreement=observe(s,fixture_company.id,fixture_source.id,'technical_capability','laser cutting supported',
                'A synthetic conflicting source reports laser cutting capability',.8,AS_OF,AS_OF,AS_OF)
            add_capability(s,fixture_company.id,'technical','laser cutting',agreement.id,.8,AS_OF,state='supported')
            conflicted=evaluation_results(s,evaluate_request(s,denied_request.id,'conflicting-run',AS_OF).id)
            checks['conflicting_capability_stays_uncertain']=any(r['company_id']==fixture_company.id and r['factors']['capabilities'] is None for r in conflicted['candidates'])
            known_customers=set(s.scalars(select(RecordLink.company_id).join(Order,Order.record_id==RecordLink.record_id).where(Order.seller_company_id==supplier)))
            candidate_ids={r['company_id'] for r in output['candidates']}
            checks['requester_and_existing_customers_excluded']=supplier not in candidate_ids and not candidate_ids&known_customers
            checks['source_evidence_on_each_recommendation']=all(r['supporting_evidence'] for r in output['candidates'])
            checks['unknown_factors_preserved_as_null']=any(any(v is None for v in r['factors'].values()) for r in output['candidates'])
            checks['business_potential_never_invented']=all(r['business_potential'] is None for r in output['candidates'])
            checks['scoring_configuration_and_time_stored']=output['weights']==DEFAULT_WEIGHTS and output['scoring_method']=='objective_rules_v1' and bool(output['evaluated_at'])
            same=evaluate_request(s,request.id,'test-evaluation-v3',AS_OF)
            checks['evaluation_retry_idempotent']=same.id==evaluation.id
            changed=evaluate_request(s,request.id,'test-geography-priority',AS_OF,weights={**DEFAULT_WEIGHTS,'geography':10})
            checks['configurable_weights_change_scores']=any(a['score']!=b['score'] for a,b in zip(output['candidates'],evaluation_results(s,changed.id)['candidates']))
            count=s.query(ProspectEvaluation).count()
            try:
                evaluate_request(s,request.id,'test-evaluation-v3','2027-01-01T00:00:00+00:00')
                checks['conflicting_evaluation_retry_rejected']=False
            except ValueError:
                checks['conflicting_evaluation_retry_rejected']=s.query(ProspectEvaluation).count()==count
            preferred=output['candidates'][0]['company_id']
            excluded=create_request(s,supplier,'test-exclusions','Find industrial prospects',target_regions=['South India'],
                excluded_company_ids=[preferred],search_filters={'limit':100})
            exclusion_result=evaluation_results(s,evaluate_request(s,excluded.id,'run',AS_OF).id)
            checks['explicit_company_exclusion_respected']=preferred not in {r['company_id'] for r in exclusion_result['candidates']}
            unknown=create_request(s,supplier,'test-unknown-capability','Find warehouse automation customers',
                required_criteria=['unobserved vacuum welding'],search_filters={'limit':100})
            unknown_result=evaluation_results(s,evaluate_request(s,unknown.id,'run',AS_OF).id)
            checks['missing_capability_is_unknown']=all(r['factors']['capabilities'] is None for r in unknown_result['candidates'])
            strict=create_request(s,supplier,'test-strict-capability','Find warehouse automation customers',
                required_criteria=['unobserved vacuum welding'],search_filters={'strict_required':True})
            checks['strict_filter_excludes_unconfirmed']=not evaluation_results(s,evaluate_request(s,strict.id,'run',AS_OF).id)['candidates']
            # Multi-role companies are represented by independent evidence-backed rows.
            role_request=create_request(s,supplier,'test-unknown-role','Find prospects',desired_profiles={'roles':['oem']})
            role_result=evaluation_results(s,evaluate_request(s,role_request.id,'run',AS_OF).id)
            checks['unobserved_role_does_not_mean_lacks_role']=all(r['factors']['profile'] is None for r in role_result['candidates'])
            checks['multiple_roles_supported']=s.query(CompanyRole).filter_by(company_id=supplier).count()>=2
            checks['existing_catalogue_reused']=s.query(Product).count()==9 and s.query(CompanyOffering).filter_by(company_id=supplier).count()==9
            completed=s.scalar(select(BusinessSignal).where(BusinessSignal.project_status=='completed'))
            checks['completed_project_not_active']=not signal_state(completed,s.get(Source,completed.source_id),AS_OF)['eligible']
            graph=sales_route_graph(s,evaluation.id)
            suggestions=[(a,b,key,d) for a,b,key,d in graph.edges(keys=True,data=True) if d['relationship_kind']=='suggested']
            checks['sales_graph_has_distinct_suggested_routes']=bool(suggestions) and all(d['relationship_type']=='SUGGESTED_CUSTOMER' for _,_,_,d in suggestions)
            edge=s.get(GraphEdge,suggestions[0][2])
            try:
                review_relationship(s,edge.id,'verified','Attempt to promote a suggestion')
                checks['suggestion_cannot_be_verified']=False
            except ValueError:
                checks['suggestion_cannot_be_verified']=edge.confidence_status!='verified'
            checks['graph_includes_product_categories']=any(data['entity_type']=='product_categories' for _,data in graph.nodes(data=True))
            checks['graph_includes_existing_customer_relationships']=any(data['relationship_type']=='CUSTOMER_OF' and data['relationship_kind']=='observed' for *_,data in graph.edges(data=True))
            checks['scoped_account_and_territory_queries']=bool(brief(s,1,AS_OF,requesting_business_id=supplier)['past'] and territory(s,AS_OF,requesting_business_id=supplier))
            # Buying from another supplier does not make a company an existing customer of this requester.
            bayline=s.scalar(select(Company).where(Company.legal_name=='Synthetic Bayline Integration Works'))
            other=add_entity(s,Company,legal_name='Synthetic Other Seller',normalized_name='syntheticotherseller',identity_confidence=.9)
            record=s.scalar(select(CompanyRecord).join(RecordLink,RecordLink.record_id==CompanyRecord.id).where(RecordLink.company_id==bayline.id))
            add_entity(s,Order,record_id=record.id,seller_company_id=other.id,source_id=1,external_key='TEST-OTHER-SELLER',
                order_number='TEST-OTHER-SELLER',order_date=AS_OF,observed_at=AS_OF,status='draft',total_paise=0)
            scoped=evaluation_results(s,evaluate_request(s,request.id,'test-other-seller',AS_OF).id)
            checks['purchases_from_another_business_do_not_exclude_prospect']=bayline.id in {r['company_id'] for r in scoped['candidates']}
            unknown_order=add_entity(s,Order,record_id=record.id,source_id=1,external_key='TEST-UNKNOWN-SELLER',
                order_number='TEST-UNKNOWN-SELLER',order_date=AS_OF,observed_at=AS_OF,status='draft',total_paise=0)
            unresolved=evaluation_results(s,evaluate_request(s,request.id,'test-unknown-seller',AS_OF).id)
            checks['unknown_seller_does_not_prove_never_purchased']=bayline.id not in {r['company_id'] for r in unresolved['candidates']}
            checks['all_recommendation_evidence_references_valid']=not s.execute(text('PRAGMA foreign_key_check')).all()
            checks['evaluation_snapshots_keep_reference_context']='reference_customer_ids' in evaluation.request_snapshot and 'effective_product_ids' in evaluation.request_snapshot
        # Raw SQL enforcement runs inside a rollback-only connection.
        with engine.connect() as connection:
            try:
                connection.exec_driver_sql("UPDATE graph_edges SET confidence_status='verified' WHERE id=?",(edge.id,))
                checks['raw_sql_cannot_verify_suggestion']=False
            except Exception:
                checks['raw_sql_cannot_verify_suggestion']=True
            connection.rollback()
        engine.dispose()
    assert all(checks.values()),{k:v for k,v in checks.items() if not v}
    return checks

if __name__=='__main__':
    result=verify()
    Path('pathfinder_test_results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
