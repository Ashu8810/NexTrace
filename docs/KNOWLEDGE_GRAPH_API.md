# NexTrace — Knowledge Graph API (Phase 2C.1)

This is the backend integration contract for the Phase 2C.2 constellation graph.
All operations are read-only GETs over the existing SQLite V3 database. No React
graph UI, layout coordinates, colours, ingestion, matching, graph materialization,
ranking refresh or Pathfinder evaluation is implemented here.

Base URL: `http://127.0.0.1:8000/api`. Live schemas: `/openapi.json`; Swagger: `/docs`.
The generated [JSON schema bundle](KNOWLEDGE_GRAPH_SCHEMAS.json) contains every
referenced public model and exact request constraints. The
[captured examples](knowledge_graph_examples.json) contain complete live responses.

## Architecture and original graph

`nextrace.graph.build_graph` creates a NetworkX **MultiDiGraph**. Its integer node
keys are the actual shared `entities.id` values; its parallel edge keys are actual
`graph_edges.id` values. Direction is `source_entity_id → target_entity_id`.
`neighborhood` currently builds the global graph and follows descendants without
a depth bound. `sales_route_graph` also constructs that global projection.

Those builders are read-only, but are unsuitable as the HTTP boundary: they load
every entity, can traverse other accounts, and omit rejected/ineligible signal
relations needed by an inspector. The thin `GraphProjection` adapter instead
uses the same existing models, persisted edge direction/keys, NetworkX graph type,
existing `AccountContext` provenance and `signal_state` freshness policy. It first
constructs a fixed, bounded account allowlist and bulk-hydrates safe fields. It
does not introduce a replacement graph engine or new graph database.

Original mutators such as `materialize`, `review_relationship`, identity review,
`sync_project_requirements`, `observe`, recommendation refresh and Pathfinder
evaluation are never called. Original `db.connect` is not used because it can run
migrations and change journal mode. Existing `mode=ro`, `query_only=ON`, foreign
keys, request sessions, NullPool and database error handling remain in force.

## Endpoints

All paths start `/api/companies/{company_id}/graph`.

| Suffix | Model | Meaning |
| --- | --- | --- |
| empty | `GraphResponse` | Bounded neighbourhood of the canonical focal company |
| `/nodes/{node_id}/neighbors` | `GraphResponse` | Bounded expansion within the same fixed account context |
| `/nodes/{node_id}` | `NodeResponse` | Safe discriminated entity-specific details |
| `/edges/{edge_id}` | `EdgeResponse` | Actual relationship nature, stored state and inspectable provenance |
| `/metadata` | `MetadataResponse` | Legend, available counts, filters, limits and interpretation |

Every endpoint accepts optional aware ISO `as_of`, using the existing Phase 2A
reference dependency. All graph endpoints return `company_id` as a **decimal
string**, `as_of` as UTC `Z`, `reference_mode` (`current`, `configured`, `explicit`),
`identity_semantics` and `temporal_semantics`. Company route parameters remain
positive SQLite integers up to 9223372036854775807. Existing account endpoints are
unchanged and retain their original numeric company IDs.

Unknown query parameters are rejected. Inspection/metadata accept only `as_of`;
neighbourhood and expansion additionally accept the parameters below.

## Bounds and filters

| Parameter | Default / range | Meaning |
| --- | --- | --- |
| `depth` | 1; integers 1–3 | Undirected neighbourhood hops; returned edge direction is unchanged |
| `max_nodes` | 60; integers 1–200 | Maximum returned nodes, including root and expansion connectors |
| `max_edges` | 120; integers 1–400 | Maximum returned edges, including parallel edges and connectors |
| `node_types` | absent; repeated values | Exact supported entity kinds; focal company is retained |
| `relationship_types` | absent; repeated values | Exact supported persisted/projected type names |
| `relationship_natures` | absent; repeated values | `observed`, `inferred`, `structural` |
| `min_confidence` | absent; finite 0–1 | Edge weight threshold; null weights are excluded even at zero |
| `confidence_states` | absent; repeated values | `verified`, `probable`, `uncertain`, `rejected`; null is excluded |
| `lifecycle_states` | absent; repeated values | Actual stored status values listed by this account's metadata |
| `freshness_states` | absent; repeated values | Supported signal/evaluation classifications; null is excluded |
| `eligible` | absent; Boolean | Only relationships with defined matching signal/requirement eligibility |

Example list syntax: `?node_types=products&node_types=orders`. Values within one
filter form a union; different filters intersect. Duplicate values are normalized
and sorted. List lengths and individual string lengths are validated. Invalid
values never silently become an unrestricted graph response.

Filters apply **before traversal**, to both potential nodes and edges. No hidden
unfiltered connector relationships are added. Disconnected remnants are removed.
For example, filtering exclusively to `REQUIREMENT_MATCHES_PRODUCT` can leave
only the focal company; retain the other desired path types to reach those edges.
Relationship nature, confidence state, lifecycle and temporal state are independent.

The adapter also enforces work budgets: 1,000 rows per account collection,
10,000 relevant stored edges and 10,000 evidence references. Oversized account
contexts fail explicitly with 503 rather than constructing an unbounded global
graph or claiming a complete partial scope. These limits suit the supplied MVP;
larger deployments need SQL batching/pagination within the same privacy policy.

## Account scope and permitted expansion

The allowlist includes the focal canonical company, its linked source records,
unlinked non-rejected identity candidates already permitted by account identity,
its contacts (minimal), applicable locations/capabilities, trusted-link orders,
sessions/events, direct or accepted explicit project signals and their requirements.
Products come only from these orders/events/requirement matches, existing stored
opportunities or the focal company's catalogue. Their actual category entities
may be included.

Other companies are recruited only through direct persisted `CUSTOMER_OF` or
`SUGGESTED_CUSTOMER` edges incident to the focal company. They are **public summary
leaves**: their contacts, identities, sessions, orders, recommendations and other
neighbours are not recruited. An identity candidate linked to another canonical
company is excluded. Shared products, categories, sources and evidence cannot
recruit other accounts or private records. Sources are safe metadata, not portals.

Only the root-connected portion of this fixed allowlist is inspectable. Node and
edge detail requests independently enforce exactly that membership, regardless
of guessed IDs. Being cited by an account's evidence does not automatically grant
graph-node traversal to the evidence's entity. UI filters are not permissions.

Expansion uses the same account/reference and stable IDs. It explores around the
selected permitted node and retains a deterministic root-to-anchor connecting
path under the applied filters. This connector path may extend beyond the local
expansion radius and counts toward limits. If the filters disconnect the anchor,
or limits cannot retain its root path, the response is 422. No global traversal
or alternative-account context is opened.

This is a local synthetic-data MVP without production authentication or multi-tenant
authorization. Account scoping is a server-side data boundary, not an authentication system.

## Stable identifiers and entity types

- Node ID: `entity:<actual entities.id>`; underlying `entity_id` is a decimal string.
- Persisted edge ID: `edge:<actual graph_edges.id>`; direction/parallel keys are preserved.
- Existing opportunity projection: `opportunity:<actual opportunities.id>`.
- Activity/product foreign key projection: `activity_product:<actual activity_events.id>`.

Different rows with the same display label remain distinct. Graph IDs, source IDs,
evidence references and recommendation references are strings, preserving SQLite
precision beyond JavaScript's safe-integer limit. They are identifiers, never
directory positions, generated ranks or visual coordinates.

| Actual entity kind | Legend label | Details allowlist |
| --- | --- | --- |
| `companies` | Company | Focal/related context, industry, size, safe website, updated date |
| `company_records` | Source identity record | GSTIN/domain/PIN, observed/imported dates, link method/state, linked versus unresolved |
| `contacts` | Business contact (minimal) | Designation/purpose; generic label, no personal name/email/phone |
| `locations` | Business location | Address type, city/district/state/country/PIN, primary flag, observed date |
| `orders` | Order | Number, date/observation, currency, integer paise string, nullable seller ID |
| `sessions` | Browsing session (minimal) | Start/end and resolution status; no device/IP/user-agent/contact details |
| `activity_events` | Observed activity | Stored event type/time, allowed search query, nullable product reference |
| `business_signals` | Business signal / project | Type/category/dates, project lifecycle, safe source URL, existing freshness |
| `project_requirements` | Extracted project requirement | Category, extraction method, relevance, validity and version status |
| `company_capabilities` | Company capability | Kind/state/last verified; actual name and description in node header |
| `products` | Product | SKU/category/subcategory/brand/stock status; actual description |
| `product_categories` | Product category | Actual category name |

Details use a discriminated union keyed by `details.entity_kind`. Responses never
return raw row dictionaries. Registry kinds for prospect requests/recommendations
are deliberately not exposed as graph nodes. Legacy opportunities are not entity
registry rows and are represented by their existing recommendation edges, not
invented standalone stars. Evidence uses the existing inspector rather than new
evidence/source nodes or unrestricted traversal endpoints.

## Relationship legend and distinct dimensions

Persisted types are retained separately:

| Type | Meaning / semantic nature |
| --- | --- |
| `COMPANY_HAS_RECORD` | Stored canonical/source association; observed link |
| `COMPANY_HAS_CONTACT` | Observed contact association |
| `COMPANY_LOCATED_AT` | Observed business location |
| `COMPANY_PLACED_ORDER` | Stored observed order attribution |
| `CUSTOMER_OF` | Directed observed commercial relationship |
| `ORDER_CONTAINS_PRODUCT` | Observed order/product connection |
| `COMPANY_HAS_SESSION` | Observed session association |
| `SESSION_HAS_EVENT` | Observed event association |
| `COMPANY_INTERESTED_IN_PRODUCT` | Observed engagement, not guaranteed intent |
| `COMPANY_HAS_SIGNAL` | Signal observation, independent of signal eligibility |
| `COMPANY_ASSOCIATED_WITH_PROJECT` | Explicit observed project association under the existing account policy |
| `IDENTITY_CANDIDATE` | Stored inferred identity match; not a confirmed alias |
| `SIGNAL_HAS_REQUIREMENT` | Stored inferred rule extraction |
| `REQUIREMENT_MATCHES_PRODUCT` | Stored inferred category match, not technical approval |
| `COMPANY_HAS_CAPABILITY` | Observed capability record with independent state |
| `OFFERS_PRODUCT` | Observed catalogue ownership |
| `PRODUCT_IN_CATEGORY` | Persisted product/category relationship and lifecycle |
| `SUGGESTED_CUSTOMER` | Stored inferred Pathfinder suggestion; never converted to `CUSTOMER_OF` |

