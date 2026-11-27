import hashlib
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.exc import OperationalError

from app.config import Settings
from app.main import create_app
from app.schemas import account_intelligence as a

SECTIONS = ("brief", "purchases", "activity", "signals", "identity", "opportunities", "evidence")
MODELS = (a.BriefResponse, a.PurchasesResponse, a.ActivityResponse, a.SignalsResponse,
          a.IdentityResponse, a.OpportunitiesResponse, a.EvidenceResponse)
REFERENCE = "2026-11-28T00:00:00Z"


def get(client, section, company_id=1, **params):
    return client.get(f"/api/companies/{company_id}/{section}", params={"as_of": REFERENCE, **params})


@pytest.mark.parametrize("section,model", list(zip(SECTIONS, MODELS)))
def test_each_endpoint_has_a_valid_public_schema(client, section, model):
    response = get(client, section)
    assert response.status_code == 200, response.text
    parsed = model.model_validate(response.json())
    assert parsed.company_id == 1
    assert parsed.as_of == datetime(2026, 11, 28, tzinfo=timezone.utc)
    assert parsed.reference_mode == "explicit"
    schema = client.get("/openapi.json").json()["paths"][f"/api/companies/{{company_id}}/{section}"]["get"]
    assert {"200", "404", "422", "503"} <= schema["responses"].keys()


@pytest.mark.parametrize("section", SECTIONS)
@pytest.mark.parametrize("company_id,status", [(0, 422), ("bad", 422), (9223372036854775808, 422), (99999999, 404)])
def test_invalid_or_missing_company(client, section, company_id, status):
    assert get(client, section, company_id).status_code == status


@pytest.mark.parametrize("section", SECTIONS[1:])
@pytest.mark.parametrize("params", [{"page": 0}, {"page_size": 101}, {"page": "invalid"}])
def test_pagination_validation(client, section, params):
    assert get(client, section, **params).status_code == 422


@pytest.mark.parametrize("section", SECTIONS)
def test_reference_time_validation(client, section):
    assert get(client, section, as_of="2026-11-28T00:00:00").status_code == 422
    assert get(client, section, as_of="not-a-timestamp").status_code == 422
    body = get(client, section, as_of="2026-11-28T05:30:00+05:30").json()
    assert body["as_of"] == REFERENCE


def test_reference_configuration_and_current_default(database_path, monkeypatch):
    with TestClient(create_app(Settings(database_path, reference_time="2026-11-26T00:00:00Z"))) as client:
        body = client.get("/api/companies/1/brief").json()
        assert body["reference_mode"] == "configured"
        assert body["as_of"] == "2026-11-26T00:00:00Z"
        assert get(client, "brief").json()["reference_mode"] == "explicit"
    monkeypatch.setenv("NEXTRACE_REFERENCE_TIME", "2026-11-26T00:00:00Z")
    assert Settings.from_environment().reference_time == "2026-11-26T00:00:00Z"
    with pytest.raises(ValueError, match="NEXTRACE_REFERENCE_TIME"):
        Settings(database_path, reference_time="2026-11-26")
    with TestClient(create_app(Settings(database_path))) as client:
        before = datetime.now(timezone.utc).replace(microsecond=0)
        body = client.get("/api/companies/1/purchases").json()
        assert body["reference_mode"] == "current"
        assert datetime.fromisoformat(body["as_of"]) >= before


def test_purchase_aggregates_are_exact_and_not_page_limited(client, database_path):
    body = get(client, "purchases", page_size=1).json()
    with closing(sqlite3.connect(database_path)) as connection:
        completed = connection.execute("""SELECT COUNT(*),SUM(o.total_paise),MAX(o.order_date)
            FROM orders o JOIN record_links l ON l.record_id=o.record_id
            WHERE l.company_id=1 AND l.confidence_status IN ('verified','probable')
            AND o.status IN ('paid','fulfilled')""").fetchone()
        first_id = body["orders"]["items"][0]["id"]
        lines = connection.execute("SELECT quantity,unit_price_paise,discount_paise,subtotal_paise FROM order_items WHERE order_id=? ORDER BY line_number", (first_id,)).fetchall()
    assert body["summary"]["completed_order_count"] == completed[0]
    assert body["summary"]["completed_value_paise"] == completed[1]
    assert body["summary"]["completed_order_count"] > len(body["orders"]["items"])
    assert body["summary"]["monetary_unit"] == "paise"
    assert body["summary"]["currency"] == "INR"
    assert datetime.fromisoformat(body["summary"]["most_recent_completed_purchase"]) == datetime.fromisoformat(completed[2])
    assert [tuple(row[key] for key in ("quantity", "unit_price_paise", "discount_paise", "subtotal_paise"))
            for row in body["orders"]["items"][0]["items"]] == lines
    assert all(line["product"]["category"] for line in body["orders"]["items"][0]["items"])


