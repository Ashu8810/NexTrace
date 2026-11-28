"""Public views of persisted headers and snapshots; never recompute rankings."""

from collections import Counter

from fastapi import HTTPException

from ..schemas import trajectory as t
from .account_context import page_of
from .trajectory_context import components, date, descending, number, reason_preview, state, text, timing


def snapshot(row):
    return row.payload if isinstance(row.payload, dict) else {}


def evidence_ids(payload):
    result = set()
    for link in payload.get("evidence", []) if isinstance(payload.get("evidence"), list) else []:
        value = link.get("evidence_id") if isinstance(link, dict) else None
        if type(value) is int and 1 <= value <= 9_223_372_036_854_775_807:
            result.add(value)
    return result


def stored_action(value):
    if value is None:
        return None
    if isinstance(value, dict):
        identifier, action, status = value.get("id"), value.get("action"), value.get("status")
    else:
        identifier, action, status = value.id, value.action, value.status
    if type(identifier) is not int or identifier < 1 or not isinstance(action, str) or not isinstance(status, str):
        return None
    return t.StoredAction(id=str(identifier), action=action, status=status)


def headers(data):
    counts = Counter(row.opportunity_id for row in data.revisions)
    result = []
    for row in data.c.opportunities:
        reasons, omitted = reason_preview(row.reasons)
        result.append(t.OpportunityEvolutionItem(id=str(row.id), product=data.product(row.product_id),
            evaluation_as_of=row.as_of, generated_at=row.generated_at,
            generated_after_reference=date(row.generated_at) > data.c.time, score=row.score,
            confidence=row.confidence, category=row.category, stored_status=row.status,
            evaluation_state=state(row.as_of, data.c.cutoff, row.status), evaluation_timing=timing(row.as_of, data.c.time), is_product_gap=row.is_product_gap,
            reasons=reasons, reasons_omitted=omitted, components=components(row.components),
            sales_action=stored_action(data.actions.get(row.id)), evidence=data.evidence(data.opportunity_links[row.id]),
            revision_count=counts[row.id], graph=data.graph(edge=f"opportunity:{row.id}")))
    return descending(result, lambda item: item.evaluation_as_of, lambda item: int(item.id))


def revisions(data):
    owners = {row.id: row for row in data.c.opportunities}
    result = []
    for row in data.revisions:
        payload = snapshot(row)
        product_id = payload.get("product_id")
        entry = data.projection.rows.get(product_id) if type(product_id) is int else None
        historical_product = data.product(product_id) if entry and entry[0] == "products" else None
        reasons, omitted = reason_preview(payload.get("reasons"))
        raw_generated = text(payload.get("generated_at"))
        generated = None
        if raw_generated:
            try:
                generated = date(raw_generated)
            except HTTPException:
                # Old/heterogeneous optional payload fields stay unavailable.
                generated = None
        result.append(t.TrajectoryOpportunityRevision(id=str(row.id), opportunity_id=str(row.opportunity_id),
            product=historical_product, current_product=data.product(owners[row.opportunity_id].product_id), evaluation_as_of=row.as_of,
            recorded_at=row.recorded_at, recorded_after_reference=date(row.recorded_at) > data.c.time,
            generated_at=generated, score=number(payload.get("score"), 100), confidence=number(payload.get("confidence")),
            category=text(payload.get("category")), stored_status=text(payload.get("status")),
            evaluation_state=state(row.as_of, data.c.cutoff, text(payload.get("status"))), evaluation_timing=timing(row.as_of, data.c.time),
            is_product_gap=payload.get("is_product_gap") if type(payload.get("is_product_gap")) is bool else None,
            reasons=reasons if isinstance(payload.get("reasons"), list) else None, reasons_omitted=omitted if isinstance(payload.get("reasons"), list) else None, components=components(payload.get("components")),
            sales_action=stored_action(payload.get("action")), evidence=data.evidence(evidence_ids(payload))))
    return descending(result, lambda item: item.evaluation_as_of, lambda item: item.recorded_at, lambda item: int(item.id))


def suggestions(data):
    result = []
    for edge in data.suggestions:
        peer_id = int((edge.target if edge.source == f"entity:{data.c.id}" else edge.source).split(":")[1])
        kind, row = data.projection.rows[peer_id]
        if kind != "companies":
            raise HTTPException(503, "Stored trajectory suggestion cannot be read safely")
        result.append(t.SuggestedCustomerEvaluation(relationship=edge, related_company=data.company(row)))
    return descending(result, lambda item: date(item.relationship.recommendation.as_of) if item.relationship.recommendation else data.c.time,
                      lambda item: int(item.relationship.id.split(":")[1]))


def opportunities(data, page=1, page_size=20, revision_page=1, revision_page_size=20,
                  suggestion_page=1, suggestion_page_size=20, opportunity_id=None, evaluation_states=()):
    if opportunity_id is not None and opportunity_id not in {row.id for row in data.c.opportunities}:
        raise HTTPException(404, "Trajectory item not found in this account context")
    current, history, suggested = headers(data), revisions(data), suggestions(data)
    if opportunity_id is not None:
        current = [item for item in current if item.id == str(opportunity_id)]
        history = [item for item in history if item.opportunity_id == str(opportunity_id)]
        suggested = []
    if evaluation_states:
        current = [item for item in current if item.evaluation_state in evaluation_states]
        history = [item for item in history if item.evaluation_state in evaluation_states]
        suggested = [item for item in suggested if (item.relationship.freshness_status or "unknown") in evaluation_states]
    return t.OpportunityEvolutionResponse(**data.reference, opportunities=page_of(current, page, page_size),
        revisions=page_of(history, revision_page, revision_page_size),
        suggested_customers=page_of(suggested, suggestion_page, suggestion_page_size),
        opportunity_id=str(opportunity_id) if opportunity_id is not None else None,
        evaluation_states=sorted(set(evaluation_states)))