Two additional, explicitly labelled projections use actual stored foreign keys:

| Type | Origin and semantics |
| --- | --- |
| `STORED_OPPORTUNITY` | `stored_opportunity_projection`: existing opportunity company → product, with stored score/confidence, evidence and evaluation date; legacy supplier unattributed |
| `ACTIVITY_REFERENCES_PRODUCT` | `foreign_key_projection`: event → product from `activity_events.product_id`; structural, with null confidence/state/eligibility and no invented evidence |

No connection is inferred from shared industry, similar names, categories alone
or visual proximity. These projections exist only in the response, not SQLite.
Persisted edges use `origin=stored_graph_edge` and preserve the original
`relationship_kind` (`observed` or `suggested`). Projection edges have null stored
kind. `relationship_nature` is separate (`observed`, `inferred`, `structural`).
The original identity/project rule writers store several inferred relationships
with kind `observed`; the API preserves that stored field while identifying the
rule-derived nature. It does not rewrite the database to reconcile the names.

`confidence_status` retains actual verified/probable/uncertain/rejected states.
Conflicting observations appear via signal freshness or capability state rather
than an invented graph confidence enum. Lifecycle `status` is the actual stored
string or null. An inferred edge can also be uncertain, active, historical and
ineligible. Degree/centrality is not an importance or commercial-value metric.

## Responses, counts and truncation

`GraphNode` includes ID/kind/label, safe nullable description, `is_root`, actual
verification/status/confidence, inspectable `evidence_ids`, unavailable-evidence
count/note, `can_expand` and an applicable account workspace section.

`GraphEdge` includes IDs/endpoints, exact type/direction, original kind, semantic
nature, origin, nullable confidence/state/status, actual timestamps, temporal
state, signal freshness/eligibility where defined, requirement version state,
safe stored explanation, evidence IDs/availability/source and an optional stored
evaluation reference. Unknown values remain null. Structural weights remain null.
The evaluation reference contains ID, nullable evaluation ID/rank, stored score,
evaluation cutoff, recording date and nullable legacy supplier scope.

`GraphResponse` also includes root/center IDs, requested limits/depth, normalized
filters, returned counts, available counts, truncation and metadata. Counts are
exact **within the fixed permitted projection**, never estimates of the global DB.
Available counts describe the filtered requested radius plus any root connector;
metadata scope counts describe the complete root-connected permitted projection
before display filters and response limits.

Traversal is deterministic BFS over both directions, ordered by underlying node
ID. Connector edges are chosen in stable origin/ID order and retained before
other edges; remaining edges follow that same stable order. Cycles are safe.
Every returned edge has both endpoints, every returned node is root-connected,
IDs are unique, and parallel edges remain separate. Edge limits can reduce node
count before max_nodes is filled in order to preserve connectivity.

`truncation` reports omitted node/edge counts, node/edge limit flags,
`depth_limited`, and `has_more`. `can_expand` in graph responses means additional
incident permitted edges exist outside this returned view under the active
filters; in a standalone node response it means the node has permitted incident
relationships. Expand such nodes or increase limits and merge by stable IDs.
There is no opaque continuation cursor. The supplied graphs fit the absolute
caps; pathological parallel bundles larger than the edge cap would need a future
edge-pagination extension. No incomplete global counts are presented as complete.
Unknown stored relationship types are excluded with an explicit
`metadata.unsupported_relationship_count`; they are never silently relabelled.

## Reference time, confidence and freshness

The existing precedence is explicit aware `as_of`, then configured
`NEXTRACE_REFERENCE_TIME`, otherwise real current UTC. Naive times are rejected;
offsets normalize to UTC seconds. The existing frontend should pass its pinned
brief timestamp to every graph/expansion/detail/evidence request. Preserve the
frontend's originating reference-mode label when pinning explicitly.

Applicable orders/events/session starts, signal publication/discovery,
requirement validity, location observation and capability verification use the
existing account cutoff. Observed stored edges first seen after the cutoff are
excluded. Ended relationships remain inspectable with `temporal_state=historical`
and their actual lifecycle/valid_to, rather than being deleted or rewritten.
Graph edge comparisons handle equivalent `Z`/UTC-offset timestamps as instants.

Stored opportunity and Pathfinder evaluation headers remain latest stored
knowledge. Their relative evaluation classifications are `at_evaluation_cutoff`,
`historical_evaluation`, `future_evaluation`, or `inactive`. A matching cutoff is
not verified current demand; graph evaluation eligibility stays null. Future
suggestions remain explicitly future, never observed commercial relationships.
Supplier attribution of legacy opportunities remains unavailable.

Signal/requirement edges reuse `signal_state` for active/conflicting/expired/stale/
completed/not-yet-observed information. Ended/inactive relationship validity,
requirement version closure and rejected relationship state additionally make
their defined eligibility false. Confidence,
eligibility and lifecycle remain separate; a conflicting signal can have positive
effective weight and still be ineligible. There is no universal entity TTL or
freshness classifier. Other edges have null freshness/eligibility.

Identity, profile/lifecycle and catalogue ownership retain latest stored knowledge.
This is **not** an exact historical knowledge graph or as-known-then snapshot.
Confidence weights are uncalibrated evidence weights; scores are stored rankings,
not identity/purchase probabilities. No scoring, matching or forecast is generated.

## Evidence integration and privacy

Each inspectable evidence ID resolves through the unchanged endpoint:

`GET /api/companies/{company_id}/evidence?evidence_id=<id>&as_of=<same-reference>`.

Only IDs in the existing `AccountContext.evidence_rows` are offered. Node
references include applicable explicit capability/requirement evidence, not only
evidence owned by that entity. Unavailable references are counted with a generic
note, without revealing their IDs or bypassing account/reference policy.
This especially affects existing Pathfinder suggestion evidence, whose provenance
is not part of the Phase 2A account evidence policy. Extending that policy would
require a separately reviewed contract; this milestone does not relax it.

Safe edge explanations use the same Phase 2A public attribute/kind allowlist;
contact/session values and explanations stay withheld. Source references, raw
source payloads, contact personal details and private session fields are absent.
Explicitly permitted peer evidence is inspectable under its returned contexts;
it does not authorize traversing that peer's graph. Structural connections have
no invented evidence. Generic evidence age remains descriptive, not an expiry rule.

For the current frontend inspector, string evidence IDs in this contract can be
converted only after a JavaScript safe-integer check. A future inspector can accept
the decimal string directly when constructing its existing query URL. The old
account response schemas still use numeric IDs and retain their documented JS
precision limit; the graph does not silently round them or change those APIs.

## Errors

| HTTP | Meaning / safe body |
| --- | --- |
| 404 | Company absent: `{"detail":"Company not found"}`. Malformed, absent and out-of-context graph items: `{"detail":"Graph item not found in this account context"}` |
| 422 | Invalid company ID/time/depth/limit/filter, unknown query parameter, or filters/limits cannot retain an expansion path. `GraphValidationError.detail` is a validation-issue array or a safe explanatory string |
| 503 | `{"detail":"Database unavailable"}` or `{"detail":"Account graph exceeds the supported projection budget"}` |

An isolated company returns 200 with just the focal company and no edges.
Out-of-context identifiers never disclose whether another account has that item.
Errors do not expose SQL, filesystem paths, raw exceptions or credentials.

## Recommended React Flow mapping for Phase 2C.2

| API field | React Flow use |
| --- | --- |
| `GraphNode.id` | `Node.id`; merge by ID, never label |
| `entity_kind` | Node renderer/category and interactive legend; preserve exact underlying kind |
| `label`, `description`, `is_root` | Label, inspector and focal-company emphasis |
| `GraphEdge.id`, `source`, `target` | Edge identity/endpoints; keep parallel edges distinct |
| `directed` | Directional marker; do not add reciprocal edges |
| `relationship_type` + metadata label | Edge label and type filter |
| `relationship_nature` | Separate observed/inferred/structural line treatment |
| `relationship_kind` | Original persisted classification available to the inspector |
| `confidence_status`, `status`, `freshness_status`, `eligible` | Independent state indicators and filters |
| `evidence_ids` / unavailable note | Existing company-scoped evidence drawer and availability feedback |
| `can_expand`, `truncation`, available counts | Expand/increase-limit controls without implying a full global graph |
| `workspace_section` | Existing account tab deep link with the same reference |

A midnight-blue canvas, node colours, halos, geometry, layout and pan/zoom/fullscreen
are frontend responsibilities. Do not imply that glow, node size, position or
degree represents confidence, value or importance. Preserve simultaneous semantic
dimensions and use text/shapes as well as colour. No styling is stored in SQLite.

## Useful existing demonstrations and reproducibility

Company 1, RoboTech Industries Pvt Ltd: parallel order/customer and engagement
edges, project requirements/product matches, conflicting ineligible signal,
unresolved identities, legacy historical opportunities and redacted evidence.
Company 677, Synthetic NexTrace Component Supply: observed customers alongside
30 stored `SUGGESTED_CUSTOMER` edges from existing evaluations, uncertain/probable
states and explicitly unavailable suggestion evidence. Company 13, Torquevale
Components Pvt Ltd, provides another connected purchase/activity account.

With the real backend running, from repository root:

```powershell
.\.venv\Scripts\python.exe backend/scripts/export_graph_contract.py
.\.venv\Scripts\python.exe -m pytest -c backend/pytest.ini backend/tests -q
```

