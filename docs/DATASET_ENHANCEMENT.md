# Phase 3.5 dataset enhancement

The candidate is `data/nextrace_demo.sqlite`; the original fixture remains `data/nextrace.sqlite`. **The application default is unchanged.** Both use exactly the existing V3 tables, columns, constraints, indexes and API contracts. Review the candidate before choosing it for demonstrations. Actual counts, checksums, comparisons and verification results are in [PHASE_3_5_REPORT.txt](../PHASE_3_5_REPORT.txt), [before audit](DATASET_QUALITY_BEFORE.json), [after audit](DATASET_QUALITY_AFTER.json), and [enhanced validation](PHASE_3_5_ENHANCED_VALIDATION.json).

The verified candidate has **110 companies, 235 identity records, 52 products, 10 catalogue suppliers, 688 orders, 893 sessions, 2,938 events and 140 signals** across 19 city markers. It retains 94 requirement versions, 4,602 opportunity revisions and six Pathfinder evaluations. Independent candidate builds are byte-identical with the documented seed/reference. All 110 accounts pass the existing work guards; 270 actual HTTP requests passed with median 115 ms, p95 329 ms and maximum 760 ms in the recorded local run. These are backend/download measurements, not a frontend rendering benchmark.

Useful review accounts: **1** recurring customer, **13** expanding account with versioned requirements, **29** sparse, **41** conflicting project, **45** uncertain identity, **49** no actionable opportunity evidence, **677** supplier, and **1018** aerospace supplier / orders-only in Hyderabad.

## What the original audit established

The original database contains 28 distinct companies, seven industries, nine products, 72 orders, 104 sessions, 296 events and 29 signals. All 28 companies have size `50-200` and identity confidence `0.95`. Twenty-four base accounts each have four sessions and twelve events. Of the 104 sessions, 96 last twelve minutes; all use `mobile`. There are only three distinct ordered event patterns. The original generator cycles sectors/cities, uses 25-day order intervals and repeated quantities, and supplies fixed source reliability tiers and signal confidence/relevance.

This does **not** mean every company, relationship or score is duplicated. The full industry/size/role/capability/location profile combinations are all distinct in the current fixture, and its 101 opportunities already have 56 distinct scores. The audit preserves these findings rather than treating visual similarity as proof of universal duplication. Historical deduplication and privacy deletions also explain why current table counts differ from the original generator's intended row counts.

Some repeated weights belong to protected engine rules: identity matching has fixed component weights and an acceptance cap; source-record field evidence uses `0.9`; order-item/session-event graph links use `0.95`; company record materialization uses a `0.95` fallback. Changing fictional inputs cannot eliminate these constants. The candidate does not repaint relationship confidence, opportunity scores or Pathfinder ranks.

## Provenance boundaries and scenario design

Public facts are kept in `data/geography/`. Only city points, administrative names/codes and concise regional industrial context come from public sources. Fictional company-to-city assignments are separately recorded in `nextrace_demo.manifest.json`. They use shared city markers and never claim a real factory location, street address or verified premises.

All commercial database sources have `kind=synthetic`. Company names begin `Fictional Demo`, registration claims are explicitly excluded, emails/websites use reserved `.example` domains, contact names describe fictional procurement desks, telephone fields are null or clearly synthetic markers, and identifiers begin `SYNTH-`. No real company, employee, purchasing record, browsing history or Udyam aggregate is imported. Public industrial facts are never used as evidence of a fictional account's purchases or projects.

Profiles cover robotics, automotive, electronics, distribution, integration, aerospace, logistics, precision engineering, machine manufacturing, industrial services, drones and additive manufacturing. City-specific choices inform plausible scenario placement; this is an authored demonstration, not a statistically representative sample of India's industrial economy.

Recurring, new, dormant, competitor-customer, prospect, engagement-only, orders-only, sparse, expanding, completed-project, conflicting-project, uncertain-identity, no-actionable-evidence and supplier cases have differentiated activity volumes. Zero observations remain meaningful missing observations, not proof of inactivity. Orders use coherent sector categories, varied quantities and integer-paise discounts; attributed sellers must actually offer every purchased product. Unknown sellers and unresolved sessions remain explicitly unattributed.

The catalogue retains the nine familiar product IDs and adds 43 illustrative products. Subcategories distinguish industrial sensors, machine vision, microcontrollers, embedded systems, motor drivers, stepper/servo motors, PLCs, communication modules, automation accessories, robotics, power supplies, drone electronics and additive components. The nine original top-level category families remain compatible with the existing extraction rules. Several SKU variants share base technical specifications; the audit separately counts specification sets with demo metadata removed. There is no claim that 52 SKUs represent 52 distinct hardware designs. Category matching remains an inferred category fit, not verified technical compatibility. No prices are presented as current real vendor quotations.

## Generation and derived intelligence

`python -m enhancement.generate` reads the authoritative schema and familiar metadata in SQLite read-only mode, creates an empty isolated staging database, and generates fresh commercial/evidence rows. It never copies old graph edges or evidence to unrelated accounts. It reuses `ingest.upsert`, `identity.resolve`, `graph.materialize`, profile/catalogue helpers, `projects.sync_project_requirements`, `analytics.refresh_opportunities`, `pathfinder.create_request`, `pathfinder.evaluate_request`, and the provenance snapshot mechanism. Scores are the actual protected rules' outputs. As in the original seed workflow, supplied fictional source-account keys explicitly associate primary records and most aliases; a representative alias subset and every conflicting/insufficient fragment use the unmodified matcher. This avoids unnecessary quadratic comparisons of already known account keys. The aerospace supplier case is explicitly included rather than left to a chance regional draw.

