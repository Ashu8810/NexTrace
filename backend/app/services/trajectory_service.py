"""Read-only Past/Present/Future adapters over existing temporal policies."""

from collections import Counter
from datetime import timedelta

from fastapi import HTTPException

from ..schemas import account_intelligence as a
from ..schemas import trajectory as t
from .account_context import page_of
from .account_service import PUBLIC_EVIDENCE_ATTRIBUTES, activity_summary, purchase_summary
from .timeline_service import items as timeline_items
from .trajectory_context import EVENTS, EVALUATION_STATES, LIMITATIONS, LIMITS, counts, date, time_range, state


def coverage(data, timeline=None):
    timeline = timeline_items(data) if timeline is None else timeline
    observed = [item.occurred_at for item in timeline if item.nature == "observed"
        and item.timestamp_meaning in ("order_date", "started_at", "event_time", "observed_at", "published_at", "discovered_at")]
    return t.TemporalCoverage(timeline_primary_time_range=time_range(item.occurred_at for item in timeline),
        observed_event_time_range=time_range(observed),
        recording_time_range=time_range([*(row.imported_at for row in data.record_rows),
            *(row.recorded_at for row in data.revisions),
            *(edge.recommendation.recorded_at for edge in data.suggestions if edge.recommendation)]),
        evaluation_time_range=time_range([*(row.as_of for row in data.c.opportunities),
            *(row.as_of for row in data.revisions),
            *(edge.recommendation.as_of for edge in data.suggestions if edge.recommendation)]))


def observed_purchases(data):
    original = purchase_summary(data.c.orders)
    return t.TrajectoryPurchaseSummary(order_count=original.order_count, completed_order_count=original.completed_order_count,
        completed_value_paise=str(original.completed_value_paise) if original.completed_value_paise is not None else None,
        currency=original.currency, most_recent_completed_purchase=original.most_recent_completed_purchase,
        by_supplier_and_currency=[t.TrajectoryPurchaseBucket(currency=row.currency,
            seller_company_id=str(row.seller_company_id) if row.seller_company_id is not None else None,
            completed_order_count=row.completed_order_count, completed_value_paise=str(row.completed_value_paise))
            for row in original.by_supplier_and_currency])


def overview(data, recent_days=30):
    c = data.c
    timeline = timeline_items(data)
    lower = c.time - timedelta(days=recent_days)
    recent_events = [row for row in c.events if date(row.event_time) >= lower]
    recent_sessions = [row for row in c.sessions if date(row.started_at) >= lower]
    recent = a.ActivitySummary(event_count=len(recent_events), session_count=len(recent_sessions),
        events_by_type=dict(Counter(row.event_type for row in recent_events)),
        most_recent_event=max((date(row.event_time) for row in recent_events), default=None))
    return t.TrajectoryOverviewResponse(**data.reference, company=data.company(), coverage=coverage(data, timeline),
        past=t.PastPerspective(purchases=observed_purchases(data), activity=activity_summary(c),
            timeline_item_count=len(timeline), retained_revision_recording_events=sum(item.event_kind == "opportunity_revision" for item in timeline)),
        present=t.PresentPerspective(recent_activity=t.RecentActivity(window_days=recent_days, window_from=lower,
                window_to=c.time, summary=recent), signal_count=len(c.signals),
            signal_freshness_counts=counts(value["effective_status"] for value in data.projection.signal_states.values()),
            eligible_signal_count=sum(value["eligible"] for value in data.projection.signal_states.values()),
            requirement_version_count=len(c.requirements),
            active_requirement_version_count=sum(data.requirement_active(row) for row in c.requirements),
            relationship_nature_counts=counts(edge.relationship_nature for edge in data.projection.edges.values())),
        future=t.FuturePerspective(stored_product_opportunity_count=len(c.opportunities),
            product_opportunity_evaluation_states=counts(state(row.as_of, c.cutoff, row.status) for row in c.opportunities),
            stored_revision_count=len(data.revisions), stored_suggested_customer_count=len(data.suggestions),
            suggested_customer_evaluation_states=counts(edge.freshness_status or "unknown" for edge in data.suggestions),
            stored_project_product_match_count=len(data.matches),
            eligible_project_product_match_count=sum(bool(data.project_evaluations.get((row.requirement_id, row.product_id), {}).get("eligible"))
                and data.requirement_active(next(req for req in c.requirements if req.id == row.requirement_id)) for row in data.matches)),
        evidence=data.evidence(c.evidence_rows), limitations=LIMITATIONS)


def signal_item(data, row):
    evidence = data.entity_evidence(row.id)
    observations = sorted((item for item in data.c.evidence_rows.values() if item.entity_id == row.id),
                          key=lambda item: (date(item.observed_at), item.id), reverse=True)
    return t.SignalLifecycleItem(id=str(row.id), title=row.title, signal_type=row.signal_type, category=row.category,
        association="direct" if row.company_id == data.c.id else "observed_project_relationship",
        published_at=row.published_at, discovered_at=row.discovered_at, last_seen=row.last_seen, expires_at=row.expires_at,
        stored_status=row.status, project_status=row.project_status, confidence=row.confidence, relevance=row.relevance,
        verification_status=data.verification(evidence), freshness=data.projection.signal_states[row.id],
        source=data.source(row.source_id), evidence=evidence,
        observations=[t.ObservationStamp(evidence_id=str(item.id), observed_at=item.observed_at, first_seen=item.first_seen,
            last_seen=item.last_seen, verification_status=item.verification_status, source=data.source(item.source_id))
            for item in observations[:LIMITS.maximum_observation_preview]],
        observations_omitted=max(0, len(observations) - LIMITS.maximum_observation_preview),
        requirement_version_count=sum(item.signal_id == row.id for item in data.c.requirements), graph=data.graph(node=row.id))


