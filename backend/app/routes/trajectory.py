"""Additive read-only Trajectory Intelligence routes."""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import AfterValidator, AwareDatetime
from sqlalchemy.orm import Session

from ..database import get_session
from ..schemas import trajectory as t
from ..schemas.knowledge_graph import GraphValidationError
from ..services import timeline_service, trajectory_opportunities, trajectory_service
from ..services.trajectory_context import EVENTS, LIMITS, TrajectoryData
from .account_intelligence import CompanyID, OptionalID, PageNumber, PageSize, get_context

router = APIRouter(prefix="/companies/{company_id}/trajectory", tags=["Trajectory Intelligence"], responses={
    404: {"model": GraphValidationError, "description": "Company or scoped item not found"},
    422: {"model": GraphValidationError, "description": "Invalid parameters, aware dates, ranges or filters"},
    503: {"model": GraphValidationError, "description": "Database unavailable or supported work budget exceeded"},
})
QUERY_NAMES = {
    "": {"as_of", "recent_days"},
    "/timeline": {"as_of", "from", "to", "page", "page_size", "event_kinds"},
    "/signals": {"as_of", "page", "page_size", "requirement_page", "requirement_page_size", "signal_id"},
    "/opportunities": {"as_of", "page", "page_size", "revision_page", "revision_page_size", "suggestion_page", "suggestion_page_size", "opportunity_id", "evaluation_states"},
    "/metadata": {"as_of"},
}


def query_time(value: datetime):
    try:
        value = value.astimezone(timezone.utc)
        if not LIMITS.minimum_query_time <= value <= LIMITS.maximum_query_time:
            raise ValueError()
    except (OverflowError, ValueError):
        raise ValueError("Trajectory dates must be between 1990-01-01 and 2100-12-31 UTC") from None
    return value


QueryTime = Annotated[AwareDatetime, AfterValidator(query_time)]


def trajectory_context(company_id: CompanyID, request: Request, session: Annotated[Session, Depends(get_session)],
                       as_of: Annotated[QueryTime | None, Query(description="Aware reference; explicit > configured > current UTC, normalized to UTC seconds.")] = None):
    suffix = request.url.path.rstrip("/").split("/trajectory", 1)[1]
    if set(request.query_params) - QUERY_NAMES[suffix]:
        raise HTTPException(422, "Unsupported trajectory query parameter")
    if any(len(request.query_params.getlist(key)) > 1 for key in request.query_params if key not in ("event_kinds", "evaluation_states")):
        raise HTTPException(422, "Only documented list filters can be repeated")
    context = get_context(company_id, request, session, as_of)
    try:
        query_time(context.time)
    except ValueError:
        raise HTTPException(422, "Trajectory reference is outside the supported date range") from None
    return context


def trajectory_data(context=Depends(trajectory_context)):
    return TrajectoryData(context)


Data = Annotated[TrajectoryData, Depends(trajectory_data)]
Kinds = Annotated[list[t.EventKind] | None, Query(max_length=len(EVENTS))]
States = Annotated[list[t.EvaluationState] | None, Query(max_length=5)]


@router.get("", response_model=t.TrajectoryOverviewResponse, summary="Read complementary Past, Present and stored Future perspectives")
def overview(data: Data, recent_days: Annotated[int, Query(ge=1, le=365)] = 30):
    return trajectory_service.overview(data, recent_days)


@router.get("/timeline", response_model=t.TimelineResponse, summary="Read real stored events with explicit timestamp meanings")
def timeline(data: Data, page: PageNumber = 1, page_size: PageSize = 20,
             from_time: Annotated[QueryTime | None, Query(alias="from")] = None,
             to_time: Annotated[QueryTime | None, Query(alias="to")] = None, event_kinds: Kinds = None):
    return timeline_service.timeline(data, page, page_size, from_time, to_time, event_kinds or ())


@router.get("/signals", response_model=t.SignalLifecycleResponse, summary="Read latest signal lifecycle knowledge and persisted requirement validity versions")
def signals(data: Data, page: PageNumber = 1, page_size: PageSize = 20,
            requirement_page: PageNumber = 1, requirement_page_size: PageSize = 20, signal_id: OptionalID = None):
    return trajectory_service.signals(data, page, page_size, requirement_page, requirement_page_size, signal_id)


@router.get("/opportunities", response_model=t.OpportunityEvolutionResponse, summary="Read stored headers, retained snapshots and existing suggested-customer evaluations")
def opportunities(data: Data, page: PageNumber = 1, page_size: PageSize = 20,
                  revision_page: PageNumber = 1, revision_page_size: PageSize = 20,
                  suggestion_page: PageNumber = 1, suggestion_page_size: PageSize = 20,
                  opportunity_id: OptionalID = None, evaluation_states: States = None):
    return trajectory_opportunities.opportunities(data, page, page_size, revision_page, revision_page_size,
        suggestion_page, suggestion_page_size, opportunity_id, evaluation_states or ())


@router.get("/metadata", response_model=t.TrajectoryMetadataResponse, summary="Read actual temporal coverage, event kinds, limits and interpretation")
def metadata(data: Data):
    return trajectory_service.metadata(data)
