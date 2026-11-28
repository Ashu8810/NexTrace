# NexTrace backend

Python 3.12 + FastAPI adapter for the existing NexTrace SQLite database. The
existing database and intelligence modules remain the source of truth.

## Install and run

Run these PowerShell commands from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
cd backend
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

If PowerShell blocks activation, use the virtual environment executables directly:

```powershell
# From the repository root:
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
cd backend
Copy-Item .env.example .env
..\.venv\Scripts\uvicorn.exe app.main:app --reload
```

On macOS/Linux, activate with `source .venv/bin/activate` and copy the environment
example with `cp .env.example .env`; the Python, pip and Uvicorn commands are the same.

Swagger UI: <http://127.0.0.1:8000/docs>. OpenAPI: <http://127.0.0.1:8000/openapi.json>.

Dependencies include the root project's SQLAlchemy/NetworkX dependencies plus
FastAPI, Pydantic v2, Uvicorn and python-dotenv. Pytest and HTTPX run the tests.

## Environment

`NEXTRACE_DATABASE_PATH` defaults to `data/nextrace.sqlite`. Relative paths resolve
from the **repository root**, even when Uvicorn runs from `backend/`. Absolute
paths are also supported. Configuration loads `backend/.env`; an existing process
environment variable takes precedence. Do not commit your `.env`.

```dotenv
NEXTRACE_DATABASE_PATH=data/nextrace.sqlite
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

`NEXTRACE_DATABASE_PATH` is the preferred database configuration variable.
The Python package remains `nextrace` and the database filename remains
`nextrace.sqlite`.

`CORS_ORIGINS` accepts explicit comma-separated HTTP(S) origins. Both local
frontend origins above are allowed by default. Whitespace, duplicate origins,
and trailing slashes are normalized. An explicitly empty value disables
cross-origin access. Wildcards, credentials, URL paths, queries and fragments
are rejected. Existing process variables take precedence over `backend/.env`.

The file must already exist and have NexTrace schema version 3. Missing files,
unsupported schema versions, and incompatible schemas stop startup with an error.
The API never creates a database, seeds data, changes the schema, or runs migrations.

## API

| Method | Endpoint | Response |
| --- | --- | --- |
| GET | `/api/health` | Application status, actual database-read connectivity and app version; 200 when connected, 503 when a database query fails |
| GET | `/api/companies` | Company profiles and pagination metadata |
| GET | `/api/companies/{company_id}` | Canonical company profile plus identifiers, locations and contacts |
| GET | `/api/companies/{company_id}/brief` | Concise typed account summary and bounded previews |
| GET | `/api/companies/{company_id}/purchases` | Paginated order lines, exact completed totals and supplier/currency trends |
| GET | `/api/companies/{company_id}/activity` | Observed events, sessions and product-interest counts |
| GET | `/api/companies/{company_id}/signals` | Stored signals, project requirements, matches and freshness |
| GET | `/api/companies/{company_id}/identity` | Stored source links, identifiers, matches and candidate identities |
| GET | `/api/companies/{company_id}/opportunities` | Stored legacy rankings, supplier limitations, actions and revisions |
| GET | `/api/companies/{company_id}/evidence` | Paginated, privacy-filtered account provenance and scoped evidence lookup |
| GET | `/api/companies/{company_id}/trajectory` | Complete Past, Present and stored Future summaries |
| GET | `/api/companies/{company_id}/trajectory/timeline` | Typed recorded events, inclusive date filters and pagination |
| GET | `/api/companies/{company_id}/trajectory/signals` | Latest signal lifecycle knowledge and persisted requirement versions |
| GET | `/api/companies/{company_id}/trajectory/opportunities` | Independently paginated stored headers, retained revisions and suggestions |
| GET | `/api/companies/{company_id}/trajectory/metadata` | Actual temporal coverage, timestamp meanings, filters and limits |
| GET | `/api/companies/{company_id}/graph` | Bounded, typed account graph with filters and truncation |
| GET | `/api/companies/{company_id}/graph/nodes/{node_id}/neighbors` | Bounded expansion within the same fixed account scope |
| GET | `/api/companies/{company_id}/graph/nodes/{node_id}` | Entity-specific public node details |
| GET | `/api/companies/{company_id}/graph/edges/{edge_id}` | Actual relationship direction, state and evidence availability |
| GET | `/api/companies/{company_id}/graph/metadata` | Semantic legend, filters and exact scoped counts |

Listing accepts `q` (optional, 1–200 characters, whitespace trimmed), `page`
(default 1, 1–2147483647) and `page_size` (default 20, 1–100). Without `q`, all
canonical accounts are listed in ascending database-ID order. Search reuses
`nextrace.analytics.search`, which matches normalized canonical/source names and
also supports GSTIN, domain and phone identifiers. It respects the existing
verified/probable source-link rules. Existing search returns matching IDs in
memory before the API applies SQL pagination; this is suitable for the MVP dataset.

Example requests:

```text
GET /api/companies?q=RoboTech&page=1&page_size=10
GET /api/companies/1
```

Listing response shape:

```json
{"items": [], "total": 0, "page": 1, "page_size": 20, "total_pages": 0}
```

Unmatched searches and pages beyond the last page return 200 with an empty
`items` list. `total` always counts all matches before pagination. Empty result
sets have `total_pages: 0`. Blank search terms and invalid pagination/IDs return
422. Valid positive integer IDs absent from `companies` return
404 with `{"detail": "Company not found"}`. IDs use the actual shared entity
registry identifiers and are not consecutive. The maximum accepted ID is SQLite's
signed 64-bit integer maximum. Database request failures return 503 without SQL,
connection information, or filesystem paths in the response.

Company profile fields use the real `companies` column names, including
`legal_name`, `normalized_name`, `identity_confidence`, and `verification_status`.
Related collections retain their original IDs, source references and stored
confidence values. Dates remain the stored UTC ISO 8601 strings. Detail responses
show current stored records; no contact retention or intelligence refresh runs
as a side effect of reading them.

CORS permits GET requests from the configured explicit origins. The React app
is in `frontend/` and normally runs at `http://localhost:5173`;
`http://127.0.0.1:5173` is also allowed by the API by default. The API has no
authentication or tenant authorization and is intended for the local MVP.

