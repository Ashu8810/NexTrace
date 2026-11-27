"""Run against temporary copies, leaving the delivered demo intact."""
import json
import sqlite3
import tempfile
from pathlib import Path
from sqlalchemy import select,text
from sqlalchemy.orm import Session
from nextrace.db import connect
from nextrace.models import *
from nextrace.ingest import ingest_batch
from nextrace.privacy import delete_individual,locate
from nextrace.analytics import refresh_opportunities
from nextrace.generate import AS_OF


def verify():
    results={}
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/'verify.sqlite'
        with sqlite3.connect('data/nextrace.sqlite') as origin, sqlite3.connect(path) as copy:
            origin.backup(copy)
        engine=connect(path)
        with Session(engine) as s:
            order=s.scalar(select(Order).order_by(Order.id))
            key=order.external_key
            record=s.scalar(select(CompanyRecord).order_by(CompanyRecord.id))
            record_id=record.id
            record_key=record.external_key
            original_phone=record.phone
            baseline=s.query(Order).count()
            contact=s.scalar(select(Contact).order_by(Contact.id))
            contact_id=contact.id
            contact_email=contact.work_email
            signal=s.scalar(select(BusinessSignal).where(BusinessSignal.status=='active'))
            signal_payload={c.name:getattr(signal,c.name) for c in BusinessSignal.__table__.columns if c.name not in ('id','source_id')}
            signal_source=signal.source_id
        ingest_batch(engine,1,'orders',[{'external_key':key}])
        ingest_batch(engine,1,'company_records',[{'external_key':record_key,'raw_name':'Updated Synthetic Company Pvt Ltd'}])
        with Session(engine) as s:
            results['order_replay_no_double_count']=s.query(Order).count()==baseline
            results['partial_update_preserves_phone']=s.scalar(select(CompanyRecord).where(CompanyRecord.external_key==record_key)).phone==original_phone
            results['change_log_recorded']=s.query(ChangeLog).count()>0
        try:
            ingest_batch(engine,1,'orders',[{'external_key':'NEW-BAD','record_id':record_id,'order_number':'NEW-BAD',
                'order_date':AS_OF,'observed_at':AS_OF,'status':'paid','total_paise':999}])
        except ValueError:
            with Session(engine) as s:
                results['failed_batch_rolled_back']=s.query(Order).count()==baseline
                results['failed_run_retained']=s.query(IngestionRun).filter_by(status='failed').count()==1
        with Session(engine) as s:
            product=s.scalar(select(Product).order_by(Product.id))
            product_id=product.id
        new_order={'external_key':'NEW-GOOD','record_id':record_id,'order_number':'NEW-GOOD',
            'order_date':AS_OF,'observed_at':AS_OF,'status':'paid','total_paise':1000,
            'items':[{'product_id':product_id,'line_number':1,'quantity':2,'unit_price_paise':500,
                      'discount_paise':0,'subtotal_paise':1000}]}
        ingest_batch(engine,1,'orders',[new_order])
        ingest_batch(engine,1,'orders',[new_order])
        with Session(engine) as s:
            results['new_order_atomic_and_replay_safe']=s.query(Order).count()==baseline+1
            results['new_order_graph_updated']=s.query(GraphEdge).filter_by(relationship_type='ORDER_CONTAINS_PRODUCT').count()>0
        # Replayed signal creates neither a second signal nor duplicate graph edges.
        ingest_batch(engine,signal_source,'business_signals',[signal_payload])
        with Session(engine) as s:
            first=s.query(GraphEdge).count()
            signal_count=s.query(BusinessSignal).count()
        ingest_batch(engine,signal_source,'business_signals',[signal_payload])
        with Session(engine) as s:
            results['signal_replay_idempotent']=s.query(BusinessSignal).count()==signal_count and s.query(GraphEdge).count()==first
        with Session(engine) as s, s.begin():
            before=s.query(WebSession).count()
            deleted=delete_individual(s,contact_id)
            results['contact_deleted']=not locate(s,contact_email)
            results['linked_browsing_deleted']=s.query(WebSession).count()==before-deleted['deleted_sessions']
            results['deletion_foreign_keys']=not s.execute(text('PRAGMA foreign_key_check')).all()
            refresh_opportunities(s,AS_OF)
            results['scoring_after_deletion']=s.query(Opportunity).count()>0
        with Session(engine) as s, s.begin():
            for source in s.scalars(select(Source)):
                source.status='unreachable'
            before=sum(s.scalars(select(Opportunity.score)))
            refresh_opportunities(s,AS_OF)
            after=sum(s.scalars(select(Opportunity.score)))
            results['unreachable_sources_reduce_scores']=after<before
        engine.dispose()
    if not all(results.values()):
        raise AssertionError(results)
    return results

if __name__=='__main__':
    result=verify()
    Path('regression_results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
