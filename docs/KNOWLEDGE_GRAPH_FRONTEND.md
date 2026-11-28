# Account Constellation — Phase 2C.2

Open `/accounts/:companyId?tab=graph` or **Open Knowledge Graph** in the brief.
This is the existing account workspace's eighth section. It reads the Phase 2C.1
graph API and never runs graph inference, writes data or opens a global projection.

## Explore

The central, larger star is the focal company. Twelve metadata-labelled kinds use
the shared colours and icons in `frontend/src/lib/graphMapping.ts`. Halos, size and
position are presentation properties. Background points are decorative and inert.

Observed relationships are solid pale blue; inferred relationships are dashed
purple; structural relationships are dotted slate. Arrowheads follow the response's
source and target. Every parallel edge keeps its own stable ID and deterministic
curve. Hover/select to reveal a relationship label, or enable **Show edge labels**.
Dense graphs are easier to inspect by zooming, selecting, using **Locate star** or
opening **Loaded records**, which includes every individual parallel relationship.

Select a star to emphasize its actual incident neighbourhood. Select a relationship
to emphasize its two endpoints. Unrelated records remain visible at lower opacity.
The inspector shows actual public details, source metadata and stored explanations.
No missing explanation is generated. **Clear selection** clears highlighting.

Use zoom, pan, drag, fit and layout reset independently. **Expanded view** has an
explicit exit button and Escape support. **Reset loaded graph** discards expansions
and manual positions, retries the initial response and retains URL filters. Layout
reset retains the loaded dataset. Tab changes retain a loaded graph session and its
viewport while unmounting the canvas; pending requests are aborted. Context and
filter changes discard incompatible expansions. Metadata refresh is explicit;
embedded graph metadata avoids an initial duplicate request.

## Legend and server filters

**Legend & Filters** opens by default and can be collapsed/reopened. Its entity
counts describe the complete permitted account projection before view filtering.
They can differ from displayed counts. All 12 types remain in the key, including
zero-count kinds. Three nature samples and all 20 supported relationship labels
and interpretations come from metadata and the central presentation mapping.

Filter groups are URL-backed:

| URL parameter | Backend parameter / meaning |
| --- | --- |
| `g_node` (repeatable) | `node_types` |
| `g_relation` (repeatable) | `relationship_types` |
| `g_nature` (repeatable) | `relationship_natures` |
| `g_confidence` | `min_confidence` |
| `g_confidence_state` (repeatable) | `confidence_states` |
| `g_lifecycle` (repeatable) | `lifecycle_states` |
| `g_freshness` (repeatable) | `freshness_states` |
| `g_eligible` | `eligible=true/false` |
| `g_depth` | `depth` |
| `g_nodes`, `g_edges` | `max_nodes`, `max_edges` |

Absent/empty repeated lists mean **All**, never “none visible.” The last category
cannot be deselected into an unrestricted request; use All to remove that group.
Advanced selects provide Any to clear individual filters, and Reset all clears
the graph query parameters. Repeated advanced values in direct URLs remain sent
exactly; selecting a value in that control replaces its group with one value.

Filters apply on the server before traversal. Removing an intermediate kind or
relationship can remove a connecting path and leave only the focal company. A
confidence threshold of zero still excludes null confidence. Undefined eligibility
is separate from false. Search only finds labels and stable IDs in loaded records;
it is not a server filter or a database search.

## Expansion and layout

Initial defaults are depth 1 / 60 nodes / 120 edges. Metadata supplies control and
merge limits (currently depth 3 / 200 nodes / 400 edges). The + marker and inspector
action use the graph response's `can_expand`, not invented topology. Expansion uses
the same account, exact reference, filters and response limits. Completed anchors
are disabled at the same settings to avoid repeated identical requests.

Merges validate root, company, reference, unique IDs and every endpoint. Both new
nodes and edges are deduplicated by exact string IDs. An over-budget merge is
rejected atomically so a root-to-anchor path cannot be partially removed. The
interface offers reset/narrowing rather than growing indefinitely. Per-response
available counts are never added across expansions; displayed counts use unique
merged IDs. Last-response radius/path counts and truncation are labelled separately
from full permitted projection counts. Unsupported stored types remain excluded.

The static deterministic layout groups records radially, places deeper categories
beside an actual connected parent, and separates label rectangles. New records
appear near the anchor/actual parent; existing and manually dragged positions stay
fixed. No simulation, random positions, extra dependency or continuous animation
is used. Panel resizing adjusts the screen centre without changing zoom. Fit and
re-layout are explicit. Reduced-motion CSS disables presentation transitions.

## Reference, precision and scope

The brief pins an aware `as_of` before graph loading. All five graph GETs and the
existing evidence GET reuse it. The original current/configured/explicit display
meaning remains in the account header/URL even when graph responses say explicit.
Reset reference and company changes remount the workspace, discard caches and
close evidence/selection. Canonical identity, lifecycle and catalogue knowledge
remain latest stored values; this is not an exact historical reconstruction.

All graph identifiers stay strings, including `entity:`, `edge:`, `opportunity:`
and `activity_product:` namespaces. Source/evaluation/evidence IDs are never
converted to ordinary numbers. Order paise strings use BigInt formatting. The
existing account response parser continues rejecting unsafe numeric integers;
graph evidence lookup passes exact strings and reports that limitation when the
account response cannot be represented safely.

There are no evidence, source or opportunity nodes. Stored product opportunities
are supplier-unattributed inferred edges. Stored suggested customers remain
suggestions and are never displayed as confirmed customers. Ranking scores are
not purchase probabilities. Category matches do not confirm technical suitability.
Nature, stored kind, confidence, lifecycle, freshness, temporal classification and
eligibility are displayed independently. Structural nulls remain unknown.

Related companies remain public-summary leaves. Contact/session details use the
backend allowlists. Evidence uses the existing scoped/redacted modal with focus
restoration and Escape. Unavailable Pathfinder provenance is a count/note without
an invented link. No endpoint or private scope was broadened.

## Verification and demonstrations

Live scenarios use RoboTech (1), Synthetic NexTrace Component Supply (677) and
Torquevale (13). Company 680 supplies actual capability records for the twelfth
detail variant. Tests never alter the authoritative SQLite database. Rare failures
and precision edge cases use isolated transport mocks around actual responses.

Run the existing commands from `frontend/` with FastAPI/Vite running:

```powershell
npm.cmd run lint
npm.cmd run build
npm.cmd run test:api
npm.cmd run test:browser
```

Playwright starts the same applications if necessary and reuses healthy servers.
The API suite loads Vite-transformed application modules. Screenshot filenames
01–12 in graph browser test output cover the requested desktop/mobile scenarios;
output and traces are ignored under `frontend/test-results/`. See
`PHASE_2C_2_REPORT.txt` and `docs/PHASE_2C_2_PRESERVATION.json` for executed results.

Chromium is verified; Firefox/WebKit and production hosting are unverified. At
dense zoom levels labels truncate and users should zoom, use the inspector or the
loaded list. Manually dragged nodes can overlap until layout reset. No global
Market Constellation, full Trajectory Intelligence, new recommendations, backend
mutation, migration, authentication or external data ingestion was added.
