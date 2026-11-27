"""Version-2 feature regressions use SQLite backup copies, preserving demo records."""
import json
import sqlite3
import tempfile
from pathlib import Path
from types import SimpleNamespace
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from nextrace.db import connect,add_entity
from nextrace.models import *
from nextrace.analytics import (refresh_opportunities,product_gaps,customer_timeline,brief,territory,leads,search)
from nextrace.projects import project_matches,sync_project_requirements
from nextrace.freshness import signal_state,FreshnessPolicy
from nextrace.identity import compare,review_match
from nextrace.graph import build_graph,review_relationship
from nextrace.ingest import ingest_batch
from nextrace.temporal import update_company_profile

AS_OF='2026-11-26T00:00:00+00:00'
FUTURE='2027-07-01T00:00:00+00:00'


def verify():
    results={}
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/'upgrade.sqlite'
        with sqlite3.connect('data/nextrace.sqlite') as src,sqlite3.connect(path) as dst:
            src.backup(dst)
        engine=connect(path)
        with Session(engine) as s, s.begin():
            company=s.scalar(select(Company).order_by(Company.id))
            company_id=company.id
            initial_counts={m.__tablename__:s.query(m).count() for m in (Company,CompanyRecord,Product,Order,OrderItem)}
            sync_project_requirements(s)
            before=s.query(ProjectRequirement).count(),s.query(RequirementProductMatch).count()
            sync_project_requirements(s)
            results['requirement_extraction_idempotent']=before==(s.query(ProjectRequirement).count(),s.query(RequirementProductMatch).count())
            matches=project_matches(s,company_id,AS_OF)
            results['warehouse_maps_multiple_categories']={'Sensors','Motors','Controllers'}<={m['category'] for m in matches}
            results['matches_have_source_explanation_evidence']=all(m['explanation'] and m['source_url'] and s.get(Evidence,m['evidence_id']) for m in matches)
            gap=product_gaps(s,company_id,AS_OF)
            results['gaps_have_positive_evidence']=bool(gap) and all(g['supporting_evidence'] for g in gap)
            results['purchased_products_excluded_from_gaps']=not s.execute(text('''SELECT 1 FROM opportunities x JOIN order_items i ON i.product_id=x.product_id
                JOIN orders o ON o.id=i.order_id JOIN record_links l ON l.record_id=o.record_id
                WHERE x.company_id=:id AND x.status='inferred' AND x.is_product_gap=1
                AND l.company_id=x.company_id AND o.status IN ('paid','fulfilled') LIMIT 1'''),{'id':company_id}).first()
            before_revisions=s.query(OpportunityRevision).count()
            refresh_opportunities(s,AS_OF)
            refresh_opportunities(s,AS_OF)
            results['repeat_scores_retain_history_without_duplicate_versions']=s.query(OpportunityRevision).count()==before_revisions
            results['existing_four_workflows']=bool(search(s,'RoboTech') and brief(s,company_id,AS_OF)['future'] and territory(s,AS_OF,city='Bengaluru') and leads(s,AS_OF))
            results['new_graph_relationships']=all(s.scalar(select(GraphEdge.id).where(GraphEdge.relationship_type==kind)) for kind in ['SIGNAL_HAS_REQUIREMENT','REQUIREMENT_MATCHES_PRODUCT'])
            edge=s.scalar(select(GraphEdge).where(GraphEdge.relationship_type=='REQUIREMENT_MATCHES_PRODUCT'))
            review_relationship(s,edge.id,'verified','Synthetic reviewer confirmed the catalogue category match',.95)
            results['verified_relationship_supported']=s.get(GraphEdge,edge.id).confidence_status=='verified'
            review_relationship(s,edge.id,'rejected','Synthetic reviewer found an unsuitable specification')
            graph=build_graph(s)
            results['rejected_match_excluded_from_project_recommendations']=not any(
                m['requirement_id']==edge.source_entity_id and m['product_id']==edge.target_entity_id
                for m in project_matches(s,company_id,AS_OF))
            results['rejected_relationship_preserved_but_excluded']=s.get(GraphEdge,edge.id) is not None and not graph.has_edge(edge.source_entity_id,edge.target_entity_id,edge.id)
            # Unknown company with no activity or similar industry has no invented demand.
            quiet=add_entity(s,Company,legal_name='Synthetic Quiet Firm',normalized_name='syntheticquietfirm',industry='Unknown niche',identity_confidence=.8)
            refresh_opportunities(s,AS_OF,company_ids=[quiet.id])
            results['absence_of_purchase_alone_generates_no_gap']=not product_gaps(s,quiet.id,AS_OF)
            # Expiry is derived, leaving original source status and project records available.
            signal=s.get(BusinessSignal,matches[0]['signal_id'])
            source=s.get(Source,signal.source_id)
            results['old_signal_ineligible']=not signal_state(signal,source,FUTURE)['eligible']
            results['configurable_ageing']=not signal_state(signal,source,AS_OF,FreshnessPolicy(max_age_days={'project':1,'tender':1}))['eligible']
            original_expiry=signal.expires_at
            signal.expires_at='2026-11-25T00:00:00+00:00'
            results['explicit_deadline_enforced']=not signal_state(signal,source,AS_OF)['eligible']
            signal.expires_at=original_expiry
            refresh_opportunities(s,FUTURE)
            results['expired_projects_absent_from_current_matches']=not project_matches(s,company_id,FUTURE)
            results['historical_project_records_preserved']=s.query(ProjectRequirement).count()==before[0]
            results['recommendation_versions_preserved']=s.query(OpportunityRevision).count()>=before_revisions
            timeline=customer_timeline(s,company_id,FUTURE)
            results['timeline_includes_old_interests_signals_and_recommendations']=bool(timeline['past'] and timeline['recommendation_history'])
            results['source_data_unchanged_by_refresh']=all(s.query(m).count()==initial_counts[m.__tablename__] for m in (CompanyRecord,Product,Order,OrderItem))
            # Manual review and no-GSTIN anchor are exercised independently of the demo labels.
            strong=SimpleNamespace(normalized_name='syntheticcontrols',gstin=None,phone='syntheticphone',domain='company.example',raw_address='Synthetic estate 7',pin_code='560001')
            results['missing_gstin_strong_combination_accepted']=compare(strong,strong)[1]=='accepted'
            weak=SimpleNamespace(normalized_name='otherfirm',gstin=None,phone=None,domain='generic-mail.example',raw_address=None,pin_code='560001')
            results['shared_pin_and_generic_mail_insufficient']=compare(strong,weak)[1]!='accepted'
            update_company_profile(s,company_id,{'company_size':'200-500'},1,AS_OF)
            results['profile_change_and_fact_evidence_retained']=bool(s.scalar(select(ChangeLog.id).where(ChangeLog.entity_id==company_id,ChangeLog.field_name=='company_size')))
            signal_id=signal.id
            signal_key=signal.external_key
            source_id=signal.source_id
            old_requirements={x.id for x in s.scalars(select(ProjectRequirement).where(ProjectRequirement.signal_id==signal_id))}
        # A corrected project is versioned through the normal importer.
        ingest_batch(engine,source_id,'business_signals',[dict(external_key=signal_key,
            description='SYNTHETIC revised project needs power systems.',category='Power systems',
            last_seen='2026-11-27T00:00:00+00:00')],as_of='2026-11-27T00:00:00+00:00')
        with Session(engine) as s,s.begin():
            results['project_correction_versions_old_requirements']=all(s.get(ProjectRequirement,x).valid_to is not None for x in old_requirements)
            current=project_matches(s,company_id,'2026-11-27T00:00:00+00:00')
            results['corrected_project_matches_new_category']=any(x['category']=='Power systems' for x in current)
            anchor=s.scalar(select(CompanyRecord).where(CompanyRecord.external_key=='C00-anchor'))
            anchor_key=anchor.external_key
            anchor_id=anchor.id
            anchor_source=anchor.source_id
            old_link=s.get(RecordLink,anchor_id).company_id
        ingest_batch(engine,anchor_source,'company_records',[dict(external_key=anchor_key,raw_gstin='SYNTH-CONFLICT-NEW')])
        with Session(engine) as s:
            link=s.get(RecordLink,anchor_id)
            results['changed_gstin_flags_link_without_deleting_history']=link.company_id==old_link and link.confidence_status=='uncertain'
            pending=next(m for m in s.scalars(select(IdentityMatch).where(IdentityMatch.status=='needs_review'))
                if s.get(RecordLink,m.record_a) is None or s.get(RecordLink,m.record_b) is None
                or s.get(RecordLink,m.record_a).company_id!=s.get(RecordLink,m.record_b).company_id)
            review_match(s,pending.id,'rejected','Synthetic manual review confirmed distinct source identities')
            results['manual_identity_review_persisted']=pending.status=='rejected' and bool(pending.reviewed_at)
            results['identity_decisions_source_attributed']=s.query(IdentityMatchEvidence).count()>0
            results['foreign_keys_after_upgrade_and_corrections']=not s.execute(text('PRAGMA foreign_key_check')).all()
        engine.dispose()
    if not all(results.values()):
        raise AssertionError({k:v for k,v in results.items() if not v})
    return results

if __name__=='__main__':
    results=verify()
    Path('upgrade_test_results.json').write_text(json.dumps(results,indent=2)+'\n')
    print(json.dumps(results,indent=2))
