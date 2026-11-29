# Territory Intelligence API — Phase 4

All routes are additive, GET-only and use the existing V3 read-only SQLAlchemy connection. No intelligence evaluation, generation, ingestion, migration or database mutation is performed. The actual generated contract is [TERRITORY_INTELLIGENCE_SCHEMAS.json](TERRITORY_INTELLIGENCE_SCHEMAS.json); [HTTP examples](TERRITORY_INTELLIGENCE_HTTP_EXAMPLES.json) are captured from both databases. Frontend types are generated from this contract, preserving decimal-string IDs and integer-paise strings.

## Endpoints

| GET path | Response and purpose |
| --- | --- |
| `/api/territories/overview` | Complete filtered unique-account/location coverage, industry/role distributions, observed purchases, engagement, signal states, requirements and stored inference counts. |
| `/api/territories/regions` | Complete country/state/city breakdown, independent of company/product pagination. Unique companies are deduplicated within each region. |
| `/api/territories/companies` | Safe company summaries, current matching locations, relationship classifications, activity/signal counts and pinned account drill-down URLs. Server pagination. |
| `/api/territories/products` | Product/category transaction line totals, quantities, engagement, applicable requirement matches and current catalogue availability. Server pagination. |
| `/api/territories/metadata` | Actual supplier/product/industry/role/geographic options, coordinates/provenance, map availability and limits. Options describe the whole selected database. |
| `/api/territories/map` | Only the explicitly enabled local, restricted SOI display GeoJSON. Otherwise 404. Not a bundled/public frontend asset. |
| `/api/companies/{company_id}/geography` | Account-scoped location, constellation and trajectory geography. `scope=locations` (default), `graph`, or `trajectory`. Reuses the existing account reference and projection guards. |

Public JSON response models exclude contacts, raw identity records, street addresses, IP/device details and private activity payloads. Regional totals do not invent aggregate evidence IDs. Contributing accounts are accessed through ordinary account URLs and their existing scoped evidence endpoint.

## Territory query parameters

The five JSON territory endpoints share one validated query model. Unknown or repeated parameters are rejected. Metadata accepts the same parameters but returns complete database options.

| Parameter | Meaning |
| --- | --- |
| `as_of` | Aware ISO timestamp, normalized to UTC seconds; supported 1990–2100. Precedence: explicit, configured `NEXTRACE_REFERENCE_TIME`, current UTC. |
| `supplier_id` | Positive SQLite decimal **string** for an actual current catalogue supplier, obtained from metadata. |
| `country_id`, `state_id`, `city_id` | Stable keys returned by metadata. Known India state IDs have the form `IN-STATE-LGD-29`; known city keys such as `IN-CITY-Q1355` are project/Wikidata keys, not LGD city codes. Unknown/stored-only regions have explicitly nonofficial derived keys. |
| `industry`, `role` | Exact available metadata option. Unknown company industry is represented by `Unknown`. |
| `product_id`, `category` | Actual catalogue option; when combined, both apply. A product need not be currently offered by the selected supplier to read a historical attributed order. |
| `q` | Case-insensitive company-name/industry search, maximum 200 characters. |
| `relationship` | `all`, `completed_customer`, `recorded_order_only`, `stored_suggestion`, `other_supplier_customer`, `unattributed_orders`, or `no_observed_relationship`. |
| `group_by` | `country`, `state`, or `city`; affects regional breakdown, default city. No invented district/polygon grouping. |
| `page`, `page_size` | Companies/products only; 1-based page up to 2,147,483,647; size 1–100, default 20. Full totals remain complete. |

The browser pins the first effective reference returned by metadata, then sends that same reference for aggregates, account navigation, graph/trajectory geography and evidence. Changing filters invalidates old request generations and aborts pending requests.

## Attribution and counting semantics

**Account presence:** current stored company locations, deduplicated per company/region. More than one city/state may contain the same company. Regional company counts therefore cannot be summed to infer a national unique total. Location counts remain separate. Companies lacking stored locations receive an explicit unmapped presence bucket; missing values are not silently assigned a primary city.

**Coordinates:** known city names/state/country are joined to the pinned Phase 3.5 reference. Existing stored latitude/longitude are retained where present; otherwise an explicitly labelled public city-point association is possible. `coordinate_basis`, `coordinate_source`, angular source precision and qualifications distinguish these cases. Source precision is not surveyed positional accuracy. Existing `address_type` and `is_primary` are returned as stored, never invented. Fictional assignments do not represent verified real factory premises.