Temporary evidence/edge lookup indexes speed the offline build and are dropped before publication. The published schema is compared exactly with the original V3 `sqlite_master` definitions. No migration, production index change, map dependency, new backend route or frontend change is introduced.

Generation fixes `PYTHONHASHSEED=0` in a child process and uses a seeded local PRNG. A process-local simulation clock supplies model defaults without editing protected code or changing scoring math. The original datetime class is restored on exit. This clock is never injected into the running API process. Registry initialization timestamps are simulation metadata, not a claim about historical business knowledge. Business event dates are generated before the configured reference; retention/expiry dates and later recording metadata may follow it.

Opportunity evaluations retain three distinct cutoffs: reference minus 180 days, minus 60 days, and the reference. They are recorded at distinct simulated times on the reference day. Expansion signals then receive actual simulated source-content changes through `upsert`, closing previous requirement versions and deriving new requirements/matches. Re-evaluation at the same cutoff retains changed snapshots and actions. Pathfinder stores independent supplier requests and evaluations at two cutoffs.

The schema cannot reconstruct every historical source/profile/lifecycle change. Earlier cutoffs use the supported business-event-time filters and retained snapshots, with latest stored identity/catalogue/status/reliability knowledge where the original engine does so. They are **not complete bitemporal reconstruction**. Legacy opportunity scores remain supplier-unattributed; a seller catalogue does not retroactively attribute those scores. The original graph materializer can produce `CUSTOMER_OF` evidence for stored orders of different statuses; completed-value aggregates and scoring still use the engine's paid/fulfilled rules.

## Reproduce safely

Run from the repository root with the existing Python environment (Python 3.12 used for verification):

```powershell
.\.venv\Scripts\python.exe -m enhancement.generate `
  --seed 3501 --companies 110 --reference '2026-11-28T00:00:00+00:00' `
  --output data\nextrace_demo_review.sqlite

.\.venv\Scripts\python.exe -m enhancement.audit data\nextrace_demo_review.sqlite `
  --output docs\DATASET_QUALITY_REVIEW.json

.\.venv\Scripts\python.exe -m enhancement.validate data\nextrace_demo_review.sqlite `
  --output docs\DATASET_VALIDATION_REVIEW.json

.\.venv\Scripts\python.exe -m pytest enhancement\tests -q
```

Ordinary generation has no network or geography-processing dependency. It reads the pinned reference JSON and the preserved original V3 schema. The optional geographic preparation dependencies are separate in `enhancement/requirements-geo.txt`; no map renderer was installed.

`--seed`, `--companies` (bounded 28–120), `--reference` (aware UTC) and `--output` are explicit/configurable. The generator refuses an authoritative/protected path, existing file, manifest, SQLite sidecar or symlink/junction path. It uses a unique staging filename and publishes without replacing an existing output. Choose a new filename for another candidate; there is no destructive overwrite flag. Candidate publication is separate from application activation.

Logical reproducibility is defined by canonical, sorted full-table records, including retained versions, evidence and generated IDs. `enhancement.audit.logical_hash` excludes SQLite container layout but includes every stored row. SQLite free pages and offline indexing can produce different physical checksums with identical logical contents; the report gives the measured result, not an assumed byte-reproducibility promise.

## Select a dataset in Windows PowerShell

Use a **new PowerShell terminal**, starting in the repository root. Stop/restart only the backend process you intend to replace; this task leaves the existing original-fixture server running.

For the normal frontend/backend ports, explicitly choose the candidate before launching the backend:

```powershell
$env:NEXTRACE_DATABASE_PATH = (Resolve-Path .\data\nextrace_demo.sqlite).Path
$env:NEXTRACE_REFERENCE_TIME = '2026-11-28T00:00:00+00:00'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Start the frontend normally in another terminal (`cd frontend; npm run dev`). Existing URLs and interfaces work through the established configuration. To compare without replacing the existing backend, use `--port 8002`; a separate frontend terminal can set `$env:VITE_API_BASE_URL = 'http://127.0.0.1:8002/api'` before launching Vite on an available port. CORS must include that frontend's origin if its port differs from the established 5173 origins.

To return to the original fixture, launch/restart the intended backend process with:

```powershell
$env:NEXTRACE_DATABASE_PATH = (Resolve-Path .\data\nextrace.sqlite).Path
Remove-Item Env:NEXTRACE_REFERENCE_TIME -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

These environment changes are process-local; no `.env`, permanent environment setting or application default is changed. Existing regression tests continue to copy their original fixture. Enhanced checks are separate and never substitute for those regressions.

## Validation and remaining limits

The enhanced validator checks schema/FKs/entities, graph/evidence references, identity benchmark labels, integer-paise arithmetic, seller catalogue support, event windows, UTC dates, confidence ranges, scenario/category coherence and geographic assignments. It exercises the original read functions on a read-only engine, rejects an attempted write, and checks candidate hashes after reads. Every account is projected under unchanged graph/evidence/timeline/revision-payload budgets. Representative scenario accounts exercise every existing API family over actual local HTTP, including detail/expansion/evidence inspection.

Production work limits remain unchanged. Small response pages do not prove underlying account work is bounded; both are tested. Request latency and byte sizes are recorded with actual data in the enhanced validation JSON. Retained recordings after a query cutoff remain explicitly labelled by the existing trajectory interface.

Read [GEOGRAPHIC_DATA_SOURCES.md](GEOGRAPHIC_DATA_SOURCES.md) before using map assets. The national outline has restricted noncommercial terms. State/UT polygons, verified district-code joins and any required commercial distribution permission remain future prerequisites. No Territory Atlas/API, Pathfinder frontend, AI/ML model, lead workflow, new scoring algorithm, authentication or deployment is part of this milestone.
