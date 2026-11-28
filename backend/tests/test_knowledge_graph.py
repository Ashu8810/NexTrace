"""Live stored graphs plus isolated SQLite copies for exceptional cases."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone

import networkx as nx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.exc import OperationalError

from app.config import Settings
from app.main import create_app
from app.schemas import knowledge_graph as g
from app.services.graph_projection import GraphProjection

REFERENCE = "2026-11-28T00:00:00Z"
BASE = "/api/companies/{cid}/graph"


def get(client, suffix="", cid=1, **params):
    return client.get(BASE.format(cid=cid) + suffix, params={"as_of": REFERENCE, **params})


def graph(client, cid=1, **params):
    response = get(client, cid=cid, **params)
    assert response.status_code == 200, response.text
    g.GraphResponse.model_validate(response.json())
    return response.json()


def check_graph(data):
    nodes = {node["id"] for node in data["nodes"]}
    assert len(nodes) == data["returned_node_count"] == len(data["nodes"])
    assert len({edge["id"] for edge in data["edges"]}) == data["returned_edge_count"] == len(data["edges"])
    assert data["root_node_id"] in nodes
    assert len(nodes) <= data["max_nodes"]
    assert len(data["edges"]) <= data["max_edges"]
    view = nx.Graph()
    view.add_nodes_from(nodes)
    for edge in data["edges"]:
        assert edge["source"] in nodes and edge["target"] in nodes
        assert edge["directed"] is True
        view.add_edge(edge["source"], edge["target"])
    assert nx.is_connected(view)
    assert data["available_node_count"] - len(nodes) == data["truncation"]["nodes_omitted"]
    assert data["available_edge_count"] - len(data["edges"]) == data["truncation"]["edges_omitted"]


@pytest.mark.parametrize("cid", [1, 13, 89, 677])
def test_actual_root_stable_ids_determinism_and_valid_endpoints(client, cid):
    first = graph(client, cid, depth=3, max_nodes=200, max_edges=400)
    second = graph(client, cid, depth=3, max_nodes=200, max_edges=400)
    assert first == second
    assert first["company_id"] == str(cid)
    assert first["root_node_id"] == f"entity:{cid}"
    assert first["nodes"][0]["entity_kind"] == "companies"
    assert first["nodes"][0]["is_root"]
    assert first["metadata"]["graph_type"] == "MultiDiGraph"
    assert all(node["entity_id"].isdigit() for node in first["nodes"])
    check_graph(first)


def test_parallel_relationships_and_direction_remain_distinct(client):
    data = graph(client, depth=3, max_nodes=200, max_edges=400)
    routes = [edge for edge in data["edges"] if edge["relationship_type"] == "CUSTOMER_OF"]
    assert len(routes) == 3
    assert all(edge["source"] == "entity:1" and edge["target"] == "entity:677" for edge in routes)
    assert len({edge["id"] for edge in routes}) == 3
    assert len({tuple(edge["evidence_ids"]) for edge in routes}) == 3
    engagement = [edge for edge in data["edges"] if edge["source"] == "entity:1" and edge["target"] == "entity:100" and edge["relationship_type"] == "COMPANY_INTERESTED_IN_PRODUCT"]
    assert len(engagement) == 3


@pytest.mark.parametrize("params", [{"depth": 0}, {"depth": 4}, {"depth": "bad"},
    {"max_nodes": 0}, {"max_nodes": 201}, {"max_edges": 0}, {"max_edges": 401},
    {"node_types": "bogus"}, {"relationship_types": "CUSTOMER_OF_GUESSED"},
    {"relationship_natures": "fake"}, {"confidence_states": "conflicting"},
    {"min_confidence": -0.1}, {"min_confidence": 1.1}, {"min_confidence": "nan"},
    {"lifecycle_states": "nonexistent"}, {"freshness_states": "forever_fresh"},
    {"eligible": "bad"}, {"unknown_filter": "value"}, {"as_of": "2026-11-28T00:00:00"},
    {"as_of": "bad"}])
def test_invalid_filters_limits_and_times_are_not_unrestricted_graphs(client, params):
    response = get(client, **params)
    assert response.status_code == 422
    g.GraphValidationError.model_validate(response.json())


@pytest.mark.parametrize("cid, status", [(0, 422), ("bad", 422), (9223372036854775808, 422), (99999999, 404)])
@pytest.mark.parametrize("suffix", ["", "/metadata", "/nodes/entity:1", "/edges/edge:1", "/nodes/entity:1/neighbors"])
def test_company_errors_on_every_route(client, cid, status, suffix):
    assert get(client, suffix, cid=cid).status_code == status


@pytest.mark.parametrize("params", [{"max_nodes": 1}, {"max_nodes": 3}, {"max_edges": 1},
    {"max_nodes": 200, "max_edges": 2}, {"max_nodes": 4, "max_edges": 3}])
def test_limits_truncation_and_connecting_paths(client, params):
    data = graph(client, depth=3, **params)
    check_graph(data)
    assert data["truncation"]["has_more"]
    assert data["truncation"]["nodes_omitted"] > 0 or data["truncation"]["edges_omitted"] > 0
    assert data["truncation"]["node_limit_reached"] or data["truncation"]["edge_limit_reached"]


def test_depth_and_expansion_are_bounded_and_merge_stably(client):
    first = graph(client)
    deeper = graph(client, depth=3, max_nodes=200, max_edges=400)
    assert first["returned_node_count"] < deeper["returned_node_count"]
    assert first["truncation"]["depth_limited"]
    expanded_response = get(client, "/nodes/entity:630/neighbors", depth=2)
    assert expanded_response.status_code == 200
    expanded = expanded_response.json()
    assert expanded == get(client, "/nodes/entity:630/neighbors", depth=2).json()
    assert expanded["center_node_id"] == "entity:630"
    check_graph(expanded)
    merged = {node["id"]: node for node in [*first["nodes"], *expanded["nodes"]]}
    assert len(merged) == len({node["id"] for node in first["nodes"]} | {node["id"] for node in expanded["nodes"]})
    assert any(node["entity_kind"] == "project_requirements" for node in expanded["nodes"])
    assert get(client, "/nodes/entity:630/neighbors", max_nodes=1).status_code == 422


def test_filters_apply_before_traversal_with_root_retention(client):
    for params in [{"node_types": "products"}, {"relationship_types": "COMPANY_PLACED_ORDER"},
                   {"relationship_natures": "inferred"}, {"confidence_states": "uncertain"},
                   {"lifecycle_states": "inferred"}, {"eligible": False}, {"freshness_states": "conflicting"}]:
        data = graph(client, depth=3, max_nodes=200, max_edges=400, **params)
        check_graph(data)
    products = graph(client, node_types="products")
    assert {node["entity_kind"] for node in products["nodes"]} == {"products", "companies"}
    orders = graph(client, relationship_types="COMPANY_PLACED_ORDER", depth=3)
    assert len(orders["edges"]) == 3
    assert all(edge["relationship_type"] == "COMPANY_PLACED_ORDER" for edge in orders["edges"])
    isolated = graph(client, min_confidence=1)
    assert len(isolated["nodes"]) == 1 and not isolated["edges"]
    assert get(client, "/nodes/entity:630/neighbors", node_types="products").status_code == 422


def test_repeated_filters_are_a_union_and_metadata_is_explicit(client):
    response = client.get(BASE.format(cid=1), params=[("as_of", REFERENCE), ("node_types", "products"), ("node_types", "orders"), ("depth", 3)])
    assert response.status_code == 200
    data = response.json()
    check_graph(data)
    assert data["applied_filters"]["node_types"] == ["orders", "products"]
    result = get(client, "/metadata")
    assert result.status_code == 200
    g.MetadataResponse.model_validate(result.json())
    meta = result.json()["metadata"]
    assert meta["counts_are"] == "exact_within_permitted_account_projection"
    assert meta["limits"]["maximum_nodes"] == 200 and meta["limits"]["maximum_edges"] == 400
    assert {item["relationship_type"] for item in meta["relationship_types"]} >= {"CUSTOMER_OF", "SUGGESTED_CUSTOMER", "ACTIVITY_REFERENCES_PRODUCT"}
    assert "sources" not in {item["entity_kind"] for item in meta["node_types"]}
    assert all("color" not in item for item in meta["node_types"])
    assert "Unknown" in meta["confidence_note"]


def test_structural_connections_do_not_invent_confidence_or_evidence(client):
    all_data = graph(client, depth=3, max_nodes=200, max_edges=400)
    structural = [edge for edge in all_data["edges"] if edge["origin"] == "foreign_key_projection"]
    assert structural
    for edge in structural:
        assert edge["relationship_nature"] == "structural"
        for key in ("relationship_kind", "confidence", "confidence_status", "eligible", "freshness", "first_seen"):
            assert edge[key] is None
        assert edge["evidence_ids"] == []
    filtered = graph(client, depth=3, min_confidence=0, max_nodes=200, max_edges=400)
    assert all(edge["confidence"] is not None for edge in filtered["edges"])
    assert not any(edge["origin"] == "foreign_key_projection" for edge in filtered["edges"])


def test_stored_inference_keeps_persisted_kind_and_suggested_is_not_customer(client):
    data = graph(client, depth=3, max_nodes=200, max_edges=400)
    extracted = [edge for edge in data["edges"] if edge["relationship_type"] == "REQUIREMENT_MATCHES_PRODUCT"]
    assert extracted and all(edge["relationship_kind"] == "observed" and edge["relationship_nature"] == "inferred" for edge in extracted)
    supplier = graph(client, cid=677, depth=3, max_nodes=200, max_edges=400)
    suggestions = [edge for edge in supplier["edges"] if edge["relationship_kind"] == "suggested"]
    assert len(suggestions) == 30
    for edge in suggestions:
        assert edge["relationship_type"] == "SUGGESTED_CUSTOMER"
        assert edge["relationship_nature"] == "inferred"
        assert edge["confidence_status"] != "verified"
        assert edge["recommendation"]["evaluation_id"] is not None
        assert edge["unavailable_evidence_count"] == 1
        assert edge["evidence_ids"] == [] and edge["explanation"] is None
        assert edge["evidence_note"]


def test_conflicting_signals_keep_positive_weight_but_are_ineligible(client):
    data = graph(client, depth=3, max_nodes=200, max_edges=400)
    conflict = next(edge for edge in data["edges"] if edge["target"] == "entity:654" and edge["relationship_type"] == "COMPANY_HAS_SIGNAL")
    assert conflict["freshness_status"] == "conflicting"
    assert conflict["freshness"]["effective_weight"] > 0
    assert conflict["eligible"] is False
    assert any(edge["confidence_status"] == "uncertain" for edge in data["edges"])
    later = graph(client, as_of="2027-11-28T00:00:00Z", depth=3)
    assert any(edge["freshness_status"] == "expired" and edge["eligible"] is False for edge in later["edges"])


def test_evaluation_headers_are_not_current_demand_and_are_not_entities(client):
    data = graph(client)
    opportunities = [edge for edge in data["edges"] if edge["origin"] == "stored_opportunity_projection"]
    assert opportunities
    for edge in opportunities:
        assert edge["freshness_status"] == "historical_evaluation"
        assert edge["recommendation"]["supplier_scope"] == "legacy_single_supplier_unattributed"
        assert edge["eligible"] is None
    assert "opportunities" not in {node["entity_kind"] for node in data["nodes"]}
    earlier = graph(client, as_of="2026-11-25T00:00:00Z")
    assert any(edge["freshness_status"] == "future_evaluation" for edge in earlier["edges"])
    suggestions = graph(client, cid=677, as_of="2026-11-25T00:00:00Z")
    assert any(edge["relationship_kind"] == "suggested" and edge["freshness_status"] == "future_evaluation" for edge in suggestions["edges"])


def test_every_offered_evidence_id_resolves_and_redaction_is_preserved(client):
    for cid in (1, 677):
        data = graph(client, cid=cid, depth=3, max_nodes=200, max_edges=400)
        refs = {key for item in [*data["nodes"], *data["edges"]] for key in item["evidence_ids"]}
        assert refs
        redacted = False
        for key in sorted(refs, key=int):
            response = client.get(f"/api/companies/{cid}/evidence", params={"as_of": data["as_of"], "evidence_id": key})
            assert response.status_code == 200
            items = response.json()["evidence"]["items"]
            assert len(items) == 1 and str(items[0]["id"]) == key
            if items[0]["redacted"]:
                redacted = True
                assert items[0]["value"] is None and items[0]["explanation"] is None
        if cid == 1:
            assert redacted


def test_node_details_are_typed_and_private_fields_are_absent(client):
    data = graph(client, depth=3, max_nodes=200, max_edges=400)
    kinds = set()
    for item in data["nodes"]:
        result = get(client, "/nodes/" + item["id"])
        assert result.status_code == 200
        parsed = g.NodeResponse.model_validate(result.json())
        assert parsed.node.id == item["id"]
        kinds.add(parsed.node.entity_kind)
        assert parsed.details.entity_kind == parsed.node.entity_kind
        text = result.text
        for forbidden in ('"work_email"', '"raw_email"', '"raw_phone"', '"source_ip"', '"device_identifier"', '"user_agent"', '"details_payload"', '"external_key"', '"raw_address"'):
            assert forbidden not in text
    assert {"companies", "contacts", "sessions", "project_requirements", "orders", "products"} <= kinds
    contact = get(client, "/nodes/entity:4").json()
    assert contact["node"]["label"] == "Business contact #4"
    requirement = next(item for item in data["nodes"] if item["entity_kind"] == "project_requirements")
    assert requirement["evidence_ids"]


@pytest.mark.parametrize("suffix", ["/nodes/entity:5", "/nodes/entity:6", "/nodes/entity:99999999", "/nodes/not-an-id",
    "/nodes/entity:9223372036854775808", "/nodes/entity:5/neighbors", "/edges/edge:99999999", "/edges/opportunity:99999999", "/edges/bad"])
def test_guessed_unrelated_and_invalid_identifiers_have_safe_not_found(client, suffix):
    response = get(client, suffix)
    assert response.status_code == 404
    assert response.json() == {"detail": "Graph item not found in this account context"}


def test_shared_products_and_peer_companies_never_recruit_private_accounts(client):
    data = graph(client, depth=3, max_nodes=200, max_edges=400)
    assert {node["entity_id"] for node in data["nodes"] if node["entity_kind"] == "companies"} == {"1", "677"}
    expanded = get(client, "/nodes/entity:100/neighbors", depth=3, max_nodes=200, max_edges=400).json()
    check_graph(expanded)
    assert {node["entity_id"] for node in expanded["nodes"] if node["entity_kind"] == "companies"} == {"1", "677"}
    peer = get(client, "/nodes/entity:677/neighbors", depth=3, max_nodes=200, max_edges=400).json()
    assert not any(edge["relationship_type"] == "SUGGESTED_CUSTOMER" for edge in peer["edges"])
    assert get(client, "/nodes/entity:5/neighbors").status_code == 404
    for edge in graph(client, cid=677, depth=3, max_nodes=200, max_edges=400)["edges"]:
        if edge["source"] != "entity:677":
            assert edge["target"] == "entity:677" or edge["relationship_type"] == "PRODUCT_IN_CATEGORY"


def test_cycles_are_safe_and_actual_reverse_edge_is_preserved(database_path):
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("INSERT INTO graph_edges(source_entity_id,target_entity_id,relationship_type,evidence_id,confidence,first_seen,last_seen,status,confidence_status,relationship_kind) VALUES(677,1,'CUSTOMER_OF',182,.8,?,?, 'active','probable','observed')", (REFERENCE, REFERENCE))
        connection.commit()
    with TestClient(create_app(Settings(database_path))) as client:
        data = graph(client, depth=3, max_nodes=200, max_edges=400)
        check_graph(data)
        assert any(edge["source"] == "entity:677" and edge["target"] == "entity:1" for edge in data["edges"])


def test_isolated_company_and_historical_validity(database_path):
    with closing(sqlite3.connect(database_path)) as connection:
        # All removals affect only this isolated snapshot.
        connection.execute("DELETE FROM graph_edges WHERE source_entity_id=1 OR target_entity_id=1")
        connection.execute("DELETE FROM opportunities WHERE company_id=1")
        connection.commit()
    with TestClient(create_app(Settings(database_path))) as client:
        data = graph(client, depth=3)
        assert data["returned_node_count"] == 1 and not data["edges"]
        assert not data["truncation"]["has_more"]


def test_historical_and_inactive_states_remain_inspectable(database_path):
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("UPDATE graph_edges SET status='superseded',valid_to=? WHERE id=1017", ("2026-11-27T00:00:00+00:00",))
        connection.execute("UPDATE opportunities SET status='inactive' WHERE company_id=1")
        connection.execute("UPDATE business_signals SET project_status='withdrawn' WHERE id=654")
        connection.commit()
    with TestClient(create_app(Settings(database_path))) as client:
        data = graph(client, depth=3, max_nodes=200, max_edges=400)
        check_graph(data)
        historical = get(client, "/edges/edge:1017").json()["edge"]
        assert historical["status"] == "superseded" and historical["temporal_state"] == "historical"
        assert historical["eligible"] is False
        assert any(edge["freshness_status"] == "inactive" for edge in data["edges"])
        assert any(edge["freshness_status"] == "completed" and edge["eligible"] is False for edge in data["edges"])


def test_reference_modes_offsets_and_cross_endpoint_consistency(database_path):
    with TestClient(create_app(Settings(database_path, reference_time=REFERENCE))) as client:
        initial = client.get(BASE.format(cid=1)).json()
        assert initial["reference_mode"] == "configured" and initial["as_of"] == REFERENCE
        explicit = graph(client, as_of="2026-11-28T05:30:00+05:30")
        assert explicit["as_of"] == REFERENCE and explicit["reference_mode"] == "explicit"
        for suffix in ["/metadata", "/nodes/entity:1", "/edges/edge:1", "/nodes/entity:1/neighbors"]:
            data = get(client, suffix).json()
            assert data["as_of"] == explicit["as_of"] and data["company_id"] == "1"
        assert client.get("/api/companies/1/brief", params={"as_of": REFERENCE}).json()["as_of"] == REFERENCE
    with TestClient(create_app(Settings(database_path))) as client:
        data = client.get(BASE.format(cid=1)).json()
        assert data["reference_mode"] == "current" and data["as_of"].endswith("Z")
        assert abs((datetime.fromisoformat(data["as_of"]) - datetime.now(timezone.utc)).total_seconds()) < 10


def test_read_only_projection_calls_no_mutating_intelligence_functions(client, monkeypatch):
    from nextrace import analytics, db, graph as original_graph, identity, pathfinder, projects, provenance, temporal
    def forbidden(*args, **kwargs):
        raise AssertionError("Forbidden mutation called")
    for module, names in [(original_graph, ["materialize", "review_relationship", "build_graph", "neighborhood", "sales_route_graph"]),
        (db, ["connect", "add_entity"]), (analytics, ["refresh_opportunities"]),
        (identity, ["resolve", "review_match", "attach_match_evidence"]), (projects, ["sync_project_requirements"]),
        (provenance, ["observe", "snapshot_opportunity"]), (pathfinder, ["evaluate_request", "create_request", "_suggestion_edge"]),
        (temporal, ["update_company_profile", "set_source_status"])]:
        for name in names:
            monkeypatch.setattr(module, name, forbidden)
    for suffix in ["", "/metadata", "/nodes/entity:1", "/edges/edge:1", "/nodes/entity:630/neighbors"]:
        assert get(client, suffix).status_code == 200


def test_queries_are_batched_read_only_and_connections_close(client):
    statements = []
    opened, closed = [], []
    engine = client.app.state.engine
    def statement(connection, cursor, sql, parameters, context, many):
        statements.append(sql)
    def connected(connection, record):
        opened.append(connection)
    def disconnected(connection, record):
        closed.append(connection)
    event.listen(engine, "before_cursor_execute", statement)
    event.listen(engine, "connect", connected)
    event.listen(engine, "close", disconnected)
    try:
        data = graph(client, depth=3, max_nodes=200, max_edges=400)
    finally:
        event.remove(engine, "before_cursor_execute", statement)
        event.remove(engine, "connect", connected)
        event.remove(engine, "close", disconnected)
    assert data["nodes"]
    assert len(statements) < 100
    assert all(sql.lstrip().upper().startswith(("SELECT", "PRAGMA")) for sql in statements)
    assert opened and len(opened) == len(closed)


def test_concurrent_requests_remain_scope_and_reference_local(client):
    def read(cid):
        data = graph(client, cid=cid, depth=2)
        check_graph(data)
        assert data["root_node_id"] == f"entity:{cid}" and data["as_of"] == REFERENCE
        return data["company_id"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(read, [1, 13, 677, 89, 1, 677, 13, 89])) == ["1", "13", "677", "89", "1", "677", "13", "89"]


def test_database_failure_is_safe_and_is_not_empty_graph(client, monkeypatch):
    def unavailable(self):
        raise OperationalError("private SQL", {}, Exception("private filesystem/credentials"))
    monkeypatch.setattr(GraphProjection, "_guard_account", unavailable)
    response = get(client)
    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
    assert "private" not in response.text


def test_projection_budget_failure_is_explicit_not_partial_or_unbounded(client, monkeypatch):
    import app.services.graph_projection as projection
    monkeypatch.setattr(projection, "COLLECTION_BUDGET", 1)
    # _guard default is fixed, but _add_rows also enforces the live budget.
    response = get(client)
    assert response.status_code == 503
    assert response.json() == {"detail": "Account graph exceeds the supported projection budget"}


def test_large_ids_are_strings_and_names_do_not_collapse_distinct_entities(database_path):
    large = 9007199254740993
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("INSERT INTO entities(id,kind,created_at) VALUES(?, 'companies', ?)", (large, REFERENCE))
        connection.execute("INSERT INTO companies(id,legal_name,normalized_name,status,identity_confidence,verification_status,updated_at) VALUES(?, 'RoboTech Industries Pvt Ltd','same-name-test','active',.7,'synthetic',?)", (large, REFERENCE))
        connection.execute("INSERT INTO graph_edges(id,source_entity_id,target_entity_id,relationship_type,evidence_id,confidence,first_seen,last_seen,status,confidence_status,relationship_kind) VALUES(?,1,?,'CUSTOMER_OF',182,.7,?,?,'active','probable','observed')", (large, large, REFERENCE, REFERENCE))
        connection.commit()
    with TestClient(create_app(Settings(database_path))) as client:
        data = graph(client)
        assert any(node["id"] == f"entity:{large}" and node["entity_id"] == str(large) for node in data["nodes"])
        assert any(edge["id"] == f"edge:{large}" for edge in data["edges"])
        assert get(client, f"/nodes/entity:{large}").status_code == 200
        assert get(client, f"/edges/edge:{large}").status_code == 200
        assert len([node for node in data["nodes"] if node["entity_kind"] == "companies" and node["label"] == "RoboTech Industries Pvt Ltd"]) == 2


def test_openapi_declares_public_models_errors_and_get_only(client):
    document = client.get("/openapi.json").json()
    for path, methods in document["paths"].items():
        if "/graph" not in path:
            continue
        assert set(methods) == {"get"}
        assert {"200", "404", "422", "503"} <= methods["get"]["responses"].keys()
        assert methods["get"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]


def test_private_payload_canaries_never_escape_node_or_relationship_details(database_path):
    canary = "PRIVATE-GRAPH-CANARY"
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("UPDATE contacts SET full_name=?,work_email=?,phone=? WHERE company_id=1", (canary, canary, canary))
        connection.execute("UPDATE company_records SET raw_email=?,raw_phone=?,raw_address=? WHERE id IN (SELECT record_id FROM record_links WHERE company_id=1)", (canary, canary, canary))
        connection.execute("UPDATE sessions SET device_identifier=?,source_ip=?,user_agent=?,resolution_reason=? WHERE company_id=1", (canary, canary, canary, canary))
        connection.execute("UPDATE activity_events SET details=? WHERE session_id IN (SELECT id FROM sessions WHERE company_id=1)", ('{"private":"' + canary + '"}',))
        connection.execute("UPDATE evidence SET supporting_text=?,observed_value=? WHERE entity_id IN (SELECT id FROM contacts WHERE company_id=1 UNION SELECT id FROM sessions WHERE company_id=1)", (canary, canary))
        connection.execute("UPDATE sources SET reference=?", ('https://user:' + canary + '@example.org/private',))
        connection.commit()
    with TestClient(create_app(Settings(database_path))) as client:
        data = graph(client, depth=3, max_nodes=200, max_edges=400)
        assert canary not in get(client, depth=3).text
        for node in data["nodes"]:
            assert canary not in get(client, "/nodes/" + node["id"]).text
        for edge in data["edges"]:
            assert canary not in get(client, "/edges/" + edge["id"]).text


@pytest.mark.parametrize("suffix", ["/metadata", "/nodes/entity:1", "/edges/edge:1"])
def test_inspection_endpoints_reject_inapplicable_query_parameters(client, suffix):
    assert get(client, suffix, node_types="products").status_code == 422


def test_stored_edge_identifiers_and_values_match_sqlite(database_path):
    with TestClient(create_app(Settings(database_path))) as client:
        data = graph(client, depth=3, max_nodes=200, max_edges=400)
    with closing(sqlite3.connect(database_path)) as connection:
        for edge in data["edges"]:
            if edge["origin"] != "stored_graph_edge":
                continue
            row = connection.execute("SELECT source_entity_id,target_entity_id,relationship_type,confidence,confidence_status,status,relationship_kind FROM graph_edges WHERE id=?", (int(edge["id"].split(":")[1]),)).fetchone()
            assert row == (int(edge["source"].split(":")[1]), int(edge["target"].split(":")[1]),
                           edge["relationship_type"], edge["confidence"], edge["confidence_status"], edge["status"], edge["relationship_kind"])


def test_dense_isolated_fixture_reaches_absolute_response_limits_without_dangling_nodes(database_path):
    stored_time = "2026-11-27T00:00:00+00:00"
    with closing(sqlite3.connect(database_path)) as connection:
        for offset in range(240):
            identifier = 200000 + offset
            connection.execute("INSERT INTO entities(id,kind,created_at) VALUES(?,'contacts',?)", (identifier, stored_time))
            connection.execute("INSERT INTO contacts(id,company_id,source_id,purpose,retain_until,confidence) VALUES(?,1,1,'Isolated graph limit fixture',?,.9)", (identifier, stored_time))
            for version in range(2):
                cursor = connection.execute("INSERT INTO evidence(entity_id,source_id,attribute_name,observed_value,supporting_text,confidence,verification_status,observed_at,first_seen,last_seen) VALUES(?,1,'record',?,'Isolated graph limit fixture',.9,'synthetic',?,?,?)", (identifier, str(identifier) + ':' + str(version), stored_time, stored_time, stored_time))
                connection.execute("INSERT INTO graph_edges(source_entity_id,target_entity_id,relationship_type,evidence_id,confidence,first_seen,last_seen,status,confidence_status,relationship_kind) VALUES(1,?,'COMPANY_HAS_CONTACT',?,.9,?,?,'active','probable','observed')", (identifier, cursor.lastrowid, stored_time, stored_time))
        connection.commit()
    with TestClient(create_app(Settings(database_path))) as client:
        for limits in ({}, {"max_nodes": 200, "max_edges": 400}):
            data = graph(client, depth=3, **limits)
            check_graph(data)
            assert data["returned_node_count"] == limits.get("max_nodes", 60)
            assert data["returned_edge_count"] == limits.get("max_edges", 120)
            assert data["truncation"]["node_limit_reached"] and data["truncation"]["edge_limit_reached"]


def test_unknown_stored_relationships_are_counted_not_silently_relabelled(database_path):
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("INSERT INTO graph_edges(source_entity_id,target_entity_id,relationship_type,evidence_id,confidence,first_seen,last_seen,status,confidence_status,relationship_kind) VALUES(1,100,'UNSUPPORTED_FIXTURE',182,.8,?,?,'active','probable','observed')", (REFERENCE, REFERENCE))
        connection.commit()
    with TestClient(create_app(Settings(database_path))) as client:
        data = graph(client)
        assert data["metadata"]["unsupported_relationship_count"] == 1
        assert not any(edge["relationship_type"] == "UNSUPPORTED_FIXTURE" for edge in data["edges"])


def test_inactive_signal_relationship_is_not_eligible_even_when_signal_is_fresh(database_path):
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("UPDATE graph_edges SET status='inactive' WHERE id=1017")
        connection.commit()
    with TestClient(create_app(Settings(database_path))) as client:
        edge = get(client, "/edges/edge:1017").json()["edge"]
        assert edge["freshness"]["eligible"] is True
        assert edge["status"] == "inactive" and edge["eligible"] is False