def test_cancelled_uncertain_and_multi_supplier_records(database_path):
    with closing(sqlite3.connect(database_path)) as connection:
        ids = [row[0] for row in connection.execute("SELECT o.id FROM orders o JOIN record_links l ON l.record_id=o.record_id WHERE l.company_id=1 ORDER BY o.id")]
        assert len(ids) >= 3
        connection.execute("UPDATE orders SET seller_company_id=NULL WHERE id=?", (ids[0],))
        connection.execute("UPDATE orders SET seller_company_id=5 WHERE id=?", (ids[1],))
        connection.execute("UPDATE orders SET status='cancelled' WHERE id=?", (ids[2],))
        expected = connection.execute("SELECT SUM(o.total_paise) FROM orders o JOIN record_links l ON l.record_id=o.record_id WHERE l.company_id=1 AND o.status IN ('paid','fulfilled')").fetchone()[0]
        connection.commit()
    with TestClient(create_app(Settings(database_path))) as client:
        body = get(client, "purchases", page_size=100).json()
        assert body["summary"]["completed_value_paise"] == expected
        assert any(row["seller"] is None for row in body["orders"]["items"])
        assert any(row["status"] == "cancelled" for row in body["orders"]["items"])
        scoped = get(client, "purchases", seller_company_id=5).json()
        assert scoped["orders"]["total"] == 1
        assert scoped["orders"]["items"][0]["seller"]["id"] == 5
        assert any(bucket["seller_company_id"] is None for bucket in body["summary"]["by_supplier_and_currency"])
        assert get(client, "purchases", seller_company_id=99999999).status_code == 404
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("UPDATE orders SET currency='USD' WHERE id=?", (ids[0],))
        connection.commit()
    with TestClient(create_app(Settings(database_path))) as client:
        summary = get(client, "purchases").json()["summary"]
        assert summary["completed_value_paise"] is None
        assert summary["currency"] is None
        assert {bucket["currency"] for bucket in summary["by_supplier_and_currency"]} == {"INR", "USD"}
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("UPDATE record_links SET confidence_status='uncertain' WHERE company_id=1")
        connection.commit()
    with TestClient(create_app(Settings(database_path))) as client:
        assert get(client, "purchases").json()["summary"]["completed_value_paise"] == 0


def test_empty_existing_account_and_multiple_locations(client, database_path):
    with closing(sqlite3.connect(database_path)) as connection:
        company_id = connection.execute("""SELECT c.id FROM companies c WHERE
            NOT EXISTS (SELECT 1 FROM record_links l JOIN orders o ON o.record_id=l.record_id WHERE l.company_id=c.id)
            LIMIT 1""").fetchone()[0]
        no_activity = connection.execute("SELECT c.id FROM companies c WHERE NOT EXISTS (SELECT 1 FROM sessions s WHERE s.company_id=c.id) LIMIT 1").fetchone()[0]
        # The shipped data need not contain an account empty in every dimension.
        # Empty only the legacy recommendations of one existing temporary account.
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("DELETE FROM opportunities WHERE company_id=1")
        connection.commit()
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    purchase = get(client, "purchases", company_id).json()
    assert purchase["orders"]["items"] == []
    assert purchase["summary"]["completed_value_paise"] == 0
    assert purchase["summary"]["currency"] is None
    assert purchase["summary"]["most_recent_completed_purchase"] is None
    assert get(client, "activity", no_activity).json()["events"]["items"] == []
    assert get(client, "opportunities").json()["opportunities"]["items"] == []
    assert len(get(client, "brief").json()["locations"]) > 1


@pytest.mark.parametrize("section,key", [("purchases", "orders"), ("activity", "events"), ("signals", "signals"), ("identity", "matches"), ("opportunities", "opportunities"), ("evidence", "evidence")])
def test_deterministic_pages_and_boundaries(client, section, key):
    complete = get(client, section, page_size=100).json()[key]
    first = get(client, section, page_size=1).json()[key]
    second = get(client, section, page=2, page_size=1).json()[key]
    assert first["total"] == second["total"] == complete["total"]
    assert first["items"] == complete["items"][:1]
    assert second["items"] == complete["items"][1:2]
    assert get(client, section, page=2147483647).json()[key]["items"] == []


