# Phase 4 geographic integration

The new standalone route is `/territory`. It uses live typed `/api/territories` reads, actual supplier/catalogue options, official LGD state identifiers and project city identifiers. The UI provides supplier/state/city/industry/category/product filters, an aware UTC reference, four data layers, city inspection, complete metrics, account search/pagination, product summaries and pinned account drill-down. No regional score, predicted sales, synthetic heat intensity or new recommendation is generated.

## Shared offline map

`frontend/src/components/geography/IndiaMap.tsx` is a lazy-loaded, local SVG renderer. It uses an explicitly labelled equirectangular display with longitude/latitude input, keyboard and pointer pan/zoom, fit/reset, native hover descriptions, keyboard city selection, coordinate grouping, actual-metric marker sizing and selected-marker highlighting. Zero has a labelled minimum visible radius. Equal coordinates are grouped without fake offsets. No map framework, external tile service, API key or paid service was added.

The default application handles unavailable restricted geometry explicitly: **National outline unavailable**, while the actual city markers, filters, account explorer, regional summaries and navigation continue to work. It never silently substitutes an unverified national boundary. State filtering uses administrative membership and city points; no state polygons are drawn.

The only national geometry is derived from the preserved official Survey of India outline. The full original Phase 3.5 ZIP and GeoJSON remain unchanged. `enhancement/prepare_display_map.py` prepares a **separate local display** using the source LCC-WGS84 CRS and a topology-preserving 100 m simplification parameter, then reprojects to EPSG:4326 with longitude/latitude order. There is no manual boundary editing, tracing, invented polygon or geometry repair.

Measured validation:

| Property | Original | Display |
| --- | --- | --- |
| Vertices | 562,339 | 39,598 |
| GeoJSON bytes | 21,620,572 | 1,526,545 |
| Polygon parts / holes | 1,044 / 7 | 1,044 / 7 |
| Curated city points covered | 19 | 19 |
| Valid geometry | Yes | Yes |

The signed area change is −0.0006384%. The **measured symmetric discrete Hausdorff distance is 161.053 m**, distinct from the simplifier's nominal 100 m parameter and below the independent 200 m display budget. These are processing checks, not a claim of surveyed boundary accuracy. Full details/hashes are in the ignored local `data/geography/restricted-soi/local-display/display-validation.json`.

A real headless Chromium run measured original/display JSON parsing at 110.6/9.4 ms and SVG construction/layout/two animation frames at 303.1/76.3 ms. Total local loading/rendering measured 598.8/281.3 ms in those single samples. HTTP overhead varied, so these are observations, not a general end-to-end speedup guarantee. The local benchmark JSON is beside the display validation. Application HTTP measurements are separately recorded in `docs/PHASE_4_HTTP_VERIFICATION.json`.

## Rights and distribution boundary

