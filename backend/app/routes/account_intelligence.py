from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from ..database import get_session
from ..schemas import account_intelligence as a
from ..services import account_service as service
from ..services.account_context import AccountContext

router = APIRouter(prefix="/companies/{company_id}", tags=["Account Intelligence"], responses={
    404: {"model": a.ErrorResponse, "description": "Company or explicitly requested seller not found"},
    503: {"model": a.ErrorResponse, "description": "Database unavailable; internal details are not exposed"},
})
CompanyID = Annotated[int, Path(ge=1, le=9_223_372_036_854_775_807)]
PageNumber = Annotated[int, Query(ge=1, le=2_147_483_647)]
PageSize = Annotated[int, Query(ge=1, le=100)]
OptionalID = Annotated[int | None, Query(ge=1, le=9_223_372_036_854_775_807)]


def get_context(company_id: CompanyID, request: Request,
                session: Annotated[Session, Depends(get_session)],
                as_of: Annotated[AwareDatetime | None, Query(description="Aware ISO 8601 reference time; normalized to UTC seconds. Defaults to configured reference time or real current UTC.")] = None):
    configured = request.app.state.settings.reference_time
    reference = as_of or (datetime.fromisoformat(configured) if configured else datetime.now(timezone.utc))
    return AccountContext(session, company_id, reference,
                          "explicit" if as_of else "configured" if configured else "current")


Context = Annotated[AccountContext, Depends(get_context)]


@router.get("/brief", response_model=a.BriefResponse, summary="Read a concise account brief without regenerating intelligence")
def brief(context: Context):
    return service.brief(context)


@router.get("/purchases", response_model=a.PurchasesResponse, summary="Read paginated orders and full-dataset completed purchase aggregates")
def purchases(context: Context, page: PageNumber = 1, page_size: PageSize = 20, seller_company_id: OptionalID = None):
    return service.purchases(context, page, page_size, seller_company_id)


@router.get("/activity", response_model=a.ActivityResponse, summary="Read observed browsing sessions and activity, not inferred transactions")
def activity(context: Context, page: PageNumber = 1, page_size: PageSize = 20,
             session_page: PageNumber = 1, session_page_size: PageSize = 20):
    return service.activity(context, page, page_size, session_page, session_page_size)


@router.get("/signals", response_model=a.SignalsResponse, summary="Read current and historical signals with existing freshness and project semantics")
def signals(context: Context, page: PageNumber = 1, page_size: PageSize = 20):
    return service.signals(context, page, page_size)


@router.get("/identity", response_model=a.IdentityResponse, summary="Read stored identity decisions without matching, merging or exposing raw payloads")
def identity(context: Context, page: PageNumber = 1, page_size: PageSize = 20):
    return service.identity(context, page, page_size)


@router.get("/opportunities", response_model=a.OpportunitiesResponse, summary="Read stored legacy product scores, actions and revisions; never evaluate or refresh")
def opportunities(context: Context, page: PageNumber = 1, page_size: PageSize = 20):
    return service.opportunities(context, page, page_size)


@router.get("/evidence", response_model=a.EvidenceResponse, summary="Read bounded account provenance; optionally resolve an evidence ID in this account")
def evidence(context: Context, page: PageNumber = 1, page_size: PageSize = 20, evidence_id: OptionalID = None):
    return service.evidence(context, page, page_size, evidence_id)