## Database integration and existing architecture

The supplied `data/nextrace.sqlite` is schema version 3, with 37 tables and 28
canonical companies at inspection time. `entities` is a shared identifier
registry. `company_records` retains original source records and `record_links`
maps them to canonical `companies` with confidence states. `company_identifiers`,
`locations` and `contacts` reference those canonical accounts. Orders reference
original records, with line items linked to products. Sessions/activity, business
signals, evidence and graph edges preserve source and temporal context. Version 2
adds project requirements and recommendation history; version 3 adds company roles,
capabilities, supplier offerings and Opportunity Pathfinder tables. Constraints
and indexes enforce identity, provenance and transaction integrity; the inspected
database passes `PRAGMA foreign_key_check`.

The API reuses `nextrace.models` and the existing search service. The legacy
`nextrace.db.connect()` automatically initializes/upgrades databases and changes
journal mode, so this HTTP adapter deliberately does not call it. Instead it
uses the same SQLAlchemy Session pattern and connection settings (foreign keys
enabled, 20-second busy timeout) with SQLite `mode=ro` and `query_only=ON`.
These prevent writes and accidental creation at the connection layer. There is
one engine per app lifespan and one session per request. `NullPool` closes each
DBAPI connection when returned, avoiding thread-local pooling selected by a bare
SQLite creator URL. The engine is also disposed on shutdown. SQLite's normal read-only WAL behavior is retained; the API does not
switch journal mode or use `immutable=1`, so it can observe externally committed
updates. Normal SQLite directory/WAL permissions are still required.

Existing CLI and analytics, ingestion (`nextrace/ingest.py`, not `ingestion.py`),
identity, graph, freshness, project, provenance, temporal and Pathfinder modules
are unchanged. Full intelligence workflows remain callable through those modules;
Phase 2A additionally exposes seven read-only Account Intelligence endpoints. The
existing health/list/detail contracts remain unchanged.

