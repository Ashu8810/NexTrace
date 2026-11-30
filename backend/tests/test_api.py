import json
import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.exc import OperationalError

from app import PROJECT_ROOT
from app.config import Settings
from app.main import create_app


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected", "version": client.app.version}


def test_company_listing(client, expected_companies):
    response = client.get("/api/companies")
    assert response.status_code == 200
    body = response.json()
    assert body["items"] == expected_companies[:20]
    assert body["total"] == len(expected_companies)
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert body["total_pages"] == (len(expected_companies) + 19) // 20


def test_company_search(client, expected_companies):
    company = expected_companies[0]
    query = company["legal_name"].split()[0].upper()
    response = client.get("/api/companies", params={"q": f"  {query}  "})
    assert response.status_code == 200
    body = response.json()
    assert company["id"] in [item["id"] for item in body["items"]]
    assert body["total"] < len(expected_companies)


def test_search_original_source_name(client, database_path):
    with closing(sqlite3.connect(database_path)) as connection:
        company_id, raw_name = connection.execute("""
            SELECT l.company_id, r.raw_name FROM company_records r
            JOIN record_links l ON l.record_id=r.id
            JOIN companies c ON c.id=l.company_id
            WHERE l.confidence_status IN ('verified','probable')
              AND r.raw_name IS NOT NULL AND r.raw_name != c.legal_name
            ORDER BY r.id LIMIT 1
        """).fetchone()
    response = client.get("/api/companies", params={"q": raw_name})
    assert response.status_code == 200
    assert company_id in [item["id"] for item in response.json()["items"]]


def test_search_identifier(client, database_path):
    with closing(sqlite3.connect(database_path)) as connection:
        company_id, identifier = connection.execute("""
            SELECT company_id, normalized_value FROM company_identifiers
            WHERE kind='gstin' ORDER BY id LIMIT 1
        """).fetchone()
    response = client.get("/api/companies", params={"q": identifier})
    assert response.status_code == 200
    assert company_id in [item["id"] for item in response.json()["items"]]


def test_pagination(client, expected_companies):
    first = client.get("/api/companies", params={"page_size": 3}).json()
    second_response = client.get("/api/companies", params={"page": 2, "page_size": 3})
    assert second_response.status_code == 200
    second = second_response.json()
    assert first["items"] == expected_companies[:3]
    assert second["items"] == expected_companies[3:6]
    assert second["total"] == len(expected_companies)
    assert second["total_pages"] == (len(expected_companies) + 2) // 3


def test_search_pagination(client):
    all_matches = client.get("/api/companies", params={"q": "a", "page_size": 100}).json()
    assert all_matches["total"] > 2
    response = client.get("/api/companies", params={"q": "a", "page": 2, "page_size": 2})
    assert response.status_code == 200
    assert response.json()["items"] == all_matches["items"][2:4]
    assert response.json()["total"] == all_matches["total"]


def test_page_beyond_results(client, expected_companies):
    response = client.get("/api/companies", params={"page": 1000})
    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == len(expected_companies)


@pytest.mark.parametrize("query", ["zzzz-no-such-nextrace-company", "' OR 1=1 --", "%_"])
def test_search_without_results(client, query):
    response = client.get("/api/companies", params={"q": query})
    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0
    assert response.json()["total_pages"] == 0


@pytest.mark.parametrize("params", [
    {"page": 0}, {"page": -1}, {"page": "invalid"}, {"page": "1.5"},
    {"page": 2_147_483_648}, {"page_size": 0}, {"page_size": 101},
    {"page_size": "invalid"}, {"q": ""}, {"q": "   "}, {"q": "x" * 201},
])
def test_invalid_listing_parameters(client, params):
    assert client.get("/api/companies", params=params).status_code == 422


