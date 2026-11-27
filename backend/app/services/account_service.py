from collections import Counter, defaultdict
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import select

from nextrace import analytics
from nextrace import models as m
from nextrace.freshness import signal_state

from ..schemas import account_intelligence as a
from .account_context import page_of
from .account_opportunities import opportunities
from .account_signals import signals


def purchase_summary(orders):
    completed = [row for row in orders if row.status in ("paid", "fulfilled")]
    currencies = {row.currency for row in orders}
    buckets = defaultdict(lambda: [0, 0])
    months = defaultdict(lambda: [0, 0])
    for row in completed:
        key = (row.currency, row.seller_company_id)
        buckets[key][0] += 1
        buckets[key][1] += row.total_paise
        month_key = (row.order_date[:7], *key)
        months[month_key][0] += 1
        months[month_key][1] += row.total_paise
    def bucket(key, values):
        return dict(currency=key[0], seller_company_id=key[1], completed_order_count=values[0], completed_value_paise=values[1])
    return a.PurchaseSummary(
        order_count=len(orders), completed_order_count=len(completed),
        completed_value_paise=sum(row.total_paise for row in completed) if len(currencies) <= 1 else None,
        currency=next(iter(currencies)) if len(currencies) == 1 else None,
        most_recent_completed_purchase=max((row.order_date for row in completed), default=None),
        by_supplier_and_currency=[bucket(key, value) for key, value in sorted(buckets.items(), key=lambda item: (item[0][0], item[0][1] or 0))],
        monthly_completed_purchases=[dict(month=key[0], **bucket(key[1:], value)) for key, value in sorted(months.items(), key=lambda item: (item[0][0], item[0][1], item[0][2] or 0))],
    )


def purchases(context, page=1, page_size=20, seller_company_id=None):
    if seller_company_id is not None and context.s.get(m.Company, seller_company_id) is None:
        raise HTTPException(404, "Seller company not found")
    orders = [row for row in context.orders if seller_company_id is None or row.seller_company_id == seller_company_id]
    result = page_of(orders, page, page_size)
    items = []
    for order in result.items:
        lines = []
        for line in context.s.scalars(select(m.OrderItem).where(m.OrderItem.order_id == order.id).order_by(m.OrderItem.line_number, m.OrderItem.id)):
            lines.append(a.OrderLine.model_validate(dict(
                **{column.name: getattr(line, column.name) for column in line.__table__.columns},
                product=context.product(line.product_id))))
        items.append(a.Purchase.model_validate(dict(
            **{column.name: getattr(order, column.name) for column in order.__table__.columns},
            seller=context.s.get(m.Company, order.seller_company_id) if order.seller_company_id is not None else None,
            items=lines, evidence_ids=context.entity_refs(order.id))))
    result.items = items
    return a.PurchasesResponse(**context.reference, seller_company_id=seller_company_id,
                               summary=purchase_summary(orders), orders=result)


def activity_summary(context):
    return a.ActivitySummary(session_count=len(context.sessions), event_count=len(context.events),
        events_by_type=dict(Counter(row.event_type for row in context.events)),
        most_recent_event=max((row.event_time for row in context.events), default=None))


def activity(context, page=1, page_size=20, session_page=1, session_page_size=20):
    sessions = {row.id: row for row in context.sessions}
    events_page = page_of(context.events, page, page_size)
    events_page.items = [a.ActivityItem(
        id=row.id, session_id=row.session_id, source_id=sessions[row.session_id].source_id,
        event_type=row.event_type, event_time=row.event_time, search_query=row.search_query,
        product=context.product(row.product_id), resolution_confidence=sessions[row.session_id].confidence,
        evidence_ids=context.entity_refs(row.id)) for row in events_page.items]
    sessions_page = page_of(context.sessions, session_page, session_page_size)
    sessions_page.items = [a.BrowsingSession.model_validate(dict(
        **{column.name: getattr(row, column.name) for column in row.__table__.columns},
        evidence_ids=context.entity_refs(row.id))) for row in sessions_page.items]
    interests = defaultdict(list)
    for row in context.events:
        if row.product_id is not None:
            interests[row.product_id].append(row)
    return a.ActivityResponse(**context.reference, summary=activity_summary(context), sessions=sessions_page,
        events=events_page, product_interests=[a.ProductInterest(product=context.product(key),
            event_count=len(rows), most_recent_event=max(row.event_time for row in rows))
            for key, rows in sorted(interests.items())])


def source_record(context, record):
    return a.SourceRecord(id=record.id, source_id=record.source_id, name=record.raw_name,
        gstin=record.gstin, domain=record.domain, pin_code=record.pin_code,
        observed_at=record.observed_at, imported_at=record.imported_at,
        link=context.links.get(record.id))


