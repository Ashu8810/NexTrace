# NexTrace — Account Intelligence API (Phase 2A)

This is the Phase 2B integration contract for the existing FastAPI app. All seven
new endpoints are **GET-only**, use the existing SQLite V3 database and expose
stored facts/inferences through typed Pydantic models. They do not evaluate,
generate, refresh, merge, seed, migrate, or write intelligence. No expanded React
pages, graph exploration API or Pathfinder evaluation is included.

Base URL: `http://127.0.0.1:8000/api`. Swagger: `http://127.0.0.1:8000/docs`.
OpenAPI: `http://127.0.0.1:8000/openapi.json`.

## Requests and common response fields

Every path begins `/api/companies/{company_id}`. IDs are actual SQLite integers,
not consecutive directory positions. Valid IDs range from 1 to 9223372036854775807.
The company must exist even when its requested collection is empty.

| Endpoint suffix | Response model | Parameters in addition to `as_of` |
| --- | --- | --- |
| `/brief` | `BriefResponse` | None; signals/opportunities are first-page previews of up to 5 each |
| `/purchases` | `PurchasesResponse` | `page`, `page_size`, optional `seller_company_id` |
| `/activity` | `ActivityResponse` | `page`, `page_size` for events; `session_page`, `session_page_size` independently for sessions |
| `/signals` | `SignalsResponse` | `page`, `page_size` |
| `/identity` | `IdentityResponse` | `page`, `page_size` for matches; current source records/identifiers are separate collections |
| `/opportunities` | `OpportunitiesResponse` | `page`, `page_size` |
| `/evidence` | `EvidenceResponse` | `page`, `page_size`, optional `evidence_id` to resolve an ID within this company context |

Pagination defaults: page 1, page size 20. Page sizes range from 1 to 100;
page numbers range from 1 to 2147483647. Activity's session pagination has the
same defaults and bounds. All paginated collections have this shape:

```json
{"items": [], "total": 0, "page": 1, "page_size": 20, "total_pages": 0}
```

`total` is the full applicable count before pagination. Pages beyond the last
page return an empty `items` array and retain the full count. Brief previews
retain their complete collection totals. Aggregates and product-interest counts
are computed across all applicable stored records, never just the returned page.
The adapters materialize a company's applicable rows before slicing pages; this
simple strategy suits the supplied MVP data. Large deployments may require SQL
pagination/batching without changing these response contracts.

Every response includes `company_id`, effective `as_of`, `reference_mode`,
`identity_semantics`, and `temporal_semantics`. Timestamp values in these new
responses are ISO 8601 UTC strings serialized with `Z`. Unknown values remain
JSON `null`; known empty collections remain empty arrays. A zero count/value
means no matching **stored** records, not proof that no business occurred
outside this connected dataset.

## Reference time and temporal limits

`as_of` accepts an aware ISO 8601 timestamp, including explicit non-UTC offsets;
the server normalizes it to UTC whole seconds. A naive date/time is rejected.
Reference precedence is:

1. Query `as_of`: `reference_mode = "explicit"`.
2. Optional backend `NEXTRACE_REFERENCE_TIME`: `reference_mode = "configured"`.
3. Real current UTC: `reference_mode = "current"` (the default).

For a deliberate demonstration reference, set
`NEXTRACE_REFERENCE_TIME=2026-11-26T00:00:00+00:00`. The response always identifies
the effective value and mode; historical dates are not silently labelled current.
The existing `NEXTRACE_DATABASE_PATH` variable is unchanged.

Order event dates, session starts, activity event dates, signal publication and
discovery dates, requirement validity and evidence observation dates are used
where applicable. Signals not yet published/discovered at the cutoff are omitted.
Known stale/expired/completed/conflicting observations remain available with
their effective status. An event cutoff is **not a bitemporal reconstruction**:
canonical identity, source links, profile fields, lifecycle states and catalogue
ownership are the latest stored knowledge. Collection/import/recording timestamps
may be later than `as_of` and remain visible. The API does not rewrite source dates
or reconstruct historical identity clusters.

## Ordering

- Orders: `order_date DESC, id DESC`; lines: `line_number ASC, id ASC`.
- Events: `event_time DESC, id DESC`; sessions: `started_at DESC, id DESC`.
- Signals: `published_at DESC, id DESC`; requirements/matches: ID ascending.
- Identity matches: `created_at DESC, id DESC`; source records and identifiers: ID ascending.
- Opportunities: `score DESC, id ASC`; revisions: `as_of DESC, id DESC`.
- Evidence: `observed_at DESC, id DESC`.
- Purchase trends: observed month, currency and supplier ascending; no synthetic zero-filled months.

## Purchase and supplier semantics

Only `verified`/`probable` canonical record links contribute orders. Uncertain or
rejected mappings do not establish a purchase attribution. Orders of every stored
status remain visible; only `paid` and `fulfilled` contribute to completed counts,
values, most-recent purchase dates and monthly totals.

Amounts are returned unchanged as integer `*_paise` storage values. The supplied
dataset uses INR (100 paise = INR 1). No currency conversion is performed.
`by_supplier_and_currency` and `monthly_completed_purchases` preserve separate
supplier/currency buckets. If multiple currencies occur, top-level `currency`
and `completed_value_paise` are null rather than an invalid mixed sum. If there
are no orders, completed value/count are genuinely zero and currency/date are null.
Unknown seller attribution is `seller: null` on an order and
`seller_company_id: null` in aggregate buckets. It is never assigned to a guessed
supplier. An explicit purchase `seller_company_id` filters orders **and** the
complete summary; the seller must exist.

Legacy `opportunities` rows have **no supplier column**. Their scope is always
`legacy_single_supplier_unattributed` and `supplier_company_id` is null.
`catalogue_owners` comes from actual `company_offerings`; it does not establish
the supplier attribution of a historical score. No supplier-specific ranking
is calculated or inferred in these endpoints. Pathfinder recommendations are
not mixed into legacy product opportunities.

## Observed activity versus inferred opportunity

Activity uses the exact stored event types: `view`, `search`, `enquiry`,
`add_to_cart`, `download`, `quote_request`. A product can be null, particularly
for search events. Product-interest counts are observed event counts, not intent
probabilities. Sessions omit contact IDs, IPs, device identifiers, user agents
and unrestricted event-details payloads.

Opportunities expose only stored product scores/actions/revisions. Scores in
0–100 are ranking/relevance measures; confidence, relevance and reliability
weights in 0–1 are uncalibrated evidence weights, not purchase probabilities.
No GET runs refresh/evaluation, creates actions, snapshots revisions or updates graphs.

`freshness_status` is `historical_evaluation`, `future_evaluation`, `inactive`, or
`at_evaluation_cutoff`. `is_current` requires a matching stored cutoff and no
ineligible related signals under the existing rules. It is not a guarantee of
current demand. Read `freshness_note` and `supporting_signal_statuses` together
with the stored status. Historical/future evaluations are never current. The
latest stored header remains accessible even for a past reference; its applicable
stored revisions are filtered by revision `as_of`. No new recommendation TTL or
algorithm is invented.

## Signal freshness and verification

`freshness` reuses `nextrace.freshness.signal_state` and the existing policy.
Default maximum ages in days: tender 45, project 180, hiring 60, import/export
120, news/website update 90. Confirmation TTL is 90 days. Tender/project half-lives
are 21/90 days; the default half-life is 60. Explicit expiry and completed,
withdrawn, cancelled or awarded project states also affect eligibility.

`effective_status` and `eligible` must be used instead of interpreting the stored
`status: "active"` as current. Conflicting observations can retain a positive
effective weight under the original helper while still being ineligible.
Source availability/reliability and age reduce effective weight. Signal
`verification_status` reflects visible evidence statuses (or mixed/null); source
kind alone does not mean verified. Synthetic records remain explicitly labelled.
Stored project matches reuse `project_matches(..., include_inactive=True)` for
relationship confidence and eligibility, preserving closed requirement versions
and rejected/uncertain relationship qualifications. Match `created_at` is exposed
separately from the requirement's event-time validity.