def test_company_details(client, expected_companies, database_path):
    company = expected_companies[0]
    response = client.get(f"/api/companies/{company['id']}")
    assert response.status_code == 200
    body = response.json()
    assert {key: body[key] for key in company} == company
    with closing(sqlite3.connect(database_path)) as connection:
        connection.row_factory = sqlite3.Row
        for relationship, table in (
            ("identifiers", "company_identifiers"), ("locations", "locations"), ("contacts", "contacts")
        ):
            expected = [dict(row) for row in connection.execute(
                f"SELECT * FROM {table} WHERE company_id=? ORDER BY id", (company["id"],)
            )]
            assert body[relationship] == expected


def test_unknown_company(client, expected_companies):
    missing_id = max(company["id"] for company in expected_companies) + 1
    response = client.get(f"/api/companies/{missing_id}")
    assert response.status_code == 404
    assert response.json() == {"detail": "Company not found"}


@pytest.mark.parametrize("company_id", ["0", "-1", "abc", "1.5", "9223372036854775808"])
def test_invalid_company_id(client, company_id):
    assert client.get(f"/api/companies/{company_id}").status_code == 422


def test_empty_database(database_path):
    # Empty only the temporary backup, using its actual tables and constraints.
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("PRAGMA foreign_keys=OFF")
        tables = [row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )]
        for table in tables:
            connection.execute(f'DELETE FROM "{table}"')
        connection.commit()
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    with TestClient(create_app(Settings(database_path))) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/companies").json() == {
            "items": [], "total": 0, "page": 1, "page_size": 20, "total_pages": 0
        }
        assert client.get("/api/companies/1").status_code == 404


@pytest.mark.parametrize("url", ["/api/health", "/api/companies", "/api/companies/1"])
def test_database_failure(client, url):
    def fail_query(*args):
        raise OperationalError("sensitive SQL and local path", {}, Exception("disconnected"))

    engine = client.app.state.engine
    event.listen(engine, "before_cursor_execute", fail_query)
    try:
        response = client.get(url)
    finally:
        event.remove(engine, "before_cursor_execute", fail_query)
    assert response.status_code == 503
    if url == "/api/health":
        assert response.json() == {
            "status": "degraded", "database": "unavailable", "version": client.app.version
        }
    else:
        assert response.json() == {"detail": "Database unavailable"}
    assert "sensitive" not in response.text


