# Lead Discovery API — Phase 5

Four additive read-only GET endpoints use the existing V3 read-only SQLAlchemy sessions. No new evaluation, scoring run, data generation, ingestion, migration or graph materialization occurs. The original 27 paths and all 157 Phase 4 schemas are pinned in `PHASE_4_BASELINE_OPENAPI.json`; the older 20-path/138-schema checks remain as well.

| Path | Purpose |
| --- | --- |
| `/api/leads/metadata` | Actual catalogue suppliers, selected supplier's products/categories, industry/geographic options and interpretation. Supplier is optional only here. |
| `/api/leads/overview` | Complete considered-company counts and overlapping relationship/relevance counts. |
| `/api/leads` | Deterministic, searchable, sortable, paginated company summaries with selected-product observations and navigation. |
| `/api/leads/{company_id}` | Selected result's product context, applicable requirements, eligible/ineligible signals, stored inference and focal-account evidence references. |

Generated models are in `LEAD_DISCOVERY_SCHEMAS.json`; actual responses are in `LEAD_DISCOVERY_HTTP_EXAMPLES.json`. Frontend types are generated with `node frontend/scripts/generate-lead-types.mjs`; `--check` detects drift. IDs and integer paise remain decimal strings. No JavaScript floating-point conversion is used for monetary amounts. Currency totals stay separate.

## Query contract

| Parameter | Meaning |
| --- | --- |
| `supplier_id` | Required actual current catalogue supplier for discovery, overview and detail. Metadata may omit it to start supplier selection. The requesting supplier is excluded from candidate results. |
| `product_ids` | Repeat for multiple positive SQLite decimal IDs. Products must be currently offered by the selected supplier. Maximum 50 explicit selections. |
| `categories` | Repeat for multiple categories offered by that supplier, maximum 20. |
| `industry`, `state_id`, `city_id` | Actual metadata options. Geography uses stored current company presence, official LGD state keys and project city keys. Company results are unique despite multiple locations. |
| `relationship` | `all`, `completed_customer`, `recorded_order_only`, `competitor_customer`, `engagement`, `project_requirement`, `stored_suggestion`, `unconfirmed_customer`, `insufficient_evidence`. Classifications overlap. |
| `population` | `relevant` (default), or `all` to review relationship-only/unsupported accounts. The UI automatically uses all when selecting insufficient support. |
| `q` | Case-insensitive company-name/industry search, maximum 200 characters. |
| `sort` | `relevance` (evidence groups), `name`, `engagement`, `stored_score`. |
| `page`, `page_size` | 1-based page up to 2,147,483,647; size 1–100, default 20. |
| `as_of` | Aware ISO timestamp, UTC-normalized to seconds, supported 1990–2100. Explicit reference overrides configured `NEXTRACE_REFERENCE_TIME`, then current UTC. |

Explicit products and selected categories form a **union within the selected supplier's catalogue**. With neither selected, use the full current catalogue. Empty and conflicting valid filter combinations produce empty results. Products outside the catalogue, unknown/repeated scalar filters, duplicate selections, naive dates, unsafe IDs and unsupported options return 422. A company outside the selected result population returns 404 for detail. Database/work-budget unavailability returns 503. POST and other mutations are unsupported.

Overview applies geography/industry/search/relationship filters but deliberately describes **all considered candidates before the population restriction**. Its relevance/relationship counts can exceed the current result-page total. Aggregates are independent of pagination. `filters` echoes the validated query, and `effective_product_ids` records the resolved catalogue union.

## Relevance and commercial attribution

A company is supported only by an actual selected-product observation: a completed purchase from a known selected/competing supplier, observed product engagement, an applicable requirement match, or a retained supplier-specific suggestion whose evaluation snapshot intersects the selection. Missing purchases or a low legacy opportunity score never independently qualify or exclude a company.