Read the [specific SOI notice](https://surveyofindia.gov.in/documents/ibd-vectorformat.pdf), [general copyright policy](https://surveyofindia.gov.in/pages/copyright-policy), delivered [geography notice](../data/geography/NOTICE.txt) and [source review](GEOGRAPHIC_DATA_SOURCES.md). The specific notice permits designated individual/internal/educational/research/website purposes and expressly excludes commercial usage. It does not establish a blanket public-repository redistribution or general derivative licence.

The optimized file is a **local noncommercial display reference**, not an open commercial asset. SOI retains copyright/IPR. No public redistribution permission for either original geometry, derived geometry or map screenshots is asserted. The UI attributes Survey of India and qualifies city points as Wikidata CC0/stored references. Source coordinate encoding precision is not positional accuracy.

Safeguards:

- Restricted source/display files stay under `data/geography/restricted-soi/`, which is ignored by Git. They are never copied/imported into `frontend/public` or the production bundle.
- `NEXTRACE_LOCAL_MAP=1` is an explicit process-local opt-in. The backend serves only the fixed local display path, with private cache headers, and otherwise returns 404. The recommended server binds localhost.
- QA images under `docs/phase4-screenshots/` may reproduce the restricted map, so they too are Git-ignored local review artifacts.
- No commit, staging, push, registration, hosting or deployment is performed.

Review rights before enabling the asset on any public/commercial host. City reference facts remain separate from restricted national geometry. State/UT polygons and unverified district identifier joins remain unresolved future sourcing work; this milestone does not fabricate or delay on them.

## Account integration

The brief includes a compact map with stored location types/primary flags, supported city markers, source precision qualification and Territory links carrying the same reference. It reuses the existing brief's location rows plus public territory metadata, preserving the existing seven-section account lazy-loading contract. A missing coordinate pair is not invented from a partial pair. Only known curated city identifiers can supply a named city-reference fallback; otherwise missing geography remains unavailable.

## Knowledge Graph integration

`Constellation View` and `Geographic View` share the existing account/reference context. The original React Flow graph remains mounted while hidden, retains its completed expansions and camera, and continues to supply the geographic view's exact loaded/filtered allowlist. A ResizeObserver fix ignores zero dimensions while the canvas is hidden so it cannot corrupt the saved camera. Positive visible-size adjustments remain intact.

The geographic view obtains only locatable records from the same permitted root-connected projection, then intersects them with the loaded graph. Stored locations can support companies, order shipping/billing references and signal references/context. Products, evidence, sessions and identity records are not assigned coordinates. Actual relationships with geographic associations at both endpoints are inspectable; observed/inferred/structural natures remain distinct. Co-located relationships are listed without geographic offsets. Lines are not routes, movement or proximity-derived commercial links. Existing graph inspection and the scoped evidence modal are reused.

The geographic component is retained after first opening so its own viewport/selection can survive view switches; inactive account-scoped requests are cancelled. Company/reference changes discard incompatible context. Existing cancellation guards for account navigation and expansions remain active.

## Trajectory integration

`Timeline View` keeps the complete existing Past–Present–Future implementation. `Geographic View` reuses the shared map for order location references, explicit signal locations, labelled company-location context, observed location associations and already stored customer suggestions. A type filter and record list expose dates/status/attribution and existing evidence inspection. Every offered evidence ID is intersected with the focal account allowlist at the same reference.

No purchasing route, company migration, predicted movement or new future event is drawn. Stored prospective intelligence remains inference with actual evaluation timing; absent geography remains unavailable. Latest location/source/lifecycle knowledge is not a historical geographic reconstruction.

## Standalone trajectory navigation

`/trajectory` is a lightweight searchable company selector. It opens `/accounts/{id}?tab=trajectory` and carries any existing reference pin. It reuses the existing workspace rather than duplicating trajectory logic or redesigning the shell.

## Local commands

From the repository root, prepare the optional display file if it is absent:

```powershell
.\.venv\Scripts\python.exe -m pip install -r enhancement\requirements-geo.txt
.\.venv\Scripts\python.exe -m enhancement.prepare_display_map --local-noncommercial
```

The preparation helper refuses an existing output and leaves original geometry untouched. The delivered local display already exists in this workspace. If either the source or display is unavailable, keep the asset opt-in off; regional exploration remains functional.

Run a separate enhanced demo backend:

```powershell
$env:NEXTRACE_DATABASE_PATH = (Resolve-Path .\data\nextrace_demo.sqlite).Path
$env:NEXTRACE_REFERENCE_TIME = '2026-11-28T00:00:00+00:00'
$env:NEXTRACE_LOCAL_MAP = '1'
$env:CORS_ORIGINS = 'http://127.0.0.1:5174,http://localhost:5174'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8002
```

In another PowerShell terminal:

```powershell
cd frontend
$env:VITE_API_BASE_URL = 'http://127.0.0.1:8002/api'
node scripts\preview-enhanced.mjs
```

Open `http://127.0.0.1:5174/territory`. The helper uses a separate Vite cache and does not interrupt an existing server on 5173. All ordinary demo data/assets are local; no live tiles or commercial scraping is required.

For original-fixture regression verification, use `data/nextrace.sqlite` and remove the process reference override so recorded revisions after the original evaluation cutoff remain visible at current UTC. Existing tests assume their original fixture; they are not valid enhanced-dataset expected values. No `.env` or permanent database default is changed. The user's initial process-local enhanced selection is restored after the regression session.

## Review artifacts and limits

Six actual enhanced-dataset captures are in the local ignored `docs/phase4-screenshots/`: full atlas, selected Pune/account panel, supplier coverage, account mini-map, knowledge graph geography and trajectory geography. These are local restricted-map review artifacts, not public distribution files.

Remaining limits are explicit: no state polygons, no verified factory coordinates, current-knowledge geographic joins rather than full historical reconstruction, no new lead scores/recommendation generation, and no authentication/deployment. The authorized final regression cleanup updates the exact contract test to all 27 paths while pinning all 20 original path definitions and 138 original schemas. Navigation tests verify functional Territory/standalone Trajectory pages and retain placeholder assertions for the three unfinished modules. Actual complete final suite results are recorded in `PHASE_4_REPORT.txt` and `docs/PHASE_4_VERIFICATION.json`.
