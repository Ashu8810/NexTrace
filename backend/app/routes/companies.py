from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import AfterValidator
from sqlalchemy.orm import Session

from ..database import get_session
from ..schemas.company import CompanyDetail, CompanyPage
from ..services import company_service

router = APIRouter(prefix="/companies", tags=["Companies"])
DatabaseSession = Annotated[Session, Depends(get_session)]


def clean_query(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("Search query must not be blank")
    return value


SearchQuery = Annotated[str, AfterValidator(clean_query)]


@router.get("", response_model=CompanyPage)
def list_companies(
    session: DatabaseSession,
    q: Annotated[SearchQuery | None, Query(min_length=1, max_length=200)] = None,
    page: Annotated[int, Query(ge=1, le=2_147_483_647)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return company_service.list_companies(session, q, page, page_size)


@router.get("/{company_id}", response_model=CompanyDetail)
def get_company(
    company_id: Annotated[int, Path(ge=1, le=9_223_372_036_854_775_807)],
    session: DatabaseSession,
):
    company = company_service.get_company(session, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")
    return company