## Tests

From `backend/`, with the virtual environment active:

```powershell
python -m pytest
```

From the repository root, without activation:

```powershell
.\.venv\Scripts\python.exe -m pytest -c backend/pytest.ini backend/tests
```

Tests use SQLite's backup API to snapshot the existing database into Pytest's
temporary directory, then create isolated copies per test. No fabricated tables
or new seed records are used. The empty-database test removes rows only from its
temporary copy. A session-level check verifies the original database, synthetic
input and SQL schema hashes remain unchanged. Tests cover health, connectivity,
read-only enforcement, missing files, refusal to migrate old versions, environment
paths, listing, original/canonical name and identifier search, pagination, detail
relationships, invalid parameters, empty results, database failures, CORS and docs.

## Files

`app/config.py` loads environment settings; `app/database.py` manages safe
connections; `app/main.py` wires lifespan, error handling and CORS. `app/routes/`
contains health/company routes, `app/schemas/company.py` defines validated
responses, and `app/services/company_service.py` handles company queries.
`tests/` contains integration and database protection tests.

## Health and Phase 1.5 verification

The health handler executes a real `SELECT` on `companies`. It reports the
FastAPI application's `version` directly, with no second version constant:

```json
{"status":"ok","database":"connected","version":"0.1.0"}
```

If the read fails, it returns HTTP 503 with `status: "degraded"`,
`database: "unavailable"` and the same application version. Error responses do
not expose SQL, credentials, filesystem paths or internal exceptions. Missing or
incompatible database files stop startup safely rather than initializing them.

The tests retain the original cases and add CORS GET/preflight allow/deny checks,
configuration validation, health version/read checks, identifier searches,
connection closure and rejection of company writes. Preservation checks cover
the original database, schema, synthetic input, intelligence modules and
migration backups. All mutating fixtures use temporary SQLite backup copies.

The Phase 2B frontend consumes the seven read-only Account Intelligence endpoints
below. Territory, Lead Discovery, Next-Need, Opportunity Pathfinder and Trajectory
remain labelled placeholders. No new intelligence generation or schema migrations
are included. See `../frontend/README.md` for workspace behavior and browser checks.

## Phase 2A Account Intelligence contract

See [docs/ACCOUNT_INTELLIGENCE_API.md](../docs/ACCOUNT_INTELLIGENCE_API.md) for
every request parameter, all response fields, complete real synthetic examples,
ordering, errors, privacy rules and recommended Phase 2B section usage. Swagger
also exposes the response models and 404/422/503 contracts.

All seven endpoints accept an optional aware `as_of`. Otherwise they use
`NEXTRACE_REFERENCE_TIME` when configured, or real current UTC when unset. The
effective UTC time and `reference_mode` are always returned. A deliberate demo
configuration can use `NEXTRACE_REFERENCE_TIME=2026-11-26T00:00:00+00:00`.
Do not silently treat the historical dataset as current. This is an event-time
cutoff over current stored identities/lifecycle states, not an as-known-then
historical reconstruction.

Purchase totals use integer storage paise and paid/fulfilled orders only, with
currency/supplier separation and full-result aggregates. Legacy product scores
do not have a supplier ID; current catalogue ownership is reported separately
and never used to invent historical supplier attribution. Stored evaluations
and evidence are qualified for time and verification, not recalculated.

The original `brief()` is reused only through a typed allowlist. Freshness and
project matching reuse existing read-only functions. The adapters never invoke
identity resolution, recommendation refresh, Pathfinder evaluation, graph
materialization, provenance writes or automatic migrations. `NullPool`,
`mode=ro`, `query_only=ON` and request-session cleanup remain unchanged.

Refresh the generated contract appendix from a running backend (repository root):

```powershell
.\.venv\Scripts\python.exe backend/scripts/export_account_contract.py
```

This exporter makes only GET requests and updates the contract's schema/example
appendix. It does not modify the database. Backend tests include schema validity,
all seven routes, scoped evidence resolution, safe errors, nullable fields,
historical/freshness states, exact money, concurrent requests, connection cleanup
and blocked mutation/evaluation calls. Tests that modify data use temporary copies.

