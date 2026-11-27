from pydantic import BaseModel, ConfigDict, Field


class DatabaseRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CompanySummary(DatabaseRow):
    id: int
    legal_name: str
    normalized_name: str
    industry: str | None
    description: str | None
    website: str | None
    company_size: str | None
    status: str
    identity_confidence: float = Field(ge=0, le=1)
    verification_status: str
    updated_at: str


class CompanyIdentifier(DatabaseRow):
    id: int
    company_id: int
    source_id: int
    kind: str
    original_value: str
    normalized_value: str
    verified: bool
    first_seen: str
    last_seen: str


class CompanyLocation(DatabaseRow):
    id: int
    company_id: int
    source_id: int
    address_type: str
    address_line: str | None
    city: str | None
    district: str | None
    state: str | None
    country: str
    pin_code: str | None
    latitude: float | None
    longitude: float | None
    is_primary: bool
    confidence: float = Field(ge=0, le=1)
    observed_at: str


class CompanyContact(DatabaseRow):
    id: int
    company_id: int | None
    source_id: int
    full_name: str | None
    designation: str | None
    work_email: str | None
    phone: str | None
    purpose: str
    retain_until: str
    confidence: float = Field(ge=0, le=1)


class CompanyDetail(CompanySummary):
    identifiers: list[CompanyIdentifier]
    locations: list[CompanyLocation]
    contacts: list[CompanyContact]


class CompanyPage(BaseModel):
    items: list[CompanySummary]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total_pages: int = Field(ge=0)