## Identity, evidence and privacy

Identity endpoints read stored canonical/source links, identifiers, candidate
matches, reasons and match-evidence links; they never rerun identity matching or
merge records. Unlinked non-rejected candidates are presented separately. Raw
source email/phone/address payloads are omitted; business identifiers retain their
actual values. Match explanations are typed allowlists rather than unrestricted JSON.

Every returned `evidence_id`/`evidence_ids` is resolvable with the **same company
and reference** via `/evidence?evidence_id=ID`. An ID outside the account context
returns an empty page, without revealing whether it exists elsewhere. Context is
bounded by owned entities and explicit stored identity, relationship, requirement,
offering, opportunity and revision provenance. Explicitly cited peer evidence can
have an entity belonging to another account; it is related through that stored
recommendation, not through arbitrary network traversal.

Evidence includes source IDs/name/kind/purpose, status/reliability, entity kind,
observation/collection/confirmation dates, verification and confidence. Private
or non-allowlisted observation values/text are null with `redacted: true`.
Source references containing internal paths or credentials are not exposed.
Signal URLs omit credentials/query strings/fragments. Generic evidence reports
age without inventing an expiry or verification policy; signal evidence uses the
existing signal-state helper. Evidence alone does not assert that an associated
identity or relationship was accepted; use the relevant endpoint's decision state.

## Errors and safety

| Status | Meaning | Body |
| --- | --- | --- |
| 404 | Company absent, or explicitly requested seller absent | `{"detail":"Company not found"}` or `{"detail":"Seller company not found"}` |
| 422 | Malformed/out-of-range IDs, pagination or timestamps, including naive times | FastAPI validation `detail` array |
| 503 | Database access/query unavailable | `{"detail":"Database unavailable"}` |

Real database failures do not expose SQL, local paths, credentials or internal
exceptions. Existing `mode=ro`, `query_only=ON`, foreign keys, 20-second busy
timeout, one session per request, NullPool closure and shutdown disposal remain.
Missing files and incompatible versions stop startup without creation/migration.
The existing health/list/detail paths and frontend contracts are unchanged.

## Recommended Phase 2B usage

| Future workspace section | Backend source |
| --- | --- |
| Account header, roles/capabilities, location cards and compact summary | `/brief` |
| Purchase table, supplier buckets, completed totals and observed monthly chart | `/purchases` |
| Browsing timeline, event-type counts, sessions and observed product interests | `/activity` |
| Signals, source/freshness labels, project requirements and product matches | `/signals` |
| Identity panel, source aliases, matching reasons and unresolved candidates | `/identity` |
| Stored recommendations, qualification, actions and revisions | `/opportunities` |
| Provenance drawer and evidence-ID lookup | `/evidence` |

Pass one explicit `as_of` to all sections when a consistent workspace reference
is required. Use backend totals, states and classifications; do not recalculate
monetary summaries, confidence, freshness or supplier scope in React. Brief
previews deliberately omit full recommendation histories and project payloads;
load their dedicated endpoints when the user opens those sections.

## Schema reference and live synthetic examples

The appendices below are generated from the running app's actual OpenAPI and
complete live JSON responses. Examples use company 1 and explicit reference
`2026-11-28T00:00:00Z`, with page sizes of 1 where supported. They are real
fictional demonstration records, not invented fixtures or claims about current
business activity. Brief has its fixed 5-item preview limit. Nullable types are
shown explicitly in the field tables. Exact source schemas remain available in Swagger.

### Typed model fields

#### AccountCompany

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `legal_name` | `string` | yes |
| `normalized_name` | `string` | yes |
| `industry` | `string or null` | yes |
| `description` | `string or null` | yes |
| `website` | `string or null` | yes |
| `company_size` | `string or null` | yes |
| `status` | `string` | yes |
| `identity_confidence` | `number` | yes |
| `verification_status` | `string` | yes |
| `updated_at` | `string (UTC date-time)` | yes |

#### Action

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `action` | `string` | yes |
| `status` | `string` | yes |

#### ActivityItem

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `session_id` | `integer` | yes |
| `source_id` | `integer` | yes |
| `event_type` | `enum: view, search, enquiry, add_to_cart, download, quote_request` | yes |
| `event_time` | `string (UTC date-time)` | yes |
| `search_query` | `string or null` | yes |
| `product` | `ProductRef or null` | yes |
| `resolution_confidence` | `number` | yes |
| `evidence_ids` | `array<integer>` | yes |

#### ActivityResponse

| Field | Type | Required |
| --- | --- | --- |
| `company_id` | `integer` | yes |
| `as_of` | `string (UTC date-time)` | yes |
| `reference_mode` | `enum: current, configured, explicit` | yes |
| `identity_semantics` | `string` | defaulted |
| `temporal_semantics` | `string` | defaulted |
| `summary` | `ActivitySummary` | yes |
| `sessions` | `Page_BrowsingSession_` | yes |
| `events` | `Page_ActivityItem_` | yes |
| `product_interests` | `array<ProductInterest>` | yes |
| `interpretation` | `string` | defaulted |

#### ActivitySummary

| Field | Type | Required |
| --- | --- | --- |
| `session_count` | `integer` | yes |
| `event_count` | `integer` | yes |
| `events_by_type` | `map<string, integer>` | yes |
| `most_recent_event` | `string (UTC date-time) or null` | yes |

#### BriefResponse

| Field | Type | Required |
| --- | --- | --- |
| `company_id` | `integer` | yes |
| `as_of` | `string (UTC date-time)` | yes |
| `reference_mode` | `enum: current, configured, explicit` | yes |
| `identity_semantics` | `string` | defaulted |
| `temporal_semantics` | `string` | defaulted |
| `company` | `AccountCompany` | yes |
| `roles` | `array<Role>` | yes |
| `capabilities` | `array<Capability>` | yes |
| `locations` | `array<Location>` | yes |
| `purchase_summary` | `PurchaseSummary` | yes |
| `activity_summary` | `ActivitySummary` | yes |
| `business_signals` | `Page_SignalSummary_` | yes |
| `stored_opportunities` | `Page_OpportunitySummary_` | yes |
| `evidence_ids` | `array<integer>` | yes |
| `evidence_total` | `integer` | yes |

#### BrowsingSession

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `source_id` | `integer` | yes |
| `started_at` | `string (UTC date-time)` | yes |
| `ended_at` | `string (UTC date-time)` | yes |
| `resolution_status` | `string` | yes |
| `confidence` | `number` | yes |
| `evidence_ids` | `array<integer>` | yes |

#### Capability

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `kind` | `string` | yes |
| `name` | `string` | yes |
| `details` | `string or null` | yes |
| `state` | `string` | yes |
| `evidence_id` | `integer` | yes |
| `confidence` | `number` | yes |
| `last_verified` | `string (UTC date-time)` | yes |

#### CompanyRef

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `legal_name` | `string` | yes |

#### EvidenceItem

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `entity_id` | `integer` | yes |
| `entity_kind` | `string` | yes |
| `source` | `SourceInfo` | yes |
| `attribute_name` | `string` | yes |
| `value` | `string or null` | yes |
| `explanation` | `string or null` | yes |
| `redacted` | `boolean` | yes |
| `confidence` | `number` | yes |
| `verification_status` | `string` | yes |
| `observed_at` | `string (UTC date-time)` | yes |
| `first_seen` | `string (UTC date-time)` | yes |
| `last_seen` | `string (UTC date-time)` | yes |
| `age_days` | `number` | yes |
| `freshness_status` | `string` | yes |
| `contexts` | `array<string>` | yes |

#### EvidenceResponse

| Field | Type | Required |
| --- | --- | --- |
| `company_id` | `integer` | yes |
| `as_of` | `string (UTC date-time)` | yes |
| `reference_mode` | `enum: current, configured, explicit` | yes |
| `identity_semantics` | `string` | defaulted |
| `temporal_semantics` | `string` | defaulted |
| `evidence` | `Page_EvidenceItem_` | yes |
| `interpretation` | `string` | defaulted |

