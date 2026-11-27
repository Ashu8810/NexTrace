from sqlalchemy import func, select
from sqlalchemy.orm import Session

from nextrace.analytics import search
from nextrace.models import Company, Contact, Identifier, Location

from ..schemas.company import CompanyDetail, CompanyPage, CompanySummary


def list_companies(
    session: Session, query: str | None, page: int, page_size: int
) -> CompanyPage:
    statement = select(Company)
    if query:
        # Reuse canonical/source-name normalization and trusted identity links.
        # The existing search also supports GSTIN, domain and phone identifiers.
        matches = search(session, query)
        statement = statement.where(Company.id.in_([match["id"] for match in matches]))

    total = session.scalar(select(func.count()).select_from(statement.subquery()))
    companies = session.scalars(
        statement.order_by(Company.id).offset((page - 1) * page_size).limit(page_size)
    )
    return CompanyPage(
        items=[CompanySummary.model_validate(company) for company in companies],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
    )


def get_company(session: Session, company_id: int) -> CompanyDetail | None:
    company = session.get(Company, company_id)
    if company is None:
        return None
    return CompanyDetail(
        **CompanySummary.model_validate(company).model_dump(),
        identifiers=list(session.scalars(
            select(Identifier).where(Identifier.company_id == company_id).order_by(Identifier.id)
        )),
        locations=list(session.scalars(
            select(Location).where(Location.company_id == company_id).order_by(Location.id)
        )),
        contacts=list(session.scalars(
            select(Contact).where(Contact.company_id == company_id).order_by(Contact.id)
        )),
    )