The exporter only performs GETs and writes this document's example appendix and
the schema/example JSON files. It never seeds, migrates or updates the database.
Measured request times, payload sizes, tests and preservation are recorded in
`PHASE_2C_1_REPORT.txt`. The exact response schemas and following examples are
authoritative; frontend styling or mock-ups do not redefine graph semantics.

## Captured live JSON examples

These complete responses were obtained from the running API over the existing synthetic database. Small graph limits deliberately demonstrate truncation. No rows were seeded or modified.

### Company Graph

`GET /api/companies/1/graph?as_of=2026-11-28T04%3A55%3A56Z&max_nodes=4&max_edges=5`

```json
{
  "company_id": "1",
  "as_of": "2026-11-28T04:55:56Z",
  "reference_mode": "explicit",
  "identity_semantics": "Latest stored canonical identity; as_of is an event-time cutoff, not a historical identity snapshot.",
  "temporal_semantics": "Event dates are filtered at as_of. Profile fields, lifecycle states and knowledge are the latest stored values; this is not an as-known-then reconstruction.",
  "root_node_id": "entity:1",
  "center_node_id": "entity:1",
  "depth": 1,
  "max_nodes": 4,
  "max_edges": 5,
  "nodes": [
    {
      "id": "entity:1",
      "entity_id": "1",
      "entity_kind": "companies",
      "label": "RoboTech Industries Pvt Ltd",
      "description": "Fictional robotics business for the NexTrace demonstration.",
      "is_root": true,
      "verification_status": "synthetic",
      "status": "active",
      "confidence": 0.95,
      "evidence_ids": [
        "1",
        "2"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "can_expand": true,
      "workspace_section": "brief"
    },
    {
      "id": "entity:2",
      "entity_id": "2",
      "entity_kind": "locations",
      "label": "registered \u00b7 Bengaluru \u00b7 Karnataka",
      "description": null,
      "is_root": false,
      "verification_status": "synthetic",
      "status": null,
      "confidence": 0.95,
      "evidence_ids": [
        "125"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "can_expand": false,
      "workspace_section": "brief"
    },
    {
      "id": "entity:3",
      "entity_id": "3",
      "entity_kind": "locations",
      "label": "warehouse \u00b7 Bengaluru \u00b7 Karnataka",
      "description": null,
      "is_root": false,
      "verification_status": "synthetic",
      "status": null,
      "confidence": 0.95,
      "evidence_ids": [
        "126"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "can_expand": false,
      "workspace_section": "brief"
    },
    {
      "id": "entity:4",
      "entity_id": "4",
      "entity_kind": "contacts",
      "label": "Business contact #4",
      "description": null,
      "is_root": false,
      "verification_status": "synthetic",
      "status": null,
      "confidence": 0.95,
      "evidence_ids": [
        "101"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "can_expand": false,
      "workspace_section": "brief"
    }
  ],
  "edges": [
    {
      "id": "edge:49",
      "source": "entity:1",
      "target": "entity:4",
      "relationship_type": "COMPANY_HAS_CONTACT",
      "directed": true,
      "relationship_kind": "observed",
      "relationship_nature": "observed",
      "origin": "stored_graph_edge",
      "confidence": 0.95,
      "confidence_status": "probable",
      "status": "active",
      "first_seen": "2026-11-26T17:18:29Z",
      "last_seen": "2026-11-26T17:18:29Z",
      "valid_to": null,
      "temporal_state": "applicable",
      "freshness": null,
      "freshness_status": null,
      "eligible": null,
      "requirement_version_active": null,
      "explanation": null,
      "evidence_ids": [
        "101"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "evidence_source": {
        "id": "1",
        "name": "Synthetic ERP",
        "kind": "synthetic",
        "status": "available",
        "reliability": 0.95,
        "purpose": "Hackathon customer intelligence demonstration"
      },
      "recommendation": null
    },
    {
      "id": "edge:73",
      "source": "entity:1",
      "target": "entity:2",
      "relationship_type": "COMPANY_LOCATED_AT",
      "directed": true,
      "relationship_kind": "observed",
      "relationship_nature": "observed",
      "origin": "stored_graph_edge",
      "confidence": 0.95,
      "confidence_status": "probable",
      "status": "active",
      "first_seen": "2026-11-26T00:00:00Z",
      "last_seen": "2026-11-26T00:00:00Z",
      "valid_to": null,
      "temporal_state": "applicable",
      "freshness": null,
      "freshness_status": null,
      "eligible": null,
      "requirement_version_active": null,
      "explanation": "Synthetic source row supporting this relationship",
      "evidence_ids": [
        "125"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "evidence_source": {
        "id": "1",
        "name": "Synthetic ERP",
        "kind": "synthetic",
        "status": "available",
        "reliability": 0.95,
        "purpose": "Hackathon customer intelligence demonstration"
      },
      "recommendation": null
    },
    {
      "id": "edge:74",
      "source": "entity:1",
      "target": "entity:3",
      "relationship_type": "COMPANY_LOCATED_AT",
      "directed": true,
      "relationship_kind": "observed",
      "relationship_nature": "observed",
      "origin": "stored_graph_edge",
      "confidence": 0.95,
      "confidence_status": "probable",
      "status": "active",
      "first_seen": "2026-11-26T00:00:00Z",
      "last_seen": "2026-11-26T00:00:00Z",
      "valid_to": null,
      "temporal_state": "applicable",
      "freshness": null,
      "freshness_status": null,
      "eligible": null,
      "requirement_version_active": null,
      "explanation": "Synthetic source row supporting this relationship",
      "evidence_ids": [
        "126"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "evidence_source": {
        "id": "1",
        "name": "Synthetic ERP",
        "kind": "synthetic",
        "status": "available",
        "reliability": 0.95,
        "purpose": "Hackathon customer intelligence demonstration"
      },
      "recommendation": null
    }
  ],
  "applied_filters": {
    "node_types": [],
    "relationship_types": [],
    "relationship_natures": [],
    "confidence_states": [],
    "lifecycle_states": [],
    "freshness_states": [],
    "min_confidence": null,
    "eligible": null
  },
  "returned_node_count": 4,
  "returned_edge_count": 3,
  "available_node_count": 21,
  "available_edge_count": 42,
  "truncation": {
    "nodes_omitted": 17,
    "edges_omitted": 39,
    "node_limit_reached": true,
    "edge_limit_reached": false,
    "depth_limited": true,
    "has_more": true
  },
  "metadata": {
    "graph_type": "MultiDiGraph",
    "node_types": [
      {
        "entity_kind": "companies",
        "label": "Company",
        "available_count": 2
      },
      {
        "entity_kind": "company_records",
        "label": "Source identity record",
        "available_count": 4
      },
      {
        "entity_kind": "contacts",
        "label": "Business contact (minimal)",
        "available_count": 1
      },
      {
        "entity_kind": "locations",
        "label": "Business location",
        "available_count": 2
      },
      {
        "entity_kind": "orders",
        "label": "Order",
        "available_count": 3
      },
      {
        "entity_kind": "sessions",
        "label": "Browsing session (minimal)",
        "available_count": 4
      },
      {
        "entity_kind": "activity_events",
        "label": "Observed activity",
        "available_count": 12
      },
      {
        "entity_kind": "business_signals",
        "label": "Business signal / project",
        "available_count": 2
      },
      {
        "entity_kind": "project_requirements",
        "label": "Extracted project requirement",
        "available_count": 5
      },
      {
        "entity_kind": "company_capabilities",
        "label": "Company capability",
        "available_count": 0
      },
      {
        "entity_kind": "products",
        "label": "Product",
        "available_count": 5
      },
      {
        "entity_kind": "product_categories",
        "label": "Product category",
        "available_count": 5
      }
    ],
    "relationship_types": [
      {
        "relationship_type": "COMPANY_HAS_RECORD",
        "label": "Has source record",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 2,
        "interpretation": "Stored canonical/source link; not a fresh identity decision."
      },
      {
        "relationship_type": "COMPANY_HAS_CONTACT",
        "label": "Has business contact",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 1,
        "interpretation": "Minimal contact node; no email, phone or personal name."
      },
      {
        "relationship_type": "COMPANY_LOCATED_AT",
        "label": "Located at",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 2,
        "interpretation": "Stored source-attributed business location."
      },
      {
        "relationship_type": "COMPANY_PLACED_ORDER",
        "label": "Placed order",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 3,
        "interpretation": "Stored order attribution; order status remains separate from completion."
      },
      {
        "relationship_type": "CUSTOMER_OF",
        "label": "Customer of",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 3,
        "interpretation": "Stored directed commercial relationship; parallel order provenance remains distinct."
      },
      {
        "relationship_type": "ORDER_CONTAINS_PRODUCT",
        "label": "Order contains product",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 6,
        "interpretation": "Stored order/product relationship."
      },
      {
        "relationship_type": "COMPANY_HAS_SESSION",
        "label": "Has browsing session",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 4,
        "interpretation": "Observed session; no private device/network data."
      },
      {
        "relationship_type": "SESSION_HAS_EVENT",
        "label": "Session contains event",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 12,
        "interpretation": "Observed event within a scoped session."
      },
      {
        "relationship_type": "COMPANY_INTERESTED_IN_PRODUCT",
        "label": "Observed product engagement",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 12,
        "interpretation": "Observed engagement, not guaranteed buying intent."
      },
      {
        "relationship_type": "COMPANY_HAS_SIGNAL",
        "label": "Has business signal",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 2,
        "interpretation": "Observation of a signal; freshness and eligibility are independent."
      },
      {
        "relationship_type": "COMPANY_ASSOCIATED_WITH_PROJECT",
        "label": "Associated with project",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 0,
        "interpretation": "Explicit stored project association under the existing account policy."
      },
      {
        "relationship_type": "IDENTITY_CANDIDATE",
        "label": "Identity match candidate",
        "relationship_nature": "inferred",
        "origin": "stored_graph_edge",
        "available_count": 10,
        "interpretation": "Stored identity inference; rejected/uncertain candidates are not aliases."
      },
      {
        "relationship_type": "SIGNAL_HAS_REQUIREMENT",
        "label": "Has extracted requirement",
        "relationship_nature": "inferred",
        "origin": "stored_graph_edge",
        "available_count": 5,
        "interpretation": "Stored deterministic extraction, not a confirmed specification."
      },
      {
        "relationship_type": "REQUIREMENT_MATCHES_PRODUCT",
        "label": "Requirement matches product category",
        "relationship_nature": "inferred",
        "origin": "stored_graph_edge",
        "available_count": 5,
        "interpretation": "Stored category match; confirm technical suitability, quantity and budget."
      },
      {
        "relationship_type": "COMPANY_HAS_CAPABILITY",
        "label": "Has capability record",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 0,
        "interpretation": "Stored capability observation; denied/conflicting states remain visible."
      },
      {
        "relationship_type": "OFFERS_PRODUCT",
        "label": "Offers product",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 0,
        "interpretation": "Stored catalogue ownership; not historical recommendation supplier attribution."
      },
      {
        "relationship_type": "PRODUCT_IN_CATEGORY",
        "label": "Product in category",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 5,
        "interpretation": "Persisted category relationship, including its recorded lifecycle."
      },
      {
        "relationship_type": "SUGGESTED_CUSTOMER",
        "label": "Suggested customer",
        "relationship_nature": "inferred",
        "origin": "stored_graph_edge",
        "available_count": 0,
        "interpretation": "Stored Pathfinder suggestion; never an observed CUSTOMER_OF relationship."
      },
      {
        "relationship_type": "STORED_OPPORTUNITY",
        "label": "Stored product opportunity",
        "relationship_nature": "inferred",
        "origin": "stored_opportunity_projection",
        "available_count": 5,
        "interpretation": "Projection of an existing legacy opportunity row; supplier unattributed; score is not a probability."
      },
      {
        "relationship_type": "ACTIVITY_REFERENCES_PRODUCT",
        "label": "Activity references product",
        "relationship_nature": "structural",
        "origin": "foreign_key_projection",
        "available_count": 12,
        "interpretation": "Projection of activity_events.product_id; no invented confidence or relationship evidence."
      }
    ],
    "confidence_states": [
      "verified",
      "probable",
      "uncertain",
      "rejected"
    ],
    "lifecycle_states": [
      "active",
      "inferred",
      "superseded"
    ],
    "freshness_states": [
      "active",
      "conflicting",
      "expired",
      "stale",
      "completed",
      "not_yet_observed",
      "at_evaluation_cutoff",
      "historical_evaluation",
      "future_evaluation",
      "inactive"
    ],
    "filters": [
      {
        "parameter": "node_types",
        "applies_to": "Nodes before traversal",
        "interpretation": "Only allowed kinds can connect paths; the focal company is always retained."
      },
      {
        "parameter": "relationship_types",
        "applies_to": "Edges before traversal",
        "interpretation": "Exact persisted or explicitly documented projection types; repeated parameters form a union."
      },
      {
        "parameter": "relationship_natures",
        "applies_to": "Edges before traversal",
        "interpretation": "Observed, inferred or structural semantics; does not overwrite stored relationship_kind."
      },
      {
        "parameter": "min_confidence",
        "applies_to": "Edges before traversal",
        "interpretation": "Unknown weights are excluded when a threshold is supplied, even if zero. No unknown weight is assigned zero."
      },
      {
        "parameter": "confidence_states",
        "applies_to": "Edges before traversal",
        "interpretation": "Exact stored states; unknown/null states are excluded when filtering."
      },
      {
        "parameter": "lifecycle_states",
        "applies_to": "Edges before traversal",
        "interpretation": "Actual stored statuses present in this scoped projection; metadata lists valid values."
      },
      {
        "parameter": "freshness_states",
        "applies_to": "Edges before traversal",
        "interpretation": "Only signal/requirement or evaluation rules have freshness. Null/undefined freshness is excluded."
      },
      {
        "parameter": "eligible",
        "applies_to": "Signal/requirement edges before traversal",
        "interpretation": "Signal freshness, requirement version, edge validity/lifecycle and rejection state apply together; unknown eligibility is excluded."
      }
    ],
    "limits": {
      "default_depth": 1,
      "maximum_depth": 3,
      "default_max_nodes": 60,
      "maximum_nodes": 200,
      "default_max_edges": 120,
      "maximum_edges": 400,
      "account_collection_budget": 1000,
      "stored_edge_scan_budget": 10000,
      "evidence_budget": 10000
    },
    "scope_node_count": 45,
    "scope_edge_count": 89,
    "counts_are": "exact_within_permitted_account_projection",
    "scope_note": "Fixed account allowlist, not global traversal. Related companies are public summary leaves. Shared products, categories and evidence never recruit other accounts or their private records. Only the root-connected permitted projection is inspectable. Local MVP: no production authentication or tenant authorization.",
    "temporal_note": "Observed edge first_seen and applicable entity event dates are cut off at as_of. Ended relationships remain historical. Stored evaluation headers remain visible with their relative cutoff classification. Identity, lifecycle and catalogue knowledge are latest stored values, not a historical graph snapshot.",
    "confidence_note": "Heuristic evidence weights, not calibrated probabilities. Unknown confidence remains null.",
    "unsupported_relationship_count": 0
  }
}
```