#### EvidenceSupport

| Field | Type | Required |
| --- | --- | --- |
| `evidence_id` | `integer` | yes |
| `contribution` | `number` | yes |
| `component` | `string` | yes |
| `explanation` | `string` | yes |
| `is_current` | `boolean` | yes |

#### Identifier

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `company_id` | `integer` | yes |
| `source_id` | `integer` | yes |
| `kind` | `string` | yes |
| `original_value` | `string` | yes |
| `normalized_value` | `string` | yes |
| `verified` | `boolean` | yes |
| `first_seen` | `string (UTC date-time)` | yes |
| `last_seen` | `string (UTC date-time)` | yes |

#### IdentityLink

| Field | Type | Required |
| --- | --- | --- |
| `company_id` | `integer` | yes |
| `confidence` | `number` | yes |
| `confidence_status` | `string` | yes |
| `method` | `string` | yes |
| `explanation` | `string` | yes |
| `decided_at` | `string (UTC date-time)` | yes |

#### IdentityMatchInfo

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `record_a` | `integer` | yes |
| `record_b` | `integer` | yes |
| `score` | `number` | yes |
| `status` | `string` | yes |
| `reasons` | `MatchReasons` | yes |
| `created_at` | `string (UTC date-time)` | yes |
| `reviewed_at` | `string (UTC date-time) or null` | yes |
| `evidence_ids` | `array<integer>` | yes |

#### IdentityResponse

| Field | Type | Required |
| --- | --- | --- |
| `company_id` | `integer` | yes |
| `as_of` | `string (UTC date-time)` | yes |
| `reference_mode` | `enum: current, configured, explicit` | yes |
| `identity_semantics` | `string` | defaulted |
| `temporal_semantics` | `string` | defaulted |
| `company` | `AccountCompany` | yes |
| `identifiers` | `array<Identifier>` | yes |
| `source_records` | `array<SourceRecord>` | yes |
| `unresolved_candidates` | `array<SourceRecord>` | yes |
| `matches` | `Page_IdentityMatchInfo_` | yes |
| `interpretation` | `string` | defaulted |

#### Location

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `company_id` | `integer` | yes |
| `source_id` | `integer` | yes |
| `address_type` | `string` | yes |
| `address_line` | `string or null` | yes |
| `city` | `string or null` | yes |
| `district` | `string or null` | yes |
| `state` | `string or null` | yes |
| `country` | `string` | yes |
| `pin_code` | `string or null` | yes |
| `latitude` | `number or null` | yes |
| `longitude` | `number or null` | yes |
| `is_primary` | `boolean` | yes |
| `confidence` | `number` | yes |
| `observed_at` | `string (UTC date-time)` | yes |

#### MatchReasons

| Field | Type | Required |
| --- | --- | --- |
| `components` | `map<string, number>` | defaulted |
| `gstin_conflict` | `boolean or null` | defaulted |
| `name_similarity` | `number or null` | defaulted |
| `strong_anchor` | `boolean or null` | defaulted |
| `rule` | `string or null` | defaulted |
| `review_explanation` | `string or null` | defaulted |

#### OpportunitiesResponse

| Field | Type | Required |
| --- | --- | --- |
| `company_id` | `integer` | yes |
| `as_of` | `string (UTC date-time)` | yes |
| `reference_mode` | `enum: current, configured, explicit` | yes |
| `identity_semantics` | `string` | defaulted |
| `temporal_semantics` | `string` | defaulted |
| `opportunities` | `Page_OpportunityItem_` | yes |
| `interpretation` | `string` | defaulted |

#### OpportunityItem

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `product` | `ProductRef` | yes |
| `score` | `number` | yes |
| `category` | `string` | yes |
| `confidence` | `number` | yes |
| `reasons` | `array<string>` | yes |
| `components` | `map<string, number>` | yes |
| `generated_at` | `string (UTC date-time)` | yes |
| `as_of` | `string (UTC date-time)` | yes |
| `status` | `string` | yes |
| `is_product_gap` | `boolean` | yes |
| `supplier_company_id` | `integer or null` | defaulted |
| `scope` | `literal: legacy_single_supplier_unattributed` | defaulted |
| `catalogue_owners` | `array<CompanyRef>` | yes |
| `freshness_status` | `enum: at_evaluation_cutoff, historical_evaluation, future_evaluation, inactive` | yes |
| `is_current` | `boolean` | yes |
| `supporting_signal_statuses` | `map<string, string>` | yes |
| `freshness_note` | `string` | defaulted |
| `supporting_evidence` | `array<EvidenceSupport>` | yes |
| `related_signal_ids` | `array<integer>` | yes |
| `related_requirement_ids` | `array<integer>` | yes |
| `sales_action` | `Action or null` | yes |
| `revisions` | `array<Revision>` | yes |

#### OpportunitySummary

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `product` | `ProductRef` | yes |
| `score` | `number` | yes |
| `confidence` | `number` | yes |
| `status` | `string` | yes |
| `scope` | `string` | yes |
| `supplier_company_id` | `integer or null` | yes |
| `freshness_status` | `string` | yes |
| `is_current` | `boolean` | yes |
| `as_of` | `string (UTC date-time)` | yes |
| `evidence_ids` | `array<integer>` | yes |

#### OrderLine

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `line_number` | `integer` | yes |
| `quantity` | `integer` | yes |
| `unit_price_paise` | `integer` | yes |
| `discount_paise` | `integer` | yes |
| `subtotal_paise` | `integer` | yes |
| `product` | `ProductRef` | yes |

#### Page_ActivityItem_

| Field | Type | Required |
| --- | --- | --- |
| `items` | `array<ActivityItem>` | yes |
| `total` | `integer` | yes |
| `page` | `integer` | yes |
| `page_size` | `integer` | yes |
| `total_pages` | `integer` | yes |

#### Page_BrowsingSession_

| Field | Type | Required |
| --- | --- | --- |
| `items` | `array<BrowsingSession>` | yes |
| `total` | `integer` | yes |
| `page` | `integer` | yes |
| `page_size` | `integer` | yes |
| `total_pages` | `integer` | yes |

#### Page_EvidenceItem_

| Field | Type | Required |
| --- | --- | --- |
| `items` | `array<EvidenceItem>` | yes |
| `total` | `integer` | yes |
| `page` | `integer` | yes |
| `page_size` | `integer` | yes |
| `total_pages` | `integer` | yes |

#### Page_IdentityMatchInfo_

| Field | Type | Required |
| --- | --- | --- |
| `items` | `array<IdentityMatchInfo>` | yes |
| `total` | `integer` | yes |
| `page` | `integer` | yes |
| `page_size` | `integer` | yes |
| `total_pages` | `integer` | yes |

#### Page_OpportunityItem_

| Field | Type | Required |
| --- | --- | --- |
| `items` | `array<OpportunityItem>` | yes |
| `total` | `integer` | yes |
| `page` | `integer` | yes |
| `page_size` | `integer` | yes |
| `total_pages` | `integer` | yes |

#### Page_OpportunitySummary_

| Field | Type | Required |
| --- | --- | --- |
| `items` | `array<OpportunitySummary>` | yes |
| `total` | `integer` | yes |
| `page` | `integer` | yes |
| `page_size` | `integer` | yes |
| `total_pages` | `integer` | yes |

#### Page_Purchase_

| Field | Type | Required |
| --- | --- | --- |
| `items` | `array<Purchase>` | yes |
| `total` | `integer` | yes |
| `page` | `integer` | yes |
| `page_size` | `integer` | yes |
| `total_pages` | `integer` | yes |

#### Page_SignalSummary_

| Field | Type | Required |
| --- | --- | --- |
| `items` | `array<SignalSummary>` | yes |
| `total` | `integer` | yes |
| `page` | `integer` | yes |
| `page_size` | `integer` | yes |
| `total_pages` | `integer` | yes |

#### Page_Signal_

