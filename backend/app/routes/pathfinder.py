from datetime import datetime
import time
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from pydantic import AwareDatetime
from fastapi.routing import APIRoute
from sqlalchemy import select, func, cast, LargeBinary
from sqlalchemy.orm import Session, load_only
from nextrace import models as m
from ..database import get_session
from ..schemas import pathfinder as p
from ..schemas.account_intelligence import ErrorResponse
from ..services.pathfinder_service import PathfinderRead, reference, isolated, stored_raw

class BoundedEvaluationRoute(APIRoute):
    def get_route_handler(self):
        handler=super().get_route_handler()
        async def bounded(request):
            if request.method!='POST':return await handler(request)
            chunks=[];size=0
            async for chunk in request.stream():
                size+=len(chunk)
                if size>32768:raise HTTPException(422,'Evaluation request exceeds the 32 KB body budget')
                chunks.append(chunk)
            async def receive():return {'type':'http.request','body':b''.join(chunks),'more_body':False}
            return await handler(Request(request.scope,receive=receive))
        return bounded


router=APIRouter(route_class=BoundedEvaluationRoute,tags=['Opportunity Pathfinder'],responses={404:{'model':ErrorResponse},503:{'model':ErrorResponse}})
S=Annotated[Session,Depends(get_session)]


@router.get('/pathfinder/metadata',response_model=p.PathfinderMetadata)
def metadata(request:Request,session:S,as_of:AwareDatetime|None=None):
    when,mode=reference(request.app.state.settings,as_of)
    return PathfinderRead(session,when,mode).metadata()


@router.post('/pathfinder/evaluate',response_model=p.PathfinderEvaluation)
def evaluate(request:Request,session:S,body:p.PathfinderInput):
    when,mode=reference(request.app.state.settings,body.as_of)
    context=PathfinderRead(session,when,mode,body.supplier_id)
    pids=context.validate(body)
    payload=body.model_dump(mode='json');payload['effective_product_ids']=[str(x) for x in pids]
    started=time.perf_counter();runtime=request.app.state.pathfinder_runtime
    raw=isolated(runtime,request.app.state.settings.database_path,payload,when.isoformat())
    entry={'raw':raw,'body':body,'when':when,'mode':mode,'pids':pids,'database':str(request.app.state.settings.database_path)}
    token=runtime.remember(entry)
    result=context.evaluation(raw,body,set(pids),'session',None,(time.perf_counter()-started)*1000,token)
    entry['result']=result
    return result


@router.get('/pathfinder/evaluations',response_model=p.PathfinderHistory)
def history(request:Request,session:S,as_of:AwareDatetime|None=None,page:Annotated[int,Query(ge=1,le=2147483647)]=1,page_size:Annotated[int,Query(ge=1,le=50)]=20):
    when,mode=reference(request.app.state.settings,as_of)
    condition=func.julianday(m.ProspectEvaluation.as_of)<=func.julianday(when.isoformat())
    total=session.scalar(select(func.count()).select_from(m.ProspectEvaluation).where(condition))
    if total>1000:raise HTTPException(503,'Stored evaluations exceed the history work budget')
    largest=session.scalar(select(func.max(func.length(cast(m.ProspectEvaluation.request_snapshot,LargeBinary)))).where(condition))
    if largest and largest>64000:raise HTTPException(503,'Stored history exceeds the snapshot byte budget')
    rows=session.scalars(select(m.ProspectEvaluation).options(load_only(m.ProspectEvaluation.id,m.ProspectEvaluation.request_snapshot,
        m.ProspectEvaluation.as_of,m.ProspectEvaluation.evaluated_at,m.ProspectEvaluation.scoring_method)).where(condition).order_by(m.ProspectEvaluation.as_of.desc(),m.ProspectEvaluation.evaluated_at.desc(),m.ProspectEvaluation.id.desc()).offset((page-1)*page_size).limit(page_size))
    items=[]
    for row in rows:
        snapshot=row.request_snapshot;cid=snapshot['requesting_company_id']
        items.append(p.PathfinderStoredItem(id=str(row.id),supplier=session.get(m.Company,cid).legal_name,supplier_id=str(cid),objective=snapshot['objective'],as_of=row.as_of,
            recorded_at=row.evaluated_at,recorded_after_reference=datetime.fromisoformat(row.evaluated_at)>when,method=row.scoring_method,
            recommendation_count=session.scalar(select(func.count()).select_from(m.ProspectRecommendation).where(m.ProspectRecommendation.evaluation_id==row.id))))
    return p.PathfinderHistory(as_of=when,reference_mode=mode,items=items,total=total,page=page,page_size=page_size)


def retained(request,session,eid):
    row,body,pids,raw=stored_raw(session,eid)
    when=datetime.fromisoformat(row.as_of)
    context=PathfinderRead(session,when,'explicit',body.supplier_id)
    return context,context.evaluation(raw,body,pids,'stored',eid),raw


@router.get('/pathfinder/evaluations/{evaluation_id}',response_model=p.PathfinderEvaluation)
def stored(request:Request,session:S,evaluation_id:Annotated[int,Path(ge=1,le=9223372036854775807)]):
    return retained(request,session,evaluation_id)[1]


@router.get('/pathfinder/evaluations/{evaluation_id}/companies/{company_id}',response_model=p.PathfinderDetail)
def stored_detail(request:Request,session:S,evaluation_id:Annotated[int,Path(ge=1,le=9223372036854775807)],company_id:Annotated[int,Path(ge=1,le=9223372036854775807)]):
    context,result,raw=retained(request,session,evaluation_id)
    return context.detail(result,raw,company_id)


@router.get('/pathfinder/sessions/{token}/companies/{company_id}',response_model=p.PathfinderDetail)
def session_detail(request:Request,session:S,token:Annotated[str,Path(pattern='^[a-f0-9]{32}$')],company_id:Annotated[int,Path(ge=1,le=9223372036854775807)]):
    entry=request.app.state.pathfinder_runtime.retrieve(token)
    if entry['database']!=str(request.app.state.settings.database_path):raise HTTPException(404,'Session evaluation not found')
    return PathfinderRead(session,entry['when'],entry['mode'],entry['body'].supplier_id).detail(entry['result'],entry['raw'],company_id)