### Node Expansion

`GET /api/companies/1/graph/nodes/entity:630/neighbors?as_of=2026-11-28T04%3A55%3A56Z&depth=1&max_nodes=4&max_edges=5`

```json
{
  "company_id": "1",
  "as_of": "2026-11-28T04:55:56Z",
  "reference_mode": "explicit",
  "identity_semantics": "Latest stored canonical identity; as_of is an event-time cutoff, not a historical identity snapshot.",
  "temporal_semantics": "Event dates are filtered at as_of. Profile fields, lifecycle states and knowledge are the latest stored values; this is not an as-known-then reconstruction.",
  "root_node_id": "entity:1",
  "center_node_id": "entity:630",
  "depth": 1,
  "max_nodes": 4,
  "max_edges": 5,
  "nodes": [
    {
      "id": "entity:1",
      "entity_id": "1",
      "entity_kind": "companies",
      "label": "RoboTech Industries Pvt Ltd",
      "description": "Fictional robotics business for the NexTrace demonstration.",
      "is_root": true,
      "verification_status": "synthetic",
      "status": "active",
      "confidence": 0.95,
      "evidence_ids": [
        "1",
        "2"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "can_expand": true,
      "workspace_section": "brief"
    },
    {
      "id": "entity:630",
      "entity_id": "630",
      "entity_kind": "business_signals",
      "label": "SYNTHETIC Warehouse automation project",
      "description": "Fictional Sensors requirement for a simulated business activity.",
      "is_root": false,
      "verification_status": "synthetic",
      "status": "active",
      "confidence": 0.85,
      "evidence_ids": [
        "654",
        "655",
        "3093",
        "3094",
        "3095",
        "3096",
        "3193",
        "3194",
        "3195",
        "3196"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "can_expand": true,
      "workspace_section": "signals"
    },
    {
      "id": "entity:655",
      "entity_id": "655",
      "entity_kind": "project_requirements",
      "label": "Controllers requirement",
      "description": "Rule infers possible Controllers requirements from \"warehouse automation\"",
      "is_root": false,
      "verification_status": "synthetic",
      "status": null,
      "confidence": null,
      "evidence_ids": [
        "3193"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "can_expand": true,
      "workspace_section": "signals"
    },
    {
      "id": "entity:656",
      "entity_id": "656",
      "entity_kind": "project_requirements",
      "label": "Industrial automation requirement",
      "description": "Rule infers possible Industrial automation requirements from \"warehouse automation\"",
      "is_root": false,
      "verification_status": "synthetic",
      "status": null,
      "confidence": null,
      "evidence_ids": [
        "3194"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "can_expand": true,
      "workspace_section": "signals"
    }
  ],
  "edges": [
    {
      "id": "edge:1017",
      "source": "entity:1",
      "target": "entity:630",
      "relationship_type": "COMPANY_HAS_SIGNAL",
      "directed": true,
      "relationship_kind": "observed",
      "relationship_nature": "observed",
      "origin": "stored_graph_edge",
      "confidence": 0.85,
      "confidence_status": "probable",
      "status": "active",
      "first_seen": "2026-11-18T00:00:00Z",
      "last_seen": "2026-11-18T00:00:00Z",
      "valid_to": null,
      "temporal_state": "applicable",
      "freshness": {
        "effective_status": "active",
        "age_days": 10.21,
        "days_since_confirmation": 3.21,
        "source_status": "available",
        "effective_weight": 0.551943,
        "eligible": true
      },
      "freshness_status": "active",
      "eligible": true,
      "requirement_version_active": null,
      "explanation": "Synthetic source row supporting this relationship",
      "evidence_ids": [
        "654"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "evidence_source": {
        "id": "3",
        "name": "Synthetic company announcements",
        "kind": "synthetic",
        "status": "available",
        "reliability": 0.8,
        "purpose": "Hackathon customer intelligence demonstration"
      },
      "recommendation": null
    },
    {
      "id": "edge:3130",
      "source": "entity:630",
      "target": "entity:655",
      "relationship_type": "SIGNAL_HAS_REQUIREMENT",
      "directed": true,
      "relationship_kind": "observed",
      "relationship_nature": "inferred",
      "origin": "stored_graph_edge",
      "confidence": 0.6375,
      "confidence_status": "uncertain",
      "status": "active",
      "first_seen": "2026-11-18T00:00:00Z",
      "last_seen": "2026-11-25T00:00:00Z",
      "valid_to": null,
      "temporal_state": "applicable",
      "freshness": {
        "effective_status": "active",
        "age_days": 10.21,
        "days_since_confirmation": 3.21,
        "source_status": "available",
        "effective_weight": 0.551943,
        "eligible": true
      },
      "freshness_status": "active",
      "eligible": true,
      "requirement_version_active": true,
      "explanation": "SYNTHETIC Warehouse automation project. Rule infers possible Controllers requirements from \"warehouse automation\". Source text: Fictional Sensors requirement for a simulated business activity.",
      "evidence_ids": [
        "3193"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "evidence_source": {
        "id": "3",
        "name": "Synthetic company announcements",
        "kind": "synthetic",
        "status": "available",
        "reliability": 0.8,
        "purpose": "Hackathon customer intelligence demonstration"
      },
      "recommendation": null
    },
    {
      "id": "edge:3132",
      "source": "entity:630",
      "target": "entity:656",
      "relationship_type": "SIGNAL_HAS_REQUIREMENT",
      "directed": true,
      "relationship_kind": "observed",
      "relationship_nature": "inferred",
      "origin": "stored_graph_edge",
      "confidence": 0.6375,
      "confidence_status": "uncertain",
      "status": "active",
      "first_seen": "2026-11-18T00:00:00Z",
      "last_seen": "2026-11-25T00:00:00Z",
      "valid_to": null,
      "temporal_state": "applicable",
      "freshness": {
        "effective_status": "active",
        "age_days": 10.21,
        "days_since_confirmation": 3.21,
        "source_status": "available",
        "effective_weight": 0.551943,
        "eligible": true
      },
      "freshness_status": "active",
      "eligible": true,
      "requirement_version_active": true,
      "explanation": "SYNTHETIC Warehouse automation project. Rule infers possible Industrial automation requirements from \"warehouse automation\". Source text: Fictional Sensors requirement for a simulated business activity.",
      "evidence_ids": [
        "3194"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "evidence_source": {
        "id": "3",
        "name": "Synthetic company announcements",
        "kind": "synthetic",
        "status": "available",
        "reliability": 0.8,
        "purpose": "Hackathon customer intelligence demonstration"
      },
      "recommendation": null
    }
  ],
  "applied_filters": {
    "node_types": [],
    "relationship_types": [],
    "relationship_natures": [],
    "confidence_states": [],
    "lifecycle_states": [],
    "freshness_states": [],
    "min_confidence": null,
    "eligible": null
  },
  "returned_node_count": 4,
  "returned_edge_count": 3,
  "available_node_count": 6,
  "available_edge_count": 5,
  "truncation": {
    "nodes_omitted": 2,
    "edges_omitted": 2,
    "node_limit_reached": true,
    "edge_limit_reached": false,
    "depth_limited": true,
    "has_more": true
  },
  "metadata": {
    "graph_type": "MultiDiGraph",
    "node_types": [
      {
        "entity_kind": "companies",
        "label": "Company",
        "available_count": 2
      },
      {
        "entity_kind": "company_records",
        "label": "Source identity record",
        "available_count": 4
      },
      {
        "entity_kind": "contacts",
        "label": "Business contact (minimal)",
        "available_count": 1
      },
      {
        "entity_kind": "locations",
        "label": "Business location",
        "available_count": 2
      },
      {
        "entity_kind": "orders",
        "label": "Order",
        "available_count": 3
      },
      {
        "entity_kind": "sessions",
        "label": "Browsing session (minimal)",
        "available_count": 4
      },
      {
        "entity_kind": "activity_events",
        "label": "Observed activity",
        "available_count": 12
      },
      {
        "entity_kind": "business_signals",
        "label": "Business signal / project",
        "available_count": 2
      },
      {
        "entity_kind": "project_requirements",
        "label": "Extracted project requirement",
        "available_count": 5
      },
      {
        "entity_kind": "company_capabilities",
        "label": "Company capability",
        "available_count": 0
      },
      {
        "entity_kind": "products",
        "label": "Product",
        "available_count": 5
      },
      {
        "entity_kind": "product_categories",
        "label": "Product category",
        "available_count": 5
      }
    ],
    "relationship_types": [
      {
        "relationship_type": "COMPANY_HAS_RECORD",
        "label": "Has source record",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 2,
        "interpretation": "Stored canonical/source link; not a fresh identity decision."
      },
      {
        "relationship_type": "COMPANY_HAS_CONTACT",
        "label": "Has business contact",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 1,
        "interpretation": "Minimal contact node; no email, phone or personal name."
      },
      {
        "relationship_type": "COMPANY_LOCATED_AT",
        "label": "Located at",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 2,
        "interpretation": "Stored source-attributed business location."
      },
      {
        "relationship_type": "COMPANY_PLACED_ORDER",
        "label": "Placed order",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 3,
        "interpretation": "Stored order attribution; order status remains separate from completion."
      },
      {
        "relationship_type": "CUSTOMER_OF",
        "label": "Customer of",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 3,
        "interpretation": "Stored directed commercial relationship; parallel order provenance remains distinct."
      },
      {
        "relationship_type": "ORDER_CONTAINS_PRODUCT",
        "label": "Order contains product",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 6,
        "interpretation": "Stored order/product relationship."
      },
      {
        "relationship_type": "COMPANY_HAS_SESSION",
        "label": "Has browsing session",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 4,
        "interpretation": "Observed session; no private device/network data."
      },
      {
        "relationship_type": "SESSION_HAS_EVENT",
        "label": "Session contains event",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 12,
        "interpretation": "Observed event within a scoped session."
      },
      {
        "relationship_type": "COMPANY_INTERESTED_IN_PRODUCT",
        "label": "Observed product engagement",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 12,
        "interpretation": "Observed engagement, not guaranteed buying intent."
      },
      {
        "relationship_type": "COMPANY_HAS_SIGNAL",
        "label": "Has business signal",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 2,
        "interpretation": "Observation of a signal; freshness and eligibility are independent."
      },
      {
        "relationship_type": "COMPANY_ASSOCIATED_WITH_PROJECT",
        "label": "Associated with project",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 0,
        "interpretation": "Explicit stored project association under the existing account policy."
      },
      {
        "relationship_type": "IDENTITY_CANDIDATE",
        "label": "Identity match candidate",
        "relationship_nature": "inferred",
        "origin": "stored_graph_edge",
        "available_count": 10,
        "interpretation": "Stored identity inference; rejected/uncertain candidates are not aliases."
      },
      {
        "relationship_type": "SIGNAL_HAS_REQUIREMENT",
        "label": "Has extracted requirement",
        "relationship_nature": "inferred",
        "origin": "stored_graph_edge",
        "available_count": 5,
        "interpretation": "Stored deterministic extraction, not a confirmed specification."
      },
      {
        "relationship_type": "REQUIREMENT_MATCHES_PRODUCT",
        "label": "Requirement matches product category",
        "relationship_nature": "inferred",
        "origin": "stored_graph_edge",
        "available_count": 5,
        "interpretation": "Stored category match; confirm technical suitability, quantity and budget."
      },
      {
        "relationship_type": "COMPANY_HAS_CAPABILITY",
        "label": "Has capability record",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 0,
        "interpretation": "Stored capability observation; denied/conflicting states remain visible."
      },
      {
        "relationship_type": "OFFERS_PRODUCT",
        "label": "Offers product",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 0,
        "interpretation": "Stored catalogue ownership; not historical recommendation supplier attribution."
      },
      {
        "relationship_type": "PRODUCT_IN_CATEGORY",
        "label": "Product in category",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 5,
        "interpretation": "Persisted category relationship, including its recorded lifecycle."
      },
      {
        "relationship_type": "SUGGESTED_CUSTOMER",
        "label": "Suggested customer",
        "relationship_nature": "inferred",
        "origin": "stored_graph_edge",
        "available_count": 0,
        "interpretation": "Stored Pathfinder suggestion; never an observed CUSTOMER_OF relationship."
      },
      {
        "relationship_type": "STORED_OPPORTUNITY",
        "label": "Stored product opportunity",
        "relationship_nature": "inferred",
        "origin": "stored_opportunity_projection",
        "available_count": 5,
        "interpretation": "Projection of an existing legacy opportunity row; supplier unattributed; score is not a probability."
      },
      {
        "relationship_type": "ACTIVITY_REFERENCES_PRODUCT",
        "label": "Activity references product",
        "relationship_nature": "structural",
        "origin": "foreign_key_projection",
        "available_count": 12,
        "interpretation": "Projection of activity_events.product_id; no invented confidence or relationship evidence."
      }
    ],
    "confidence_states": [
      "verified",
      "probable",
      "uncertain",
      "rejected"
    ],
    "lifecycle_states": [
      "active",
      "inferred",
      "superseded"
    ],
    "freshness_states": [
      "active",
      "conflicting",
      "expired",
      "stale",
      "completed",
      "not_yet_observed",
      "at_evaluation_cutoff",
      "historical_evaluation",
      "future_evaluation",
      "inactive"
    ],
    "filters": [
      {
        "parameter": "node_types",
        "applies_to": "Nodes before traversal",
        "interpretation": "Only allowed kinds can connect paths; the focal company is always retained."
      },
      {
        "parameter": "relationship_types",
        "applies_to": "Edges before traversal",
        "interpretation": "Exact persisted or explicitly documented projection types; repeated parameters form a union."
      },
      {
        "parameter": "relationship_natures",
        "applies_to": "Edges before traversal",
        "interpretation": "Observed, inferred or structural semantics; does not overwrite stored relationship_kind."
      },
      {
        "parameter": "min_confidence",
        "applies_to": "Edges before traversal",
        "interpretation": "Unknown weights are excluded when a threshold is supplied, even if zero. No unknown weight is assigned zero."
      },
      {
        "parameter": "confidence_states",
        "applies_to": "Edges before traversal",
        "interpretation": "Exact stored states; unknown/null states are excluded when filtering."
      },
      {
        "parameter": "lifecycle_states",
        "applies_to": "Edges before traversal",
        "interpretation": "Actual stored statuses present in this scoped projection; metadata lists valid values."
      },
      {
        "parameter": "freshness_states",
        "applies_to": "Edges before traversal",
        "interpretation": "Only signal/requirement or evaluation rules have freshness. Null/undefined freshness is excluded."
      },
      {
        "parameter": "eligible",
        "applies_to": "Signal/requirement edges before traversal",
        "interpretation": "Signal freshness, requirement version, edge validity/lifecycle and rejection state apply together; unknown eligibility is excluded."
      }
    ],
    "limits": {
      "default_depth": 1,
      "maximum_depth": 3,
      "default_max_nodes": 60,
      "maximum_nodes": 200,
      "default_max_edges": 120,
      "maximum_edges": 400,
      "account_collection_budget": 1000,
      "stored_edge_scan_budget": 10000,
      "evidence_budget": 10000
    },
    "scope_node_count": 45,
    "scope_edge_count": 89,
    "counts_are": "exact_within_permitted_account_projection",
    "scope_note": "Fixed account allowlist, not global traversal. Related companies are public summary leaves. Shared products, categories and evidence never recruit other accounts or their private records. Only the root-connected permitted projection is inspectable. Local MVP: no production authentication or tenant authorization.",
    "temporal_note": "Observed edge first_seen and applicable entity event dates are cut off at as_of. Ended relationships remain historical. Stored evaluation headers remain visible with their relative cutoff classification. Identity, lifecycle and catalogue knowledge are latest stored values, not a historical graph snapshot.",
    "confidence_note": "Heuristic evidence weights, not calibrated probabilities. Unknown confidence remains null.",
    "unsupported_relationship_count": 0
  }
}
```

