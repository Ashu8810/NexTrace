"""Additive read-only geographic APIs and explicitly opt-in local map reference."""
from datetime import datetime, timezone
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from ..database import get_session
from ..schemas import territory as t
from ..schemas.account_intelligence import ErrorResponse
from ..services.territory_service import TerritoryData, DISPLAY_MAP, map_asset
from ..services.account_geography import geography
from .account_intelligence import Context

router=APIRouter(tags=['Territory Intelligence'],responses={
    404:{'model':ErrorResponse,'description':'Scoped account or local map unavailable'},
    503:{'model':ErrorResponse,'description':'Database unavailable or supported work budget exceeded'},
})


def context(request:Request,session:Annotated[Session,Depends(get_session)],query:Annotated[t.TerritoryQuery,Query()]):
    configured=request.app.state.settings.reference_time
    reference=query.as_of or (datetime.fromisoformat(configured) if configured else datetime.now(timezone.utc))
    reference=reference.astimezone(timezone.utc).replace(microsecond=0)
    if not datetime(1990,1,1,tzinfo=timezone.utc)<=reference<=datetime(2100,12,31,23,59,59,tzinfo=timezone.utc):raise HTTPException(422,'Use a reference between 1990 and 2100 UTC')
    for name in request.query_params:
        if len(request.query_params.getlist(name))>1:raise HTTPException(422,'Territory filters cannot be repeated')
    return TerritoryData(session,query,reference,'explicit' if query.as_of else 'configured' if configured else 'current')


Data=Annotated[TerritoryData,Depends(context)]


@router.get('/territories/overview',response_model=t.TerritoryOverview)
def overview(data:Data):return data.overview()


@router.get('/territories/regions',response_model=t.TerritoryRegions)
def regions(data:Data):return data.regions()


@router.get('/territories/companies',response_model=t.TerritoryCompanies)
def companies(data:Data):return data.company_page()


@router.get('/territories/products',response_model=t.TerritoryProducts)
def products(data:Data):return data.product_page()


@router.get('/territories/metadata',response_model=t.TerritoryMetadata)
def metadata(data:Data):return data.metadata()


@router.get('/territories/map',response_class=FileResponse,responses={404:{'description':'Local restricted map is disabled or unavailable'}},include_in_schema=True)
def local_map():
    if not map_asset().available:raise HTTPException(404,'Local restricted map is not enabled or is missing')
    return FileResponse(DISPLAY_MAP,media_type='application/geo+json',headers={'Cache-Control':'private, max-age=86400','X-Content-Type-Options':'nosniff'})


@router.get('/companies/{company_id}/geography',response_model=t.AccountGeography)
def account_geography(context:Context,scope:Literal['locations','graph','trajectory']='locations'):
    return geography(context,scope)
