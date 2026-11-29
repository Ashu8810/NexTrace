from datetime import datetime, timezone
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from sqlalchemy.orm import Session
from ..database import get_session
from ..schemas import next_needs as n
from ..schemas.account_intelligence import ErrorResponse
from ..services.next_need_service import NextNeedData

router = APIRouter(tags=['Next-Need Intelligence'],responses={404:{'model':ErrorResponse},503:{'model':ErrorResponse}})


def query_context(request:Request,session:Annotated[Session,Depends(get_session)],query:Annotated[n.NextNeedQuery,Query()]):
    for key in request.query_params:
        if key not in ('product_ids','categories') and len(request.query_params.getlist(key))>1: raise HTTPException(422,'Single-value filters cannot be repeated')
    configured=request.app.state.settings.reference_time
    reference=query.as_of or (datetime.fromisoformat(configured) if configured else datetime.now(timezone.utc))
    reference=reference.astimezone(timezone.utc).replace(microsecond=0)
    if not 1990<=reference.year<=2100: raise HTTPException(422,'Use a reference between 1990 and 2100 UTC')
    return session,query,reference,'explicit' if query.as_of else 'configured' if configured else 'current'


def scoped(company_id:Annotated[int,Path(ge=1,le=9223372036854775807)],context:Annotated[tuple,Depends(query_context)]):
    return NextNeedData(*context,company_id=company_id)


Data=Annotated[NextNeedData,Depends(scoped)]


@router.get('/next-needs/metadata',response_model=n.NextNeedMetadata)
def metadata(context:Annotated[tuple,Depends(query_context)]): return NextNeedData(*context).metadata()


@router.get('/companies/{company_id}/next-needs/overview',response_model=n.NextNeedOverview)
def overview(data:Data): return data.overview()


@router.get('/companies/{company_id}/next-needs',response_model=n.NextNeedPage)
def products(data:Data): return data.page()


@router.get('/companies/{company_id}/next-needs/{product_id}',response_model=n.NextNeedDetail)
def product(data:Data,product_id:Annotated[int,Path(ge=1,le=9223372036854775807)]): return data.detail(product_id)
