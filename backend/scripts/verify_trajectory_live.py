"""Verify all accounts and offered provenance using actual local HTTP GETs."""

import argparse
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.schemas import trajectory as t  # noqa: E402

SUFFIXES = ["", "/timeline", "/signals", "/opportunities", "/metadata"]
MODELS = [t.TrajectoryOverviewResponse, t.TimelineResponse, t.SignalLifecycleResponse,
          t.OpportunityEvolutionResponse, t.TrajectoryMetadataResponse]


def refs(value, evidence, nodes, edges):
    if isinstance(value, dict):
        evidence.update(value.get("evidence_ids", []))
        if "evidence_id" in value:
            evidence.add(value["evidence_id"])
        if value.get("node_id"):
            nodes.add(value["node_id"])
        if value.get("edge_id"):
            edges.add(value["edge_id"])
        for child in value.values():
            refs(child, evidence, nodes, edges)
    elif isinstance(value, list):
        for child in value:
            refs(child, evidence, nodes, edges)


def verify(base_url, baseline_openapi=None):
    def read(path, params=None):
        url = base_url.rstrip("/") + path + ("?" + urlencode(params, doseq=True) if params else "")
        started = time.perf_counter()
        with urlopen(url, timeout=45) as response:
            raw = response.read()
        return json.loads(raw), len(raw), (time.perf_counter() - started) * 1000

    directory = read("/api/companies", {"page_size": 100})[0]
    assert directory["total"] == len(directory["items"]) == 28

    def check(company):
        cid = str(company["id"])
        prefix = f"/api/companies/{cid}"
        pin = {"as_of": read(prefix + "/brief")[0]["as_of"]}
        payloads = []
        for suffix, model in zip(SUFFIXES, MODELS):
            options = {**pin}
            if suffix == "/timeline":
                options["page_size"] = 100
            elif suffix == "/signals":
                options.update(page_size=100, requirement_page_size=100)
            elif suffix == "/opportunities":
                options.update(page_size=100, revision_page_size=100, suggestion_page_size=100)
            data = read(prefix + "/trajectory" + suffix, options)[0]
            model.model_validate(data)
            assert data["company_id"] == cid and data["as_of"] == pin["as_of"]
            payloads.append(data)
            for key, parameter in {"timeline": "page", "signals": "page", "requirements": "requirement_page",
                                   "opportunities": "page", "revisions": "revision_page", "suggested_customers": "suggestion_page"}.items():
                if key in data:
                    for page in range(2, data[key]["total_pages"] + 1):
                        more = read(prefix + "/trajectory" + suffix, {**options, parameter: page})[0]
                        model.model_validate(more)
                        payloads.append(more)
        overview = payloads[0]
        timeline = next(value for value in payloads if "timeline" in value)
        metadata = next(value for value in payloads if "event_kinds" in value)
        assert timeline["timeline"]["total"] == overview["past"]["timeline_item_count"]
        assert sum(row["applicable_count"] for row in metadata["event_kinds"]) == timeline["timeline"]["total"]
        evidence, nodes, edges = set(), set(), set()
        refs(payloads, evidence, nodes, edges)
        redacted = 0
        for identifier in sorted(evidence):
            assert isinstance(identifier, str) and identifier.isdecimal()
            response = read(prefix + "/evidence", {**pin, "evidence_id": identifier})[0]["evidence"]
            assert response["total"] == 1 and str(response["items"][0]["id"]) == identifier
            if response["items"][0]["redacted"]:
                redacted += 1
                assert response["items"][0]["value"] is None and response["items"][0]["explanation"] is None
        graph = read(prefix + "/graph", {**pin, "depth": 3, "max_nodes": 200, "max_edges": 400})[0]
        graph_nodes, graph_edges = {row["id"] for row in graph["nodes"]}, {row["id"] for row in graph["edges"]}
        detail_checks = 0
        for collection, identifiers, visible, singular in [("nodes", nodes, graph_nodes, "node"), ("edges", edges, graph_edges, "edge")]:
            # Full graph membership checks every offered reference; direct detail
            # GETs verify a sample and any item beyond the bounded returned radius.
            inspect = identifiers - visible
            if identifiers:
                inspect.add(sorted(identifiers)[0])
            for identifier in sorted(inspect):
                detail = read(prefix + f"/graph/{collection}/{quote(identifier, safe='')}", pin)[0]
                assert detail[singular]["id"] == identifier and detail["as_of"] == pin["as_of"]
                detail_checks += 1
        return {"company_id": cid, "trajectory_endpoint_checks": 5, "as_of": pin["as_of"],
            "timeline_items": timeline["timeline"]["total"], "purchase_value_paise": overview["past"]["purchases"]["completed_value_paise"],
            "activity_count": overview["past"]["activity"]["event_count"], "signal_states": overview["present"]["signal_freshness_counts"],
            "revision_count": overview["future"]["stored_revision_count"], "suggestion_count": overview["future"]["stored_suggested_customer_count"],
            "evidence_lookup_checks": len(evidence), "redacted_evidence_checks": redacted,
            "graph_reference_checks": len(nodes) + len(edges), "graph_detail_http_checks": detail_checks}

    with ThreadPoolExecutor(max_workers=4) as pool:
        companies = list(pool.map(check, directory["items"]))
    historical = []
    for reference in ["2000-01-01T00:00:00Z", "2026-11-20T00:00:00Z", "2026-11-26T00:00:00Z", "2027-03-01T00:00:00Z"]:
        for suffix, model in zip(SUFFIXES, MODELS):
            value = read("/api/companies/1/trajectory" + suffix, {"as_of": reference})[0]
            model.model_validate(value)
            assert value["as_of"] == reference
            historical.append({"path_suffix": suffix, "as_of": reference, "passed": True})
    invalid = []
    for suffix, params, status in [
        ("", {"as_of": "2026-11-28T00:00:00"}, 422),
        ("/timeline", {"from": "2026-11-28T00:00:00Z", "to": "2026-11-27T00:00:00Z"}, 422),
        ("/timeline", {"event_kinds": "forecast_order"}, 422),
        ("/timeline", {"page_size": 101}, 422),
        ("/signals", {"signal_id": 633}, 404),
        ("/opportunities", {"opportunity_id": 12}, 404),
    ]:
        try:
            read("/api/companies/1/trajectory" + suffix, {"as_of": "2026-11-28T00:00:00Z", **params})
            raise AssertionError("Expected scoped/validation error")
        except HTTPError as error:
            assert error.code == status
            invalid.append({"suffix": suffix, "params": params, "status": status})
    filtered = read("/api/companies/1/trajectory/timeline", {"as_of": "2026-11-28T00:00:00Z",
        "from": "2026-11-18T00:00:00Z", "to": "2026-11-26T00:00:00Z", "event_kinds": ["signal_published", "signal_discovered"]})[0]
    assert filtered["timeline"]["total"] == 4
    benchmarks = []
    for cid in (1, 13, 677):
        pin = {"as_of": "2026-11-28T00:00:00Z"}
        for suffix in SUFFIXES:
            runs = [read(f"/api/companies/{cid}/trajectory" + suffix, pin) for _ in range(3)]
            elapsed = [result[2] for result in runs]
            benchmarks.append({"company_id": str(cid), "suffix": suffix or "/", "runs": 3,
                "median_ms": round(statistics.median(elapsed), 2), "minimum_ms": round(min(elapsed), 2),
                "maximum_ms": round(max(elapsed), 2), "response_bytes": runs[-1][1]})
    compatibility = None
    if baseline_openapi:
        before = json.loads(Path(baseline_openapi).read_text(encoding="utf-8"))
        after = read("/openapi.json")[0]
        changed_paths = [key for key, value in before["paths"].items() if after["paths"].get(key) != value]
        changed_schemas = [key for key, value in before["components"]["schemas"].items() if after["components"]["schemas"].get(key) != value]
        assert not changed_paths and not changed_schemas
        compatibility = {"existing_paths": len(before["paths"]), "existing_schemas": len(before["components"]["schemas"]),
            "changed_paths": changed_paths, "changed_schemas": changed_schemas,
            "new_paths": sorted(set(after["paths"]) - set(before["paths"]))}
    report = {"captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "trajectory_endpoint_checks_passed": sum(row["trajectory_endpoint_checks"] for row in companies),
        "evidence_lookup_checks_passed": sum(row["evidence_lookup_checks"] for row in companies),
        "graph_reference_checks_passed": sum(row["graph_reference_checks"] for row in companies),
        "graph_detail_http_checks_passed": sum(row["graph_detail_http_checks"] for row in companies),
        "companies": companies, "historical_reference_checks": historical, "invalid_query_checks": invalid,
        "filtered_timeline_total": filtered["timeline"]["total"], "benchmarks": benchmarks, "existing_openapi": compatibility,
        "performance_note": "Three sequential warm local HTTP GETs per endpoint/configuration after the concurrent company verification. Observations only, not production throughput or user-load guarantees."}
    (ROOT / "docs/TRAJECTORY_INTELLIGENCE_VERIFICATION.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Passed {report['trajectory_endpoint_checks_passed']} trajectory endpoint checks across {len(companies)} companies; "
          f"{report['evidence_lookup_checks_passed']} exact evidence lookups; {report['graph_reference_checks_passed']} graph-reference checks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--baseline-openapi")
    args = parser.parse_args()
    verify(args.base_url, args.baseline_openapi)