def test_activity_matches_observed_records_and_is_chronological(client, database_path):
    body = get(client, "activity", page_size=100).json()
    with closing(sqlite3.connect(database_path)) as connection:
        expected = connection.execute("SELECT COUNT(*) FROM activity_events e JOIN sessions s ON s.id=e.session_id WHERE s.company_id=1").fetchone()[0]
    assert body["summary"]["event_count"] == expected
    assert sum(body["summary"]["events_by_type"].values()) == expected
    ordering = [(row["event_time"], row["id"]) for row in body["events"]["items"]]
    assert ordering == sorted(ordering, reverse=True)
    assert get(client, "activity", session_page=2147483647).json()["sessions"]["items"] == []
    assert "not completed transactions" in body["interpretation"]


def test_signal_history_and_stored_opportunity_cutoffs(client):
    now = get(client, "signals", as_of="2026-11-28T00:00:00Z").json()["signals"]["items"]
    future = get(client, "signals", as_of="2030-01-01T00:00:00Z").json()["signals"]["items"]
    assert now and future
    assert any(row["freshness"]["eligible"] for row in now)
    assert all(not row["freshness"]["eligible"] for row in future)
    assert {row["id"] for row in now} == {row["id"] for row in future}
    assert all(row["source"]["reliability"] <= 1 for row in future)
    historic = get(client, "opportunities").json()["opportunities"]["items"]
    assert historic and all(row["freshness_status"] == "historical_evaluation" and not row["is_current"] for row in historic)
    at_cutoff = get(client, "opportunities", as_of="2026-11-26T00:00:00Z").json()["opportunities"]["items"]
    assert all(row["freshness_status"] == "at_evaluation_cutoff" for row in at_cutoff)
    assert all(row["scope"] == "legacy_single_supplier_unattributed" and row["supplier_company_id"] is None for row in historic)
    assert all(row["catalogue_owners"] for row in historic)
    assert any(row["revisions"] for row in historic)
    not_yet = get(client, "opportunities", as_of="2000-01-01T00:00:00Z").json()["opportunities"]["items"]
    assert all(row["freshness_status"] == "future_evaluation" and not row["is_current"] for row in not_yet)
    assert all(row["supporting_evidence"] == [] and row["revisions"] == [] for row in not_yet)


@pytest.mark.parametrize("phase", ["stale", "expired", "completed", "conflicting"])
def test_signal_lifecycle_is_qualified_not_hidden(database_path, phase):
    with closing(sqlite3.connect(database_path)) as connection:
        signal_id = connection.execute("SELECT id FROM business_signals WHERE company_id=1 ORDER BY id LIMIT 1").fetchone()[0]
        connection.execute("""UPDATE business_signals SET signal_type='project',status='active',
            project_status='unknown',expires_at=NULL,published_at='2026-11-20T00:00:00+00:00',
            discovered_at='2026-11-20T00:00:00+00:00',last_seen='2026-11-20T00:00:00+00:00' WHERE id=?""", (signal_id,))
        if phase == "stale":
            connection.execute("UPDATE business_signals SET published_at='2026-07-21T00:00:00+00:00',discovered_at='2026-07-21T00:00:00+00:00',last_seen='2026-07-21T00:00:00+00:00' WHERE id=?", (signal_id,))
        elif phase == "expired":
            connection.execute("UPDATE business_signals SET expires_at='2026-11-27T00:00:00+00:00' WHERE id=?", (signal_id,))
        elif phase == "completed":
            connection.execute("UPDATE business_signals SET project_status='completed' WHERE id=?", (signal_id,))
        else:
            connection.execute("UPDATE business_signals SET status='conflicting' WHERE id=?", (signal_id,))
        connection.commit()
    with TestClient(create_app(Settings(database_path))) as client:
        row = next(row for row in get(client, "signals").json()["signals"]["items"] if row["id"] == signal_id)
        assert row["freshness"]["effective_status"] == phase
        assert row["freshness"]["eligible"] is False


def test_nullable_identity_and_profile_fields_stay_null(database_path):
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("UPDATE companies SET description=NULL,website=NULL,company_size=NULL,industry=NULL WHERE id=1")
        connection.execute("UPDATE company_records SET gstin=NULL,domain=NULL,pin_code=NULL WHERE id IN (SELECT record_id FROM record_links WHERE company_id=1)")
        connection.commit()
    with TestClient(create_app(Settings(database_path))) as client:
        profile = get(client, "brief").json()["company"]
        assert all(profile[key] is None for key in ("description", "website", "company_size", "industry"))
        records = get(client, "identity").json()["source_records"]
        assert records and all(row["gstin"] is None and row["domain"] is None for row in records)


