# Opportunity Pathfinder

`/pathfinder` is a guided supplier-driven investigation workflow. It runs the **unmodified original Pathfinder engine on demand**, rather than redisplaying the same stored recommendations. Authoritative SQLite files remain read-only and byte-identical. Stored authoritative evaluations have their own history section.

## API

| Method and path | Purpose |
| --- | --- |
| `GET /api/pathfinder/metadata` | Actual supplier profiles/catalogues/capabilities, recognized products, candidate capability criteria, industry/region/city options, original method and default weights. Optional aware `as_of`. |
| `POST /api/pathfinder/evaluate` | Validated business brief → original-engine session evaluation. Never writes to an authoritative database. |
| `GET /api/pathfinder/evaluations` | Stored history with cutoff, recording time, supplier/objective and original result counts. Optional aware `as_of`, `page`, `page_size` (1–50). |
| `GET /api/pathfinder/evaluations/{evaluation_id}` | Original retained ranks, score factors, full allowlisted request scope and policy. |
| `GET /api/pathfinder/evaluations/{evaluation_id}/companies/{company_id}` | Selected stored candidate, scoped authoritative observations/evidence and review prompt. |
| `GET /api/pathfinder/sessions/{token}/companies/{company_id}` | Selected transient candidate; expires with its bounded server session. |

Generated reachable Pydantic contracts: `OPPORTUNITY_PATHFINDER_SCHEMAS.json`; strict generated TypeScript: `frontend/src/api/pathfinderTypes.ts`. All 35 prior paths and all 185 prior schemas are frozen in `PHASE_6_BASELINE_OPENAPI.json` and checked unchanged. Total path count is 41. The original 20/138, Phase 4 27/157 and Phase 5 31/170 contract checks remain.

IDs are decimal strings. Session IDs use `session:<random token>` and never represent persistent evaluation, recommendation, graph or hypothetical-company IDs. Temporary paths and raw payloads are not returned. Metadata and existing APIs remain GET-only; only computational evaluation uses POST. Path-scoped CORS permits POST only on `/api/pathfinder/evaluate` for the same explicit development origins; existing company-route POST preflight remains rejected.

## Validated business brief

Existing mode: `mode=existing`, a real catalogue `supplier_id`, optional repeated-in-JSON `product_ids` (at most 50), `categories` (at most 20). No product/category selection uses the entire supplier catalogue. Original semantics are restrictive: categories narrow the catalogue, and explicitly selected products must belong to those categories. This differs from Phase 6's union semantics. A supplier change clears incompatible selections.

Custom mode: `mode=custom`, `business_name` (2–120 characters), optional recognized `business_industry`, recognized products/categories and no existing supplier ID. A fresh hypothetical Company and user-declared, unverified catalogue evidence are created only inside the temporary copy. Declarations are timestamped now, not fabricated as historical offerings at the selected cutoff. No existing identity, transaction history, reference customers or capabilities are copied to it. Declared industry is profile context, not an extra scoring factor. There is no arbitrary free-text semantic product matching. A hypothetical supplier is never passed to authoritative supplier filters.

`objective` is nonempty free text, 4–500 characters. There is **one method**, `objective_rules_v1`; there are no invented acquisition/expansion/project objective identifiers. Objective keywords refine project relevance under the original engine. Prior supplier-order exclusions make existing-customer expansion unsupported.

`required_capabilities` selects at most 10 recognized **candidate** capability names. These are desired customer attributes, not the requesting supplier's own capability selection. The original method uses substring matching of recorded names/details, confirmation age and supported/denied/conflicting states. `strict_required=true` excludes unknown/conflicting required capabilities as well. A denied required capability already excludes by default. Supplier capabilities remain public profile context and are not secretly added to scoring.

`target_industries` (maximum 13) and `target_regions` (maximum 20) use actual metadata. They are original scoring preferences, not hard filters. Region strings match stored state/city/district/PIN context; the structured UI offers actual states/cities and the original `South India` expansion. No new geocoding is performed.

`result_state_id`/`result_city_id` are clearly labelled **post-evaluation filters** over the bounded ranked pool. City/state membership is validated. They do not rescore candidates or rewrite original ranks. The client may display company-name order while retaining each original rank.

