"""Real stored temporal records; exceptional fixtures only modify isolated copies."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import NullPool

from app.config import Settings
from app.main import create_app
from app.schemas import trajectory as t

REFERENCE = "2026-11-28T00:00:00Z"
BASE = "/api/companies/{cid}/trajectory"
SECTIONS = ["", "/timeline", "/signals", "/opportunities", "/metadata"]
MODELS = [t.TrajectoryOverviewResponse, t.TimelineResponse, t.SignalLifecycleResponse,
          t.OpportunityEvolutionResponse, t.TrajectoryMetadataResponse]


def get(client, suffix="", cid=1, **params):
    return client.get(BASE.format(cid=cid) + suffix, params={"as_of": REFERENCE, **params})


def read(client, suffix="", cid=1, **params):
    result = get(client, suffix, cid, **params)
    assert result.status_code == 200, result.text
    return result.json()


def all_timeline(client, cid=1, **params):
    first = read(client, "/timeline", cid, page_size=100, **params)["timeline"]
    return [*first["items"], *(item for page in range(2, first["total_pages"] + 1)
        for item in read(client, "/timeline", cid, page=page, page_size=100, **params)["timeline"]["items"])]


def references(value, evidence=None, nodes=None, edges=None):
    evidence, nodes, edges = (set() if part is None else part for part in (evidence, nodes, edges))
    if isinstance(value, dict):
        evidence.update(value.get("evidence_ids", []))
        if "evidence_id" in value:
            evidence.add(value["evidence_id"])
        if value.get("node_id"):
            nodes.add(value["node_id"])
        if value.get("edge_id"):
            edges.add(value["edge_id"])
        for item in value.values():
            references(item, evidence, nodes, edges)
    elif isinstance(value, list):
        for item in value:
            references(item, evidence, nodes, edges)
    return evidence, nodes, edges


@pytest.mark.parametrize("suffix,model", list(zip(SECTIONS, MODELS)))
def test_typed_endpoints_reference_and_additive_schema(client, suffix, model):
    data = read(client, suffix)
    model.model_validate(data)
    assert data["company_id"] == "1" and data["as_of"] == REFERENCE
    assert data["reference_mode"] == "explicit"
    assert "not a historical identity snapshot" in data["identity_semantics"]
    assert "not an as-known-then" in data["temporal_semantics"]
    route = client.get("/openapi.json").json()["paths"][BASE.format(cid="{company_id}") + suffix]
    assert set(route) == {"get"}
    assert {"200", "404", "422", "503"} <= route["get"]["responses"].keys()


@pytest.mark.parametrize("suffix", SECTIONS)
@pytest.mark.parametrize("cid,status", [(0, 422), ("bad", 422), (9223372036854775808, 422), (99999999, 404)])
def test_missing_and_malformed_company(client, suffix, cid, status):
    assert get(client, suffix, cid).status_code == status


@pytest.mark.parametrize("suffix", SECTIONS)
@pytest.mark.parametrize("reference", ["not-a-date", "2026-11-28T00:00:00", "1989-12-31T23:59:59Z", "2101-01-01T00:00:00Z"])
def test_invalid_or_out_of_bounds_reference(client, suffix, reference):
    response = get(client, suffix, as_of=reference)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], (str, list))


def test_precedence_offsets_and_current_reference(database_path):
    with TestClient(create_app(Settings(database_path, reference_time="2026-11-26T05:30:00+05:30"))) as client:
        configured = client.get(BASE.format(cid=1)).json()
        assert configured["as_of"] == "2026-11-26T00:00:00Z" and configured["reference_mode"] == "configured"
        for suffix in SECTIONS:
            assert read(client, suffix) == read(client, suffix, as_of="2026-11-28T05:30:00+05:30")
    with TestClient(create_app(Settings(database_path))) as client:
        before = datetime.now(timezone.utc).replace(microsecond=0)
        data = client.get(BASE.format(cid=1) + "/metadata").json()
        assert before <= datetime.fromisoformat(data["as_of"]) <= datetime.now(timezone.utc)
        assert data["reference_mode"] == "current"


def test_actual_timeline_ids_order_and_timestamp_meanings(client, database_path):
    items = all_timeline(client)
    assert len(items) == 126 and len({item["id"] for item in items}) == 126
    dates = [datetime.fromisoformat(item["occurred_at"]) for item in items]
    assert dates == sorted(dates, reverse=True)
    for moment in set(dates):
        group = [(item["event_kind"], item["id"]) for item in items if datetime.fromisoformat(item["occurred_at"]) == moment]
        assert group == sorted(group)
    purchases = [item for item in items if item["event_kind"] == "purchase"]
    with sqlite3.connect(database_path) as connection:
        actual = connection.execute("select o.id,o.order_date,o.observed_at,o.total_paise from orders o join record_links l on l.record_id=o.record_id where l.company_id=1").fetchall()
    assert {item["entity"]["id"] for item in purchases} == {str(row[0]) for row in actual}
    for identifier, occurred, observed, amount in actual:
        item = next(item for item in purchases if item["entity"]["id"] == str(identifier))
        assert item["id"] == f"timeline:order:{identifier}"
        assert datetime.fromisoformat(item["occurred_at"]) == datetime.fromisoformat(occurred)
        assert datetime.fromisoformat(item["times"]["observed_at"]) == datetime.fromisoformat(observed)
        assert item["timestamp_meaning"] == "order_date"
        assert item["details"]["total_paise"] == str(amount)
        assert item["confidence"] is None
    sources = [item for item in items if item["event_kind"] == "source_record_observed"]
    assert sources and all(item["times"]["imported_at"] for item in sources)
    revisions = [item for item in items if item["event_kind"] == "opportunity_revision"]
    assert len(revisions) == 19
    assert all(item["timestamp_meaning"] == "recorded_at" and item["graph"] is None for item in revisions)


def test_timeline_filters_pagination_inclusive_ranges_and_null_product(client):
    all_items = all_timeline(client)
    first = read(client, "/timeline", page_size=1)["timeline"]
    second = read(client, "/timeline", page=2, page_size=1)["timeline"]
    assert first["total"] == second["total"] == len(all_items)
    assert first["items"][0]["id"] != second["items"][0]["id"]
    assert read(client, "/timeline", page=2147483647)["timeline"]["items"] == []
    moment = first["items"][0]["occurred_at"]
    same = read(client, "/timeline", **{"from": moment, "to": moment}, page_size=100)["timeline"]
    assert same["total"] > 0 and all(item["occurred_at"] == moment for item in same["items"])
    selected = read(client, "/timeline", event_kinds=["purchase", "quote_request"], page_size=100)["timeline"]
    assert selected["total"] == sum(item["event_kind"] in ("purchase", "quote_request") for item in all_items)
    assert all(item["event_kind"] in ("purchase", "quote_request") for item in selected["items"])
    searches = read(client, "/timeline", event_kinds=["search"], page_size=100)["timeline"]["items"]
    assert searches and all(item["details"]["event_type"] == "search" for item in searches)
    assert all(item["confidence_basis"] == "session_resolution" for item in searches)


@pytest.mark.parametrize("params", [
    {"page": 0}, {"page": "bad"}, {"page_size": 101}, {"page_size": 0},
    {"event_kinds": "forecast_order"}, {"from": "bad"}, {"to": "2026-11-28T00:00:00"},
    {"from": "2026-11-27T00:00:00Z", "to": "2026-11-26T00:00:00Z"},
    {"to": "2027-01-01T00:00:00Z"}, {"event_kinds": ["purchase"] * 18}, {"not_a_filter": "value"},
])
def test_timeline_invalid_queries(client, params):
    assert get(client, "/timeline", **params).status_code == 422


@pytest.mark.parametrize("suffix,params", [
    ("", {"recent_days": 0}), ("", {"recent_days": 366}), ("", {"recent_days": "bad"}),
    ("/signals", {"requirement_page": 0}), ("/signals", {"requirement_page_size": 101}),
    ("/opportunities", {"revision_page": 0}), ("/opportunities", {"revision_page_size": 101}),
    ("/opportunities", {"suggestion_page": 0}), ("/opportunities", {"suggestion_page_size": 101}),
    ("/opportunities", {"evaluation_states": "certain_purchase"}),
    ("/metadata", {"page": 1}), ("/signals", {"signal_id": -1}),
])
def test_other_invalid_queries(client, suffix, params):
    assert get(client, suffix, **params).status_code == 422


def test_repeated_scalar_is_rejected(client):
    response = client.get(BASE.format(cid=1) + "/timeline", params=[("as_of", REFERENCE), ("page", "1"), ("page", "2")])
    assert response.status_code == 422


def test_historical_cutoff_empty_history_and_date_ranges(client):
    for suffix in SECTIONS:
        data = read(client, suffix, as_of="2000-01-01T00:00:00Z")
        assert data["as_of"] == "2000-01-01T00:00:00Z"
    overview = read(client, as_of="2000-01-01T00:00:00Z")
    assert overview["past"]["purchases"]["completed_value_paise"] == "0"
    assert overview["past"]["activity"]["event_count"] == 0
    assert overview["past"]["timeline_item_count"] == 0
    assert overview["coverage"]["observed_event_time_range"] == {"minimum": None, "maximum": None}
    assert overview["future"]["stored_product_opportunity_count"] == 5
    early = all_timeline(client, as_of="2026-11-26T00:00:00Z")
    assert not any(item["event_kind"] == "opportunity_revision" for item in early)
    assert all(datetime.fromisoformat(item["occurred_at"]) <= datetime(2026, 11, 26, tzinfo=timezone.utc) for item in early)
    assert not read(client, "/signals", as_of="2026-11-20T00:00:00Z")["signals"]["items"]


def test_overview_complete_totals_recent_window_and_conflicting_signal(client):
    result = read(client)
    assert result["past"]["purchases"]["completed_value_paise"] == "9315000"
    assert result["past"]["purchases"]["completed_order_count"] == 3
    assert result["past"]["activity"]["event_count"] == 12
    assert result["present"]["eligible_signal_count"] == 1
    assert result["present"]["signal_freshness_counts"] == [{"state": "active", "count": 1}, {"state": "conflicting", "count": 1}]
    assert result["future"]["stored_revision_count"] == 19
    assert read(client, recent_days=1)["present"]["recent_activity"]["summary"]["event_count"] == 0
    assert read(client, recent_days=365)["present"]["recent_activity"]["summary"]["event_count"] == 12
    signal = next(item for item in read(client, "/signals")["signals"]["items"] if item["stored_status"] == "conflicting")
    assert signal["freshness"]["eligible"] is False
    assert signal["lifecycle_transition_history_available"] is False
    assert signal["freshness"]["effective_weight"] > 0
    assert signal["published_at"] != signal["discovered_at"]


@pytest.mark.parametrize("reference,expected", [("2027-03-01T00:00:00Z", "stale"), ("2027-12-01T00:00:00Z", "expired")])
def test_existing_freshness_policies_at_later_references(client, reference, expected):
    data = read(client, "/signals", as_of=reference)
    assert data["signals"]["items"]
    assert {item["freshness"]["effective_status"] for item in data["signals"]["items"]} == {expected}
    assert all(item["freshness"]["eligible"] is False for item in data["signals"]["items"])


def test_real_revision_evaluation_and_recording_chronologies(client):
    result = read(client, "/opportunities", page_size=1, revision_page_size=100)
    assert result["opportunities"]["total"] == 5 and len(result["opportunities"]["items"]) == 1
    revisions = result["revisions"]["items"]
    assert len(revisions) == 19
    keys = [(item["evaluation_as_of"], item["recorded_at"], int(item["id"])) for item in revisions]
    assert keys == sorted(keys, reverse=True)
    same = [item for item in revisions if item["opportunity_id"] == "1"]
    assert len(same) == 4 and len({item["evaluation_as_of"] for item in same}) == 1
    assert len({item["recorded_at"] for item in same}) > 1
    assert all(item["supplier_company_id"] is None and item["supplier_scope"] == "legacy_single_supplier_unattributed" for item in same)
    selected = read(client, "/opportunities", opportunity_id=1)
    assert selected["opportunities"]["total"] == 1 and selected["revisions"]["total"] == 4
    early = read(client, "/opportunities", as_of="2026-11-20T00:00:00Z")
    assert all(item["evaluation_state"] == "future_evaluation" and item["evaluation_timing"] == "after_reference" for item in early["opportunities"]["items"])
    assert all(item["recorded_after_reference"] for item in early["revisions"]["items"])
    assert not read(client, "/opportunities", evaluation_states="inactive")["opportunities"]["items"]


def test_supplier_stored_suggestions_and_unavailable_provenance(client):
    response = read(client, "/opportunities", cid=677, suggestion_page_size=1)
    assert response["suggested_customers"]["total"] == 30
    relation = response["suggested_customers"]["items"][0]["relationship"]
    assert relation["relationship_type"] == "SUGGESTED_CUSTOMER" and relation["relationship_nature"] == "inferred"
    assert relation["evidence_ids"] == [] and relation["unavailable_evidence_count"] == 1
    assert relation["explanation"] is None
    assert relation["recommendation"]["evaluation_id"] in ("1", "2", "3")
    overview = read(client, cid=677)
    assert overview["past"]["purchases"]["order_count"] == 0
    assert overview["future"]["stored_suggested_customer_count"] == 30
    torquevale = read(client, cid=13)
    assert torquevale["past"]["purchases"]["completed_value_paise"] == "5940000"
    assert torquevale["past"]["activity"]["event_count"] == 12


def test_every_offered_evidence_and_graph_reference_resolves(client):
    payloads = [read(client), all_timeline(client), read(client, "/signals"), read(client, "/opportunities", revision_page_size=100)]
    evidence, nodes, edges = references(payloads)
    assert evidence and nodes and edges
    redacted = False
    for identifier in evidence:
        assert isinstance(identifier, str) and identifier.isdecimal()
        result = client.get("/api/companies/1/evidence", params={"as_of": REFERENCE, "evidence_id": identifier})
        assert result.status_code == 200
        item = result.json()["evidence"]["items"][0]
        assert str(item["id"]) == identifier
        if item["redacted"]:
            redacted = True
            assert item["value"] is None and item["explanation"] is None
    assert redacted
    for kind, identifiers in (("nodes", nodes), ("edges", edges)):
        for identifier in identifiers:
            result = client.get(f"/api/companies/1/graph/{kind}/{identifier}", params={"as_of": REFERENCE})
            assert result.status_code == 200, (identifier, result.text)


def test_closed_requirement_versions_only_use_persisted_dates(client, database_path):
    with sqlite3.connect(database_path) as connection:
        connection.execute("update project_requirements set valid_to='2026-11-25T00:00:00+00:00' where id=655")
        connection.execute("insert into entities(id,kind,created_at) values(9007199254740995,'project_requirements','2026-11-25T00:00:00+00:00')")
        connection.execute("insert into project_requirements(id,signal_id,category,requirement_text,extraction_method,content_hash,relevance,evidence_id,valid_from) select 9007199254740995,signal_id,category,requirement_text,extraction_method,'isolated-version',relevance,evidence_id,'2026-11-25T00:00:00+00:00' from project_requirements where id=655")
    versions = read(client, "/signals")["requirements"]["items"]
    old = next(item for item in versions if item["id"] == "655")
    new = next(item for item in versions if item["id"] == "9007199254740995")
    assert old["closed_in_latest_store"] and not old["version_active_at_reference"]
    assert all(not match["eligible"] for match in old["matches"])
    assert new["version_active_at_reference"] and new["graph"] is None
    closed = read(client, "/timeline", event_kinds="requirement_version_closed")["timeline"]["items"]
    assert len(closed) == 1 and closed[0]["entity"]["id"] == "655"
    earlier = read(client, "/signals", as_of="2026-11-24T00:00:00Z")["requirements"]["items"]
    assert next(item for item in earlier if item["id"] == "655")["version_active_at_reference"]


def test_mixed_currencies_null_seller_and_lossless_large_amounts(client, database_path):
    with sqlite3.connect(database_path) as connection:
        connection.execute("update orders set total_paise=9223372036854775807 where id=158")
        connection.execute("update orders set currency='USD',seller_company_id=null where id=159")
    data = read(client)
    assert data["past"]["purchases"]["completed_value_paise"] is None
    buckets = data["past"]["purchases"]["by_supplier_and_currency"]
    assert any(item["currency"] == "USD" and item["seller_company_id"] is None for item in buckets)
    orders = read(client, "/timeline", event_kinds="purchase")["timeline"]["items"]
    assert next(item for item in orders if item["entity"]["id"] == "158")["details"]["total_paise"] == "9223372036854775807"


def test_snapshot_nulls_extra_private_fields_and_inactive_future_are_independent(client, database_path):
    payload = {"score": None, "confidence": None, "status": None, "is_product_gap": False,
               "raw_payload": {"password": "PRIVATE-CANARY"}, "generated_at": "invalid", "components": {"project": None}}
    with sqlite3.connect(database_path) as connection:
        connection.execute("update opportunity_revisions set payload=? where id=1", (json.dumps(payload),))
        connection.execute("update opportunities set status='inactive',as_of='2027-01-01T00:00:00+00:00' where id=1")
    result = read(client, "/opportunities", revision_page_size=100)
    row = next(item for item in result["revisions"]["items"] if item["id"] == "1")
    assert row["score"] is None and row["confidence"] is None and row["generated_at"] is None
    assert row["is_product_gap"] is False and row["evaluation_state"] == "unknown"
    assert row["reasons"] is None and row["reasons_omitted"] is None
    assert "PRIVATE-CANARY" not in json.dumps(result)
    header = next(item for item in result["opportunities"]["items"] if item["id"] == "1")
    assert header["evaluation_state"] == "inactive" and header["evaluation_timing"] == "after_reference"


def test_nullable_product_and_zero_snapshot_weights_remain_distinct(client, database_path):
    with sqlite3.connect(database_path) as connection:
        connection.execute("update activity_events set product_id=null where id=231")
        connection.execute("update opportunity_revisions set payload=? where id=1",
                           (json.dumps({"score": 0, "confidence": 0, "status": "inferred", "reasons": [], "components": {"project": 0}}),))
    events = read(client, "/timeline", event_kinds="search")["timeline"]["items"]
    assert next(item for item in events if item["entity"]["id"] == "231")["details"]["product"] is None
    snapshots = read(client, "/opportunities", revision_page_size=100)["revisions"]["items"]
    row = next(item for item in snapshots if item["id"] == "1")
    assert row["score"] == 0 and row["confidence"] == 0
    assert row["components"]["project"] == 0 and row["components"]["history"] is None
    assert row["reasons"] == []


def test_collection_budget_does_not_silently_return_partial_history(client, database_path):
    with sqlite3.connect(database_path) as connection:
        connection.executemany("insert into opportunity_revisions(opportunity_id,as_of,recorded_at,fingerprint,payload) values(1,'2026-11-26T00:00:00+00:00','2026-11-27T00:00:00+00:00',?,?)",
            [(f"isolated-budget-{i}", "{}") for i in range(1001)])
    result = get(client, "/timeline")
    assert result.status_code == 503 and "budget" in result.json()["detail"]


def test_page_collections_are_independent_and_fixed_reference_graph_links_agree(client):
    first = read(client, "/signals", page_size=1, requirement_page_size=1)
    second = read(client, "/signals", page_size=1, requirement_page=2, requirement_page_size=1)
    assert first["signals"] == second["signals"]
    assert first["requirements"]["items"][0]["id"] != second["requirements"]["items"][0]["id"]
    for reference in ("2000-01-01T00:00:00Z", "2026-11-26T00:00:00Z"):
        data = read(client, "/opportunities", as_of=reference)
        for item in data["opportunities"]["items"]:
            edge_id = item["graph"]["edge_id"]
            response = client.get(f"/api/companies/1/graph/edges/{edge_id}", params={"as_of": reference})
            assert response.status_code == 200
            assert response.json()["edge"]["freshness_status"] == item["evaluation_state"]


def test_unavailable_snapshot_evidence_does_not_disclose_identifiers(client, database_path):
    private = 9223372036854775805
    with sqlite3.connect(database_path) as connection:
        connection.execute("update opportunity_revisions set as_of='2027-01-01T00:00:00+00:00',payload=? where id=1",
                           (json.dumps({"status": "inferred", "evidence": [{"evidence_id": private}]}),))
    result = read(client, "/opportunities", revision_page_size=100)
    row = next(item for item in result["revisions"]["items"] if item["id"] == "1")
    assert row["evidence"]["unavailable_count"] == 1 and row["evidence"]["evidence_ids"] == []
    assert str(private) not in json.dumps(result)


def test_historical_product_identity_is_not_reconstructed_from_current_header(client, database_path):
    with sqlite3.connect(database_path) as connection:
        connection.execute("update opportunity_revisions set payload=? where id=1",
                           (json.dumps({"product_id": 9223372036854775805, "status": "inferred"}),))
    data = read(client, "/opportunities", revision_page_size=100)
    row = next(item for item in data["revisions"]["items"] if item["id"] == "1")
    assert row["product"] is None and row["current_product"]["id"] == "97"
    assert "9223372036854775805" not in json.dumps(data)
    timeline = read(client, "/timeline", event_kinds="opportunity_revision", page_size=100)["timeline"]["items"]
    item = next(item for item in timeline if item["entity"]["id"] == "1")
    assert item["details"]["product"] is None and "unavailable" in item["title"]


@pytest.mark.parametrize("suffix", SECTIONS)
def test_large_company_ids_and_sparse_empty_data(client, database_path, suffix):
    identifier = 9223372036854775806
    with sqlite3.connect(database_path) as connection:
        connection.execute("insert into entities(id,kind,created_at) values(?,'companies','2026-11-26T00:00:00+00:00')", (identifier,))
        connection.execute("insert into companies(id,legal_name,normalized_name,status,identity_confidence,verification_status,updated_at) values(?,'Isolated sparse company','isolatedsparse','active',0.5,'synthetic','2026-11-26T00:00:00+00:00')", (identifier,))
    result = read(client, suffix, cid=identifier)
    assert result["company_id"] == str(identifier)


@pytest.mark.parametrize("suffix,params", [("/signals", {"signal_id": 633}), ("/opportunities", {"opportunity_id": 12})])
def test_items_of_other_accounts_are_not_accessible(client, suffix, params):
    response = get(client, suffix, **params)
    assert response.status_code == 404 and "this account context" in response.json()["detail"]


@pytest.mark.parametrize("suffix", SECTIONS)
def test_database_unavailability_is_not_an_empty_response(client, database_path, suffix):
    with sqlite3.connect(database_path) as connection:
        connection.execute("drop table opportunity_revisions")
    response = get(client, suffix)
    assert response.status_code == 503 and response.json() == {"detail": "Database unavailable"}


@pytest.mark.parametrize("extra", ["X" * 65000, "₹" * 23000])
def test_payload_work_budget_is_checked_before_materializing_json(client, database_path, extra):
    with sqlite3.connect(database_path) as connection:
        connection.execute("update opportunity_revisions set payload=? where id=1", (json.dumps({"private": extra}, ensure_ascii=False),))
    result = get(client)
    assert result.status_code == 503 and "payload budget" in result.json()["detail"]
    assert extra[:100] not in result.text


def test_readonly_session_enforcement_connection_closure_and_no_mutation_calls(client, monkeypatch):
    from nextrace import analytics, db, graph, identity, pathfinder, projects, provenance, temporal
    from sqlalchemy.orm import Session
    def forbidden(*args, **kwargs):
        raise AssertionError("A mutation/generation function must never run")
    for module, names in [(analytics, ["refresh_opportunities"]), (db, ["connect", "add_entity"]),
        (graph, ["materialize", "review_relationship"]), (identity, ["resolve", "review_match", "revalidate_changed_records"]),
        (pathfinder, ["evaluate_request", "create_request", "next_need_for_business"]),
        (projects, ["sync_project_requirements", "link_graph"]), (provenance, ["observe", "snapshot_opportunity"]),
        (temporal, ["update_company_profile", "set_source_status"])]:
        for name in names:
            monkeypatch.setattr(module, name, forbidden)
    monkeypatch.setattr(Session, "flush", forbidden)
    engine = client.app.state.engine
    assert isinstance(engine.pool, NullPool)
    opened, closed, statements = [], [], []
    event.listen(engine, "connect", lambda *args: opened.append(1))
    event.listen(engine, "close", lambda *args: closed.append(1))
    event.listen(engine, "before_cursor_execute", lambda connection, cursor, statement, *args: statements.append(statement))
    for suffix in SECTIONS:
        assert get(client, suffix).status_code == 200
    assert len(opened) == len(closed) == 5
    assert all(statement.lstrip().upper().startswith(("SELECT", "PRAGMA")) for statement in statements)
    with engine.connect() as connection:
        assert connection.exec_driver_sql("pragma query_only").scalar_one() == 1
        assert connection.exec_driver_sql("pragma foreign_keys").scalar_one() == 1
        with pytest.raises(OperationalError):
            connection.exec_driver_sql("update companies set legal_name='forbidden' where id=1")


def test_concurrent_fixed_reference_reads_are_deterministic(client):
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: read(client, "/timeline", page_size=3), range(8)))
    assert all(result == results[0] for result in results)


def test_metadata_ranges_supported_types_and_no_fabricated_profile_events(client):
    data = read(client, "/metadata")
    timeline = all_timeline(client)
    assert sum(item["applicable_count"] for item in data["event_kinds"]) == len(timeline)
    assert len(data["event_kinds"]) == 17
    assert data["coverage"]["timeline_primary_time_range"]["minimum"] == timeline[-1]["occurred_at"]
    assert data["coverage"]["timeline_primary_time_range"]["maximum"] == timeline[0]["occurred_at"]
    assert data["as_known_then_reconstruction"] is False and data["comparison_supported"] is False
    assert "profile_changed" not in {item["event_kind"] for item in data["event_kinds"]}
    assert not any(name in json.dumps(timeline) for name in ["device_identifier", "source_ip", "user_agent", "raw_payload", "work_email"])
