# Next-Need Intelligence

Read-only product investigation at `/next-need`. Select an existing company, optionally a catalogue supplier, products/categories and an aware UTC reference. Results explain actual observations and unchanged retained inference; they do not forecast purchases. Account brief/opportunities, Lead details, Trajectory Future and Territory account rows provide contextual entry points. Opportunity Pathfinder remains unfinished.

## Endpoints

| GET path | Response |
| --- | --- |
| `/api/next-needs/metadata` | Existing companies, suppliers, current catalogue products/categories and classification options. Company is optional. |
| `/api/companies/{company_id}/next-needs/overview` | Complete filtered unique-product metrics; support types overlap. |
| `/api/companies/{company_id}/next-needs` | Deterministically sorted, paginated product observations, retained evaluations and actions. |
| `/api/companies/{company_id}/next-needs/{product_id}` | Allowlisted specifications, observations, requirement versions, lifecycle, retained revision page, scoped evidence and workspace links. |

Typed Pydantic source: `backend/app/schemas/next_needs.py`. Generated reachable contracts: `docs/NEXT_NEED_INTELLIGENCE_SCHEMAS.json`; TypeScript: `frontend/src/api/nextNeedTypes.ts`. All 31 prior path definitions and 170 prior schemas are preserved exactly; total paths are now 35. The frozen Phase 5 contract also preserves the original 20/138 and Phase 4 27/157 checks.

## Query and errors

`as_of` must be timezone-aware. Precedence: explicit value, `NEXTRACE_REFERENCE_TIME`, current UTC; years 1990–2100. Responses identify `reference_mode`. A historical request uses latest known identity, catalogue, lifecycle and location, not exact historical reconstruction.

Optional `supplier_id` selects its actual current offerings. Repeated `product_ids` (maximum 50) and `categories` (maximum 20) form a union within that catalogue. No selection means the complete catalogue, or all products without a supplier. Unknown/out-of-catalogue or duplicate selections fail explicitly. Optional `company_id` on a scoped route must match its path.

`q` searches product name/category (maximum 200 characters). `classification` is `all`, `repeat_purchase`, `product_gap`, `engagement`, `project_requirement`, `stored_recommendation`, `competitor_purchase`, `unattributed_purchase` or `insufficient_support`. Default `population=supported`; `all` permits explicit unsupported-product review. Default `sort=evidence` groups support without calculating a score; alternatives are `name`, `stored_score` and `recent_purchase`. Ties use normalized product name and exact numeric ID. Overview counts precede population/pagination restriction but respect search and classification.

`page`/`page_size` default to 1/20, with size 1–100. Selected detail has independent `revision_page`/`revision_page_size` (1/20, maximum size 100). Frontend pages contain 10 results/revisions. `recording_scope=all` includes explicitly labelled later recordings; `at_or_before_reference` hides later-recorded revisions and prevents later-generated header fallback. Unknown fields/repeated scalar filters are 422. Missing company or product outside the selected results is 404. Existing safe error envelopes apply; writes are 405. Work-budget failures are 503 and support retry.

## Attribution and opportunity semantics

Only trusted canonical record links and paid/fulfilled orders count as completed. Without a supplier, completed buyer history includes known and unknown sellers, with unknown counts separately labelled. With a supplier, completed count/quantity/value/last date/intervals use that recorded seller only; other known and unknown sellers stay separate. Current offerings never prove historical supply. Quantities, domain IDs and matching-line integer-paise values are decimal strings. Currencies remain separate. Order intervals describe observed dates, never expected reorder dates.

A product gap requires independent support and no completed purchase in the selected attribution scope. Unknown-seller completed records prevent a gap claim. Absence alone does not qualify a product. Support may overlap: completed purchases, other-supplier/unknown-seller history, actual engagement, eligible requirements and applicable retained inference. Unique-product metrics avoid double counting. Low or missing scores do not suppress direct support.

Engagement preserves actual view/search/download/enquiry/add-to-cart/quote-request counts and times. Both session start and event time must precede the reference. Browsing is neither confirmed demand nor supplier-attributed activity.

Requirements reuse Territory attribution, original `signal_state` freshness/lifecycle/source policy, requirement-version validity and endpoint-specific graph rejection rules. Only eligible matches support current relevance. Detail retains rejected/inactive/expired/conflicting context for inspection. Category-level matching remains inferred, not confirmed technical fit.

## Retained evaluations and actions

No route invokes recommendation refresh/evaluation or persists anything. Full focal-account headers/revisions are bulk read with bounded payloads. Original score/category, confidence weight, component values, reasons and actions are allowlisted without changing weights, thresholds or classifications. Legacy scope is explicitly `legacy_single_supplier_unattributed`, even within a selected supplier catalogue.

The latest applicable snapshot uses evaluation cutoff at/before the reference, then recording time and ID. A missing historical product identity is shown as unavailable and cannot become an applicable score by substituting the current header product. Foreign-company snapshots are excluded. Inactive records remain inspectable but do not establish retained-inference support. Current headers and future-cutoff records are displayed separately; an active header is not a freshly generated current evaluation.