Commercial labels use all observed product history so a product filter cannot falsely turn an existing customer into a new one. Only trusted canonical record links, paid/fulfilled status and order dates at/before the reference establish completed customers. Other known suppliers remain distinct from the selected supplier. Draft/cancelled selected-supplier orders establish only recorded context. Unknown sellers retain an unconfirmed label and do not prove absence of an existing relationship. Materialized `CUSTOMER_OF` edges alone are not used as transaction proof.

`selected_supplier_completed_orders` and `competitor_completed_orders` describe the complete relationship history. `matching_completed_orders` and `matching_competitor_orders` describe selected products separately. Product summaries likewise separate the two known-supplier purchase contexts. `purchase_totals` includes only selected-supplier completed matching line subtotals, with exact integers separated by currency; it never adds a whole mixed basket or competitor spend to the selected supplier's sales.

Browsing is observed interest, not confirmed demand or seller-attributed traffic. Events and session starts must be at/before the reference. Requirements reuse Territory's existing validity, endpoint-specific rejected evidence handling and `freshness.signal_state`. Only eligible signals support current requirements; conflicting signals can have positive weights but remain ineligible. Inactive/conflicting/expired/completed signals can be inspected with their actual states. Category matches are inferred possibilities requiring confirmation of technical fit, quantity and budget.

## Ranking and stored scores

The original `analytics.leads` is read-only but requires both high-value same-industry peers and eligible external signals. It excludes any recorded supplier order and unknown-seller history, is not catalogue-scoped, and reports supplier-unattributed legacy product scores. It is incompatible as the sole selector for this complete workflow. The adapter reuses bounded Territory attribution and original freshness rules instead of invoking a replacement scoring engine.

Default ordering groups applicable requirements, product engagement, retained suggestions and selected-supplier purchases, followed by stable company name/ID. This is transparent grouping, not a new numerical score or aggregate confidence. Observed-interaction and name sorts are also available.

Retained Pathfinder score, rank and confidence are copied unchanged from the latest applicable stored evaluation per request, selected by `(as_of, evaluated_at, id)` with business cutoff at/before the reference. The actual evaluation snapshot supplies supplier/product scope. A narrower product selection may intersect that full snapshot, but its score is **not recomputed or a product-specific probability**. Stored-score sorting orders these retained values, with absent scores last. Records from different objectives are not a newly normalized ranking. Evaluation cutoff and later recording time are both visible. No persisted Pathfinder evaluation runs.

The enhanced legacy opportunity audit is preserved in `PHASE_5_HTTP_VERIFICATION.json`: 1,725 active headers, 1,619 low / 102 medium / 4 high; median 12.28. The protected identity-weighted fixed component formula does not renormalize absent/decayed components. This explains concentration without changing thresholds. These supplier-unattributed scores are not used to gate Lead Discovery.

## Evidence, privacy and work limits

Summary requests use bounded bulk reads and never load each candidate's full graph or evidence projection. Only selected detail invokes `AccountContext.refs`/`entity_refs`; every offered ID is intersected with the existing focal-account/time allowlist. The existing evidence inspector and `/api/companies/{id}/evidence` continue to perform redaction. No raw source payload, contacts, IP/device details or identity values are added to these responses. A stored suggestion's reference-customer evidence is not returned merely because it supports that suggestion.

Territory table budgets remain: 2,000 companies, 10,000 locations, 20,000 orders, 100,000 events, and bounded supporting tables. Lead selection additionally permits at most 200 effective catalogue products and 20 retained score records per company. Selected-detail evidence is guarded at 200,000 global evidence rows, 100,000 opportunity revisions, 500,000 graph edges and 100,000 identity matches before inherited allowlist construction. Detail output is limited to 50 relevant signals, 100 requirement matches and 100 evidence references; complete aggregate counts remain visible. Exceeded supported work fails explicitly with 503.

Navigation preserves UTC reference and focal account for Account, Constellation and Trajectory. Territory links carry supplier/geography/industry and a single product where representable. Multi-product/category unions cannot transfer to Territory's single-product filter and therefore open broader catalogue context. No new map framework, geometry copy, map opt-in, deployment or redistribution is introduced. Historical queries use latest stored catalogue/identity/source/location knowledge, not full geographic or catalogue history.