| Field | Type | Required |
| --- | --- | --- |
| `items` | `array<Signal>` | yes |
| `total` | `integer` | yes |
| `page` | `integer` | yes |
| `page_size` | `integer` | yes |
| `total_pages` | `integer` | yes |

#### ProductInterest

| Field | Type | Required |
| --- | --- | --- |
| `product` | `ProductRef` | yes |
| `event_count` | `integer` | yes |
| `most_recent_event` | `string (UTC date-time)` | yes |

#### ProductRef

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `sku` | `string` | yes |
| `name` | `string` | yes |
| `category` | `string` | yes |

#### Purchase

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `record_id` | `integer` | yes |
| `source_id` | `integer` | yes |
| `order_number` | `string` | yes |
| `order_date` | `string (UTC date-time)` | yes |
| `observed_at` | `string (UTC date-time)` | yes |
| `status` | `enum: paid, fulfilled, cancelled, draft` | yes |
| `total_paise` | `integer` | yes |
| `currency` | `string` | yes |
| `seller` | `CompanyRef or null` | yes |
| `items` | `array<OrderLine>` | yes |
| `evidence_ids` | `array<integer>` | yes |

#### PurchaseBucket

| Field | Type | Required |
| --- | --- | --- |
| `currency` | `string` | yes |
| `seller_company_id` | `integer or null` | yes |
| `completed_order_count` | `integer` | yes |
| `completed_value_paise` | `integer` | yes |

#### PurchaseSummary

| Field | Type | Required |
| --- | --- | --- |
| `order_count` | `integer` | yes |
| `completed_order_count` | `integer` | yes |
| `completed_value_paise` | `integer or null` | yes |
| `currency` | `string or null` | yes |
| `most_recent_completed_purchase` | `string (UTC date-time) or null` | yes |
| `by_supplier_and_currency` | `array<PurchaseBucket>` | yes |
| `monthly_completed_purchases` | `array<PurchaseTrend>` | yes |
| `monetary_unit` | `literal: paise` | defaulted |
| `interpretation` | `string` | defaulted |

#### PurchaseTrend

| Field | Type | Required |
| --- | --- | --- |
| `currency` | `string` | yes |
| `seller_company_id` | `integer or null` | yes |
| `completed_order_count` | `integer` | yes |
| `completed_value_paise` | `integer` | yes |
| `month` | `string` | yes |

#### PurchasesResponse

| Field | Type | Required |
| --- | --- | --- |
| `company_id` | `integer` | yes |
| `as_of` | `string (UTC date-time)` | yes |
| `reference_mode` | `enum: current, configured, explicit` | yes |
| `identity_semantics` | `string` | defaulted |
| `temporal_semantics` | `string` | defaulted |
| `seller_company_id` | `integer or null` | yes |
| `summary` | `PurchaseSummary` | yes |
| `orders` | `Page_Purchase_` | yes |

#### Requirement

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `category` | `string` | yes |
| `requirement_text` | `string` | yes |
| `extraction_method` | `string` | yes |
| `relevance` | `number` | yes |
| `evidence_id` | `integer` | yes |
| `valid_from` | `string (UTC date-time)` | yes |
| `valid_to` | `string (UTC date-time) or null` | yes |
| `version_active` | `boolean` | yes |
| `matches` | `array<RequirementMatch>` | yes |

#### RequirementMatch

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `product` | `ProductRef` | yes |
| `relevance` | `number` | yes |
| `explanation` | `string` | yes |
| `evidence_id` | `integer` | yes |
| `relationship_confidence_status` | `string or null` | yes |
| `eligible` | `boolean` | yes |
| `created_at` | `string (UTC date-time)` | yes |

#### Revision

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `as_of` | `string (UTC date-time)` | yes |
| `recorded_at` | `string (UTC date-time)` | yes |
| `score` | `number or null` | yes |
| `confidence` | `number or null` | yes |
| `status` | `string or null` | yes |
| `reasons` | `array<string>` | yes |
| `evidence_ids` | `array<integer>` | yes |

#### Role

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `role` | `string` | yes |
| `evidence_id` | `integer` | yes |
| `confidence` | `number` | yes |
| `last_verified` | `string (UTC date-time)` | yes |

#### Signal

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `company_id` | `integer or null` | yes |
| `association` | `enum: direct, observed_project_relationship` | yes |
| `signal_type` | `string` | yes |
| `title` | `string` | yes |
| `description` | `string` | yes |
| `category` | `string` | yes |
| `source_url` | `string or null` | yes |
| `published_at` | `string (UTC date-time)` | yes |
| `discovered_at` | `string (UTC date-time)` | yes |
| `last_seen` | `string (UTC date-time)` | yes |
| `expires_at` | `string (UTC date-time) or null` | yes |
| `status` | `string` | yes |
| `project_status` | `string` | yes |
| `location_id` | `integer or null` | yes |
| `confidence` | `number` | yes |
| `relevance` | `number` | yes |
| `verification_status` | `string or null` | yes |
| `source` | `SourceInfo` | yes |
| `freshness` | `SignalFreshness` | yes |
| `evidence_ids` | `array<integer>` | yes |
| `requirements` | `array<Requirement>` | yes |

#### SignalFreshness

| Field | Type | Required |
| --- | --- | --- |
| `effective_status` | `string` | yes |
| `age_days` | `number` | yes |
| `days_since_confirmation` | `number` | yes |
| `source_status` | `string` | yes |
| `effective_weight` | `number` | yes |
| `eligible` | `boolean` | yes |

#### SignalSummary

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `title` | `string` | yes |
| `signal_type` | `string` | yes |
| `source` | `SourceInfo` | yes |
| `confidence` | `number` | yes |
| `verification_status` | `string or null` | yes |
| `freshness` | `SignalFreshness` | yes |
| `evidence_ids` | `array<integer>` | yes |

#### SignalsResponse

| Field | Type | Required |
| --- | --- | --- |
| `company_id` | `integer` | yes |
| `as_of` | `string (UTC date-time)` | yes |
| `reference_mode` | `enum: current, configured, explicit` | yes |
| `identity_semantics` | `string` | defaulted |
| `temporal_semantics` | `string` | defaulted |
| `signals` | `Page_Signal_` | yes |

#### SourceInfo

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `name` | `string` | yes |
| `kind` | `string` | yes |
| `status` | `string` | yes |
| `reliability` | `number` | yes |
| `purpose` | `string` | yes |

#### SourceRecord

| Field | Type | Required |
| --- | --- | --- |
| `id` | `integer` | yes |
| `source_id` | `integer` | yes |
| `name` | `string or null` | yes |
| `gstin` | `string or null` | yes |
| `domain` | `string or null` | yes |
| `pin_code` | `string or null` | yes |
| `observed_at` | `string (UTC date-time)` | yes |
| `imported_at` | `string (UTC date-time)` | yes |
| `link` | `IdentityLink or null` | yes |

### Live GET /api/companies/1/brief

Reference: `2026-11-28T00:00:00Z`; page sizes 1 where supported.