Evaluation cutoff, generation time and recording time are separate. Later recordings are flagged. Existing enhanced revisions lack retained scoring-method identity; it remains null. Snapshots are discrete records, not assumed equivalent measurements. No deltas, interpolation or predictive trend lines are calculated. Historical actions come from their retained snapshots; current header actions remain separate. A preferred stored action is labelled as retained intelligence. Otherwise `evidence_review_rule` supplies a clearly labelled business investigation suggestion based on actual support. Neither is a sent message or customer commitment.

The protected legacy formula is `round(100 * identity_confidence * (0.15*history + 0.25*browsing + 0.15*external + 0.15*peers + 0.30*project), 2)`. Its fixed weights do not renormalize missing/decayed factors. Retained confidence is the original identity-weighted strongest component, not an aggregate probability. Existing low scores therefore remain low. This endpoint reads stored outputs; it does not rerun this formula, introduce a new aggregate confidence or calculate a supplier score.

## Engine inspection, reuse and privacy

Inspected `analytics.product_gaps(s, company_id, as_of)` (read-only, exact-header-cutoff/global purchase semantics and raw contribution evidence) and `pathfinder.next_need_for_business(s, company_id, requesting_business_id, as_of, policy=None)` (read-only live heuristic, per-product queries, different session/repeat-date assumptions). Neither is relabelled as a retained recommendation or used to generate a second score. Mutation paths `refresh_opportunities`, `sync_project_requirements`, Pathfinder evaluation, provenance observation and temporal snapshot/materialization are excluded.

Reuse: `TerritoryData` bulk trusted attribution/catalogue/event/requirement loading; original freshness `signal_state`; `AccountContext` account/reference allowlist; trajectory `snapshot`, `components`, `reason_preview`, `number`, `date`, `state`, `stored_action`, `evidence_ids` and existing revision byte guards. No protected engine file changes.

Only selected detail builds evidence context. Every offered reference intersects the existing company/reference allowlist **and** focal owned entities or the selected public product. A contribution link alone cannot expose another buyer's evidence. The native account-scoped Evidence Inspector handles provenance/redaction/focus. Unavailable and omitted counts are explicit. No raw payloads, contacts, device/IP data or unrelated private peer histories are added. The original peer method selects other same-industry purchasing companies above its global purchase-value midpoint; its legacy value comparison does not partition currencies. This is insufficient to establish technical need or a safe new comparable-peer measure. Only the retained numeric component is available. Peer identities, count and private purchases remain unavailable.

Inherited Territory table budgets apply. Additional guards: 200 effective products, 5,000 focal headers/actions, 20,000 focal revisions, existing maximum 64,000 bytes per revision and 2,000,000 bytes per account. Selected evidence guards: 200,000 global evidence rows, 500,000 graph edges, 100,000 identity matches and 20,000 requirement versions; at most 1,000 matched requirement rows and 20,000 related edges. Previews return at most 100 requirements, 50 signals, 30 events and 100 inspectable evidence references. Exceeding construction budgets fails with 503 rather than silently computing partial scores.

## Connected routes and reproducibility

Account/Graph/Trajectory Future preserve company/reference; selected-product links preserve representable scope. Lead Discovery requires a supplier, so a no-supplier link explicitly opens broader discovery. Territory receives a single selected product; incoming geographic filters cannot constrain product history and the entry link explains that scope. Very large Lead product unions open broader scope with a label. No map asset is needed by Next-Need; existing Survey of India source/display geometry and local map captures remain ignored and unstaged.

Actual responses and sequential local timings: `NEXT_NEED_INTELLIGENCE_HTTP_EXAMPLES.json` and `PHASE_6_HTTP_VERIFICATION.json`. Final results/preservation: `PHASE_6_VERIFICATION.json`, `PHASE_6_PRESERVATION.json`, root `PHASE_6_REPORT.txt`. Five actual screenshots are under `docs/phase6-screenshots/`.

From repository root, in PowerShell (stop only the intended old backend first):

```powershell
$env:NEXTRACE_DATABASE_PATH = (Resolve-Path .\data\nextrace_demo.sqlite).Path
$env:NEXTRACE_REFERENCE_TIME = '2026-11-28T00:00:00Z'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

In a separate terminal: `cd frontend; npm run dev`. Open `http://localhost:5173/next-need`.

Verification uses original `data/nextrace.sqlite` on 8000 with reference override unset for fixture-specific API/Chromium suites. Enhanced API 8002 uses the pinned reference and explicit CORS for preview 5174 (`VITE_API_BASE_URL=http://127.0.0.1:8002/api`, `node scripts/preview-enhanced.mjs`). Original comparison HTTP uses 8003. Territory local geometry alone requires the existing explicit `NEXTRACE_LOCAL_MAP=1` opt-in; Next-Need captures contain none. After verification the incoming enhanced/reference runtime is restored on 8000 and owned preview services stop. Permanent `.env`/defaults and both database files are preserved.

Regenerate only contracts after intentional schema changes:

```powershell
.\.venv\Scripts\python.exe backend/scripts/export_next_need_schema.py
cd frontend
node scripts/generate-next-need-types.mjs --check
```
