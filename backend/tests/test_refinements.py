import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.exc import OperationalError

from app.config import DEFAULT_CORS_ORIGINS, Settings, parse_cors_origins
from app.main import create_app


@pytest.mark.parametrize("origin", DEFAULT_CORS_ORIGINS)
def test_default_cors_allowed_get_and_preflight(client, origin):
    response = client.get("/api/health", headers={"Origin": origin})
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    preflight = client.options("/api/companies", headers={
        "Origin": origin, "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "Accept",
    })
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == origin


@pytest.mark.parametrize("origin", ["https://untrusted.example", "http://localhost:5174", "null"])
def test_disallowed_cors_origins(client, origin):
    response = client.get("/api/health", headers={"Origin": origin})
    assert "access-control-allow-origin" not in response.headers
    preflight = client.options("/api/companies", headers={
        "Origin": origin, "Access-Control-Request-Method": "GET",
    })
    assert preflight.status_code == 400
    assert "access-control-allow-origin" not in preflight.headers


def test_custom_cors_environment(monkeypatch, database_path):
    monkeypatch.setenv("CORS_ORIGINS", " https://sales.example/ , ,https://sales.example,http://127.0.0.1:9000 ")
    configuration = Settings.from_environment()
    assert configuration.cors_origins == ("https://sales.example", "http://127.0.0.1:9000")
    with TestClient(create_app(Settings(database_path, configuration.cors_origins))) as client:
        assert client.get("/api/health", headers={"Origin": "https://sales.example"}).headers[
            "access-control-allow-origin"] == "https://sales.example"
        assert "access-control-allow-origin" not in client.get(
            "/api/health", headers={"Origin": "http://localhost:5173"}
        ).headers


def test_empty_cors_disables_cross_origin(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", " , ")
    assert Settings.from_environment().cors_origins == ()


@pytest.mark.parametrize("origin", [
    "*", "https://*.example", "null", "file://localhost", "localhost:5173",
    "http://localhost:bad", "https://user:password@example.com", "https://example.com/path",
    "https://example.com?query=yes", "https://example.com#fragment", "https://exam ple.com",
    "http://[::1",
])
def test_unsafe_cors_configuration_rejected(origin):
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        parse_cors_origins(origin)


def test_health_uses_app_version_and_reads_companies(client):
    client.app.version = "7.2.1-test"
    statements = []
    engine = client.app.state.engine

    def record_statement(connection, cursor, statement, *args):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", record_statement)
    try:
        response = client.get("/api/health")
    finally:
        event.remove(engine, "before_cursor_execute", record_statement)
    assert response.json() == {"status": "ok", "database": "connected", "version": client.app.version}
    assert any("SELECT" in sql.upper() and "companies" in sql for sql in statements)


def test_unhealthy_version_and_cors_do_not_leak_details(client):
    client.app.version = "7.2.1-test"
    engine = client.app.state.engine

    def fail(*args):
        raise OperationalError("private filesystem path", {}, Exception("private credential"))

    event.listen(engine, "before_cursor_execute", fail)
    try:
        response = client.get("/api/health", headers={"Origin": "http://127.0.0.1:5173"})
    finally:
        event.remove(engine, "before_cursor_execute", fail)
    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unavailable", "version": client.app.version}
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"
    assert "private" not in response.text


@pytest.mark.parametrize("kind", ["gstin", "domain", "phone"])
def test_search_supported_identifiers_case_and_whitespace(client, database_path, kind):
    with closing(sqlite3.connect(database_path)) as connection:
        company_id, identifier = connection.execute(
            "SELECT company_id, normalized_value FROM company_identifiers WHERE kind=? ORDER BY id LIMIT 1",
            (kind,),
        ).fetchone()
    response = client.get("/api/companies", params={"q": f"  {identifier.swapcase()}  ", "page_size": 100})
    assert response.status_code == 200
    ids = [company["id"] for company in response.json()["items"]]
    assert company_id in ids
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
@pytest.mark.parametrize("url", ["/api/companies", "/api/companies/1"])
def test_api_exposes_no_company_write_methods(client, method, url):
    assert client.request(method, url, json={"legal_name": "Must not be saved"}).status_code == 405


def test_write_preflight_is_rejected(client):
    response = client.options("/api/companies", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST",
    })
    assert response.status_code == 400


def test_connections_returned_and_disposed(database_path):
    with TestClient(create_app(Settings(database_path))) as client:
        engine = client.app.state.engine
        active = set()
        closed = []

        def checked_out(connection, record, proxy):
            active.add(id(connection))

        def checked_in(connection, record):
            active.discard(id(connection))

        event.listen(engine, "checkout", checked_out)
        event.listen(engine, "checkin", checked_in)
        event.listen(engine, "close", lambda connection, record: closed.append(id(connection)))
        for endpoint in ("/api/health", "/api/companies", "/api/companies/1"):
            assert client.get(endpoint).status_code == 200
            assert not active
    assert not active
    assert len(closed) >= 3


def test_openapi_brand_and_unhealthy_schema(client):
    document = client.get("/openapi.json").json()
    assert document["info"]["title"] == "NexTrace — Industrial Opportunity Intelligence"
    health = document["paths"]["/api/health"]["get"]
    assert "503" in health["responses"]
    assert "version" in document["components"]["schemas"]["HealthResponse"]["required"]


def test_parallel_read_requests_are_safe(client):
    with ThreadPoolExecutor(max_workers=8) as workers:
        responses = list(workers.map(lambda _: client.get("/api/companies?page_size=1"), range(24)))
    assert all(response.status_code == 200 for response in responses)
    assert len({response.json()["items"][0]["id"] for response in responses}) == 1
