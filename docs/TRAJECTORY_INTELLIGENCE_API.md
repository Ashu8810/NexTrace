# NexTrace — Trajectory Intelligence API (Phase 3A)

This is the Phase 3B integration contract. Five additive **GET-only** endpoints
expose recorded history, applicable intelligence at a reference, and stored
prospective inferences. They never generate or refresh intelligence. The existing
Account Intelligence, constellation API and React frontend are unchanged.

Base URL: `http://127.0.0.1:8000/api`. Swagger: `/docs`; OpenAPI: `/openapi.json`.
Complete generated models and route definitions are in
[TRAJECTORY_INTELLIGENCE_SCHEMAS.json](TRAJECTORY_INTELLIGENCE_SCHEMAS.json).
[Real HTTP examples](trajectory_intelligence_examples.json) include all five
endpoints, a date filter, same-cutoff revisions, supplier suggestions, historical
evaluation classification, shared evidence and compatible graph inspection.

## Actual architecture and safe reuse

`customer_timeline(session, company_id, as_of, policy=None)` lives in
`nextrace/analytics.py`, not `temporal.py`. It is read-only, but its raw output
includes unrestricted current profile data, unbounded collections and raw snapshot
payloads. It is inspected rather than passed through HTTP. These adapters use the
same actual models with explicit public allowlists and the existing AccountContext.

Reused policies/helpers are `signal_state` through GraphProjection, read-only
`project_matches(..., include_inactive=True)`, account purchase/activity summaries,
account provenance, UTC reference handling, graph inspection membership and stored
evaluation classification. GraphProjection enforces its fixed account allowlist and
root-connected membership. No second graph API or new temporal inference engine.

`temporal.update_company_profile`, `set_source_status`, `refresh_opportunities`,
identity resolution/review, graph materialization, requirement synchronization,
evidence observation/snapshot creation, Pathfinder evaluation and original
`db.connect()` are never called. The shared read-only engine retains SQLite
`mode=ro`, `query_only=ON`, foreign keys, NullPool and per-request session closure.

## Endpoints and parameters

All paths start `/api/companies/{company_id}/trajectory`.

| Suffix | Response | Additional query parameters |
| --- | --- | --- |
| empty | `TrajectoryOverviewResponse` | `recent_days` (default 30, 1–365) |
| `/timeline` | `TimelineResponse` | `from`, `to`, repeatable `event_kinds`, `page`, `page_size` |
| `/signals` | `SignalLifecycleResponse` | optional `signal_id`; `page`, `page_size`; independent `requirement_page`, `requirement_page_size` |
| `/opportunities` | `OpportunityEvolutionResponse` | optional `opportunity_id`; repeatable `evaluation_states`; `page`, `page_size`; independent `revision_page`, `revision_page_size`, `suggestion_page`, `suggestion_page_size` |
| `/metadata` | `TrajectoryMetadataResponse` | none |

Every endpoint accepts `as_of`. IDs in path/query parameters are positive actual
SQLite IDs up to 9223372036854775807. A company must exist even for an empty result.
Unknown query names, unsupported filter values and repeated scalar parameters
are rejected. Only documented list filters may repeat; empty/absent lists mean All.
Event-kind list length is bounded to 17; evaluation-state list length to 5.

Pagination defaults to page 1 / page size 20. Page sizes are 1–100; page numbers
1–2147483647. Every page returns `items`, full applicable `total`, `page`,
`page_size`, `total_pages`. An out-of-range page has empty items and retains total.
Overview counts, monetary summaries and coverage are computed over the complete
supported account scope, never from returned previews or a page.

`signal_id` restricts both signal and requirement collections. `opportunity_id`
restricts legacy product headers/revisions and returns no unrelated suggested
customers. Scoped IDs outside this company/reference return the same generic 404.
`evaluation_states` forms a union and applies independently to headers, revisions
and suggestions. Lifecycle status and evaluation timing remain separate fields.

## Reference time and temporal limits

Precedence is explicit aware `as_of`, configured `NEXTRACE_REFERENCE_TIME`, then
real current UTC. Responses include `as_of`, `reference_mode`, `identity_semantics`
and `temporal_semantics`. Explicit offsets normalize to UTC; the reference uses
whole seconds, as in the existing account contract. Output timestamps use UTC `Z`.
Naive timestamps are invalid. Query dates are supported between 1990-01-01 and
2100-12-31 UTC; metadata provides the exact inclusive endpoints.

The reference is an event cutoff over **latest stored knowledge**. Canonical
identity/link decisions, profile fields, catalogue ownership, source availability
and lifecycle values are not reconstructed as they were known then. Additional
observation/import/generation/recording/confirmation/validity dates can be later
than the reference. Their meanings stay explicit; they are never substituted for
business event dates. Unknown values stay null, not zero, false or expired.

