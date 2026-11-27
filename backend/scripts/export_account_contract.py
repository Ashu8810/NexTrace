"""Refresh the contract's schema appendix and real examples from a running app."""

import argparse
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
SECTIONS = ("brief", "purchases", "activity", "signals", "identity", "opportunities", "evidence")


def export(base_url, company_id, as_of):
    def get(path):
        with urlopen(base_url.rstrip("/") + path, timeout=30) as response:
            return json.load(response)

    document = get("/openapi.json")
    schemas = document["components"]["schemas"]
    names = set()

    def visit(node):
        if isinstance(node, dict):
            if "$ref" in node:
                name = node["$ref"].rsplit("/", 1)[-1]
                if name not in names:
                    names.add(name)
                    visit(schemas[name])
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)

    def type_name(node):
        if "$ref" in node:
            return node["$ref"].rsplit("/", 1)[-1]
        if "anyOf" in node:
            return " or ".join(type_name(item) for item in node["anyOf"])
        if "enum" in node:
            return "enum: " + ", ".join(map(str, node["enum"]))
        if "const" in node:
            return "literal: " + str(node["const"])
        if node.get("type") == "array":
            return "array<" + type_name(node["items"]) + ">"
        if node.get("type") == "object" and isinstance(node.get("additionalProperties"), dict):
            return "map<string, " + type_name(node["additionalProperties"]) + ">"
        return node.get("type", "object") + (" (UTC date-time)" if node.get("format") == "date-time" else "")

    for section in SECTIONS:
        visit(document["paths"]["/api/companies/{company_id}/" + section]["get"]
              ["responses"]["200"]["content"]["application/json"]["schema"])
    if not names:
        raise RuntimeError("No response schemas found; refusing to export an incomplete contract")
    output = "\n\n### Typed model fields\n"
    for name in sorted(names):
        schema = schemas[name]
        output += f"\n#### {name}\n\n| Field | Type | Required |\n| --- | --- | --- |\n"
        for field, definition in schema.get("properties", {}).items():
            required = "yes" if field in schema.get("required", []) else "defaulted"
            output += f"| `{field}` | `{type_name(definition)}` | {required} |\n"
    params = urlencode(dict(as_of=as_of, page_size=1, session_page_size=1))
    for section in SECTIONS:
        response = get(f"/api/companies/{company_id}/{section}?{params}")
        output += (f"\n### Live GET /api/companies/{company_id}/{section}\n\n"
                   f"Reference: `{as_of}`; page sizes 1 where supported.\n\n```json\n"
                   + json.dumps(response, indent=2, ensure_ascii=False) + "\n```\n")
    destination = ROOT / "docs" / "ACCOUNT_INTELLIGENCE_API.md"
    header = destination.read_text(encoding="utf-8").split("\n### Typed model fields", 1)[0].rstrip()
    destination.write_text(header + output, encoding="utf-8")
    print(f"Exported {len(names)} typed models and {len(SECTIONS)} complete live examples")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--company-id", type=int, default=1)
    parser.add_argument("--as-of", default="2026-11-28T00:00:00Z")
    args = parser.parse_args()
    export(args.base_url, args.company_id, args.as_of)