### Node Details

`GET /api/companies/1/graph/nodes/entity:630?as_of=2026-11-28T04%3A55%3A56Z`

```json
{
  "company_id": "1",
  "as_of": "2026-11-28T04:55:56Z",
  "reference_mode": "explicit",
  "identity_semantics": "Latest stored canonical identity; as_of is an event-time cutoff, not a historical identity snapshot.",
  "temporal_semantics": "Event dates are filtered at as_of. Profile fields, lifecycle states and knowledge are the latest stored values; this is not an as-known-then reconstruction.",
  "node": {
    "id": "entity:630",
    "entity_id": "630",
    "entity_kind": "business_signals",
    "label": "SYNTHETIC Warehouse automation project",
    "description": "Fictional Sensors requirement for a simulated business activity.",
    "is_root": false,
    "verification_status": "synthetic",
    "status": "active",
    "confidence": 0.85,
    "evidence_ids": [
      "654",
      "655",
      "3093",
      "3094",
      "3095",
      "3096",
      "3193",
      "3194",
      "3195",
      "3196"
    ],
    "unavailable_evidence_count": 0,
    "evidence_note": null,
    "can_expand": true,
    "workspace_section": "signals"
  },
  "details": {
    "entity_kind": "business_signals",
    "signal_type": "project",
    "category": "Sensors",
    "published_at": "2026-11-18T00:00:00Z",
    "discovered_at": "2026-11-23T00:00:00Z",
    "last_seen": "2026-11-25T00:00:00Z",
    "expires_at": null,
    "project_status": "unknown",
    "source_url": "https://signals.example/SIG-0",
    "freshness": {
      "effective_status": "active",
      "age_days": 10.21,
      "days_since_confirmation": 3.21,
      "source_status": "available",
      "effective_weight": 0.551943,
      "eligible": true
    }
  },
  "source": {
    "id": "3",
    "name": "Synthetic company announcements",
    "kind": "synthetic",
    "status": "available",
    "reliability": 0.8,
    "purpose": "Hackathon customer intelligence demonstration"
  }
}
```

