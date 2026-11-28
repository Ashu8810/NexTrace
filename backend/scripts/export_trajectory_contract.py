"""Export actual live trajectory schemas/examples; GET requests and documentation writes only."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]


def export(base_url, as_of=None):
    examples = {}

    def read(path, params=None, name=None):
        url = base_url.rstrip("/") + path + ("?" + urlencode(params, doseq=True) if params else "")
        with urlopen(url, timeout=30) as response:
            value = json.load(response)
        if name:
            examples[name] = {"method": "GET", "path": path, "query": params or {}, "response": value}
        return value

    brief = read("/api/companies/1/brief", {"as_of": as_of} if as_of else None)
    pin = {"as_of": brief["as_of"]}
    prefix = "/api/companies/1/trajectory"
    read(prefix, {**pin, "recent_days": 30}, "overview")
    read(prefix + "/timeline", {**pin, "page_size": 3}, "chronological_timeline")
    read(prefix + "/timeline", {**pin, "from": "2026-11-18T00:00:00Z", "to": "2026-11-26T00:00:00Z",
        "event_kinds": ["signal_published", "signal_discovered", "purchase"], "page_size": 10}, "date_filtered_timeline")
    read(prefix + "/signals", {**pin, "page_size": 2, "requirement_page_size": 2}, "signal_lifecycle")
    read(prefix + "/opportunities", {**pin, "page_size": 2, "revision_page_size": 3}, "opportunity_evolution")
    evolution = read(prefix + "/opportunities", {**pin, "page_size": 1, "revision_page_size": 100})
    groups = {}
    for row in evolution["revisions"]["items"]:
        groups.setdefault((row["opportunity_id"], row["evaluation_as_of"]), []).append(row)
    same = next((key for key, rows in groups.items() if len(rows) > 1), None)
    if same:
        read(prefix + "/opportunities", {**pin, "opportunity_id": same[0], "revision_page_size": 100}, "same_cutoff_retained_recordings")
    read(prefix + "/metadata", pin, "metadata")
    read(prefix + "/opportunities", {"as_of": "2000-01-01T00:00:00Z", "page_size": 1, "revision_page_size": 1}, "future_evaluation_at_historical_reference")
    read("/api/companies/677/trajectory/opportunities", {**pin, "page_size": 1, "revision_page_size": 1,
        "suggestion_page_size": 2}, "supplier_stored_suggestions")
    read("/api/companies/13/trajectory", pin, "torquevale_overview")
    timeline = read(prefix + "/timeline", {**pin, "page_size": 100})["timeline"]["items"]
    node = next((item["graph"]["node_id"] for item in timeline if item["graph"] and item["graph"]["node_id"]), None)
    edge = next((item["graph"]["edge_id"] for item in timeline if item["graph"] and item["graph"]["edge_id"]), None)
    if node:
        read(f"/api/companies/1/graph/nodes/{quote(node, safe='')}", pin, "compatible_graph_node")
    if edge:
        read(f"/api/companies/1/graph/edges/{quote(edge, safe='')}", pin, "compatible_graph_relationship")
    cited = {identifier for item in timeline for identifier in item["evidence"]["evidence_ids"]}
    evidence = read("/api/companies/1/evidence", {**pin, "page_size": 100})["evidence"]["items"]
    inspectable = next((item for item in evidence if str(item["id"]) in cited and item["redacted"]), None)
    if inspectable:
        read("/api/companies/1/evidence", {**pin, "evidence_id": str(inspectable["id"])}, "shared_redacted_evidence_lookup")

    document = read("/openapi.json")
    paths = {path: routes for path, routes in document["paths"].items() if "/trajectory" in path}
    selected = {}

    def visit(value):
        if isinstance(value, dict):
            if "$ref" in value:
                name = value["$ref"].split("/")[-1]
                if name not in selected:
                    selected[name] = document["components"]["schemas"][name]
                    visit(selected[name])
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(paths)
    schema_path = ROOT / "docs/TRAJECTORY_INTELLIGENCE_SCHEMAS.json"
    schema_path.write_text(json.dumps({"openapi": document["openapi"], "paths": paths,
        "components": {"schemas": selected}}, indent=2) + "\n", encoding="utf-8")
    (ROOT / "docs/trajectory_intelligence_examples.json").write_text(json.dumps({
        "captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "as_of": brief["as_of"],
        "examples": examples, "comparison": "Deferred; no comparison endpoint was implemented.",
        "requirement_version_note": "The authoritative data has no closed requirement versions. Isolated-copy tests cover persisted version closures; no example was fabricated."}, indent=2) + "\n", encoding="utf-8")
    print(f"Captured {len(examples)} real HTTP examples and {len(selected)} reachable public schemas.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--as-of")
    args = parser.parse_args()
    export(args.base_url, args.as_of)