def requirement_item(data, row):
    matches = []
    related = [item for item in data.matches if item.requirement_id == row.id]
    for match in related[:LIMITS.maximum_match_preview]:
        evaluated = data.project_evaluations.get((row.id, match.product_id))
        evidence = data.evidence([match.evidence_id])
        observation = data.c.evidence_rows.get(match.evidence_id)
        allowed = observation is not None and observation.attribute_name in PUBLIC_EVIDENCE_ATTRIBUTES and data.projection.evidence_kinds[observation.entity_id] not in ("contacts", "sessions")
        edge = next((edge.id for edge in data.projection.edges.values() if edge.relationship_type == "REQUIREMENT_MATCHES_PRODUCT"
            and edge.source == f"entity:{row.id}" and edge.target == f"entity:{match.product_id}"
            and str(match.evidence_id) in edge.evidence_ids), None)
        matches.append(t.TrajectoryRequirementMatch(id=str(match.id), product=data.product(match.product_id),
            relevance=match.relevance, created_at=match.created_at, stored_explanation=match.explanation if allowed else None,
            relationship_confidence_status=evaluated["relationship_confidence_status"] if evaluated else None,
            eligible=bool(evaluated and evaluated["eligible"] and data.requirement_active(row)),
            evidence=evidence, graph=data.graph(edge=edge)))
    return t.RequirementVersionItem(id=str(row.id), signal_id=str(row.signal_id), category=row.category,
        extraction_method=row.extraction_method, relevance=row.relevance, valid_from=row.valid_from, valid_to=row.valid_to,
        version_active_at_reference=data.requirement_active(row), closed_in_latest_store=row.valid_to is not None,
        evidence=data.evidence([row.evidence_id]), graph=data.graph(node=row.id), matches=matches,
        matches_total=len(related), matches_omitted=max(0, len(related) - LIMITS.maximum_match_preview))


def signals(data, page=1, page_size=20, requirement_page=1, requirement_page_size=20, signal_id=None):
    if signal_id is not None and signal_id not in {row.id for row in data.c.signals}:
        raise HTTPException(404, "Trajectory item not found in this account context")
    rows = [row for row in data.c.signals if signal_id is None or row.id == signal_id]
    versions = [row for row in data.c.requirements if signal_id is None or row.signal_id == signal_id]
    rows.sort(key=lambda row: (date(row.published_at), row.id), reverse=True)
    versions.sort(key=lambda row: (date(row.valid_from), row.id), reverse=True)
    signal_page, req_page = page_of(rows, page, page_size), page_of(versions, requirement_page, requirement_page_size)
    signal_page.items = [signal_item(data, row) for row in signal_page.items]
    req_page.items = [requirement_item(data, row) for row in req_page.items]
    return t.SignalLifecycleResponse(**data.reference, signal_id=str(signal_id) if signal_id is not None else None,
        signals=signal_page, requirements=req_page)


def metadata(data):
    timeline = timeline_items(data)
    totals = Counter(item.event_kind for item in timeline)
    definitions = [
        ("from", "timeline", "Inclusive aware primary-time lower bound; must be no later than to."),
        ("to", "timeline", "Inclusive aware primary-time upper bound; defaults to as_of and cannot exceed it."),
        ("event_kinds", "timeline", "Repeated supported kinds form a union; absent means all supported kinds."),
        ("page/page_size", "all paginated primary collections", "Full applicable totals before slicing; out-of-range pages are empty."),
        ("recent_days", "overview present activity", "Inclusive caller-selected observation window, not a definition of demand."),
        ("signal_id", "signals and requirement versions", "Exact ID within this account/reference signal scope."),
        ("requirement_page/requirement_page_size", "requirement versions", "Independent pagination; all applicable versions, including closed ones."),
        ("opportunity_id", "product headers and revisions", "Exact legacy product opportunity scope; excludes unrelated suggested-customer collection."),
        ("evaluation_states", "headers, revisions and suggestions", "Repeated relative stored evaluation classifications; lifecycle remains separate."),
        ("revision_page/revision_page_size", "retained snapshots", "Independent pagination, ordered by evaluation cutoff, recording time, then ID descending."),
        ("suggestion_page/suggestion_page_size", "stored suggested customers", "Independent pagination; no new Pathfinder evaluation or broadened evidence access."),
    ]
    return t.TrajectoryMetadataResponse(**data.reference, coverage=coverage(data, timeline),
        event_kinds=[t.TimelineKindMetadata(event_kind=kind, label=label, timestamp_meaning=meaning,
            applicable_count=totals[kind]) for kind, (label, meaning) in EVENTS.items()],
        evaluation_states=EVALUATION_STATES, limits=LIMITS,
        filters=[t.TemporalFilterMetadata(parameter=param, applies_to=applies, interpretation=note) for param, applies, note in definitions],
        graph_api=f"/api/companies/{data.c.id}/graph",
        graph_note="Use the existing graph endpoints with this exact as_of. Returned graph references were checked against its permitted root-connected projection. Revisions have no graph record and return no invented graph reference.",
        evidence_api=f"/api/companies/{data.c.id}/evidence",
        evidence_note="Only inspectable decimal-string IDs are offered. Pass evidence_id and the same as_of to the existing scoped/redacted evidence endpoint. Its numeric response contract retains JavaScript safe-integer limitations. Unavailable IDs are never disclosed.",
        limitations=LIMITATIONS)
