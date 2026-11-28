"""Chronological public projections of real stored records, not synthetic events."""

from fastapi import HTTPException

from ..schemas import trajectory as t
from .account_context import page_of
from .graph_semantics import RELATIONSHIPS
from .trajectory_context import EVENTS, LIMITS, date, timing
from .trajectory_opportunities import headers, revisions


def items(data):
    c = data.c
    result = []

    def add(kind, namespace, identifier, entity_kind, title, occurred, times, details,
            section, evidence, graph=None, nature="observed", status=None, confidence=None,
            confidence_basis=None, source=None):
        occurred = date(occurred)
        if occurred is None or occurred > c.time:
            return
        if len(result) >= LIMITS.maximum_timeline_items:
            raise HTTPException(503, "Account trajectory exceeds the supported timeline work budget")
        result.append(t.TimelineItem(id=f"timeline:{namespace}:{identifier}", event_kind=kind,
            title=title, entity=t.EntityReference(kind=entity_kind, id=str(identifier)),
            occurred_at=occurred, timestamp_meaning=EVENTS[kind][1], times=times, nature=nature,
            stored_status=status, confidence=confidence, confidence_basis=confidence_basis,
            verification_status=data.verification(evidence), source=source, evidence=evidence,
            graph=graph, workspace_section=section, details=details))

    for row in c.orders:
        add("purchase", "order", row.id, "orders", f"Order {row.order_number}", row.order_date,
            t.EventTimes(business_event_at=row.order_date, observed_at=row.observed_at),
            t.PurchaseEventDetails(order_number=row.order_number, total_paise=str(row.total_paise),
                currency=row.currency, seller_company_id=str(row.seller_company_id) if row.seller_company_id is not None else None),
            "purchases", data.entity_evidence(row.id), data.graph(node=row.id), status=row.status,
            source=data.source(row.source_id))
    for row in c.sessions:
        add("session_started", "session", row.id, "sessions", f"Browsing session #{row.id}", row.started_at,
            t.EventTimes(started_at=row.started_at, ended_at=row.ended_at),
            t.SessionEventDetails(resolution_status=row.resolution_status), "activity",
            data.entity_evidence(row.id), data.graph(node=row.id), status=row.resolution_status,
            confidence=row.confidence, confidence_basis="session_resolution", source=data.source(row.source_id))
    sessions = {row.id: row for row in c.sessions}
    for row in c.events:
        session = sessions[row.session_id]
        product = data.product(row.product_id)
        title = EVENTS[row.event_type][0] + (f" · {product.name}" if product else "")
        add(row.event_type, "activity", row.id, "activity_events", title, row.event_time,
            t.EventTimes(business_event_at=row.event_time),
            t.ActivityEventDetails(event_type=row.event_type, product=product), "activity",
            data.entity_evidence(row.id), data.graph(node=row.id, edge=f"activity_product:{row.id}"),
            confidence=session.confidence, confidence_basis="session_resolution", source=data.source(session.source_id))
    for row in data.record_rows:
        link = c.links[row.id]
        add("source_record_observed", "source_record", row.id, "company_records",
            f"Source identity observation · {row.raw_name or row.id}", row.observed_at,
            t.EventTimes(observed_at=row.observed_at, imported_at=row.imported_at),
            t.SourceRecordEventDetails(link_confidence_status=link.confidence_status, link_method=link.method),
            "identity", data.entity_evidence(row.id), data.graph(node=row.id), source=data.source(row.source_id))
    for row in c.signals:
        times = t.EventTimes(published_at=row.published_at, discovered_at=row.discovered_at,
                            last_seen=row.last_seen, expires_at=row.expires_at)
        detail = t.SignalEventDetails(signal_type=row.signal_type, project_status=row.project_status,
                                     freshness=data.projection.signal_states[row.id])
        for kind, primary in (("signal_published", row.published_at), ("signal_discovered", row.discovered_at)):
            add(kind, kind, row.id, "business_signals", f"{EVENTS[kind][0]} · {row.title}", primary,
                times, detail, "signals", data.entity_evidence(row.id), data.graph(node=row.id),
                status=row.status, confidence=row.confidence, confidence_basis="record", source=data.source(row.source_id))
    for row in c.requirements:
        detail = t.RequirementEventDetails(signal_id=str(row.signal_id), category=row.category,
            extraction_method=row.extraction_method, relevance=row.relevance,
            version_active_at_reference=data.requirement_active(row))
        signal = next(signal for signal in c.signals if signal.id == row.signal_id)
        for kind, primary, namespace in (("requirement_version_started", row.valid_from, "requirement_start"),
                                         ("requirement_version_closed", row.valid_to, "requirement_end")):
            add(kind, namespace, row.id, "project_requirements", f"{row.category} requirement · {EVENTS[kind][0]}",
                primary, t.EventTimes(valid_from=row.valid_from, valid_to=row.valid_to), detail,
                "signals", data.evidence([row.evidence_id]), data.graph(node=row.id), nature="inferred",
                source=data.source(signal.source_id))
    for edge in data.projection.edges.values():
        if edge.origin != "stored_graph_edge":
            continue
        if edge.relationship_type == "SUGGESTED_CUSTOMER":
            evaluation = edge.recommendation
            if evaluation:
                add("suggested_customer_evaluation", "suggestion", int(edge.id.split(":")[1]), "graph_edges",
                    "Stored suggested-customer evaluation", evaluation.as_of,
                    t.EventTimes(evaluation_as_of=evaluation.as_of, recorded_at=evaluation.recorded_at,
                                 first_seen=edge.first_seen, last_seen=edge.last_seen, valid_to=edge.valid_to),
                    t.SuggestionEventDetails(evaluation_id=evaluation.evaluation_id, recommendation_id=evaluation.id,
                        source_node_id=edge.source, target_node_id=edge.target, score=evaluation.score,
                        rank=evaluation.rank, evaluation_state=edge.freshness_status or "unknown", evaluation_timing=timing(evaluation.as_of, c.time)),
                    "opportunities", data.edge_evidence(edge), data.graph(edge=edge.id), nature="inferred",
                    status=edge.status, confidence=edge.confidence, confidence_basis="stored_evaluation", source=edge.evidence_source)
            continue
        add("relationship_first_seen", "relationship", int(edge.id.split(":")[1]), "graph_edges",
            RELATIONSHIPS[edge.relationship_type][0], edge.first_seen,
            t.EventTimes(first_seen=edge.first_seen, last_seen=edge.last_seen, valid_to=edge.valid_to),
            t.RelationshipEventDetails(relationship_type=edge.relationship_type, source_node_id=edge.source,
                target_node_id=edge.target, relationship_kind=edge.relationship_kind,
                confidence_status=edge.confidence_status, temporal_state=edge.temporal_state,
                freshness_status=edge.freshness_status, eligible=edge.eligible),
            None, data.edge_evidence(edge), data.graph(edge=edge.id), nature=edge.relationship_nature,
            status=edge.status, confidence=edge.confidence, confidence_basis="stored_relationship", source=edge.evidence_source)
    for row in headers(data):
        add("opportunity_evaluation", "opportunity", int(row.id), "opportunities",
            f"Stored product evaluation · {row.product.name}", row.evaluation_as_of,
            t.EventTimes(evaluation_as_of=row.evaluation_as_of, generated_at=row.generated_at),
            t.EvaluationEventDetails(product=row.product, score=row.score, evaluation_state=row.evaluation_state, evaluation_timing=row.evaluation_timing),
            "opportunities", row.evidence, row.graph, nature="inferred", status=row.stored_status,
            confidence=row.confidence, confidence_basis="stored_evaluation")
    for row in revisions(data):
        add("opportunity_revision", "revision", int(row.id), "opportunity_revisions",
            f"Retained opportunity snapshot · {row.product.name if row.product else 'historical product unavailable'}", row.recorded_at,
            t.EventTimes(recorded_at=row.recorded_at, generated_at=row.generated_at, evaluation_as_of=row.evaluation_as_of),
            t.RevisionEventDetails(opportunity_id=row.opportunity_id, product=row.product, score=row.score,
                                  evaluation_state=row.evaluation_state, evaluation_timing=row.evaluation_timing),
            "opportunities", row.evidence, nature="inferred", status=row.stored_status,
            confidence=row.confidence, confidence_basis="stored_evaluation")
    result.sort(key=lambda item: (item.event_kind, item.id))
    result.sort(key=lambda item: item.occurred_at, reverse=True)
    return result


def timeline(data, page=1, page_size=20, from_time=None, to_time=None, event_kinds=()):
    lower, upper = date(from_time), date(to_time) if to_time is not None else data.c.time
    if upper > data.c.time:
        raise HTTPException(422, "Timeline to must not be after as_of")
    if lower is not None and lower > upper:
        raise HTTPException(422, "Timeline from must not be after to")
    selected = [item for item in items(data) if (lower is None or item.occurred_at >= lower)
        and item.occurred_at <= upper and (not event_kinds or item.event_kind in event_kinds)]
    return t.TimelineResponse(**data.reference, timeline=page_of(selected, page, page_size),
        applied_filters=t.TimelineFilters(from_time=lower, to_time=upper, event_kinds=sorted(set(event_kinds))))