`from` and `to` are inclusive filters on a timeline item's **primary timestamp**.
`to` defaults to `as_of` and cannot exceed it. `from` cannot exceed `to`.
Filtering does not change the reference used for identity, evidence or graph
membership. Date ranges do not imply a full historical database reconstruction.

## Past, Present and Future

`TrajectoryOverviewResponse` contains:

| Field | Meaning |
| --- | --- |
| `company` | Safe focal company summary with string ID |
| `coverage` | Actual nullable primary/observed/recording/evaluation ranges |
| `past.purchases` | Full observed order summary with exact paise strings and supplier/currency buckets |
| `past.activity` | Full scoped sessions/events and exact stored event-type counts |
| `past.timeline_item_count` | Complete primary-time-applicable timeline count |
| `past.retained_revision_recording_events` | Retained snapshots actually recorded by the reference |
| `present.recent_activity` | Explicit inclusive `window_from`–`window_to`, selected days and observed counts |
| `present.signal_freshness_counts` | Existing effective classifications, separate from eligibility |
| `present.*requirement*` | Applicable extraction-version counts, including closed versions |
| `present.relationship_nature_counts` | Nature counts in the permitted existing graph projection |
| `future` | Stored product headers, retained snapshots, suggestions and project-product match availability |
| `evidence` | Bounded inspectable references, complete availability/omission counts |
| `interpretation`, `limitations` | Required qualifications for all three perspectives |

Present means the selected reference, not necessarily today. `recent_days` is a
caller-selected observation window, not a universal definition of current demand.
Future means stored prospective intelligence, not verified future business events.
No expected purchase dates, order quantities, revenue forecasts or probabilities
are generated. The same underlying record can contribute to several perspectives;
do not sum the three panels as independent business actions.

Only paid/fulfilled orders contribute completed value. Draft/cancelled orders
remain genuine timeline records with their own status. Trusted latest identity
links determine order attribution. Unknown sellers remain null. Mixed currencies
produce null aggregate currency/value; separate buckets retain exact values. No FX
conversion. The storage monetary unit remains paise, with the original currency.

## Unified chronological timeline

Ordering is `occurred_at DESC`, then `event_kind ASC`, then stable namespaced
`id ASC`. Every identifier derives from a real primary key, never an array index
or random value. Timeline IDs are separate from graph IDs.

| Event kind | Primary timestamp meaning | Stable namespace |
| --- | --- | --- |
| `purchase` | `orders.order_date` | `timeline:order:<id>` |
| `session_started` | `sessions.started_at` | `timeline:session:<id>` |
| `view`, `search`, `enquiry`, `add_to_cart`, `download`, `quote_request` | actual `activity_events.event_time` | `timeline:activity:<id>` |
| `source_record_observed` | source identity `observed_at`; import is separate | `timeline:source_record:<id>` |
| `signal_published` | `business_signals.published_at` | `timeline:signal_published:<id>` |
| `signal_discovered` | `business_signals.discovered_at` | `timeline:signal_discovered:<id>` |
| `relationship_first_seen` | stored relationship's first observation, not a proven transition date | `timeline:relationship:<stored-edge-primary-key>` |
| `requirement_version_started` | actual extraction `valid_from` | `timeline:requirement_start:<id>` |
| `requirement_version_closed` | actual persisted `valid_to`, when present | `timeline:requirement_end:<id>` |
| `opportunity_evaluation` | latest stored header's evaluation cutoff `as_of` | `timeline:opportunity:<id>` |
| `opportunity_revision` | retained snapshot `recorded_at`; evaluation cutoff remains separate | `timeline:revision:<id>` |
| `suggested_customer_evaluation` | actual stored suggestion evaluation cutoff | `timeline:suggestion:<stored-edge-primary-key>` |

Supported kinds with zero applicable records remain explicit in metadata. No
profile-change events are fabricated from undated current fields. No synthetic
session-end transition, graph projection event, confirmed demand event or forecast
event is manufactured. The original database has no change_log rows, and this
public API does not emit unrestricted raw change-log values.

Each `TimelineItem` contains its exact kind, safe title, entity table/ID, primary
timestamp and meaning, independent `times`, nature, stored status, verification,
confidence/basis, public source metadata, evidence availability, optional compatible
graph reference and existing workspace section. `details` is a discriminated union
keyed by `details.kind`, covering purchase/session/activity/source-record/signal/
relationship/requirement/header/revision/suggestion details.

