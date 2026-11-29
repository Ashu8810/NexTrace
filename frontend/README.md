# NexTrace — Industrial Opportunity Intelligence (Phase 3B)

React, Vite, strict TypeScript and Tailwind CSS v4 extend the existing application.
All account data comes from the read-only FastAPI adapter over SQLite V3.
Verified development tools: Node 24 and Python 3.12.

## Run locally

From the repository root, start the backend in one terminal:

```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal, from the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173. Use `npm.cmd` if PowerShell blocks `npm.ps1`.
Vite uses `strictPort` to retain the origin permitted by the backend CORS config.
Production hosting needs an SPA fallback to `index.html` for React Router routes.

## Configuration and connection monitoring

`VITE_API_BASE_URL` defaults to `http://127.0.0.1:8000/api`. Copy `.env.example`
to `.env`, set the URL including `/api`, and restart Vite to override it.
Vite environment variables are public browser configuration. The backend must
allow the frontend origin through its existing `CORS_ORIGINS` setting.

The shared client handles HTTP 404/422/503 errors, malformed JSON, network errors,
a 15-second timeout and cancellation. Requests for superseded queries cannot
replace newer results. Integer response values outside JavaScript's safe range
are rejected with an explicit error rather than silently rounded. IDs in route
paths remain strings, including SQLite IDs up to 9223372036854775807; displaying
numeric Account Intelligence responses requires integers within ±9007199254740991.
Graph identifiers are exact decimal/namespaced strings, including beyond that
safe numeric range. Graph evidence URLs keep strings, while evidence responses
retain the existing numeric precision safeguard. IDs are actual
database identifiers, never directory positions.

Existing health polling continues about 30 seconds after each completed check.
The shared shell distinguishes Connecting, Connected, Disconnected and Database
unavailable, supports manual refresh and recovers automatically. The top search
supports Ctrl/Cmd+K. Directory search, pagination and return-navigation state are
preserved, including canonical/source names, GSTIN, domain and phone searches.

`VITE_WORKSPACE_DATA_MODE` retains `auto`, `demo`, `mixed` and `live`. Auto labels
a complete directory as DEMO DATA only when all records are explicitly synthetic;
incomplete samples do not establish workspace provenance. Individual synthetic
companies and sources remain labelled. No demonstration records are embedded in
production components.

## Routes and account workspace

| Route | Behavior |
| --- | --- |
| `/` | Existing overview, real company total, directory preview and API status |
| `/accounts?q=...&page=...` | Existing search and paginated company directory |
| `/accounts/:companyId?tab=brief` | Account brief, canonical profile, identifiers, locations, contacts, roles and capabilities |
| `?tab=purchases` | Backend purchase aggregates, monthly Recharts analysis with an exact table alternative, supplier/currency buckets and expandable order lines |
| `?tab=activity` | Observed event timeline, product interests and independently paginated sessions |
| `?tab=signals` | Effective signal freshness/eligibility, sources, project requirements and existing product matches |
| `?tab=identity` | Canonical identity, original source links, separate unresolved candidates and paginated match explanations |
| `?tab=opportunities` | Stored product rankings, supporting evidence, reasons, components, suggested actions and revision dates |
| `?tab=evidence` | Paginated evidence explorer and shared scoped inspector |
| `?tab=graph` | Account Constellation: stars, legend, server filters, progressive expansion and scoped inspectors |
| `?tab=trajectory` | Past–Present–Future, recorded timeline, signal observations, requirement versions and retained opportunity evolution |
| `/territory`, `/leads`, `/next-need`, `/pathfinder`, `/trajectory` | Existing planned-module placeholders |

The account header and backend summary metrics remain across sections. Section
selection and pagination use URL parameters, supporting deep links, reload and
browser history. Pagination parameters are `purchase_page`, `event_page`,
`session_page`, `signal_page`, `match_page`, `opportunity_page`, `evidence_page`.
Activity events and sessions retain their own pages. Page sizes are 2 orders,
5 events, 2 sessions, 5 signals/matches/opportunities, and 10 evidence records.
The brief's signal and opportunity previews contain at most five records and
retain backend collection totals.

The profile route loads the brief first. Only active detailed sections request
data. Each section retains up to 20 successful query responses while the workspace
is mounted. Leaving a section aborts its in-flight request; returning reuses its
successful cached response. Company/reference changes and the shell refresh
discard section caches. Per-section retry does not discard the account header.
React Strict Mode may start and cancel a development-only first mount request.
The account route and its chart code are split from the main shell bundle.

## API and TypeScript contract

The original health/list/profile clients remain. `src/api/accountIntelligence.ts`
adds typed GET clients for all seven `/api/companies/{company_id}` suffixes:
`brief`, `purchases`, `activity`, `signals`, `identity`, `opportunities`, `evidence`.
Queries use `URLSearchParams` and the existing request infrastructure. The client
also accepts supported seller and evidence filters; there is no fabricated
supplier list or page-only collection filter.

