"""Verify real local account/graph APIs and measure bounded HTTP responses.

Only GET requests are issued. Writes are limited to the JSON verification report.
"""

import argparse
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.schemas import knowledge_graph as g  # noqa: E402


def verify(base_url: str):
    def read(path, params=None):
        url = base_url.rstrip("/") + path + ("?" + urlencode(params, doseq=True) if params else "")
        with urlopen(url, timeout=30) as response:
            raw = response.read()
        return json.loads(raw), len(raw)

    companies = read("/api/companies", {"page_size": 100})[0]
    if companies["total"] != len(companies["items"]):
        raise RuntimeError("Live verification expects the supplied complete MVP directory (at most 100 accounts)")

    def check(company):
        cid = company["id"]
        prefix = f"/api/companies/{cid}"
        brief = read(prefix + "/brief")[0]
        ref = {"as_of": brief["as_of"]}
        for section in ["purchases", "activity", "signals", "identity", "opportunities", "evidence"]:
            body = read(prefix + "/" + section, ref)[0]
            assert body["company_id"] == cid and body["as_of"] == brief["as_of"]
        default = read(prefix + "/graph", ref)[0]
        g.GraphResponse.model_validate(default)
        maximum = read(prefix + "/graph", {**ref, "depth": 3, "max_nodes": 200, "max_edges": 400})[0]
        g.GraphResponse.model_validate(maximum)
        meta = read(prefix + "/graph/metadata", ref)[0]
        g.MetadataResponse.model_validate(meta)
        node = read(prefix + f"/graph/nodes/entity:{cid}", ref)[0]
        g.NodeResponse.model_validate(node)
        expanded = read(prefix + f"/graph/nodes/entity:{cid}/neighbors", ref)[0]
        g.GraphResponse.model_validate(expanded)
        graph_checks = 5
        if maximum["edges"]:
            edge = read(prefix + "/graph/edges/" + maximum["edges"][0]["id"], ref)[0]
            g.EdgeResponse.model_validate(edge)
            assert edge["as_of"] == brief["as_of"] and edge["company_id"] == str(cid)
            graph_checks += 1
        for body in (default, maximum, meta, node, expanded):
            assert body["as_of"] == brief["as_of"] and body["company_id"] == str(cid)
        nodes = {row["id"] for row in maximum["nodes"]}
        assert len(nodes) == maximum["returned_node_count"] and maximum["root_node_id"] in nodes
        assert all(row["source"] in nodes and row["target"] in nodes for row in maximum["edges"])
        return dict(company_id=str(cid), account_checks=7, graph_checks=graph_checks,
                    nodes=len(nodes), edges=len(maximum["edges"]))

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(check, companies["items"]))
    benchmarks = []
    for cid in (1, 13, 677):
        ref = read(f"/api/companies/{cid}/brief")[0]["as_of"]
        for mode, options in [("default", {}), ("maximum", {"depth": 3, "max_nodes": 200, "max_edges": 400})]:
            elapsed = []
            for _ in range(5):
                started = time.perf_counter()
                body, size = read(f"/api/companies/{cid}/graph", {"as_of": ref, **options})
                elapsed.append((time.perf_counter() - started) * 1000)
            benchmarks.append(dict(company_id=str(cid), configuration=mode, runs=5,
                median_ms=round(statistics.median(elapsed), 2), minimum_ms=round(min(elapsed), 2),
                maximum_ms=round(max(elapsed), 2), response_bytes=size,
                nodes=body["returned_node_count"], edges=body["returned_edge_count"], truncation=body["truncation"]))
    report = dict(captured_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        account_checks_passed=sum(row["account_checks"] for row in results),
        graph_checks_passed=sum(row["graph_checks"] for row in results), companies=results, benchmarks=benchmarks,
        benchmark_note="Five sequential local HTTP GETs per configuration, real synthetic data, warm server/SQLite caches, no persistent graph cache. Observations, not production throughput or user-load benchmarks.")
    target = ROOT / "docs/KNOWLEDGE_GRAPH_VERIFICATION.json"
    if target.exists():
        prior = json.loads(target.read_text(encoding="utf-8"))
        report["prior_benchmark_observations"] = prior.get("prior_benchmark_observations", prior["benchmarks"])
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Passed {report['account_checks_passed']} account and {report['graph_checks_passed']} graph checks across {len(results)} companies.")
    print(json.dumps(benchmarks, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    verify(parser.parse_args().base_url)