### Relationship Details

`GET /api/companies/1/graph/edges/edge:1017?as_of=2026-11-28T04%3A55%3A56Z`

```json
{
  "company_id": "1",
  "as_of": "2026-11-28T04:55:56Z",
  "reference_mode": "explicit",
  "identity_semantics": "Latest stored canonical identity; as_of is an event-time cutoff, not a historical identity snapshot.",
  "temporal_semantics": "Event dates are filtered at as_of. Profile fields, lifecycle states and knowledge are the latest stored values; this is not an as-known-then reconstruction.",
  "edge": {
    "id": "edge:1017",
    "source": "entity:1",
    "target": "entity:630",
    "relationship_type": "COMPANY_HAS_SIGNAL",
    "directed": true,
    "relationship_kind": "observed",
    "relationship_nature": "observed",
    "origin": "stored_graph_edge",
    "confidence": 0.85,
    "confidence_status": "probable",
    "status": "active",
    "first_seen": "2026-11-18T00:00:00Z",
    "last_seen": "2026-11-18T00:00:00Z",
    "valid_to": null,
    "temporal_state": "applicable",
    "freshness": {
      "effective_status": "active",
      "age_days": 10.21,
      "days_since_confirmation": 3.21,
      "source_status": "available",
      "effective_weight": 0.551943,
      "eligible": true
    },
    "freshness_status": "active",
    "eligible": true,
    "requirement_version_active": null,
    "explanation": "Synthetic source row supporting this relationship",
    "evidence_ids": [
      "654"
    ],
    "unavailable_evidence_count": 0,
    "evidence_note": null,
    "evidence_source": {
      "id": "3",
      "name": "Synthetic company announcements",
      "kind": "synthetic",
      "status": "available",
      "reliability": 0.8,
      "purpose": "Hackathon customer intelligence demonstration"
    },
    "recommendation": null
  }
}
```

### Filtered Graph

`GET /api/companies/1/graph?as_of=2026-11-28T04%3A55%3A56Z&relationship_types=COMPANY_HAS_SIGNAL&freshness_states=conflicting`