`src/api/accountTypes.ts` was derived from the actual backend OpenAPI response
schemas: all 48 reachable concrete response definitions are represented by 41
interfaces, including the shared generic `Page<T>` and `Reference`. Known enums,
nested records, source information, nullable fields and evidence IDs are retained.
Confidence values use numeric evidence weights; dates are aware ISO strings.
See [the API contract](../docs/ACCOUNT_INTELLIGENCE_API.md) and live `/docs`.
No backend implementation or generated API contract was changed.

## Reference time

On entry without `as_of`, the brief obtains the backend's effective reference:
current UTC by default, or the configured `NEXTRACE_REFERENCE_TIME`. The frontend
pins that exact timestamp in the URL, then passes explicit `as_of` on every
detailed/paginated/evidence request. The originating `reference_mode` is retained
as URL display metadata, so a configured demonstration reference never becomes
labelled current simply because subsequent API responses say `explicit`.

Reset reference clears the pin and section pagination, obtains a new backend
reference, closes the inspector and invalidates section data. Shell refresh
reloads data at the existing pin. A deliberate explicit cutoff can be linked as
`/accounts/1?tab=signals&as_of=<URL-encoded-aware-ISO-timestamp>`; omit
`reference_mode` when composing a new explicit cutoff. Naive timestamps are
rejected. There is no historical date-picker or full Trajectory module.

The reference is an event-time cutoff over the latest stored canonical identity,
profile fields, lifecycle states and catalogue ownership. It does not reconstruct
an exact historical or as-known-then company state. This limitation is displayed
in the reference disclosure.

## Interpretation and privacy

- Monetary amounts are integer paise. INR uses Indian grouping and two decimal
  places, preserving every paise even near the supported integer limit. Other
  currencies retain their response currency. Different currencies are separated;
  a null aggregate is explained. Only paid/fulfilled orders contribute to completed
  metrics. Cancelled/draft orders remain visible. This is purchase value, not revenue.
- Activity is observed engagement, not completed transactions or guaranteed intent.
- Signals use `freshness.effective_status` and `freshness.eligible`, independently
  of stored status or positive effective weight. Synthetic source URLs are labelled
  as fictional text; other source links must use safe HTTP/HTTPS without credentials.
  Requirement matches retain the backend explanations and are not technical approval.
- Identity weights and opportunity confidence are uncalibrated heuristic weights.
  Rejected/probable/unresolved records retain their distinctions. No merge/review
  actions exist. Opportunity scores are rankings out of 100, not purchase probabilities.
- Legacy recommendations have scope `legacy_single_supplier_unattributed` and
  no supplier ID. Catalogue owners are displayed separately and do not retroactively
  attribute scores. Historical/future/inactive evaluations remain visible and are
  never labelled current. Component contributions are not rescaled to percentages.
  Revisions show separate evaluation and recording dates, not a forecast.
- Evidence buttons use actual IDs within the same account/reference. The native
  modal drawer has loading/error/empty states, retry, close, Escape, focus wrapping
  and focus restoration. Context changes unmount it. Redacted values and explanations
  stay withheld even if a malformed/mock response contains text. Empty lookups reveal
  nothing about evidence elsewhere. Returned provenance contexts identify explicit
  relationships, including cited peer evidence. No cross-company traversal is added.

## Source organization

- `src/components/account/`: workspace header/navigation, seven sections, shared
  facts/status/source/pagination/evidence controls, inspector and scoped CSS.
- `src/components/profile/`: existing profile, contacts, identifiers and locations,
  reused inside the brief and identity sections.
- `src/hooks/useAccountIntelligence.ts`: cancellable section requests, bounded
  cache, retry and URL pagination. Existing global hooks remain.
- `src/lib/accountFormat.ts`: exact monetary display, UTC timestamps, confidence
  weights and safe source URLs.
- `tests/browser/account-intelligence.spec.ts`: new live/isolated-edge Chromium
  scenarios; existing `workspace.spec.ts` is preserved.