## Phase 2C.1 Knowledge Graph backend

See [the Knowledge Graph API contract](../docs/KNOWLEDGE_GRAPH_API.md) for the five
GET routes, every public schema, complete live examples and the React Flow mapping
for Phase 2C.2. This phase adds no graph frontend. Existing account APIs and the
Phase 2B workspace remain unchanged.

The request-local NetworkX MultiDiGraph adapter uses stored entity/edge IDs and
direction within a fixed account allowlist. It preserves parallel edges and
separates stored relationship kind, observed/inferred/structural nature,
confidence state, lifecycle, temporal state and available evidence. Related
companies are public-summary leaves; shared products/sources/evidence never open
other accounts' private graphs. Node and edge inspection enforce the same scope.

Graph references and IDs are decimal/prefixed strings to preserve SQLite integer
precision. The shared account reference dependency accepts aware `as_of`, configured
`NEXTRACE_REFERENCE_TIME`, or current UTC. Pass the Phase 2B pinned reference to
graph expansion, details and the unchanged account evidence endpoint. This is an
event cutoff with latest stored identity/lifecycle/catalogue knowledge, not an
exact historical graph snapshot. Unavailable Pathfinder evidence is counted but
does not relax the existing evidence policy.

Default depth/nodes/edges: 1 / 60 / 120. Maximums: 3 / 200 / 400. Filters apply
before traversal; the root is always retained and disconnected remnants are
removed. Work-budget excess returns an explicit 503. There is no persistent graph
cache, new materialization, database write, identity resolution or ranking refresh.
Only existing opportunity and activity/product foreign keys receive explicitly
labelled response-only projections.

With the backend running, from repository root, capture schemas and examples:

```powershell
.\.venv\Scripts\python.exe backend/scripts/export_graph_contract.py
```

The existing backend test command now includes 88 graph cases in addition to all
165 previous cases. The original OpenAPI route-inventory assertion was extended
with the five additive graph routes. Tests cover scope/privacy, exact stable IDs,
parallel edges/cycles, limits, filtering, dates, all offered evidence references,
unknown confidence, large IDs, no writes and connection closure. Exceptional
fixtures modify isolated temporary database copies only. See
`../PHASE_2C_1_REPORT.txt`, `../docs/KNOWLEDGE_GRAPH_VERIFICATION.json` and
`../docs/PHASE_2C_1_PRESERVATION.json` for actual verification results.

## Phase 3A Trajectory Intelligence backend

The [trajectory contract](../docs/TRAJECTORY_INTELLIGENCE_API.md) documents all
five additive GET routes, exact generated schemas, real HTTP examples and Phase
3B integration. Pass the same aware `as_of` pin to account, trajectory, graph and
evidence requests. This is an event cutoff over latest stored knowledge; retained
snapshots and validity intervals provide only the history actually persisted.
Stored prospective rankings are not forecasts or calibrated probabilities.

IDs and monetary values use decimal strings. Timeline, signals, requirement
versions, product headers, revisions and suggestions have bounded pagination.
Unknown historical fields remain null. Existing evidence scope, graph membership,
read-only connections and original intelligence policies are reused. No frontend,
schema, database records, scoring, lifecycle transitions or intelligence refresh
are added. Work-budget failures return 503 rather than incomplete success.

From the repository root with the backend running:

```powershell
.\.venv\Scripts\python.exe backend/scripts/export_trajectory_contract.py --as-of 2026-11-28T00:00:00Z
.\.venv\Scripts\python.exe backend/scripts/verify_trajectory_live.py
.\.venv\Scripts\python.exe -m pytest -c backend/pytest.ini backend/tests -q
```

The 104 trajectory cases supplement all 253 previous backend cases. The existing
strict OpenAPI inventory includes the five additive paths. Isolated database
copies cover closed requirement versions, missing historical fields, large IDs,
precision, privacy, budgets and read-only failures. See `../PHASE_3A_REPORT.txt`
and `../docs/PHASE_3A_PRESERVATION.json` for executed checks and limitations.
