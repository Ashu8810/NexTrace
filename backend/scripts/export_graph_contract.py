"""Capture real read-only graph examples and their actual OpenAPI schemas."""

import argparse
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]


def export(base_url: str):
    examples = {}

    def read(path, params=None, name=None):
        query = urlencode(params or {}, doseq=True)
        url = base_url.rstrip("/") + path + ("?" + query if query else "")
        with urlopen(url, timeout=30) as response:
            body = json.load(response)
        if name:
            examples[name] = {"path": path, "query": params or {}, "response": body}
        return body

    brief = read("/api/companies/1/brief")
    reference = {"as_of": brief["as_of"]}
    full = read("/api/companies/1/graph", {**reference, "depth": 3, "max_nodes": 200, "max_edges": 400})
    signal = next(node for node in full["nodes"] if node["entity_kind"] == "business_signals")
    signal_edge = next(edge for edge in full["edges"] if edge["target"] == signal["id"] and edge["relationship_type"] == "COMPANY_HAS_SIGNAL")
    read("/api/companies/1/graph", {**reference, "max_nodes": 4, "max_edges": 5}, "company_graph")
    read(f"/api/companies/1/graph/nodes/{signal['id']}/neighbors", {**reference, "depth": 1, "max_nodes": 4, "max_edges": 5}, "node_expansion")
    read(f"/api/companies/1/graph/nodes/{signal['id']}", reference, "node_details")
    read(f"/api/companies/1/graph/edges/{signal_edge['id']}", reference, "relationship_details")
    read("/api/companies/1/graph", {**reference, "relationship_types": ["COMPANY_HAS_SIGNAL"], "freshness_states": ["conflicting"]}, "filtered_graph")
    refs = {key for item in [*full["nodes"], *full["edges"]] for key in item["evidence_ids"]}
    evidence = read("/api/companies/1/evidence", {**reference, "page_size": 100})
    cited = next(row for row in evidence["evidence"]["items"] if row["redacted"] and str(row["id"]) in refs)
    read("/api/companies/1/evidence", {**reference, "evidence_id": cited["id"]}, "evidence_inspection")
    read("/api/companies/1/graph/metadata", reference, "metadata")
    supplier = read("/api/companies/677/graph", {**reference, "depth": 3, "max_nodes": 200, "max_edges": 400})
    suggestion = next(edge for edge in supplier["edges"] if edge["relationship_kind"] == "suggested")
    read(f"/api/companies/677/graph/edges/{suggestion['id']}", reference, "suggested_customer_unavailable_evidence")
    document = read("/openapi.json")
    schemas = document["components"]["schemas"]
    selected = {}

    def visit(value):
        if isinstance(value, dict):
            if "$ref" in value:
                name = value["$ref"].split("/")[-1]
                if name not in selected:
                    selected[name] = schemas[name]
                    visit(schemas[name])
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    paths = {path: routes for path, routes in document["paths"].items() if "/graph" in path}
    visit(paths)
    (ROOT / "docs/KNOWLEDGE_GRAPH_SCHEMAS.json").write_text(json.dumps(
        {"openapi": document["openapi"], "paths": paths, "components": {"schemas": selected}}, indent=2) + "\n", encoding="utf-8")
    (ROOT / "docs/knowledge_graph_examples.json").write_text(json.dumps(
        {"company": brief["company"]["legal_name"], "as_of": brief["as_of"], "examples": examples}, indent=2) + "\n", encoding="utf-8")
    appendix = ["\n## Captured live JSON examples\n", "These complete responses were obtained from the running API over the existing synthetic database. Small graph limits deliberately demonstrate truncation. No rows were seeded or modified.\n"]
    for name, example in examples.items():
        appendix.extend([f"### {name.replace('_', ' ').title()}\n", f"`GET {example['path']}?{urlencode(example['query'], doseq=True)}`\n", "```json\n" + json.dumps(example["response"], indent=2) + "\n```\n"])
    contract = ROOT / "docs/KNOWLEDGE_GRAPH_API.md"
    text = contract.read_text(encoding="utf-8").split("\n## Captured live JSON examples")[0]
    contract.write_text(text.rstrip() + "\n" + "\n".join(appendix), encoding="utf-8")
    print(f"Captured {len(examples)} real examples and {len(selected)} referenced schemas at {brief['as_of']}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    export(parser.parse_args().base_url)