Nature follows existing observation/inference/structural semantics. An identity
candidate or extracted requirement remains inferred even if the original stored
relationship_kind was observed. Session/activity confidence denotes identity
resolution, not buying intent. Orders have no invented confidence. A nullable
product stays null. Search/private raw-event payloads are not reconstructed.
Revision `product` identifies only an accessible product actually named in the
retained payload; it remains null when historical identity is absent or outside
the permitted catalogue. `current_product` separately describes the latest
opportunity header. All product attributes use latest catalogue values.

Publication and discovery are separate stored observations. An order and its
materialized relationships can describe overlapping facts. A retained revision
recording and its evaluation cutoff are separate clocks. Counts therefore describe
stored timeline records, not a deduplicated count of real-world business actions.

## Signal lifecycle and requirement versions

`signals` and `requirements` paginate independently. Signal records expose actual
publication/discovery/last-confirmation/expiry dates, stored signal/project status,
source, verification, confidence/relevance, existing effective freshness and
eligibility. Bounded observation stamps expose dates and evidence references,
without exposing raw values or asserting transition dates.

`lifecycle_transition_history_available` is false. The source stores the latest
lifecycle value and retained observations; it does not persist a complete status
transition log. A title mentioning a reportedly paused project does not establish
an active-to-paused transition date. Conflicting observations remain distinct.

The existing FreshnessPolicy is unchanged: type-specific age, confirmation TTL,
explicit expiry, terminal project states, reliability and source availability
affect effective status/weight. Stored active does not imply eligible. A conflicting
signal can retain nonzero effective weight while being ineligible.

Requirements expose actual `valid_from`/`valid_to`, `version_active_at_reference`
and `closed_in_latest_store`. A version closed later can have been active at the
selected cutoff; latest stored end knowledge remains qualified. Match eligibility
and confidence reuse existing project policies, including rejection and version
closure. A category match is not confirmed technical compatibility.

The authoritative file currently contains no closed requirement versions. Isolated
temporary-copy tests verify closure/new-version behaviour; examples do not pretend
those fixtures exist in the authoritative database.

## Stored opportunity evolution

Three independent pages return latest stored product headers, retained opportunity
snapshots, and existing scoped suggested-customer evaluations. Headers are ordered
by evaluation cutoff then ID descending. Revisions are ordered by evaluation
cutoff, recording time and ID descending. Suggestion order uses evaluation cutoff
then persisted edge ID descending.

Headers include product, exact opportunity ID, evaluation/generation dates, score,
confidence, category/status, reasons, typed known components, evidence, stored
sales action and complete revision count. They remain the **latest stored header**
even at a historical reference. `generated_after_reference` makes that distinction
explicit. Catalogue ownership is not historical supplier attribution.

Revisions expose actual evaluation cutoff and recording time separately, optional
snapshot generation time, recorded score/confidence/status/reasons/components,
stored action and scoped evidence. `recorded_after_reference` is explicit.
Missing historical fields remain null. Several recordings sharing the same
evaluation cutoff remain distinct; they are not different future forecast dates.

`evaluation_state` reuses stored evaluation classification: at cutoff, historical,
future, inactive; incomplete old payloads can be unknown. Independent
`evaluation_timing` is before/at/after reference, even when lifecycle makes the
evaluation state inactive. Do not collapse these dimensions. Scores are rankings,
not purchase probabilities. No deltas or interpolation are computed because
historical scoring-method/weight versions are not uniform enough to advertise
general comparability. An optional comparison endpoint is deferred.

All legacy product headers/revisions have supplier_company_id null and
`legacy_single_supplier_unattributed`. Existing Pathfinder suggestions remain
separate inferred relationships with their actual evaluation/rank, independent
confidence/lifecycle/freshness and public-summary related company. They are never
confirmed CUSTOMER_OF relationships. Their unavailable provenance is not bypassed
by reading unrestricted evaluation payloads.

## Evidence, privacy and graph compatibility

All new domain IDs and paise values are decimal strings. Preserve them unchanged
in JavaScript; encode route parameters. Existing Account Intelligence numeric
contracts and their safe-integer limitation are unchanged. The existing evidence
inspector already accepts exact string lookup parameters; an unsafe numeric
response still needs its explicit precision limitation.

`EvidenceAvailability` contains only offered `evidence_ids`, complete
`inspectable_count`, `unavailable_count`, `omitted_inspectable_count` and a safe
note. Every offered ID resolves with the same company and `as_of` through
`/api/companies/{company_id}/evidence?evidence_id=...`. Unavailable IDs themselves
are never disclosed. Evidence lookup retains its existing redaction and empty
response for out-of-scope IDs. Evidence availability does not verify an inference.

