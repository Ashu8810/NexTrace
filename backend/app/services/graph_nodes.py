"""Bulk-hydrated public node allowlists. Never serialize raw database rows."""

from datetime import datetime

from ..schemas import knowledge_graph as g
from .account_context import public_url

SECTIONS = {"companies": "brief", "company_records": "identity", "contacts": "brief",
            "locations": "brief", "orders": "purchases", "sessions": "activity",
            "activity_events": "activity", "business_signals": "signals",
            "project_requirements": "signals", "company_capabilities": "brief", "products": "opportunities"}


def node_id(entity_id: int) -> str:
    return f"entity:{entity_id}"


def source_info(row) -> g.GraphSource | None:
    if row is None:
        return None
    return g.GraphSource(id=str(row.id), name=row.name, kind=row.kind, status=row.status,
                         reliability=row.reliability, purpose=row.purpose)


def public_node(projection, entity_id: int, can_expand: bool = False) -> g.GraphNode:
    kind, row = projection.rows[entity_id]
    label = str(entity_id)
    description = None
    confidence = getattr(row, "confidence", None)
    status = getattr(row, "status", None)
    if kind == "companies":
        label, description, confidence = row.legal_name, row.description, row.identity_confidence
    elif kind == "company_records":
        label = row.raw_name or f"Source record #{row.id}"
        link = projection.context.links.get(row.id)
        confidence = link.confidence if link else None
    elif kind == "contacts":
        label = f"Business contact #{row.id}"
    elif kind == "locations":
        label = " · ".join(filter(None, [row.address_type, row.city, row.state])) or f"Location #{row.id}"
    elif kind == "orders":
        label = row.order_number
    elif kind == "sessions":
        label = f"Browsing session #{row.id}"
    elif kind == "activity_events":
        label = row.event_type.replace("_", " ").title()
    elif kind == "business_signals":
        label, description = row.title, row.description
    elif kind == "project_requirements":
        label, description = f"{row.category} requirement", row.requirement_text
    elif kind == "company_capabilities":
        label, description, status = row.name, row.details, row.state
    elif kind == "products":
        label, description, status = row.name, row.description, row.stock_status
    elif kind == "product_categories":
        label = row.name
    explicit = {row.evidence_id} if hasattr(row, "evidence_id") else set()
    refs = sorted(set(projection.entity_evidence.get(entity_id, [])) | set(projection.context.refs(explicit)))
    unavailable = len(explicit - set(refs))
    verification = getattr(row, "verification_status", None)
    if verification is None:
        states = {projection.context.evidence_rows[key].verification_status for key in refs}
        verification = next(iter(states)) if len(states) == 1 else "mixed" if states else None
    return g.GraphNode(id=node_id(entity_id), entity_id=str(entity_id), entity_kind=kind,
                       label=label, description=description, is_root=entity_id == projection.context.id,
                       verification_status=verification, status=status, confidence=confidence,
                       evidence_ids=[str(key) for key in refs], unavailable_evidence_count=unavailable,
                       evidence_note="Some stored evidence is unavailable in this account/reference provenance scope." if unavailable else None,
                       can_expand=can_expand,
                       workspace_section=SECTIONS.get(kind))


def node_details(projection, entity_id: int):
    kind, row = projection.rows[entity_id]
    context = projection.context
    source_id = getattr(row, "source_id", None)
    if kind == "companies":
        details = g.CompanyDetails(context="focal_company" if row.id == context.id else "related_company_public_summary",
                                   industry=row.industry, company_size=row.company_size,
                                   website=public_url(row.website), updated_at=row.updated_at)
    elif kind == "company_records":
        link = context.links.get(row.id)
        details = g.RecordDetails(gstin=row.gstin, domain=row.domain, pin_code=row.pin_code,
                                  observed_at=row.observed_at, imported_at=row.imported_at,
                                  link_method=link.method if link else None,
                                  link_confidence_status=link.confidence_status if link else None,
                                  candidate_state="linked_source_record" if link else "unresolved_candidate")
    elif kind == "contacts":
        details = g.ContactDetails(designation=row.designation, purpose=row.purpose)
    elif kind == "locations":
        details = g.LocationDetails(address_type=row.address_type, city=row.city, district=row.district,
                                    state=row.state, country=row.country, pin_code=row.pin_code,
                                    is_primary=row.is_primary, observed_at=row.observed_at)
    elif kind == "products":
        details = g.ProductDetails(sku=row.sku, category=row.category, subcategory=row.subcategory,
                                   brand=row.brand, stock_status=row.stock_status)
    elif kind == "orders":
        details = g.OrderDetails(order_number=row.order_number, order_date=row.order_date,
                                 observed_at=row.observed_at, total_paise=str(row.total_paise),
                                 currency=row.currency, seller_company_id=str(row.seller_company_id) if row.seller_company_id else None)
    elif kind == "sessions":
        details = g.SessionDetails(started_at=row.started_at, ended_at=row.ended_at, resolution_status=row.resolution_status)
    elif kind == "activity_events":
        details = g.ActivityDetails(event_type=row.event_type, event_time=row.event_time,
                                    search_query=row.search_query, product_id=str(row.product_id) if row.product_id else None)
        source_id = projection.rows[row.session_id][1].source_id
    elif kind == "business_signals":
        details = g.SignalDetails(signal_type=row.signal_type, category=row.category,
                                  published_at=row.published_at, discovered_at=row.discovered_at,
                                  last_seen=row.last_seen, expires_at=row.expires_at,
                                  project_status=row.project_status, source_url=public_url(row.source_url),
                                  freshness=projection.signal_states[row.id])
    elif kind == "project_requirements":
        details = g.RequirementDetails(category=row.category, extraction_method=row.extraction_method,
                                       relevance=row.relevance, valid_from=row.valid_from, valid_to=row.valid_to,
                                       version_active=row.valid_to is None or datetime.fromisoformat(row.valid_to) > context.time)
        source_id = projection.rows[row.signal_id][1].source_id
    elif kind == "company_capabilities":
        details = g.CapabilityDetails(kind=row.kind, state=row.state, last_verified=row.last_verified)
    else:
        details = g.CategoryDetails(name=row.name)
    return details, source_info(projection.sources.get(source_id))