```json
{
  "company_id": 1,
  "as_of": "2026-11-28T00:00:00Z",
  "reference_mode": "explicit",
  "identity_semantics": "Latest stored canonical identity; as_of is an event-time cutoff, not a historical identity snapshot.",
  "temporal_semantics": "Event dates are filtered at as_of. Profile fields, lifecycle states and knowledge are the latest stored values; this is not an as-known-then reconstruction.",
  "company": {
    "id": 1,
    "legal_name": "RoboTech Industries Pvt Ltd",
    "normalized_name": "robotechindustries",
    "industry": "Robotics",
    "description": "Fictional robotics business for the NexTrace demonstration.",
    "website": "https://company-0.example",
    "company_size": "50-200",
    "status": "active",
    "identity_confidence": 0.95,
    "verification_status": "synthetic",
    "updated_at": "2026-11-26T17:18:28Z"
  },
  "roles": [],
  "capabilities": [],
  "locations": [
    {
      "id": 2,
      "company_id": 1,
      "source_id": 1,
      "address_type": "registered",
      "address_line": "Synthetic registered unit C00",
      "city": "Bengaluru",
      "district": "Bengaluru Urban",
      "state": "Karnataka",
      "country": "India",
      "pin_code": "560001",
      "latitude": null,
      "longitude": null,
      "is_primary": true,
      "confidence": 0.95,
      "observed_at": "2026-11-26T00:00:00Z"
    },
    {
      "id": 3,
      "company_id": 1,
      "source_id": 1,
      "address_type": "warehouse",
      "address_line": "Synthetic warehouse unit C00",
      "city": "Bengaluru",
      "district": "Bengaluru Urban",
      "state": "Karnataka",
      "country": "India",
      "pin_code": "560001",
      "latitude": null,
      "longitude": null,
      "is_primary": false,
      "confidence": 0.95,
      "observed_at": "2026-11-26T00:00:00Z"
    }
  ],
  "purchase_summary": {
    "order_count": 3,
    "completed_order_count": 3,
    "completed_value_paise": 9315000,
    "currency": "INR",
    "most_recent_completed_purchase": "2026-08-28T00:00:00Z",
    "by_supplier_and_currency": [
      {
        "currency": "INR",
        "seller_company_id": 677,
        "completed_order_count": 3,
        "completed_value_paise": 9315000
      }
    ],
    "monthly_completed_purchases": [
      {
        "currency": "INR",
        "seller_company_id": 677,
        "completed_order_count": 1,
        "completed_value_paise": 2070000,
        "month": "2026-07"
      },
      {
        "currency": "INR",
        "seller_company_id": 677,
        "completed_order_count": 2,
        "completed_value_paise": 7245000,
        "month": "2026-08"
      }
    ],
    "monetary_unit": "paise",
    "interpretation": "Paid/fulfilled orders only contribute to completed totals. Null sellers remain unattributed. Mixed currencies are never summed."
  },
  "activity_summary": {
    "session_count": 4,
    "event_count": 12,
    "events_by_type": {
      "quote_request": 1,
      "view": 4,
      "search": 4,
      "add_to_cart": 3
    },
    "most_recent_event": "2026-11-24T00:08:00Z"
  },
  "business_signals": {
    "items": [
      {
        "id": 654,
        "title": "SYNTHETIC project reportedly paused",
        "signal_type": "project",
        "source": {
          "id": 4,
          "name": "Synthetic trade bulletin",
          "kind": "synthetic",
          "status": "available",
          "reliability": 0.6,
          "purpose": "Hackathon customer intelligence demonstration"
        },
        "confidence": 0.65,
        "verification_status": "synthetic",
        "freshness": {
          "effective_status": "conflicting",
          "age_days": 10.0,
          "days_since_confirmation": 3.0,
          "source_status": "available",
          "effective_weight": 0.317559,
          "eligible": false
        },
        "evidence_ids": [
          702,
          703,
          3189,
          3190,
          3191,
          3192,
          3214
        ]
      },
      {
        "id": 630,
        "title": "SYNTHETIC Warehouse automation project",
        "signal_type": "project",
        "source": {
          "id": 3,
          "name": "Synthetic company announcements",
          "kind": "synthetic",
          "status": "available",
          "reliability": 0.8,
          "purpose": "Hackathon customer intelligence demonstration"
        },
        "confidence": 0.85,
        "verification_status": "synthetic",
        "freshness": {
          "effective_status": "active",
          "age_days": 10.0,
          "days_since_confirmation": 3.0,
          "source_status": "available",
          "effective_weight": 0.553693,
          "eligible": true
        },
        "evidence_ids": [
          654,
          655,
          3093,
          3094,
          3095,
          3096,
          3193,
          3194,
          3195,
          3196
        ]
      }
    ],
    "total": 2,
    "page": 1,
    "page_size": 5,
    "total_pages": 1
  },
  "stored_opportunities": {
    "items": [
      {
        "id": 2,
        "product": {
          "id": 100,
          "sku": "SYN-003",
          "name": "Industrial inductive proximity sensor",
          "category": "Sensors"
        },
        "score": 55.45,
        "confidence": 0.95,
        "status": "inferred",
        "scope": "legacy_single_supplier_unattributed",
        "supplier_company_id": null,
        "freshness_status": "historical_evaluation",
        "is_current": false,
        "as_of": "2026-11-26T00:00:00Z",
        "evidence_ids": [
          182,
          183,
          184,
          212,
          213,
          214,
          215,
          216,
          217,
          243,
          244,
          245,
          246,
          247,
          358,
          359,
          360,
          655,
          703,
          3196
        ]
      },
      {
        "id": 1,
        "product": {
          "id": 97,
          "sku": "SYN-000",
          "name": "6-axis educational robot arm",
          "category": "Robotics"
        },
        "score": 37.67,
        "confidence": 0.95,
        "status": "inferred",
        "scope": "legacy_single_supplier_unattributed",
        "supplier_company_id": null,
        "freshness_status": "historical_evaluation",
        "is_current": false,
        "as_of": "2026-11-26T00:00:00Z",
        "evidence_ids": [
          182,
          183,
          184,
          212,
          213,
          214,
          215,
          216,
          217,
          243,
          244,
          245,
          246,
          247,
          367,
          368,
          369
        ]
      },
      {
        "id": 3,
        "product": {
          "id": 101,
          "sku": "SYN-004",
          "name": "NEMA23 stepper motor",
          "category": "Motors"
        },
        "score": 25.86,
        "confidence": 0.546,
        "status": "inferred",
        "scope": "legacy_single_supplier_unattributed",
        "supplier_company_id": null,
        "freshness_status": "historical_evaluation",
        "is_current": false,
        "as_of": "2026-11-26T00:00:00Z",
        "evidence_ids": [
          361,
          362,
          363,
          3195
        ]
      },
      {
        "id": 4,
        "product": {
          "id": 102,
          "sku": "SYN-005",
          "name": "48V brushless motor driver",
          "category": "Controllers"
        },
        "score": 25.7,
        "confidence": 0.5398,
        "status": "inferred",
        "scope": "legacy_single_supplier_unattributed",
        "supplier_company_id": null,
        "freshness_status": "historical_evaluation",
        "is_current": false,
        "as_of": "2026-11-26T00:00:00Z",
        "evidence_ids": [
          364,
          365,
          366,
          3193
        ]
      },
      {
        "id": 81,
        "product": {
          "id": 98,
          "sku": "SYN-001",
          "name": "24V PLC controller",
          "category": "Industrial automation"
        },
        "score": 12.21,
        "confidence": 0.4068,
        "status": "inferred",
        "scope": "legacy_single_supplier_unattributed",
        "supplier_company_id": null,
        "freshness_status": "historical_evaluation",
        "is_current": false,
        "as_of": "2026-11-26T00:00:00Z",
        "evidence_ids": [
          3194
        ]
      }
    ],
    "total": 5,
    "page": 1,
    "page_size": 5,
    "total_pages": 1
  },
  "evidence_ids": [
    257,
    256,
    255,
    254,
    101,
    2,
    1,
    126,
    125,
    2699,
    2697,
    2603,
    2601,
    2507,
    2505,
    2411,
    2409,
    360,
    359,
    358
  ],
  "evidence_total": 222
}
```

### Live GET /api/companies/1/purchases

Reference: `2026-11-28T00:00:00Z`; page sizes 1 where supported.