`min_score` is the original supported finite threshold, 0–100. `limit` is 1–50 (UI 10/20/50). The engine computes its original top 100 before result geography and the display limit. The response reports actual dataset size, ranked-pool size, returned count, post-filter omissions and explicit exclusion rows. It does not invent a complete pre-limit eligible count; the protected engine silently skips some candidates below the threshold or outside explicit restrictions.

The 32 KB request body is bounded before JSON parsing. Unknown body keys (including paths, SQL, weights, arbitrary method names or function names), duplicate selections and invalid catalogue/preferences fail with 422. Existing 404/422/503 conventions apply. Missing/expired sessions and out-of-result candidate details are 404. Capacity/work/timeout failures are safe 503 responses, with no private exception details.

## Original engine and scoring

Inspected `pathfinder.create_request`, `evaluate_request`, `_candidate_context`, `_orders`, `_known_evidence`, `evaluation_results`, `next_need_for_business`; company registration/catalogue helpers; `projects`, `freshness`, `provenance`, `graph`, `identity`, `temporal`, `models`, `db`; prior test/demonstration scripts and reports. `evaluation_results` is not used as a public response because it returns unrestricted evidence text/reference-customer history. `sales_route_graph` is a complete connected-graph projection, not travel optimization; selected evaluation diagrams avoid building it for every candidate.

`create_request` persists the request. `evaluate_request` synchronizes requirements and writes evaluations, recommendations, provenance and `SUGGESTED_CUSTOMER` graph edges. These original calls run only in an isolated copy; no replacement scorer exists.

Default weights: industry .15, product .25, project .20, geography .15, similarity .10, profile .05, capabilities .10. For known factors with positive weights:

```text
score = round(100 * sum(weight * factor) / sum(known weights), 2)
coverage = sum(known weights) / sum(all weights)
confidence = round(candidate.identity_confidence * coverage
                   * mean(evidence.confidence * source.reliability * availability), 4)
```

Availability is 1/.5/.2 for available/unreachable/retired. Unknown factors stay null and are excluded from the score denominator. Original ranks sort score descending, confidence descending, company ID ascending. Product or project support must be positive; industry/geography alone do not establish demand. The score-contribution table uses the known-weight denominator and is mathematically additive only for the recognized method. Unknown stored methods preserve original scores/factors and report contribution values unavailable. No incompatible-evaluation comparison is calculated.

This differs from legacy Next-Need opportunity scores, whose fixed component weights and identity multiplier do not renormalize unknown components. Pathfinder scores are kept separate. Neither score nor confidence is a calibrated conversion probability. No revenue forecast, guaranteed technical fit or purchase date is produced.

The original engine excludes **any** selected-supplier order, including draft/cancelled orders and uncertain canonical links. Unknown-seller historical orders also exclude. The UI separately shows trusted paid/fulfilled completed customers, recorded-only orders, competitor completions and unresolved sellers from existing Territory attribution. Materialized customer edges do not establish completed transactions. No-order history is not proof of a new customer. Original automatic references are up to five highest-value completed customers of the selected supplier; its value ordering does not partition currencies. Private reference identities/purchases are withheld, even when they contributed to confidence or similarity.

## Isolation, budgets and lifetime

`backend/app/services/pathfinder_worker.py` runs in a separate child process with a 45-second parent timeout. The trusted server-selected source opens as SQLite URI `mode=ro` with `query_only=ON`. SQLite backup creates a consistent copy at a unique temporary destination; resolved source and destination must differ, and the destination must not already exist. Direct SQLAlchemy connects only to that temporary file with foreign keys enabled. No initializer, migration, `nextrace.db.connect`, global environment redirection or authoritative graph materialization is called.

Two evaluations per application process may run concurrently; further attempts receive 503. Source/temp size is capped at 128 MiB per evaluation. Worker SQL progress checks add a 40-second deadline, and the parent timeout terminates/waits for the child. All temporary connections, engines/directories and semaphore slots close on success, engine failure and timeout. A cancelled browser request discards its response; the bounded worker may finish until the process budget expires. No durable background queue is created.

Worker table guards: 200 companies, 100,000 activity events, 200,000 evidence rows, 500,000 graph edges, 5,000 signals, 20,000 requirements; result pool at most 100. Supporting identity loads select only needed columns, with at most 5,000 evidence IDs/2 MB identity text per candidate and 15,000 references per evaluation. Serialized worker output is capped at 4 MB before printing. Stored snapshots are checked before loading (64 KB), recommendation payloads at 2 MB, and retained evidence has the same bounds. Stored history is limited to 1,000 evaluations and 50 per page, with snapshot guards before loading. Existing Territory/detail/revision budgets also apply. These are local demonstration limits, not production scalability claims.