def identity(context, page=1, page_size=20):
    s = context.s
    matches_page = page_of(context.matches, page, page_size)
    matches_page.items = [a.IdentityMatchInfo.model_validate(dict(
        **{column.name: getattr(row, column.name) for column in row.__table__.columns},
        evidence_ids=context.refs(s.scalars(select(m.IdentityMatchEvidence.evidence_id).where(
            m.IdentityMatchEvidence.match_id == row.id))))) for row in matches_page.items]
    candidates = {key for row in context.matches if row.status != "rejected"
                  for key in (row.record_a, row.record_b) if key not in context.links}
    candidates = [key for key in sorted(candidates) if s.get(m.RecordLink, key) is None]
    return a.IdentityResponse(**context.reference, company=a.AccountCompany.model_validate(context.company),
        identifiers=[a.Identifier.model_validate(row) for row in s.scalars(select(m.Identifier).where(
            m.Identifier.company_id == context.id).order_by(m.Identifier.id))],
        source_records=[source_record(context, s.get(m.CompanyRecord, key)) for key in sorted(context.links)],
        unresolved_candidates=[source_record(context, s.get(m.CompanyRecord, key)) for key in candidates],
        matches=matches_page)


PUBLIC_EVIDENCE_ATTRIBUTES = {
    "record", "industry", "canonical_identity", "project_requirement", "title", "description",
    "category", "status", "gstin", "domain", "pin_code", "legal_name", "raw_name", "business_activity",
}


def evidence(context, page=1, page_size=20, evidence_id=None):
    rows = list(context.evidence_rows.values())
    if evidence_id is not None:
        rows = [row for row in rows if row.id == evidence_id]
    result = page_of(rows, page, page_size)
    items = []
    for row in result.items:
        kind = context.s.get(m.Entity, row.entity_id).kind
        redacted = row.attribute_name not in PUBLIC_EVIDENCE_ATTRIBUTES or kind in ("contacts", "sessions")
        age = max(0, (context.time - datetime.fromisoformat(row.observed_at)).total_seconds() / 86400)
        state = "age_only_no_generic_expiry_policy"
        signal = context.s.get(m.BusinessSignal, row.entity_id) if kind == "business_signals" else None
        if signal:
            state = signal_state(signal, context.s.get(m.Source, signal.source_id), context.cutoff)["effective_status"]
        items.append(a.EvidenceItem(id=row.id, entity_id=row.entity_id, entity_kind=kind,
            source=context.source(row.source_id), attribute_name=row.attribute_name,
            value=None if redacted else row.observed_value,
            explanation=None if redacted else row.supporting_text, redacted=redacted,
            confidence=row.confidence, verification_status=row.verification_status,
            observed_at=row.observed_at, first_seen=row.first_seen, last_seen=row.last_seen,
            age_days=round(age, 2), freshness_status=state, contexts=sorted(context.evidence_contexts[row.id])))
    result.items = items
    return a.EvidenceResponse(**context.reference, evidence=result)


def brief(context):
    # The legacy function is read-only. Its raw records/contacts/evidence are NOT
    # passed through: the public API uses explicit allowlists and bounded provenance.
    existing = analytics.brief(context.s, context.id, context.cutoff)
    visible = context.evidence_rows
    signal_page = signals(context, 1, 5).signals
    signal_page.items = [a.SignalSummary.model_validate(row.model_dump()) for row in signal_page.items]
    opportunity_page = opportunities(context, 1, 5).opportunities
    opportunity_page.items = [a.OpportunitySummary.model_validate(dict(
        **row.model_dump(), evidence_ids=[link.evidence_id for link in row.supporting_evidence]))
        for row in opportunity_page.items]
    return a.BriefResponse(**context.reference, company=a.AccountCompany.model_validate(context.company),
        roles=[a.Role.model_validate(row) for row in existing["company_roles"]
               if row["evidence_id"] in visible and row["last_verified"] <= context.cutoff],
        capabilities=[a.Capability.model_validate(row) for row in existing["company_capabilities"]
                      if row["evidence_id"] in visible and row["last_verified"] <= context.cutoff],
        locations=[a.Location.model_validate(row) for row in existing["locations"] if row["observed_at"] <= context.cutoff],
        purchase_summary=purchase_summary(context.orders), activity_summary=activity_summary(context),
        business_signals=signal_page,
        stored_opportunities=opportunity_page,
        evidence_ids=list(visible)[:20], evidence_total=len(visible))