```json
{
  "company_id": 1,
  "as_of": "2026-11-28T00:00:00Z",
  "reference_mode": "explicit",
  "identity_semantics": "Latest stored canonical identity; as_of is an event-time cutoff, not a historical identity snapshot.",
  "temporal_semantics": "Event dates are filtered at as_of. Profile fields, lifecycle states and knowledge are the latest stored values; this is not an as-known-then reconstruction.",
  "seller_company_id": null,
  "summary": {
    "order_count": 3,
    "completed_order_count": 3,
    "completed_value_paise": 9315000,
    "currency": "INR",
    "most_recent_completed_purchase": "2026-08-28T00:00:00Z",
    "by_supplier_and_currency": [
      {
        "currency": "INR",
        "seller_company_id": 677,
        "completed_order_count": 3,
        "completed_value_paise": 9315000
      }
    ],
    "monthly_completed_purchases": [
      {
        "currency": "INR",
        "seller_company_id": 677,
        "completed_order_count": 1,
        "completed_value_paise": 2070000,
        "month": "2026-07"
      },
      {
        "currency": "INR",
        "seller_company_id": 677,
        "completed_order_count": 2,
        "completed_value_paise": 7245000,
        "month": "2026-08"
      }
    ],
    "monetary_unit": "paise",
    "interpretation": "Paid/fulfilled orders only contribute to completed totals. Null sellers remain unattributed. Mixed currencies are never summed."
  },
  "orders": {
    "items": [
      {
        "id": 160,
        "record_id": 106,
        "source_id": 1,
        "order_number": "ORD-00-02",
        "order_date": "2026-08-28T00:00:00Z",
        "observed_at": "2026-08-28T00:00:00Z",
        "status": "fulfilled",
        "total_paise": 4140000,
        "currency": "INR",
        "seller": {
          "id": 677,
          "legal_name": "Synthetic NexTrace Component Supply"
        },
        "items": [
          {
            "id": 5,
            "line_number": 1,
            "quantity": 4,
            "unit_price_paise": 950000,
            "discount_paise": 0,
            "subtotal_paise": 3800000,
            "product": {
              "id": 97,
              "sku": "SYN-000",
              "name": "6-axis educational robot arm",
              "category": "Robotics"
            }
          },
          {
            "id": 6,
            "line_number": 2,
            "quantity": 4,
            "unit_price_paise": 85000,
            "discount_paise": 0,
            "subtotal_paise": 340000,
            "product": {
              "id": 100,
              "sku": "SYN-003",
              "name": "Industrial inductive proximity sensor",
              "category": "Sensors"
            }
          }
        ],
        "evidence_ids": [
          184
        ]
      }
    ],
    "total": 3,
    "page": 1,
    "page_size": 1,
    "total_pages": 3
  }
}
```

### Live GET /api/companies/1/activity

Reference: `2026-11-28T00:00:00Z`; page sizes 1 where supported.

```json
{
  "company_id": 1,
  "as_of": "2026-11-28T00:00:00Z",
  "reference_mode": "explicit",
  "identity_semantics": "Latest stored canonical identity; as_of is an event-time cutoff, not a historical identity snapshot.",
  "temporal_semantics": "Event dates are filtered at as_of. Profile fields, lifecycle states and knowledge are the latest stored values; this is not an as-known-then reconstruction.",
  "summary": {
    "session_count": 4,
    "event_count": 12,
    "events_by_type": {
      "quote_request": 1,
      "view": 4,
      "search": 4,
      "add_to_cart": 3
    },
    "most_recent_event": "2026-11-24T00:08:00Z"
  },
  "sessions": {
    "items": [
      {
        "id": 230,
        "source_id": 2,
        "started_at": "2026-11-24T00:00:00Z",
        "ended_at": "2026-11-24T00:12:00Z",
        "resolution_status": "resolved",
        "confidence": 0.95,
        "evidence_ids": [
          254
        ]
      }
    ],
    "total": 4,
    "page": 1,
    "page_size": 1,
    "total_pages": 4
  },
  "events": {
    "items": [
      {
        "id": 233,
        "session_id": 230,
        "source_id": 2,
        "event_type": "quote_request",
        "event_time": "2026-11-24T00:08:00Z",
        "search_query": null,
        "product": {
          "id": 100,
          "sku": "SYN-003",
          "name": "Industrial inductive proximity sensor",
          "category": "Sensors"
        },
        "resolution_confidence": 0.95,
        "evidence_ids": [
          360
        ]
      }
    ],
    "total": 12,
    "page": 1,
    "page_size": 1,
    "total_pages": 12
  },
  "product_interests": [
    {
      "product": {
        "id": 97,
        "sku": "SYN-000",
        "name": "6-axis educational robot arm",
        "category": "Robotics"
      },
      "event_count": 3,
      "most_recent_event": "2026-11-21T00:08:00Z"
    },
    {
      "product": {
        "id": 100,
        "sku": "SYN-003",
        "name": "Industrial inductive proximity sensor",
        "category": "Sensors"
      },
      "event_count": 3,
      "most_recent_event": "2026-11-24T00:08:00Z"
    },
    {
      "product": {
        "id": 101,
        "sku": "SYN-004",
        "name": "NEMA23 stepper motor",
        "category": "Motors"
      },
      "event_count": 3,
      "most_recent_event": "2026-11-23T00:08:00Z"
    },
    {
      "product": {
        "id": 102,
        "sku": "SYN-005",
        "name": "48V brushless motor driver",
        "category": "Controllers"
      },
      "event_count": 3,
      "most_recent_event": "2026-11-22T00:08:00Z"
    }
  ],
  "interpretation": "Observed browsing and engagement, not completed transactions or guaranteed buying intent."
}
```

### Live GET /api/companies/1/signals

Reference: `2026-11-28T00:00:00Z`; page sizes 1 where supported.

```json
{
  "company_id": 1,
  "as_of": "2026-11-28T00:00:00Z",
  "reference_mode": "explicit",
  "identity_semantics": "Latest stored canonical identity; as_of is an event-time cutoff, not a historical identity snapshot.",
  "temporal_semantics": "Event dates are filtered at as_of. Profile fields, lifecycle states and knowledge are the latest stored values; this is not an as-known-then reconstruction.",
  "signals": {
    "items": [
      {
        "id": 654,
        "company_id": 1,
        "association": "direct",
        "signal_type": "project",
        "title": "SYNTHETIC project reportedly paused",
        "description": "Fictional source disputes project activity.",
        "category": "Sensors",
        "source_url": "https://signals.example/SIG-CONFLICT",
        "published_at": "2026-11-18T00:00:00Z",
        "discovered_at": "2026-11-23T00:00:00Z",
        "last_seen": "2026-11-25T00:00:00Z",
        "expires_at": null,
        "status": "conflicting",
        "project_status": "unknown",
        "location_id": null,
        "confidence": 0.65,
        "relevance": 0.9,
        "verification_status": "synthetic",
        "source": {
          "id": 4,
          "name": "Synthetic trade bulletin",
          "kind": "synthetic",
          "status": "available",
          "reliability": 0.6,
          "purpose": "Hackathon customer intelligence demonstration"
        },
        "freshness": {
          "effective_status": "conflicting",
          "age_days": 10.0,
          "days_since_confirmation": 3.0,
          "source_status": "available",
          "effective_weight": 0.317559,
          "eligible": false
        },
        "evidence_ids": [
          702,
          703,
          3189,
          3190,
          3191,
          3192,
          3214
        ],
        "requirements": [
          {
            "id": 676,
            "category": "Sensors",
            "requirement_text": "Source classifies the requirement as Sensors",
            "extraction_method": "catalogue_rules_v1",
            "relevance": 0.95,
            "evidence_id": 3214,
            "valid_from": "2026-11-23T00:00:00Z",
            "valid_to": null,
            "version_active": true,
            "matches": [
              {
                "id": 22,
                "product": {
                  "id": 100,
                  "sku": "SYN-003",
                  "name": "Industrial inductive proximity sensor",
                  "category": "Sensors"
                },
                "relevance": 0.95,
                "explanation": "Industrial inductive proximity sensor belongs to Sensors. Source classifies the requirement as Sensors. Catalogue specifications: {\"output\": \"NPN\", \"range_mm\": 8, \"rating\": \"IP67\", \"supply_v\": \"6-36\"}. Confirm technical suitability, quantity and budget with the customer.",
                "evidence_id": 3214,
                "relationship_confidence_status": "uncertain",
                "eligible": false,
                "created_at": "2026-11-26T18:44:16Z"
              }
            ]
          }
        ]
      }
    ],
    "total": 2,
    "page": 1,
    "page_size": 1,
    "total_pages": 2
  }
}
```

### Live GET /api/companies/1/identity