Transient entries use random tokens, per-app locking, maximum eight entries and a 15-minute TTL. No global unbounded history/list endpoint exists. The frontend keeps at most three submitted session summaries while mounted, and restores their submitted inputs explicitly. Restart/reset/eviction may lose results. Stored history is authoritative and separate.

## Time, evidence and connected views

Reference precedence is explicit aware `as_of`, configured `NEXTRACE_REFERENCE_TIME`, current UTC; normalized to seconds, years 1990–2100. Execution/recording time remains separate. A live historical-reference run executes now; it is not a run that occurred in the past. Original engine event semantics are retained, including its event-time check without an added session-start filter. Direct authoritative observations use established Territory temporal policies. Latest stored identity, locations, catalogue, source and lifecycle knowledge are not exact as-known-then reconstruction.

Stored history filters by evaluation cutoff and flags later recordings. Detail uses the original evaluation cutoff and retains original supplier/product scope. An allowlisted request-scope view includes strict/minimum-score/result-limit policies, desired roles/sizes, exclusions, reference-customer count, candidate-restriction count and actual freshness policy; no private reference identities are exposed. Stored ranks/scores are never recomputed when browsing.

Summary context is bulk; only a selected candidate builds `AccountContext`. Each live support reference must match the authoritative evidence's ID **and identity** (entity, source, attribute, observed value and observation time), intersect the actual company/reference allowlist and belong to a focal owned entity or selected public product. Temporary requirement/suggestion evidence and private reference-customer contributions remain unavailable. Safe sources omit filesystem references/raw payloads. The native Evidence Inspector handles provenance/redaction/focus/closure. Signals keep actual effective status/eligibility, including conflicting, expired, stale and completed context. Review prompts are labelled evidence-based investigation suggestions, separate from engine output or sent communications.

The selected-opportunity connection view shows requesting-business → selected catalogue (structural input scope) → candidate (inferred engine recommendation). It does not invent persisted graph edges or unsupported product-to-company facts. Exact list/score tables remain accessible. The secondary map reuses IndiaMap and sourced city associations from actual returned companies, groups shared city positions without offsets and links to Territory. City counts overlap and are not economic market estimates. No travel routes are inferred. Restricted geometry requires the existing explicit local opt-in; the workflow remains functional without it.

Account, Constellation, Trajectory, Next-Need, Lead and Territory links preserve representable company/supplier/reference/product context. Broader target context is labelled: Pathfinder objective/capability preference weights do not transfer; hypothetical suppliers have no authoritative supplier filter. Lead details provide a small Pathfinder entry point. Searchable selectors are shared with Phase 6 without redesigning completed pages.

## Local startup and checks

From repository root in PowerShell, after stopping only the intended old backend:

```powershell
$env:NEXTRACE_DATABASE_PATH = (Resolve-Path .\data\nextrace_demo.sqlite).Path
$env:NEXTRACE_REFERENCE_TIME = '2026-11-28T00:00:00Z'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

In another terminal: `cd frontend; npm run dev`; open `http://localhost:5173/pathfinder`. No dependency change, migration or deployment is required. Only local geography testing needs the existing explicit `NEXTRACE_LOCAL_MAP=1` rights opt-in.

Original fixture regressions use `data/nextrace.sqlite` on 8000 with the reference override unset. Enhanced suites use 8002 with pinned reference/CORS for 5174; frontend `VITE_API_BASE_URL=http://127.0.0.1:8002/api` and `node scripts/preview-enhanced.mjs`. Original comparison HTTP uses 8003. The incoming enhanced runtime is restored and owned test services stopped after verification.

Regenerate contracts with `.venv/Scripts/python.exe backend/scripts/export_pathfinder_schema.py`, then `node frontend/scripts/generate-pathfinder-types.mjs --check` after generation. Actual responses/timings, final results, exact inventories and database fingerprints are recorded in the Phase 7 HTTP examples, verification/preservation manifests and root `PHASE_7_REPORT.txt`. Screenshots show actual browser data; any restricted-map captures remain local and ignored.