def evidence_ids(value):
    found = set()
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "evidence_id" and isinstance(item, int):
                found.add(item)
            elif key == "evidence_ids":
                found.update(item)
            else:
                found.update(evidence_ids(item))
    elif isinstance(value, list):
        for item in value:
            found.update(evidence_ids(item))
    return found


def test_all_returned_provenance_ids_resolve_in_account_context(client, database_path):
    refs = set()
    for section in SECTIONS[:-1]:
        refs.update(evidence_ids(get(client, section, page_size=1).json()))
    assert refs
    for identifier in refs:
        resolved = get(client, "evidence", evidence_id=identifier).json()["evidence"]
        assert resolved["total"] == 1
        assert resolved["items"][0]["id"] == identifier
    with closing(sqlite3.connect(database_path)) as connection:
        unrelated = connection.execute("SELECT id FROM evidence WHERE entity_id=5 AND attribute_name='industry' LIMIT 1").fetchone()[0]
    assert get(client, "evidence", evidence_id=unrelated).json()["evidence"]["items"] == []


def test_private_payloads_are_not_exposed(database_path):
    canary = "PRIVATE_CANARY_DO_NOT_RETURN"
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("UPDATE company_records SET raw_email=?,raw_phone=?,raw_address=? WHERE id IN (SELECT record_id FROM record_links WHERE company_id=1)", (canary, canary, canary))
        connection.execute("UPDATE sessions SET source_ip=?,device_identifier=?,user_agent=? WHERE company_id=1", (canary, canary, canary))
        connection.execute("UPDATE activity_events SET details=? WHERE session_id IN (SELECT id FROM sessions WHERE company_id=1)", (json.dumps({"secret": canary}),))
        row_id = connection.execute("SELECT id FROM evidence WHERE entity_id=1 LIMIT 1").fetchone()[0]
        connection.execute("UPDATE evidence SET attribute_name='raw_email',observed_value=?,supporting_text=? WHERE id=?", (canary, canary, row_id))
        connection.commit()
    with TestClient(create_app(Settings(database_path))) as client:
        for section in SECTIONS:
            response = get(client, section)
            assert response.status_code == 200, response.text
            assert canary not in response.text
        row = get(client, "evidence", evidence_id=row_id).json()["evidence"]["items"][0]
        assert row["redacted"] and row["value"] is None and row["explanation"] is None


@pytest.mark.parametrize("section", SECTIONS)
def test_database_failures_are_safe(client, section):
    def fail(*args):
        raise OperationalError("private path", {}, Exception("secret"))
    engine = client.app.state.engine
    event.listen(engine, "before_cursor_execute", fail)
    try:
        response = get(client, section)
    finally:
        event.remove(engine, "before_cursor_execute", fail)
    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}


def test_gets_do_not_call_mutating_services_and_close_connections(client, database_path, monkeypatch):
    from nextrace import analytics, graph, identity, pathfinder, projects, provenance, temporal
    def forbidden(*args, **kwargs):
        raise AssertionError("A read-only request called a mutation/evaluation service")
    for module, names in [
        (analytics, ["refresh_opportunities"]), (graph, ["materialize", "review_relationship"]),
        (identity, ["resolve", "review_match"]), (pathfinder, ["evaluate_request", "next_need_for_business"]),
        (projects, ["sync_project_requirements"]), (provenance, ["observe", "snapshot_opportunity"]),
        (temporal, ["update_company_profile", "set_source_status"]),
    ]:
        for name in names:
            monkeypatch.setattr(module, name, forbidden)
    before = hashlib.sha256(database_path.read_bytes()).hexdigest()
    engine = client.app.state.engine
    active = set()
    def checkout(connection, record, proxy):
        active.add(id(connection))
    def checkin(connection, record):
        active.discard(id(connection))
    def readonly(connection, cursor, statement, *args):
        assert statement.lstrip().upper().startswith(("SELECT", "PRAGMA")), statement
    event.listen(engine, "checkout", checkout)
    event.listen(engine, "checkin", checkin)
    event.listen(engine, "before_cursor_execute", readonly)
    for section in SECTIONS:
        assert get(client, section).status_code == 200
        assert not active
    with ThreadPoolExecutor(max_workers=8) as workers:
        statuses = list(workers.map(lambda section: get(client, section).status_code, SECTIONS * 2))
    assert all(status == 200 for status in statuses)
    assert not active
    assert hashlib.sha256(database_path.read_bytes()).hexdigest() == before