## Verification

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest -c backend/pytest.ini backend/tests -q
```

From `frontend/`, with both local servers running for API checks:

```powershell
npm run lint
npm run build
npm run test:api
npm run test:browser
```

One-time browser install after `npm ci`: `npx playwright install chromium`.
Playwright starts existing FastAPI/Vite apps if needed and reuses healthy servers.
API tests load the actual Vite-transformed clients and monetary utilities. They
check all seven endpoints, OpenAPI responses, pinning, totals, independent paging,
redaction, errors, cancellation and integer precision. `NEXTRACE_FRONTEND_URL`
overrides the API-test frontend URL; legacy `NEXTRACK_FRONTEND_URL` is a fallback.

Browser tests cover all seven sections, URL history/refresh, lazy loading/cache,
purchase expansion/INR/paging, activity independence, freshness/conflicts,
requirements, identity reasons/candidates, historical opportunities and supplier
scope, evidence privacy/focus/errors, reference consistency/reset, empty data,
request races/timeouts, connection recovery and responsive layouts. Normal data
comes from existing synthetic records; rare edge cases are isolated response
mocks and never modify the database. Screenshots/traces/reports are ignored under
`test-results/` and `playwright-report/`. See `../PHASE_2B_REPORT.txt` for results.

## Account Constellation

The brief has an **Open Knowledge Graph** entry. React Flow, its stylesheet and
graph components load only on the first graph visit. The existing company header,
reference mode, navigation, seven account sections and evidence modal remain.

The midnight canvas uses 12 centrally mapped entity colours/icons, three nature
line styles, real directional markers, stable edge IDs and deterministic parallel
curves. The focal company has a larger star; appearance never encodes confidence
or score. **Legend & Filters** is open by default. Category, exact relationship,
nature, confidence, lifecycle, freshness and eligibility filters call the backend.
Search is explicitly limited to loaded records. The accessible **Loaded records**
list exposes every loaded node and relationship independently.

Default responses use depth 1, 60 nodes and 120 edges; controls use metadata limits
up to depth 3, 200 nodes and 400 edges. Cumulative merges are bounded as well.
Existing positions and viewport survive expansion; nodes remain draggable.
**Reset graph layout**, **Fit**, **Reset loaded graph** and **Expanded view** are
separate actions. Inspectors use public allowlists for all 12 kinds, preserve nulls,
and reuse the existing evidence modal. Peer companies remain public-summary leaves.

Graph request, state, layout and presentation modules live in `src/api/graphTypes.ts`,
`src/api/knowledgeGraph.ts`, `src/hooks/useKnowledgeGraph.ts`, `src/lib/graph*.ts`
and `src/components/graph/`. No package was added or upgraded. React Flow 13.0.3
was already installed; percentage strings are used for its fit padding.

See [graph usage, URL parameters and semantics](../docs/KNOWLEDGE_GRAPH_FRONTEND.md),
[the backend contract](../docs/KNOWLEDGE_GRAPH_API.md) and
[the milestone report](../PHASE_2C_2_REPORT.txt). `npm run test:api` preserves the
original 19 checks and adds 12 graph/client/layout checks. Browser tests preserve
all original 30 cases and add graph-specific live and isolated transport cases.

## Limits

No new intelligence generation, global graph exploration, authentication, external
ingestion or database/schema mutations. Confidence, temporal and supplier limits
come from the backend contract. Cached sections do not live-update independently;
use shell refresh to reload at the pin or Reset reference to obtain a new cutoff.
Chromium is the verified browser; Firefox/WebKit, deployment and large-dataset
performance are not covered by this milestone.

## Trajectory Intelligence

Open `/accounts/:companyId?tab=trajectory` or **Open Trajectory Intelligence** in
the brief. This is the existing workspace's ninth section. The heavy trajectory
module and styles load on demand. The global `/trajectory` route remains the
planned global workspace; Phase 3B is company-scoped.

**Overview** presents complete purchase/activity totals, applicable signals and
stored prospective availability in three complementary cards. These perspectives
overlap; their totals must not be added as independent business actions. **Past**
loads the server-ordered chronological feed, **Present** loads signal observations
and requirement versions, and **Future** loads stored headers, revisions and
customer suggestions. Detailed collections load only when their perspective is
opened. The 7/30/90-day presets and custom 1–365-day window affect the overview's
inclusive observation window, not demand eligibility or scoring.

Use **Change reference** above every account section. The date/time input is
explicitly UTC, uses exact limits from trajectory metadata, and sends an aware
timestamp. Supported input range and available record coverage are shown
separately. Applying a new pin preserves the focal company/perspective, resets
incompatible pages/date/ID filters, discards incompatible graph sessions and
closes evidence. **Reset reference** obtains the backend default. The original
configured/current meaning survives subsequent explicit pinned reads and refresh.

Trajectory URL parameters:

| Parameter | Meaning |
| --- | --- |
| `t_view` | `overview` (default), `past`, `present`, `future` |
| `t_days` | Recent observation days, default 30 |
| `t_from`, `t_to` | Inclusive aware filters on timeline primary time; `to` cannot exceed `as_of` |
| `t_kind` (repeated) | Supported event kinds; absent/empty means all |
| `t_timeline_page`, `t_timeline_size` | Timeline page and size |
| `t_signal`, `t_signal_page`, `t_signal_size` | Scoped signal filter and signal pagination |
| `t_requirement_page`, `t_requirement_size` | Independent requirement pagination |
| `t_opportunity` | Scoped legacy opportunity ID; excludes unrelated customer suggestions |
| `t_evaluation` (repeated) | Evaluation-state union applied independently to all three stored collections |
| `t_header_page`, `t_header_size` | Latest header pagination |
| `t_revision_page`, `t_revision_size` | Retained recording pagination |
| `t_suggestion_page`, `t_suggestion_size` | Stored customer suggestion pagination |
| `t_axis` | Revision chart `recording` (default) or `evaluation` time |
| `g_inspect_node`, `g_inspect_edge` | Exact scoped constellation inspection hint |

Timeline records preserve backend order and all 17 supported kinds. Date groups
are UTC; records expand into allowlisted details, separate clocks, verification,
confidence basis, source, scoped evidence and compatible graph links. No activity
is manufactured for missing dates. Publication, discovery, confirmation, expiry,
relationship observations, extraction validity, generation, recording and
evaluation cutoffs retain their meanings. Additional timestamps after the pin
are qualified as later-recorded knowledge.

Signals expose freshness separately from lifecycle, confidence and eligibility.
Conflicting observations stay distinct; a positive weight does not make them
eligible. Observation stamps are not invented lifecycle transitions. Requirement
intervals use only stored validity endpoints; an unavailable end is labelled
open-ended, not forecast continued demand. Category matches do not verify
technical compatibility. Closed-version edge cases use isolated transport mocks.

Headers, revisions and suggestions paginate independently, including rapid
updates. Revision plots use discrete points at actual recording/evaluation times
and a selected-reference line. They cover the current page only, skip null
scores and retain every recording in an exact table, including coincident
points/cutoffs. No connecting trend, interpolation, score delta, comparison
endpoint or prediction is fabricated. Historical product identity remains null
when not retained; `current_product` is explicitly the latest header's product.
All catalogue attributes remain latest stored values. Legacy product supplier
attribution stays unavailable. Suggested customers are public-summary inferred
leaves, separate from observed CUSTOMER_OF relationships.

**View in constellation** retains the company, pin and existing graph filters.
It selects an actual `entity:`, `edge:`, `opportunity:` or `activity_product:` ID.
Outside-radius/filter records use the existing scoped inspector with a visible
explanation; no path or expansion is fabricated and Locate is disabled until the
item is loaded. Custom valid URL response budgets remain accurately selected.
Revision records have no graph node. **Open constellation** navigates to the
existing renderer rather than creating a second graph.

Evidence uses the existing context, buttons and redacted modal. Only offered IDs
become links; unavailable counts and omitted inspectable counts stay separate.
Decimal IDs and paise stay strings. The shared BigInt formatter preserves exact
large values, null sellers and separate currency buckets. Unsafe numeric older
evidence responses still show the existing precision error. No provenance scope
was widened.

`src/api/trajectoryTypes.ts` represents all 58 reachable schemas, including
discriminated details, optional/default versus nullable fields, pagination and
validation errors. Regenerate with `npm.cmd run types:trajectory`; `test:api`
checks schema drift before executing all 31 previous and 11 new API cases. The
client reuses the existing base URL, timeout/error parser and GET infrastructure.
No dependency or backend implementation was changed.

The preliminary graph correction is recorded separately in
[`PHASE_3B_GRAPH_CANCELLATION.patch`](../docs/PHASE_3B_GRAPH_CANCELLATION.patch).
Navigation invalidates request generations synchronously, with layout cleanup
for context changes, preventing a late response from merging after deactivation.
Successful completed expansions, positions and viewport state are preserved.
The original regression assertion remains intact; the added deterministic case
delivers a real response through a transport deliberately ignoring abort.

Run the focused correction repeatedly without retries, then the full suite:

```powershell
npm.cmd run test:browser -- tests/browser/knowledge-graph.spec.ts -g "rapid company switching|navigation invalidates" --repeat-each=3
npm.cmd run lint
npm.cmd run build
npm.cmd run test:api
npm.cmd run test:browser
```

The browser suite preserves all 48 original cases and adds one deterministic
graph regression plus 19 trajectory cases. It covers real data, clocks,
independent pages, null history, same-cutoff recordings, UTC/reference navigation,
scoped graph/evidence integration, failure/retry, cancellation, precision,
keyboard and mobile layouts. Screenshots use actual synthetic records; exceptional
transport fixtures do not change the database. See the
[Phase 3B report](../PHASE_3B_REPORT.txt), preservation manifest and the 16 reviewed
[screenshots](../docs/phase3b-screenshots/01-trajectory-overview.png), including
[mobile](../docs/phase3b-screenshots/16-mobile-trajectory.png).
