# NexTrack backend

Python 3.12 + FastAPI adapter for the existing NexTrack SQLite database. The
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

The legacy `NEXTRACE_DATABASE_PATH` name is intentionally preserved; no
`NEXTRACK_DATABASE_PATH` alias is introduced. The Python package remains `nextrace`
and the database filename remains `nextrace.sqlite`.

`CORS_ORIGINS` accepts explicit comma-separated HTTP(S) origins. Both local
frontend origins above are allowed by default. Whitespace, duplicate origins,
and trailing slashes are normalized. An explicitly empty value disables
cross-origin access. Wildcards, credentials, URL paths, queries and fragments
are rejected. Existing process variables take precedence over `backend/.env`.

The file must already exist and have NexTrack schema version 3. Missing files,
unsupported schema versions, and incompatible schemas stop startup with an error.
The API never creates a database, seeds data, changes the schema, or runs migrations.

## API

| Method | Endpoint | Response |
| --- | --- | --- |
| GET | `/api/health` | Application status, actual database-read connectivity and app version; 200 when connected, 503 when a database query fails |
| GET | `/api/companies` | Company profiles and pagination metadata |
| GET | `/api/companies/{company_id}` | Canonical company profile plus identifiers, locations and contacts |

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
this foundation exposes only the requested health/list/detail HTTP routes.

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

The frontend exposes Account Intelligence. Territory, Lead Discovery, Next-Need,
Opportunity Pathfinder and Trajectory remain labelled placeholders. No Phase 2
logic or schema migrations are included. See `../frontend/README.md` for browser
regression commands.