Reference: `2026-11-28T00:00:00Z`; page sizes 1 where supported.

```json
{
  "company_id": 1,
  "as_of": "2026-11-28T00:00:00Z",
  "reference_mode": "explicit",
  "identity_semantics": "Latest stored canonical identity; as_of is an event-time cutoff, not a historical identity snapshot.",
  "temporal_semantics": "Event dates are filtered at as_of. Profile fields, lifecycle states and knowledge are the latest stored values; this is not an as-known-then reconstruction.",
  "company": {
    "id": 1,
    "legal_name": "RoboTech Industries Pvt Ltd",
    "normalized_name": "robotechindustries",
    "industry": "Robotics",
    "description": "Fictional robotics business for the NexTrace demonstration.",
    "website": "https://company-0.example",
    "company_size": "50-200",
    "status": "active",
    "identity_confidence": 0.95,
    "verification_status": "synthetic",
    "updated_at": "2026-11-26T17:18:28Z"
  },
  "identifiers": [
    {
      "id": 1,
      "company_id": 1,
      "source_id": 1,
      "kind": "gstin",
      "original_value": "SYNTH-GST-0000",
      "normalized_value": "SYNTH-GST-0000",
      "verified": false,
      "first_seen": "2026-05-30T00:00:00Z",
      "last_seen": "2026-05-30T00:00:00Z"
    },
    {
      "id": 2,
      "company_id": 1,
      "source_id": 1,
      "kind": "domain",
      "original_value": "company-0.example",
      "normalized_value": "company-0.example",
      "verified": false,
      "first_seen": "2026-05-30T00:00:00Z",
      "last_seen": "2026-05-30T00:00:00Z"
    },
    {
      "id": 3,
      "company_id": 1,
      "source_id": 1,
      "kind": "phone",
      "original_value": "synthphone0000",
      "normalized_value": "synthphone0000",
      "verified": false,
      "first_seen": "2026-05-30T00:00:00Z",
      "last_seen": "2026-05-30T00:00:00Z"
    }
  ],
  "source_records": [
    {
      "id": 106,
      "source_id": 1,
      "name": "RoboTech Industries Pvt Ltd",
      "gstin": "SYNTH-GST-0000",
      "domain": "company-0.example",
      "pin_code": "560001",
      "observed_at": "2026-05-30T00:00:00Z",
      "imported_at": "2026-11-26T17:18:28Z",
      "link": {
        "company_id": 1,
        "confidence": 0.95,
        "confidence_status": "probable",
        "method": "synthetic_source_account_key",
        "explanation": "Explicit synthetic ERP account association, independent of name similarity",
        "decided_at": "2026-11-26T17:18:28Z"
      }
    },
    {
      "id": 107,
      "source_id": 2,
      "name": "Robo Tech Industries",
      "gstin": "SYNTH-GST-0000",
      "domain": "robotech-alias.example",
      "pin_code": "560001",
      "observed_at": "2026-11-16T00:00:00Z",
      "imported_at": "2026-11-26T17:18:28Z",
      "link": {
        "company_id": 1,
        "confidence": 0.88,
        "confidence_status": "probable",
        "method": "weighted_rules_v1",
        "explanation": "{'components': {'name': 0.25, 'gstin': 0.6, 'phone': 0.0, 'domain': 0.0, 'address': 0.0, 'pin': 0.03}, 'gstin_conflict': False, 'name_similarity': 1.0, 'strong_anchor': True, 'rule': 'GSTIN conflict requires review; auto-link requires strong anchor and threshold'}",
        "decided_at": "2026-11-26T17:18:28Z"
      }
    }
  ],
  "unresolved_candidates": [
    {
      "id": 154,
      "source_id": 2,
      "name": "RoboTech Instruments Pvt Ltd",
      "gstin": "SYNTH-GST-9999",
      "domain": "robot-other.example",
      "pin_code": "560001",
      "observed_at": "2026-11-25T00:00:00Z",
      "imported_at": "2026-11-26T17:18:28Z",
      "link": null
    },
    {
      "id": 157,
      "source_id": 2,
      "name": "RoboTech Industries",
      "gstin": "SYNTH-GST-OTHER",
      "domain": "company-0.example",
      "pin_code": "560001",
      "observed_at": "2026-11-25T00:00:00Z",
      "imported_at": "2026-11-26T17:18:28Z",
      "link": null
    }
  ],
  "matches": {
    "items": [
      {
        "id": 998,
        "record_a": 107,
        "record_b": 157,
        "score": 0.28,
        "status": "needs_review",
        "reasons": {
          "components": {
            "name": 0.25,
            "gstin": 0.0,
            "phone": 0.0,
            "domain": 0.0,
            "address": 0.0,
            "pin": 0.03
          },
          "gstin_conflict": true,
          "name_similarity": 1.0,
          "strong_anchor": false,
          "rule": "GSTIN conflict requires review; auto-link requires strong anchor and threshold",
          "review_explanation": null
        },
        "created_at": "2026-11-26T17:18:28Z",
        "reviewed_at": null,
        "evidence_ids": [
          2698,
          2699
        ]
      }
    ],
    "total": 78,
    "page": 1,
    "page_size": 1,
    "total_pages": 78
  },
  "interpretation": "Heuristic confidence/evidence weights, not calibrated identity probabilities. No matching, merging or reassignment is performed."
}
```

### Live GET /api/companies/1/opportunities

Reference: `2026-11-28T00:00:00Z`; page sizes 1 where supported.