**Orders:** trusted canonical links (`verified`/`probable`), actual `order_date <= as_of`. Shipping location takes precedence over billing. Both are not counted twice. Missing order geography stays in an unmapped destination bucket; it is not silently imputed from a current company city. Only paid/fulfilled orders contribute completed counts and value. Product/category-filtered value is the matching line subtotal, not the full mixed basket. Product totals likewise sum matching line subtotals and quantities. Monetary totals are exact strings and are partitioned by currency.

**Customer coverage:** classifies companies at their current regional presence using their attributed order history. It is distinct from the order-destination purchase totals. With a supplier selected, purchases from other known suppliers and unknown-seller purchases remain separate. Draft/cancelled orders establish only recorded order context. The adapter does not infer completed customers from materialized `CUSTOMER_OF` edges, which the original materializer can create for several order statuses.

**Engagement:** session start and event time must be at/before the reference. The geographic association is current company-location context, not a verified historical event site. Catalogue ownership never attributes engagement to a supplier. Unresolved session/event counts remain separate in unscoped overview metrics; they cannot be assigned to a region or a company filter. Region engagement totals may overlap across company presences.

**Signals and requirements:** publication/discovery cutoffs and original `signal_state` freshness/eligibility apply. Explicit signal location references take precedence. If absent, current company-location context is labelled and may overlap regions. Associated projects follow the existing account relationship-confidence/validity constraints. Active requirement versions require applicable validity and eligible signals; rejected requirement/product relationship evidence is excluded using the original endpoint-specific matching semantics. Conflicting/expired/stale/completed signals remain visible as distinct ineligible states. Category matches are inferred possibilities, not confirmed procurement or technical compatibility.

**Stored prospective intelligence:** the latest applicable evaluation per stored Pathfinder request is selected by evaluation cutoff, recording time and ID. Supplier and product scope come from the stored request/evaluation snapshot. Companies are deduplicated for regional suggestion counts. Suggestions are separate from observed customers and never created during a request. Legacy product-header counts include all retained header statuses and expose future evaluation-cutoff counts separately; these headers are supplier-unattributed. The account trajectory remains the place to inspect exact retained revisions and evaluation timing.

Product filters select companies with relevant stored purchase, engagement, requirement-match or product-header context. Offering availability is current catalogue context, not a statement of regional stock or a historical supplier attribution.

## Geographic account scopes

`locations` returns only the focal account's stored location summaries. `graph` derives locatable entities only from the same root-connected permitted account projection used by the existing constellation. It does not traverse neighbouring companies' networks. Only companies, locations, orders with stored location references and signals with supported location/company context can receive coordinates. Products, identity records, sessions, events and evidence are never placed at invented points. A referenced location can be read for a permitted order/signal without recruiting its owner's graph.

The browser intersects geographic entities/relationships with the **currently loaded and filtered constellation**, retaining completed expansion state. Only actual loaded relationships with geographic associations at both endpoints can be drawn. Co-located relationships are listed without fake offsets. Lines represent relationships between associated entities, not shipping routes or proximity-generated business links. Existing graph inspection/evidence remains in the focal account/reference context.

`trajectory` shows actual order location references, signal location/context, observed location associations and stored customer suggestions already permitted by that account projection. Future-cutoff suggestions remain explicitly stored inference. No migration path, purchasing route or predicted future movement is generated. Offered evidence IDs are intersected with the existing account evidence allowlist.

## Budgets, errors and compatibility

Bulk aggregation uses bounded table queries, not 110 independent graph projections. Unused private/large activity and opportunity JSON fields are not deserialized. Limits include 2,000 companies, 10,000 locations, 20,000 orders, 100,000 events, 12,000 regions, page size 100 and 1,000 account geographic observations. Additional bounded collections are enforced in the adapter. Exceeding supported work returns 503; existing graph, evidence and trajectory budgets are unchanged.

Invalid dates/IDs/options/query parameters return 422, absent scoped accounts or a disabled/missing local map return 404, and unavailable databases/work budgets return 503. Error detail uses the existing string/validation-error conventions. All existing OpenAPI paths and existing schema definitions are checked for compatibility separately from the intentionally expanded path list.

Current identity, catalogue, source, lifecycle and location knowledge is not a complete historical reconstruction. Counts describe the NexTrace demonstration database, not India's whole industrial economy. Regional aggregation does not generate new scores, leads or recommendations.