```json
{
  "company_id": "1",
  "as_of": "2026-11-28T04:55:56Z",
  "reference_mode": "explicit",
  "identity_semantics": "Latest stored canonical identity; as_of is an event-time cutoff, not a historical identity snapshot.",
  "temporal_semantics": "Event dates are filtered at as_of. Profile fields, lifecycle states and knowledge are the latest stored values; this is not an as-known-then reconstruction.",
  "root_node_id": "entity:1",
  "center_node_id": "entity:1",
  "depth": 1,
  "max_nodes": 60,
  "max_edges": 120,
  "nodes": [
    {
      "id": "entity:1",
      "entity_id": "1",
      "entity_kind": "companies",
      "label": "RoboTech Industries Pvt Ltd",
      "description": "Fictional robotics business for the NexTrace demonstration.",
      "is_root": true,
      "verification_status": "synthetic",
      "status": "active",
      "confidence": 0.95,
      "evidence_ids": [
        "1",
        "2"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "can_expand": false,
      "workspace_section": "brief"
    },
    {
      "id": "entity:654",
      "entity_id": "654",
      "entity_kind": "business_signals",
      "label": "SYNTHETIC project reportedly paused",
      "description": "Fictional source disputes project activity.",
      "is_root": false,
      "verification_status": "synthetic",
      "status": "conflicting",
      "confidence": 0.65,
      "evidence_ids": [
        "702",
        "703",
        "3189",
        "3190",
        "3191",
        "3192",
        "3214"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "can_expand": false,
      "workspace_section": "signals"
    }
  ],
  "edges": [
    {
      "id": "edge:1041",
      "source": "entity:1",
      "target": "entity:654",
      "relationship_type": "COMPANY_HAS_SIGNAL",
      "directed": true,
      "relationship_kind": "observed",
      "relationship_nature": "observed",
      "origin": "stored_graph_edge",
      "confidence": 0.65,
      "confidence_status": "probable",
      "status": "active",
      "first_seen": "2026-11-18T00:00:00Z",
      "last_seen": "2026-11-18T00:00:00Z",
      "valid_to": null,
      "temporal_state": "applicable",
      "freshness": {
        "effective_status": "conflicting",
        "age_days": 10.21,
        "days_since_confirmation": 3.21,
        "source_status": "available",
        "effective_weight": 0.316556,
        "eligible": false
      },
      "freshness_status": "conflicting",
      "eligible": false,
      "requirement_version_active": null,
      "explanation": "Synthetic source row supporting this relationship",
      "evidence_ids": [
        "702"
      ],
      "unavailable_evidence_count": 0,
      "evidence_note": null,
      "evidence_source": {
        "id": "4",
        "name": "Synthetic trade bulletin",
        "kind": "synthetic",
        "status": "available",
        "reliability": 0.6,
        "purpose": "Hackathon customer intelligence demonstration"
      },
      "recommendation": null
    }
  ],
  "applied_filters": {
    "node_types": [],
    "relationship_types": [
      "COMPANY_HAS_SIGNAL"
    ],
    "relationship_natures": [],
    "confidence_states": [],
    "lifecycle_states": [],
    "freshness_states": [
      "conflicting"
    ],
    "min_confidence": null,
    "eligible": null
  },
  "returned_node_count": 2,
  "returned_edge_count": 1,
  "available_node_count": 2,
  "available_edge_count": 1,
  "truncation": {
    "nodes_omitted": 0,
    "edges_omitted": 0,
    "node_limit_reached": false,
    "edge_limit_reached": false,
    "depth_limited": false,
    "has_more": false
  },
  "metadata": {
    "graph_type": "MultiDiGraph",
    "node_types": [
      {
        "entity_kind": "companies",
        "label": "Company",
        "available_count": 2
      },
      {
        "entity_kind": "company_records",
        "label": "Source identity record",
        "available_count": 4
      },
      {
        "entity_kind": "contacts",
        "label": "Business contact (minimal)",
        "available_count": 1
      },
      {
        "entity_kind": "locations",
        "label": "Business location",
        "available_count": 2
      },
      {
        "entity_kind": "orders",
        "label": "Order",
        "available_count": 3
      },
      {
        "entity_kind": "sessions",
        "label": "Browsing session (minimal)",
        "available_count": 4
      },
      {
        "entity_kind": "activity_events",
        "label": "Observed activity",
        "available_count": 12
      },
      {
        "entity_kind": "business_signals",
        "label": "Business signal / project",
        "available_count": 2
      },
      {
        "entity_kind": "project_requirements",
        "label": "Extracted project requirement",
        "available_count": 5
      },
      {
        "entity_kind": "company_capabilities",
        "label": "Company capability",
        "available_count": 0
      },
      {
        "entity_kind": "products",
        "label": "Product",
        "available_count": 5
      },
      {
        "entity_kind": "product_categories",
        "label": "Product category",
        "available_count": 5
      }
    ],
    "relationship_types": [
      {
        "relationship_type": "COMPANY_HAS_RECORD",
        "label": "Has source record",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 2,
        "interpretation": "Stored canonical/source link; not a fresh identity decision."
      },
      {
        "relationship_type": "COMPANY_HAS_CONTACT",
        "label": "Has business contact",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 1,
        "interpretation": "Minimal contact node; no email, phone or personal name."
      },
      {
        "relationship_type": "COMPANY_LOCATED_AT",
        "label": "Located at",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 2,
        "interpretation": "Stored source-attributed business location."
      },
      {
        "relationship_type": "COMPANY_PLACED_ORDER",
        "label": "Placed order",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 3,
        "interpretation": "Stored order attribution; order status remains separate from completion."
      },
      {
        "relationship_type": "CUSTOMER_OF",
        "label": "Customer of",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 3,
        "interpretation": "Stored directed commercial relationship; parallel order provenance remains distinct."
      },
      {
        "relationship_type": "ORDER_CONTAINS_PRODUCT",
        "label": "Order contains product",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 6,
        "interpretation": "Stored order/product relationship."
      },
      {
        "relationship_type": "COMPANY_HAS_SESSION",
        "label": "Has browsing session",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 4,
        "interpretation": "Observed session; no private device/network data."
      },
      {
        "relationship_type": "SESSION_HAS_EVENT",
        "label": "Session contains event",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 12,
        "interpretation": "Observed event within a scoped session."
      },
      {
        "relationship_type": "COMPANY_INTERESTED_IN_PRODUCT",
        "label": "Observed product engagement",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 12,
        "interpretation": "Observed engagement, not guaranteed buying intent."
      },
      {
        "relationship_type": "COMPANY_HAS_SIGNAL",
        "label": "Has business signal",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 2,
        "interpretation": "Observation of a signal; freshness and eligibility are independent."
      },
      {
        "relationship_type": "COMPANY_ASSOCIATED_WITH_PROJECT",
        "label": "Associated with project",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 0,
        "interpretation": "Explicit stored project association under the existing account policy."
      },
      {
        "relationship_type": "IDENTITY_CANDIDATE",
        "label": "Identity match candidate",
        "relationship_nature": "inferred",
        "origin": "stored_graph_edge",
        "available_count": 10,
        "interpretation": "Stored identity inference; rejected/uncertain candidates are not aliases."
      },
      {
        "relationship_type": "SIGNAL_HAS_REQUIREMENT",
        "label": "Has extracted requirement",
        "relationship_nature": "inferred",
        "origin": "stored_graph_edge",
        "available_count": 5,
        "interpretation": "Stored deterministic extraction, not a confirmed specification."
      },
      {
        "relationship_type": "REQUIREMENT_MATCHES_PRODUCT",
        "label": "Requirement matches product category",
        "relationship_nature": "inferred",
        "origin": "stored_graph_edge",
        "available_count": 5,
        "interpretation": "Stored category match; confirm technical suitability, quantity and budget."
      },
      {
        "relationship_type": "COMPANY_HAS_CAPABILITY",
        "label": "Has capability record",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 0,
        "interpretation": "Stored capability observation; denied/conflicting states remain visible."
      },
      {
        "relationship_type": "OFFERS_PRODUCT",
        "label": "Offers product",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 0,
        "interpretation": "Stored catalogue ownership; not historical recommendation supplier attribution."
      },
      {
        "relationship_type": "PRODUCT_IN_CATEGORY",
        "label": "Product in category",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 5,
        "interpretation": "Persisted category relationship, including its recorded lifecycle."
      },
      {
        "relationship_type": "SUGGESTED_CUSTOMER",
        "label": "Suggested customer",
        "relationship_nature": "inferred",
        "origin": "stored_graph_edge",
        "available_count": 0,
        "interpretation": "Stored Pathfinder suggestion; never an observed CUSTOMER_OF relationship."
      },
      {
        "relationship_type": "STORED_OPPORTUNITY",
        "label": "Stored product opportunity",
        "relationship_nature": "inferred",
        "origin": "stored_opportunity_projection",
        "available_count": 5,
        "interpretation": "Projection of an existing legacy opportunity row; supplier unattributed; score is not a probability."
      },
      {
        "relationship_type": "ACTIVITY_REFERENCES_PRODUCT",
        "label": "Activity references product",
        "relationship_nature": "structural",
        "origin": "foreign_key_projection",
        "available_count": 12,
        "interpretation": "Projection of activity_events.product_id; no invented confidence or relationship evidence."
      }
    ],
    "confidence_states": [
      "verified",
      "probable",
      "uncertain",
      "rejected"
    ],
    "lifecycle_states": [
      "active",
      "inferred",
      "superseded"
    ],
    "freshness_states": [
      "active",
      "conflicting",
      "expired",
      "stale",
      "completed",
      "not_yet_observed",
      "at_evaluation_cutoff",
      "historical_evaluation",
      "future_evaluation",
      "inactive"
    ],
    "filters": [
      {
        "parameter": "node_types",
        "applies_to": "Nodes before traversal",
        "interpretation": "Only allowed kinds can connect paths; the focal company is always retained."
      },
      {
        "parameter": "relationship_types",
        "applies_to": "Edges before traversal",
        "interpretation": "Exact persisted or explicitly documented projection types; repeated parameters form a union."
      },
      {
        "parameter": "relationship_natures",
        "applies_to": "Edges before traversal",
        "interpretation": "Observed, inferred or structural semantics; does not overwrite stored relationship_kind."
      },
      {
        "parameter": "min_confidence",
        "applies_to": "Edges before traversal",
        "interpretation": "Unknown weights are excluded when a threshold is supplied, even if zero. No unknown weight is assigned zero."
      },
      {
        "parameter": "confidence_states",
        "applies_to": "Edges before traversal",
        "interpretation": "Exact stored states; unknown/null states are excluded when filtering."
      },
      {
        "parameter": "lifecycle_states",
        "applies_to": "Edges before traversal",
        "interpretation": "Actual stored statuses present in this scoped projection; metadata lists valid values."
      },
      {
        "parameter": "freshness_states",
        "applies_to": "Edges before traversal",
        "interpretation": "Only signal/requirement or evaluation rules have freshness. Null/undefined freshness is excluded."
      },
      {
        "parameter": "eligible",
        "applies_to": "Signal/requirement edges before traversal",
        "interpretation": "Signal freshness, requirement version, edge validity/lifecycle and rejection state apply together; unknown eligibility is excluded."
      }
    ],
    "limits": {
      "default_depth": 1,
      "maximum_depth": 3,
      "default_max_nodes": 60,
      "maximum_nodes": 200,
      "default_max_edges": 120,
      "maximum_edges": 400,
      "account_collection_budget": 1000,
      "stored_edge_scan_budget": 10000,
      "evidence_budget": 10000
    },
    "scope_node_count": 45,
    "scope_edge_count": 89,
    "counts_are": "exact_within_permitted_account_projection",
    "scope_note": "Fixed account allowlist, not global traversal. Related companies are public summary leaves. Shared products, categories and evidence never recruit other accounts or their private records. Only the root-connected permitted projection is inspectable. Local MVP: no production authentication or tenant authorization.",
    "temporal_note": "Observed edge first_seen and applicable entity event dates are cut off at as_of. Ended relationships remain historical. Stored evaluation headers remain visible with their relative cutoff classification. Identity, lifecycle and catalogue knowledge are latest stored values, not a historical graph snapshot.",
    "confidence_note": "Heuristic evidence weights, not calibrated probabilities. Unknown confidence remains null.",
    "unsupported_relationship_count": 0
  }
}
```

### Evidence Inspection

`GET /api/companies/1/evidence?as_of=2026-11-28T04%3A55%3A56Z&evidence_id=257`

```json
{
  "company_id": 1,
  "as_of": "2026-11-28T04:55:56Z",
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
        "age_days": 1.48,
        "freshness_status": "age_only_no_generic_expiry_policy",
        "contexts": [
          "account_entity",
          "stored_relationship"
        ]
      }
    ],
    "total": 1,
    "page": 1,
    "page_size": 20,
    "total_pages": 1
  },
  "interpretation": "Evidence is bounded by explicit account provenance links, including cited peer evidence. Non-allowlisted observation values/text are redacted. Generic evidence age is descriptive, not a verification claim."
}
```

### Metadata

`GET /api/companies/1/graph/metadata?as_of=2026-11-28T04%3A55%3A56Z`