def test_cors(client):
    response = client.options("/api/companies", headers={
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "GET",
    })
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_swagger_and_openapi(client):
    assert client.get("/docs").status_code == 200
    response = client.get("/openapi.json")
    assert response.status_code == 200
    document = response.json()
    paths = document["paths"]
    original_paths = {"/api/health", "/api/companies", "/api/companies/{company_id}"} | {
        f"/api/companies/{{company_id}}/{section}" for section in
        ("brief", "purchases", "activity", "signals", "identity", "opportunities", "evidence")
    } | {
        "/api/companies/{company_id}/graph",
        "/api/companies/{company_id}/graph/metadata",
        "/api/companies/{company_id}/graph/nodes/{node_id}",
        "/api/companies/{company_id}/graph/nodes/{node_id}/neighbors",
        "/api/companies/{company_id}/graph/edges/{edge_id}",
    } | {
        "/api/companies/{company_id}/trajectory",
        "/api/companies/{company_id}/trajectory/timeline",
        "/api/companies/{company_id}/trajectory/signals",
        "/api/companies/{company_id}/trajectory/opportunities",
        "/api/companies/{company_id}/trajectory/metadata",
    }
    territory_paths = {
        f"/api/territories/{section}"
        for section in ("overview", "regions", "companies", "products", "metadata", "map")
    } | {"/api/companies/{company_id}/geography"}
    assert len(original_paths) == 20
    assert len(territory_paths) == 7
    lead_paths = {'/api/leads', '/api/leads/metadata', '/api/leads/overview', '/api/leads/{company_id}'}
    next_need_paths = {'/api/next-needs/metadata', '/api/companies/{company_id}/next-needs',
                      '/api/companies/{company_id}/next-needs/overview', '/api/companies/{company_id}/next-needs/{product_id}'}
    pathfinder_paths = {'/api/pathfinder/metadata', '/api/pathfinder/evaluate', '/api/pathfinder/evaluations',
        '/api/pathfinder/evaluations/{evaluation_id}', '/api/pathfinder/evaluations/{evaluation_id}/companies/{company_id}',
        '/api/pathfinder/sessions/{token}/companies/{company_id}'}
    collection_paths = {'/api/collection/status', '/api/collection/preview', '/api/collection/import'}
    assert len(paths) == 44
    assert set(paths) == original_paths | territory_paths | lead_paths | next_need_paths | pathfinder_paths | collection_paths
    post_paths = {'/api/pathfinder/evaluate', '/api/collection/preview', '/api/collection/import'}
    assert all(set(methods) == ({'post'} if path in post_paths else {'get'}) for path, methods in paths.items())

    # Pin the complete pre-Phase-4 contract, including responses, validation,
    # parameters, operation IDs and every original component definition.
    # This saved review artifact predates Territory; never regenerate it
    # from the current app to make a changed contract pass.
    baseline = json.loads(
        (PROJECT_ROOT / "docs/PHASE_3B_BASELINE_OPENAPI.json").read_text(encoding="utf8")
    )
    assert set(baseline["paths"]) == original_paths
    assert len(baseline["components"]["schemas"]) == 138
    for path, specification in baseline["paths"].items():
        assert paths[path] == specification, f"Original path contract changed: {path}"
    for name, specification in baseline["components"]["schemas"].items():
        assert document["components"]["schemas"][name] == specification, (
            f"Original schema contract changed: {name}"
        )

    for section, model in {
        "overview": "TerritoryOverview", "regions": "TerritoryRegions",
        "companies": "TerritoryCompanies", "products": "TerritoryProducts",
        "metadata": "TerritoryMetadata",
    }.items():
        response_schema = paths[f"/api/territories/{section}"]["get"]["responses"]["200"]
        assert response_schema["content"]["application/json"]["schema"] == {
            "$ref": f"#/components/schemas/{model}"
        }
    geography = paths["/api/companies/{company_id}/geography"]["get"]
    assert geography["responses"]["200"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/AccountGeography"
    }
    assert {"200", "404"} <= set(paths["/api/territories/map"]["get"]["responses"])
    phase4 = json.loads((PROJECT_ROOT / 'docs/PHASE_4_BASELINE_OPENAPI.json').read_text(encoding='utf8'))
    assert len(phase4['paths']) == 27
    assert len(phase4['components']['schemas']) == 157
    for path, specification in phase4['paths'].items():
        assert paths[path] == specification, f'Phase 4 path contract changed: {path}'
    for name, specification in phase4['components']['schemas'].items():
        assert document['components']['schemas'][name] == specification, f'Phase 4 schema changed: {name}'
    phase5 = json.loads((PROJECT_ROOT / 'docs/PHASE_5_BASELINE_OPENAPI.json').read_text(encoding='utf8'))
    assert len(phase5['paths']) == 31 and len(phase5['components']['schemas']) == 170
    for path, specification in phase5['paths'].items():
        assert paths[path] == specification, f'Phase 5 path contract changed: {path}'
    for name, specification in phase5['components']['schemas'].items():
        assert document['components']['schemas'][name] == specification, f'Phase 5 schema changed: {name}'
    phase6 = json.loads((PROJECT_ROOT / 'docs/PHASE_6_BASELINE_OPENAPI.json').read_text(encoding='utf8'))
    assert len(phase6['paths']) == 35 and len(phase6['components']['schemas']) == 185
    for path, specification in phase6['paths'].items():
        assert paths[path] == specification, f'Phase 6 path changed: {path}'
    for name, specification in phase6['components']['schemas'].items():
        assert document['components']['schemas'][name] == specification, f'Phase 6 schema changed: {name}'
