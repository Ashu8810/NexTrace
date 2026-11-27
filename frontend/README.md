# NexTrace — Industrial Opportunity Intelligence (Phase 1.5)

Vite, React, TypeScript and Tailwind CSS v4. Uses the existing FastAPI backend;
all company information comes from its existing SQLite V3 database.
Verified development tools: Node 24 and Python 3.12.

## Local development

Start FastAPI in one terminal, from the repository root:

```powershell
cd backend
..\.venv\Scripts\uvicorn.exe app.main:app --reload
```

Start the frontend in a second terminal, from the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Open **http://localhost:5173**. Vite is pinned to this origin with `strictPort` so
it does not silently move to a port unsupported by the backend's existing CORS.
If PowerShell blocks `npm.ps1`, use `npm.cmd` in place of `npm`.

## API configuration

The default is `http://127.0.0.1:8000/api`. To change it, copy `.env.example` to
`.env` and set `VITE_API_BASE_URL`, then restart Vite. Include the `/api` suffix.
The backend must allow the frontend origin. Its configurable `CORS_ORIGINS`
defaults to `http://localhost:5173,http://127.0.0.1:5173`. Vite environment values are public
browser configuration; do not put secrets in them. No Vite proxy is needed.

The shared `src/api/client.ts` handles JSON, HTTP validation errors, network
failures, a 15-second timeout and cancellation. Interfaces in `src/api/types.ts`
match the existing Pydantic schemas. `useApi` cancels requests on navigation and
prevents results for an old query from replacing the current query's data.

## Available pages

| Route                                                              | Behavior                                                                                            |
| ------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------- |
| `/`                                                                | Real total company count, API/database connection status, and the first six accounts by database ID |
| `/accounts`                                                        | Company search, paginated directory, row-count selection and links to profiles                      |
| `/accounts/:companyId`                                             | Company profile, identifiers, locations, contacts and identity confidence                           |
| `/territory`, `/leads`, `/next-need`, `/pathfinder`, `/trajectory` | Clearly labelled planned modules                                                                    |

Search supports partial canonical/original source company names and exact
normalized GSTIN, domain and phone identifiers, using the existing backend search.
Input is trimmed, queries are safely encoded, and a new search resets pagination.

Search and pagination live in the URL, so browser navigation and shared links
preserve them. Profiles return to the preceding directory query. The top search
can be focused with Ctrl/Cmd+K. Refresh reloads health and the current page's data. Health monitoring also runs
automatically about 30 seconds after each completed check. It distinguishes
Connecting, Connected, Disconnected and Database unavailable; automatically
recovers; prevents overlapping health requests; and cancels timers and requests
on unmount. The first request is deferred so Strict Mode does not duplicate it.
Unchanged health responses do not update React state. Sidebar, overview and footer
share the same connection state.
The sidebar becomes a navigation drawer on narrow screens; tables scroll within
their panels when space is limited.

Only these existing endpoints are used:

- `GET /api/health`
- `GET /api/companies?q=...&page=...&page_size=...`
- `GET /api/companies/{company_id}`

There are no hardcoded company records, generated analytics, or charts. The API
does not support sorting by latest update, so the overview list is explicitly a
directory preview rather than “recent companies”. Missing values and relationships
have explicit empty states. Verification labels, including synthetic records,
remain visible. Identity confidence is an evidence weight, not a probability.
Advanced intelligence services will require additional backend API routes in a
later phase. Phase 1.5 only refines health, CORS and connection safety in the existing backend;
no database or original intelligence-module changes are included.

## Verification

```powershell
npm run build
npm run lint
```

With both development servers running, run live integration checks:

```powershell
npm run test:api
```

This uses Node's built-in test runner to load the real Vite-transformed request
module and call FastAPI. It checks health/CORS, listing, search, pagination,
details, empty results, 404/422 handling and request cancellation. It requires
the existing populated dataset, performs only GET requests and does not mock
responses. It does not perform browser rendering or interaction tests; those are covered
by the separate Playwright suite.

## Source organization

- `src/components/`: shell, company table, pagination and shared feedback.
- `src/pages/`: overview, directory, company profiles and planned modules.
- `src/api/`: API client and backend response interfaces.
- `src/hooks/`: request lifecycle and shared workspace context.
- `src/lib/`: display formatting and safe external website URLs.
- `src/index.css`: responsive dark interface, retaining the Tailwind v4 import.

React Flow and Recharts remain installed for later phases but are not used to
display placeholder analytics. Production hosting must provide an SPA fallback
to `index.html` for React Router paths and configure a reachable API address.

## Workspace demonstration metadata

`VITE_WORKSPACE_DATA_MODE` defaults to `auto`. The persistent top-bar indicator
shows DEMO DATA only when the entire returned directory fits within 100 records
and every company is explicitly verified as `synthetic`. A complete mixture
shows MIXED DATA. Incomplete, empty, failed or unclassified samples do not label
the whole workspace synthetic. The tooltip explains that demo business records
are fictional. Record-level verification labels remain unchanged.

An owner may explicitly configure `demo`, `mixed` or `live` in `frontend/.env`
when they know the workspace provenance. Use `live` for confirmed real datasets.
Changing Vite configuration requires a dev-server restart/rebuild. Company
descriptions are displayed exactly as supplied by the backend; stored descriptions
and all identifiers remain untouched.

## Browser regressions

```powershell
# One-time browser installation, after npm ci:
npx playwright install chromium
npm run test:browser
```

Playwright starts the existing FastAPI/Vite apps if necessary and reuses running
local servers. It covers overview data, company/name/identifier search, profiles,
pagination/history, all seven navigation entries, direct route refresh, empty
and error states, slow search cancellation, keyboard/mobile layouts and live
health polling. Controlled transport failures and HTTP 503 faults test automatic
disconnection and database-unavailable recovery; normal company responses come
from the real existing backend. It never modifies the authoritative database.
Reports, screenshots and retained failure traces go to ignored `playwright-report/`
and `test-results/` directories. No user browser profile is used.

The four official workflow modules are Account Intelligence, Territory
Intelligence, Lead Discovery and Next-Need Intelligence. Pathfinder and Trajectory
are additional differentiators. Only the existing Account Intelligence scope
is implemented; the other five modules remain clearly labelled placeholders.

The live API test script accepts `NEXTRACE_FRONTEND_URL` as its preferred frontend
server override. The previous `NEXTRACK_FRONTEND_URL` spelling is accepted only
as a compatibility fallback when the preferred variable is unset.