```json
{
  "company_id": "1",
  "as_of": "2026-11-28T04:55:56Z",
  "reference_mode": "explicit",
  "identity_semantics": "Latest stored canonical identity; as_of is an event-time cutoff, not a historical identity snapshot.",
  "temporal_semantics": "Event dates are filtered at as_of. Profile fields, lifecycle states and knowledge are the latest stored values; this is not an as-known-then reconstruction.",
  "root_node_id": "entity:1",
  "metadata": {
    "graph_type": "MultiDiGraph",
    "node_types": [
      {
        "entity_kind": "companies",
        "label": "Company",
        "available_count": 2
      },
      {
        "entity_kind": "company_records",
        "label": "Source identity record",
        "available_count": 4
      },
      {
        "entity_kind": "contacts",
        "label": "Business contact (minimal)",
        "available_count": 1
      },
      {
        "entity_kind": "locations",
        "label": "Business location",
        "available_count": 2
      },
      {
        "entity_kind": "orders",
        "label": "Order",
        "available_count": 3
      },
      {
        "entity_kind": "sessions",
        "label": "Browsing session (minimal)",
        "available_count": 4
      },
      {
        "entity_kind": "activity_events",
        "label": "Observed activity",
        "available_count": 12
      },
      {
        "entity_kind": "business_signals",
        "label": "Business signal / project",
        "available_count": 2
      },
      {
        "entity_kind": "project_requirements",
        "label": "Extracted project requirement",
        "available_count": 5
      },
      {
        "entity_kind": "company_capabilities",
        "label": "Company capability",
        "available_count": 0
      },
      {
        "entity_kind": "products",
        "label": "Product",
        "available_count": 5
      },
      {
        "entity_kind": "product_categories",
        "label": "Product category",
        "available_count": 5
      }
    ],
    "relationship_types": [
      {
        "relationship_type": "COMPANY_HAS_RECORD",
        "label": "Has source record",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 2,
        "interpretation": "Stored canonical/source link; not a fresh identity decision."
      },
      {
        "relationship_type": "COMPANY_HAS_CONTACT",
        "label": "Has business contact",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 1,
        "interpretation": "Minimal contact node; no email, phone or personal name."
      },
      {
        "relationship_type": "COMPANY_LOCATED_AT",
        "label": "Located at",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 2,
        "interpretation": "Stored source-attributed business location."
      },
      {
        "relationship_type": "COMPANY_PLACED_ORDER",
        "label": "Placed order",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 3,
        "interpretation": "Stored order attribution; order status remains separate from completion."
      },
      {
        "relationship_type": "CUSTOMER_OF",
        "label": "Customer of",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 3,
        "interpretation": "Stored directed commercial relationship; parallel order provenance remains distinct."
      },
      {
        "relationship_type": "ORDER_CONTAINS_PRODUCT",
        "label": "Order contains product",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 6,
        "interpretation": "Stored order/product relationship."
      },
      {
        "relationship_type": "COMPANY_HAS_SESSION",
        "label": "Has browsing session",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 4,
        "interpretation": "Observed session; no private device/network data."
      },
      {
        "relationship_type": "SESSION_HAS_EVENT",
        "label": "Session contains event",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 12,
        "interpretation": "Observed event within a scoped session."
      },
      {
        "relationship_type": "COMPANY_INTERESTED_IN_PRODUCT",
        "label": "Observed product engagement",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 12,
        "interpretation": "Observed engagement, not guaranteed buying intent."
      },
      {
        "relationship_type": "COMPANY_HAS_SIGNAL",
        "label": "Has business signal",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 2,
        "interpretation": "Observation of a signal; freshness and eligibility are independent."
      },
      {
        "relationship_type": "COMPANY_ASSOCIATED_WITH_PROJECT",
        "label": "Associated with project",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 0,
        "interpretation": "Explicit stored project association under the existing account policy."
      },
      {
        "relationship_type": "IDENTITY_CANDIDATE",
        "label": "Identity match candidate",
        "relationship_nature": "inferred",
        "origin": "stored_graph_edge",
        "available_count": 10,
        "interpretation": "Stored identity inference; rejected/uncertain candidates are not aliases."
      },
      {
        "relationship_type": "SIGNAL_HAS_REQUIREMENT",
        "label": "Has extracted requirement",
        "relationship_nature": "inferred",
        "origin": "stored_graph_edge",
        "available_count": 5,
        "interpretation": "Stored deterministic extraction, not a confirmed specification."
      },
      {
        "relationship_type": "REQUIREMENT_MATCHES_PRODUCT",
        "label": "Requirement matches product category",
        "relationship_nature": "inferred",
        "origin": "stored_graph_edge",
        "available_count": 5,
        "interpretation": "Stored category match; confirm technical suitability, quantity and budget."
      },
      {
        "relationship_type": "COMPANY_HAS_CAPABILITY",
        "label": "Has capability record",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 0,
        "interpretation": "Stored capability observation; denied/conflicting states remain visible."
      },
      {
        "relationship_type": "OFFERS_PRODUCT",
        "label": "Offers product",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 0,
        "interpretation": "Stored catalogue ownership; not historical recommendation supplier attribution."
      },
      {
        "relationship_type": "PRODUCT_IN_CATEGORY",
        "label": "Product in category",
        "relationship_nature": "observed",
        "origin": "stored_graph_edge",
        "available_count": 5,
        "interpretation": "Persisted category relationship, including its recorded lifecycle."
      },
      {
        "relationship_type": "SUGGESTED_CUSTOMER",
        "label": "Suggested customer",
        "relationship_nature": "inferred",
        "origin": "stored_graph_edge",
        "available_count": 0,
        "interpretation": "Stored Pathfinder suggestion; never an observed CUSTOMER_OF relationship."
      },
      {
        "relationship_type": "STORED_OPPORTUNITY",
        "label": "Stored product opportunity",
        "relationship_nature": "inferred",
        "origin": "stored_opportunity_projection",
        "available_count": 5,
        "interpretation": "Projection of an existing legacy opportunity row; supplier unattributed; score is not a probability."
      },
      {
        "relationship_type": "ACTIVITY_REFERENCES_PRODUCT",
        "label": "Activity references product",
        "relationship_nature": "structural",
        "origin": "foreign_key_projection",
        "available_count": 12,
        "interpretation": "Projection of activity_events.product_id; no invented confidence or relationship evidence."
      }
    ],
    "confidence_states": [
      "verified",
      "probable",
      "uncertain",
      "rejected"
    ],
    "lifecycle_states": [
      "active",
      "inferred",
      "superseded"
    ],
    "freshness_states": [
      "active",
      "conflicting",
      "expired",
      "stale",
      "completed",
      "not_yet_observed",
      "at_evaluation_cutoff",
      "historical_evaluation",
      "future_evaluation",
      "inactive"
    ],
    "filters": [
      {
        "parameter": "node_types",
        "applies_to": "Nodes before traversal",
        "interpretation": "Only allowed kinds can connect paths; the focal company is always retained."
      },
      {
        "parameter": "relationship_types",
        "applies_to": "Edges before traversal",
        "interpretation": "Exact persisted or explicitly documented projection types; repeated parameters form a union."
      },
      {
        "parameter": "relationship_natures",
        "applies_to": "Edges before traversal",
        "interpretation": "Observed, inferred or structural semantics; does not overwrite stored relationship_kind."
      },
      {
        "parameter": "min_confidence",
        "applies_to": "Edges before traversal",
        "interpretation": "Unknown weights are excluded when a threshold is supplied, even if zero. No unknown weight is assigned zero."
      },
      {
        "parameter": "confidence_states",
        "applies_to": "Edges before traversal",
        "interpretation": "Exact stored states; unknown/null states are excluded when filtering."
      },
      {
        "parameter": "lifecycle_states",
        "applies_to": "Edges before traversal",
        "interpretation": "Actual stored statuses present in this scoped projection; metadata lists valid values."
      },
      {
        "parameter": "freshness_states",
        "applies_to": "Edges before traversal",
        "interpretation": "Only signal/requirement or evaluation rules have freshness. Null/undefined freshness is excluded."
      },
      {
        "parameter": "eligible",
        "applies_to": "Signal/requirement edges before traversal",
        "interpretation": "Signal freshness, requirement version, edge validity/lifecycle and rejection state apply together; unknown eligibility is excluded."
      }
    ],
    "limits": {
      "default_depth": 1,
      "maximum_depth": 3,
      "default_max_nodes": 60,
      "maximum_nodes": 200,
      "default_max_edges": 120,
      "maximum_edges": 400,
      "account_collection_budget": 1000,
      "stored_edge_scan_budget": 10000,
      "evidence_budget": 10000
    },
    "scope_node_count": 45,
    "scope_edge_count": 89,
    "counts_are": "exact_within_permitted_account_projection",
    "scope_note": "Fixed account allowlist, not global traversal. Related companies are public summary leaves. Shared products, categories and evidence never recruit other accounts or their private records. Only the root-connected permitted projection is inspectable. Local MVP: no production authentication or tenant authorization.",
    "temporal_note": "Observed edge first_seen and applicable entity event dates are cut off at as_of. Ended relationships remain historical. Stored evaluation headers remain visible with their relative cutoff classification. Identity, lifecycle and catalogue knowledge are latest stored values, not a historical graph snapshot.",
    "confidence_note": "Heuristic evidence weights, not calibrated probabilities. Unknown confidence remains null.",
    "unsupported_relationship_count": 0
  }
}
```

### Suggested Customer Unavailable Evidence

`GET /api/companies/677/graph/edges/edge:3306?as_of=2026-11-28T04%3A55%3A56Z`

```json
{
  "company_id": "677",
  "as_of": "2026-11-28T04:55:56Z",
  "reference_mode": "explicit",
  "identity_semantics": "Latest stored canonical identity; as_of is an event-time cutoff, not a historical identity snapshot.",
  "temporal_semantics": "Event dates are filtered at as_of. Profile fields, lifecycle states and knowledge are the latest stored values; this is not an as-known-then reconstruction.",
  "edge": {
    "id": "edge:3306",
    "source": "entity:677",
    "target": "entity:89",
    "relationship_type": "SUGGESTED_CUSTOMER",
    "directed": true,
    "relationship_kind": "suggested",
    "relationship_nature": "inferred",
    "origin": "stored_graph_edge",
    "confidence": 0.3305,
    "confidence_status": "uncertain",
    "status": "active",
    "first_seen": "2026-11-26T00:00:00Z",
    "last_seen": "2026-11-26T00:00:00Z",
    "valid_to": null,
    "temporal_state": "applicable",
    "freshness": null,
    "freshness_status": "historical_evaluation",
    "eligible": null,
    "requirement_version_active": null,
    "explanation": null,
    "evidence_ids": [],
    "unavailable_evidence_count": 1,
    "evidence_note": "Some stored evidence is unavailable in this account/reference provenance scope.",
    "evidence_source": null,
    "recommendation": {
      "id": "721",
      "evaluation_id": "1",
      "score": 96.02,
      "rank": 1,
      "as_of": "2026-11-26T00:00:00Z",
      "recorded_at": "2026-11-27T07:28:08Z",
      "supplier_scope": null
    }
  }
}
```