```json
{
  "company_id": 1,
  "as_of": "2026-11-28T00:00:00Z",
  "reference_mode": "explicit",
  "identity_semantics": "Latest stored canonical identity; as_of is an event-time cutoff, not a historical identity snapshot.",
  "temporal_semantics": "Event dates are filtered at as_of. Profile fields, lifecycle states and knowledge are the latest stored values; this is not an as-known-then reconstruction.",
  "opportunities": {
    "items": [
      {
        "id": 2,
        "product": {
          "id": 100,
          "sku": "SYN-003",
          "name": "Industrial inductive proximity sensor",
          "category": "Sensors"
        },
        "score": 55.45,
        "category": "medium",
        "confidence": 0.95,
        "reasons": [
          "Historical purchase context",
          "Product browsing or enquiry",
          "Fresh business signal",
          "Same-industry high-value customer purchase",
          "Project requirements match this catalogue product",
          "Conflicting sources halve the project and external contributions"
        ],
        "components": {
          "history": 0.7071067811865476,
          "browsing": 0.8306392821321457,
          "external": 0.285508,
          "peers": 1.0,
          "project": 0.256957
        },
        "generated_at": "2026-11-27T07:29:50Z",
        "as_of": "2026-11-26T00:00:00Z",
        "status": "inferred",
        "is_product_gap": false,
        "supplier_company_id": null,
        "scope": "legacy_single_supplier_unattributed",
        "catalogue_owners": [
          {
            "id": 677,
            "legal_name": "Synthetic NexTrace Component Supply"
          }
        ],
        "freshness_status": "historical_evaluation",
        "is_current": false,
        "supporting_signal_statuses": {
          "654": "conflicting",
          "630": "active"
        },
        "freshness_note": "Current means the stored evaluation cutoff matches the reference time, not verified present demand. Supporting signal eligibility is reported separately.",
        "supporting_evidence": [
          {
            "evidence_id": 182,
            "contribution": 3.3588,
            "component": "history",
            "explanation": "Allocated score contributions for history",
            "is_current": true
          },
          {
            "evidence_id": 183,
            "contribution": 3.3588,
            "component": "history",
            "explanation": "Allocated score contributions for history",
            "is_current": true
          },
          {
            "evidence_id": 184,
            "contribution": 3.3588,
            "component": "history",
            "explanation": "Allocated score contributions for history",
            "is_current": true
          },
          {
            "evidence_id": 212,
            "contribution": 1.2955,
            "component": "peers",
            "explanation": "Allocated score contributions for peers",
            "is_current": true
          },
          {
            "evidence_id": 213,
            "contribution": 1.2955,
            "component": "peers",
            "explanation": "Allocated score contributions for peers",
            "is_current": true
          },
          {
            "evidence_id": 214,
            "contribution": 1.2955,
            "component": "peers",
            "explanation": "Allocated score contributions for peers",
            "is_current": true
          },
          {
            "evidence_id": 215,
            "contribution": 1.2955,
            "component": "peers",
            "explanation": "Allocated score contributions for peers",
            "is_current": true
          },
          {
            "evidence_id": 216,
            "contribution": 1.2955,
            "component": "peers",
            "explanation": "Allocated score contributions for peers",
            "is_current": true
          },
          {
            "evidence_id": 217,
            "contribution": 1.2955,
            "component": "peers",
            "explanation": "Allocated score contributions for peers",
            "is_current": true
          },
          {
            "evidence_id": 243,
            "contribution": 1.2955,
            "component": "peers",
            "explanation": "Allocated score contributions for peers",
            "is_current": true
          },
          {
            "evidence_id": 244,
            "contribution": 1.2955,
            "component": "peers",
            "explanation": "Allocated score contributions for peers",
            "is_current": true
          },
          {
            "evidence_id": 245,
            "contribution": 1.2955,
            "component": "peers",
            "explanation": "Allocated score contributions for peers",
            "is_current": true
          },
          {
            "evidence_id": 246,
            "contribution": 1.2955,
            "component": "peers",
            "explanation": "Allocated score contributions for peers",
            "is_current": true
          },
          {
            "evidence_id": 247,
            "contribution": 1.2955,
            "component": "peers",
            "explanation": "Allocated score contributions for peers",
            "is_current": true
          },
          {
            "evidence_id": 358,
            "contribution": 6.5759,
            "component": "browsing",
            "explanation": "Allocated score contributions for browsing",
            "is_current": true
          },
          {
            "evidence_id": 359,
            "contribution": 6.5759,
            "component": "browsing",
            "explanation": "Allocated score contributions for browsing",
            "is_current": true
          },
          {
            "evidence_id": 360,
            "contribution": 6.5759,
            "component": "browsing",
            "explanation": "Allocated score contributions for browsing",
            "is_current": true
          },
          {
            "evidence_id": 655,
            "contribution": 3.9756,
            "component": "legacy",
            "explanation": "external component split across its supporting evidence",
            "is_current": false
          },
          {
            "evidence_id": 703,
            "contribution": 3.9756,
            "component": "legacy",
            "explanation": "external component split across its supporting evidence",
            "is_current": false
          },
          {
            "evidence_id": 3196,
            "contribution": 11.3918,
            "component": "external,project",
            "explanation": "Allocated score contributions for external,project",
            "is_current": true
          }
        ],
        "related_signal_ids": [
          630,
          654
        ],
        "related_requirement_ids": [
          658
        ],
        "sales_action": {
          "id": 2,
          "action": "Ask RoboTech Industries Pvt Ltd whether Industrial inductive proximity sensor fits its current requirements. Historical purchase context; Product browsing or enquiry; Fresh business signal; Same-industry high-value customer purchase; Project requirements match this catalogue product; Conflicting sources halve the project and external contributions",
          "status": "suggested"
        },
        "revisions": [
          {
            "id": 274,
            "as_of": "2026-11-26T00:00:00Z",
            "recorded_at": "2026-11-27T07:36:13Z",
            "score": 55.45,
            "confidence": 0.95,
            "status": "inferred",
            "reasons": [
              "Historical purchase context",
              "Product browsing or enquiry",
              "Fresh business signal",
              "Same-industry high-value customer purchase",
              "Project requirements match this catalogue product",
              "Conflicting sources halve the project and external contributions"
            ],
            "evidence_ids": [
              182,
              183,
              184,
              212,
              213,
              214,
              215,
              216,
              217,
              243,
              244,
              245,
              246,
              247,
              358,
              359,
              360,
              655,
              703,
              3196
            ]
          },
          {
            "id": 183,
            "as_of": "2026-11-26T00:00:00Z",
            "recorded_at": "2026-11-27T07:36:12Z",
            "score": 55.45,
            "confidence": 0.95,
            "status": "inferred",
            "reasons": [
              "Historical purchase context",
              "Product browsing or enquiry",
              "Fresh business signal",
              "Same-industry high-value customer purchase",
              "Project requirements match this catalogue product",
              "Conflicting sources halve the project and external contributions"
            ],
            "evidence_ids": [
              182,
              183,
              184,
              212,
              213,
              214,
              215,
              216,
              217,
              243,
              244,
              245,
              246,
              247,
              358,
              359,
              360,
              655,
              703,
              3196
            ]
          },
          {
            "id": 83,
            "as_of": "2026-11-26T00:00:00Z",
            "recorded_at": "2026-11-26T18:44:16Z",
            "score": 55.45,
            "confidence": 0.95,
            "status": "inferred",
            "reasons": [
              "Historical purchase context",
              "Product browsing or enquiry",
              "Fresh business signal",
              "Same-industry high-value customer purchase",
              "Project requirements match this catalogue product",
              "Conflicting sources halve the project and external contributions"
            ],
            "evidence_ids": [
              182,
              183,
              184,
              212,
              213,
              214,
              215,
              216,
              217,
              243,
              244,
              245,
              246,
              247,
              358,
              359,
              360,
              655,
              703,
              3196
            ]
          },
          {
            "id": 2,
            "as_of": "2026-11-26T00:00:00Z",
            "recorded_at": "2026-11-26T18:44:14Z",
            "score": 64.06,
            "confidence": 0.95,
            "status": "inferred",
            "reasons": [
              "Historical purchase",
              "Recent product interest",
              "Relevant business signal",
              "Similar high-value customer purchase",
              "Conflicting external claim reduces the external contribution by half"
            ],
            "evidence_ids": [
              182,
              183,
              184,
              212,
              213,
              214,
              215,
              216,
              217,
              243,
              244,
              245,
              246,
              247,
              358,
              359,
              360,
              655,
              703
            ]
          }
        ]
      }
    ],
    "total": 5,
    "page": 1,
    "page_size": 1,
    "total_pages": 5
  },
  "interpretation": "Stored inferred ranking/relevance measures, not purchase probabilities. Catalogue ownership does not establish attribution of legacy scores. Historical evaluations are not current recommendations. No scores are generated or refreshed."
}
```

### Live GET /api/companies/1/evidence

Reference: `2026-11-28T00:00:00Z`; page sizes 1 where supported.

```json
{
  "company_id": 1,
  "as_of": "2026-11-28T00:00:00Z",
  "reference_mode": "explicit",
  "identity_semantics": "Latest stored canonical identity; as_of is an event-time cutoff, not a historical identity snapshot.",
  "temporal_semantics": "Event dates are filtered at as_of. Profile fields, lifecycle states and knowledge are the latest stored values; this is not an as-known-then reconstruction.",
  "evidence": {
    "items": [
      {
        "id": 257,
        "entity_id": 242,
        "entity_kind": "sessions",
        "source": {
          "id": 2,
          "name": "Synthetic website export",
          "kind": "synthetic",
          "status": "available",
          "reliability": 0.85,
          "purpose": "Hackathon customer intelligence demonstration"
        },
        "attribute_name": "record",
        "value": null,
        "explanation": null,
        "redacted": true,
        "confidence": 0.95,
        "verification_status": "synthetic",
        "observed_at": "2026-11-26T17:18:29Z",
        "first_seen": "2026-11-26T17:18:29Z",
        "last_seen": "2026-11-26T17:18:29Z",
        "age_days": 1.28,
        "freshness_status": "age_only_no_generic_expiry_policy",
        "contexts": [
          "account_entity",
          "stored_relationship"
        ]
      }
    ],
    "total": 222,
    "page": 1,
    "page_size": 1,
    "total_pages": 222
  },
  "interpretation": "Evidence is bounded by explicit account provenance links, including cited peer evidence. Non-allowlisted observation values/text are redacted. Generic evidence age is descriptive, not a verification claim."
}
```