No raw source payloads, private contact fields, session IP/device/user-agent data,
credentials, filesystem source references or unrelated private account records
are exposed. Snapshot fields are explicit allowlists, not raw JSON dictionaries.
Recommendation evidence restrictions, including Pathfinder limitations, remain.

Use the existing graph API at the same company/reference. Optional graph references
are checked against its permitted root-connected projection and retain `entity:`,
`edge:`, `opportunity:` or `activity_product:` namespaces. A node/edge may be outside
the initial displayed radius but still be inspectable in that same account scope.
Revisions have no graph representation; their timeline graph field is null.
Disconnected requirement versions/matches do not get invented references.

## Metadata, coverage and bounds

Metadata exposes 17 supported event kinds, labels, timestamp meanings and complete
applicable counts. Its primary/observed ranges come from actual eligible timeline
records. The recording range uses source identity imports, retained revision
recordings and stored suggestion evaluation recording times. Evaluation ranges
use actual header/revision/suggestion cutoffs in the latest permitted stored
history; these can extend beyond `as_of`. Empty ranges have null endpoints.
No earliest available date is evidence that a company did not exist beforehand.

The adapters reuse graph work budgets: 1,000 rows per account collection, 10,000
relevant edges and 10,000 evidence work references. They additionally cap timeline
work at 20,000 items and revision payloads at 64,000 UTF-8 bytes each / 2,000,000
per account, checked in SQL before JSON hydration. Exceeding a work budget returns
503 rather than a partial result falsely labelled complete.

Evidence previews cap at 50 references; signal observation, match and reason
previews cap at 20, with explicit omitted counts. No aggregation uses a preview.
Pagination caps responses; collection building remains request-local and bounded.
Foreign keys and sources are hydrated in existing bulk projections; original
project-policy reads are reused rather than replaced. Larger datasets would need
SQL event unions, cursor pagination/batching and considered indexing work. No
schema change or new index is made in this milestone.

## Errors and reliability

- 404: missing company or inaccessible scoped signal/opportunity.
- 422: malformed ID, naive/out-of-bounds time, reversed/future timeline range,
  invalid pagination/filter, unknown parameter or repeated scalar.
- 503: database unavailable or supported work/payload budget exceeded.

Detail can be a safe string or FastAPI validation array. Empty histories are
successful pages. A database failure is not an empty history. Original database
exceptions/SQL/paths are not exposed. Concurrent requests use separate read-only
sessions and connections close after each request. No GET commits or flushes.

## Recommended Phase 3B integration

1. Obtain the existing brief's effective pin and original current/configured/
   explicit meaning. Reuse the pin for account, trajectory, graph and evidence.
2. Load overview for the three panels; show complete totals and all interpretation
   notes. Keep observed purchase values separate from stored rankings.
3. Load timeline pages on demand. Use primary timestamp meanings in tooltips;
   display recording/evaluation dates independently. Do not add perspectives as
   disjoint categories or invent events between recorded points.
4. Use metadata's actual ranges and date bounds for the reference selector.
   Changing a reference only reads data; it must never trigger refresh/evaluation.
5. Present signals as observations and freshness classifications. Draw requirement
   version intervals only from persisted validity endpoints, not invented status
   transitions.
6. For revision charts, retain duplicate evaluation cutoffs and identify recordings
   separately. Null scores are gaps, not zeros. Avoid interpolation and probability
   or revenue language; no comparable score-delta endpoint is provided.
7. Use compatible graph references within the existing focal account; preserve
   unknown/null graph references. Related companies stay public-summary leaves.
8. Reuse the scoped/redacted evidence modal with exact IDs, the same pin and focus
   management. Unavailable references get a note/count without a fabricated link.

## Reproduce the real contract and verification

With the actual FastAPI app running, from repository root:

```powershell
.\.venv\Scripts\python.exe backend/scripts/export_trajectory_contract.py --as-of 2026-11-28T00:00:00Z
.\.venv\Scripts\python.exe backend/scripts/verify_trajectory_live.py --baseline-openapi docs/PHASE_3A_BASELINE_OPENAPI.json
.\.venv\Scripts\python.exe -m pytest -c backend/pytest.ini backend/tests -q
```

The verifier checks all five endpoints for all 28 companies, all offered exact
evidence lookups, existing graph membership/detail compatibility, historical
references, ranges, filters, errors and concurrent reads. It records real local
latencies and payload sizes, not production performance claims. An optional
`--baseline-openapi <captured-json-path>` verifies all previous paths/schemas are
unchanged. See `TRAJECTORY_INTELLIGENCE_VERIFICATION.json`, the generated schema
bundle, real example JSON and `../PHASE_3A_REPORT.txt` for executed results.
