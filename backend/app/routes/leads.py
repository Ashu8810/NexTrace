"""Additive GET-only Lead Discovery, sharing existing read-only DB sessions."""
from datetime import datetime, timezone
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from sqlalchemy.orm import Session
from ..database import get_session
from ..schemas import leads as l
from ..schemas.account_intelligence import ErrorResponse
from ..services.lead_service import LeadData

router = APIRouter(tags=['Lead Discovery'], responses={404: {'model': ErrorResponse}, 503: {'model': ErrorResponse}})


def context(request: Request, session: Annotated[Session, Depends(get_session)], query: Annotated[l.LeadQuery, Query()]):
    for name in request.query_params:
        if name not in ('product_ids', 'categories') and len(request.query_params.getlist(name)) > 1:
            raise HTTPException(422, 'Single-value filters cannot be repeated')
    configured = request.app.state.settings.reference_time
    reference = query.as_of or (datetime.fromisoformat(configured) if configured else datetime.now(timezone.utc))
    reference = reference.astimezone(timezone.utc).replace(microsecond=0)
    if not 1990 <= reference.year <= 2100: raise HTTPException(422, 'Use a reference between 1990 and 2100 UTC')
    return LeadData(session, query, reference, 'explicit' if query.as_of else 'configured' if configured else 'current')


Data = Annotated[LeadData, Depends(context)]


@router.get('/leads/metadata', response_model=l.LeadMetadata)
def metadata(data: Data): return data.metadata()


@router.get('/leads/overview', response_model=l.LeadOverview)
def overview(data: Data): return data.overview()


@router.get('/leads', response_model=l.LeadPage)
def leads(data: Data): return data.page()


@router.get('/leads/{company_id}', response_model=l.LeadDetail)
def detail(data: Data, company_id: Annotated[int, Path(ge=1, le=9223372036854775807)]):
    return data.detail(company_id)
