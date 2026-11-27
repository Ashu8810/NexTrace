"""Atomic batches, source-key deduplication, immutable history and failure tracking."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import *
from .db import add_entity
from .identity import normalize_name, normalize_phone

MODELS = {'company_records':CompanyRecord,'orders':Order,'sessions':WebSession,
          'activity_events':ActivityEvent,'business_signals':BusinessSignal}
IMMUTABLE = {Order, ActivityEvent}

def upsert(session, model, key_fields, values):
    row = session.scalar(select(model).filter_by(**key_fields))
    if row is None:
        return add_entity(session, model, **key_fields, **values), True
    time_field='observed_at' if model is CompanyRecord else 'last_seen' if model is BusinessSignal else None
    if time_field and values.get(time_field) and values[time_field] < getattr(row,time_field):
        raise ValueError('Older observation requires explicit historical reconciliation')
    for field, value in values.items():
        previous = getattr(row, field)
        if previous == value:
            continue
        if model in IMMUTABLE:
            raise ValueError(f'Conflicting replay for {model.__tablename__} {key_fields}; reconcile explicitly')
        session.add(ChangeLog(entity_id=row.id,field_name=field,old_value=previous,new_value=value))
        setattr(row, field, value)
    session.flush()
    return row, False

def ingest_batch(engine, source_id, table, payloads, as_of=None, policy=None):
    """Public backend entry point. Caller supplies UTC ISO timestamps and permitted fields.

    Runs are committed before the data transaction so a failed batch remains observable.
    Graph edges refresh only for affected records after successful upserts.
    """
    model = MODELS[table]
    with Session(engine) as s, s.begin():
        run = IngestionRun(source_id=source_id,status='running')
        s.add(run)
        s.flush()
        run_id = run.id
    try:
        from .graph import materialize
        with Session(engine) as s, s.begin():
            ids=[]
            changed_records=[]
            for item in payloads:
                values=dict(item)
                items=values.pop('items',None)
                key={'external_key':values.pop('external_key')}
                if model is ActivityEvent:
                    key['session_id']=values.pop('session_id')
                else:
                    key['source_id']=source_id
                if model is CompanyRecord:
                    if 'raw_name' in values:
                        values['normalized_name']=normalize_name(values['raw_name'])
                    if 'raw_gstin' in values:
                        values['gstin']=(values['raw_gstin'] or '').strip().upper() or None
                    if 'raw_email' in values:
                        values['domain']=(values['raw_email'] or '').rpartition('@')[2].lower() or None
                    if 'raw_phone' in values:
                        values['phone']=normalize_phone(values['raw_phone']) or None
                before=s.scalar(select(model).filter_by(**key))
                changed=before is None or any(getattr(before,k)!=v for k,v in values.items())
                row,created=upsert(s,model,key,values)
                if model is CompanyRecord and changed and not created:
                    changed_records.append(row.id)
                if model is Order:
                    if created and not items:
                        raise ValueError('New orders require items in the same transaction')
                    if items is not None:
                        existing=list(s.scalars(select(OrderItem).where(OrderItem.order_id==row.id).order_by(OrderItem.line_number)))
                        if created:
                            for line in items:
                                s.add(OrderItem(order_id=row.id,**line))
                        elif [{k:getattr(x,k) for k in line} for x,line in zip(existing,items)] != items or len(existing)!=len(items):
                            raise ValueError('Conflicting order item replay')
                    s.flush()
                    total=sum(x.subtotal_paise for x in s.scalars(select(OrderItem).where(OrderItem.order_id==row.id)))
                    if row.total_paise!=total:
                        raise ValueError('Order header total differs from its items')
                if model is ActivityEvent:
                    web=s.get(WebSession,row.session_id)
                    if not web.started_at<=row.event_time<=web.ended_at:
                        raise ValueError('Event falls outside session window')
                ids.append(row.id)
            if model is CompanyRecord:
                from .identity import resolve, revalidate_changed_records
                revalidate_changed_records(s,changed_records)
                resolve(s)
            materialize(s,ids)
            if as_of is not None:
                from .analytics import refresh_opportunities
                refresh_opportunities(s,as_of,policy)
            run=s.get(IngestionRun,run_id)
            run.status='completed'
            run.processed=len(payloads)
            run.completed_at=now()
        return ids
    except Exception as exc:
        with Session(engine) as s, s.begin():
            run=s.get(IngestionRun,run_id)
            run.status='failed'
            run.error=type(exc).__name__  # Avoid logging payloads containing personal data.
            run.completed_at=now()
        raise
