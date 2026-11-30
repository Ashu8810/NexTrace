NexTrace — Industrial Opportunity Intelligence, database version 3

Live public company collection is available at /collect. It previews website
claims and imports reviewed facts with source URLs, evidence and change history
into a separate, unseeded database. Optional Claude extraction uses server-side
credentials. See docs/LIVE_DATA.md for setup, checks and current limits.

Phase 3B adds Trajectory Intelligence as the ninth account section. Open
/accounts/1?tab=trajectory or use Open Trajectory Intelligence in the brief.
Past, Present and Future use the five existing read-only trajectory APIs, a
shared UTC reference selector, recorded timeline, signal observations and discrete
revision scores with exact tables. Scoped links reuse Account Constellation and
the evidence inspector. Pending graph expansions are invalidated on navigation;
completed expansions and viewport state remain available when returning.
PHASE_3B_REPORT.txt, docs/PHASE_3B_PRESERVATION.json and frontend/README.md document
the implementation. Reviewed screenshots are under docs/phase3b-screenshots/.

Phase 3A adds five read-only Trajectory Intelligence endpoints for recorded
history, reference-time intelligence and stored prospective opportunities.
No trajectory frontend or new prediction/scoring engine is introduced.
docs/TRAJECTORY_INTELLIGENCE_API.md is the Phase 3B integration contract;
PHASE_3A_REPORT.txt records tests, live verification and preservation results.

Phase 2C.2 adds Account Constellation, the eighth Account Intelligence section.
Open /accounts/1?tab=graph, or use Open Knowledge Graph in the account brief.
The lazy-loaded React Flow canvas provides custom stars, a persistent interactive
legend, server filters, bounded expansion, parallel relationships, typed node and
relationship inspectors, and the existing scoped evidence inspector. Expanded
view, keyboard-accessible loaded records and mobile drawers are included.
docs/KNOWLEDGE_GRAPH_FRONTEND.md explains controls, URL parameters and limits.
PHASE_2C_2_REPORT.txt and docs/PHASE_2C_2_PRESERVATION.json record verification.

Phase 2C.1 adds the read-only Knowledge Graph backend: company-centred graph,
scoped node expansion, node/relationship inspection and metadata/legend APIs.
docs/KNOWLEDGE_GRAPH_API.md is the Phase 2C.2 integration contract, with real
HTTP examples, exact schemas, scope, filter, evidence and temporal semantics.
PHASE_2C_1_REPORT.txt records validation, measured performance and preservation.
The Phase 2C.2 frontend consumes these five GET endpoints without backend changes.

Phase 2B implements the complete Account Intelligence frontend on the existing
Phase 2A read-only APIs. Open /accounts/:companyId to explore Brief, Purchases,
Activity, Business Signals, Identity, Opportunities and Evidence. Reference times,
section selection and independent pagination are URL-backed. Existing directory,
search, contacts, locations, connection monitoring and placeholders remain.
docs/ACCOUNT_INTELLIGENCE_API.md remains the authoritative backend contract.
PHASE_2B_REPORT.txt records implementation, validation and preservation results.
The original seven sections remain available alongside Knowledge Graph.

Application: frontend/ contains the React/Vite workspace and backend/
contains the read-only FastAPI adapter. See their README.md files for installation,
configuration, browser regression tests and run commands. The official product
name is NexTrace — Industrial Opportunity Intelligence. The nextrace Python
package, SQLite filename and NEXTRACE_DATABASE_PATH configuration remain unchanged.

Read PATHFINDER_GUIDE.txt for the version-3 Opportunity Pathfinder request, ranking, company-capability and sales-route interfaces. pathfinder_upgrade_report.txt records the current upgrade and preservation results. upgrade_report.txt describes the earlier version-2 upgrade.

This package implements the database and Python intelligence layer for Think Robotics PS1 and the NexTrace presentation. It includes a populated SQLite database, synthetic input data, SQLAlchemy models, identity matching, NetworkX projection, four workflow functions, incremental import support, contact deletion, and measured validation outputs.

Run with Python 3.12 (the verified version)

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m nextrace search --query RoboTech
    python -m nextrace brief --company-id 1
    python -m nextrace territory --pin 560001
    python -m nextrace leads
    python -m nextrace graph
    python -m nextrace report --output report.json
    python verify_regressions.py
    python verify_upgrade.py
    python verify_migration.py

Windows activation is .venv\Scripts\activate. Run commands from the extracted package directory. The provided data/nextrace.sqlite is the upgraded existing database. Its original customers, products, transactions, browsing and source signals were preserved. Original input data/synthetic.json was retained unchanged. To upgrade an older copy in place run

    python -m nextrace upgrade --db data/nextrace.sqlite
    python -m nextrace projects --company-id 1
    python -m nextrace gaps --company-id 1
    python -m nextrace timeline --company-id 1

upgrade is repeatable. It enriches existing source evidence and graph relationships and recomputes versioned recommendations. It never calls the seed generator. Existing order/product/customer data is preserved. The --as-of default is the original demo cutoff. Supply a current UTC cutoff when importing new observations.

 To generate a separate database use

    python -m nextrace generate --dataset data/synthetic.json
    python -m nextrace init --db data/fresh.sqlite
    python -m nextrace seed --db data/fresh.sqlite

Seeding requires an empty database. All commands accept --db. Demo analytics use 2026-11-26T00:00:00+00:00 so results remain reproducible. Supply --as-of with another UTC timestamp to examine event-time history. This is an event-time filter over the currently resolved company identities. Full historical identity snapshots and historical recommendation versions would need additional versioning.

Architecture

SQLite stores original records, source observations, relationships, timestamps and inferred opportunities. NetworkX is built from those records and can be recreated at any time. A shared entities table gives evidence and graph edges enforceable foreign keys across entity types. Each typed entity row uses the same primary key as its entity registry row. Source records are retained after resolution. Orders reference original company records and resolve through record_links, preventing lost transactions when account identities are clarified.

Canonical companies represent business accounts. A record can have at most one active canonical link. GSTIN, domain and phone are indexed across original records without global uniqueness. Contact data is limited to fictional business contact details, purpose and retention date. Locations support registered offices and warehouses separately. Products contain specifications and paise prices. Order items preserve historical prices, quantities and discounts. Header totals equal line totals in the seed and ingestion service. Tax is assumed included in the supplied line prices, with no separate tax ledger in this MVP. Paid and fulfilled orders contribute to account value. Cancelled and draft orders do not. Leads have no orders of any status as of the cutoff.

Evidence stores observed time, collection time, last confirmation, source, confidence and verification status. Synthetic rows are explicitly labelled. Signals remain separate even when they disagree. Unreachable sources retain their evidence and receive a lower scoring weight. A source independence group prevents multiple copies of one source from counting as independent corroboration. Default primary company fields come from the synthetic ERP. Other claims remain visible in evidence and external signals.

All dates passed to the backend must be UTC ISO 8601 strings in the same canonical format as the supplied dataset. Display conversion to local time belongs in FastAPI/React. Prices are integer paise, 100 paise = INR 1. The initial catalogue and all orders use INR. Currency conversion is outside this implementation.

Four backend workflows

nextrace.analytics.search(session, query) searches canonical and original names, GSTINs, domains and normalized phones. brief(session, company_id, as_of) returns original records, locations, contacts, chronological orders, browsing, signals, recommendations and source evidence. territory(session, as_of, **filters) supports city, district, state, PIN, industry, product_category, min_value_paise and purchased_since. It ranks by spend then recency and uses location existence checks to avoid duplicating revenue. leads(session, as_of) finds never-ordered accounts with external evidence and same-industry high-value peers. High-value means at least the median spend among purchasing customers in this demo.

refresh_opportunities(session, as_of, policy=None, company_ids=None) computes recommendations and preserves prior versions. Version 2 weights are history 0.15, browsing 0.25, fresh external activity 0.15, peer purchases 0.15 and project/product matches 0.30. Score is 100 times identity confidence times the weighted sum. Existing history, browsing and peer logic is reused. Category-level previous purchases can provide limited context for new products. Missing purchases contribute zero positive evidence. Product gaps require additional browsing, business signals, project requirements or peer patterns. Scores below 5 are omitted. High starts at 60, medium at 30. These configurable engineering weights require business calibration.

Project and tender records stay in business_signals. Rules extract categories from their supplied category, explicit product terms and phrases such as warehouse automation. project_requirements versions those extractions. requirement_product_matches connects them to existing catalogue products, with relevance, explanation and evidence. Warehouse automation can suggest sensors, motors, controllers and PLC products. Matching currently uses category and keyword rules. Specifications are displayed for human review. Detailed voltage, capacity and interface compatibility checking needs richer requirement inputs and additional rules.

FreshnessPolicy defines maximum age by signal type, half-lives, a last-confirmation age limit, and explicit expires_at handling. Defaults expire tenders after 45 days, projects after 180, hiring after 60, import/export after 120 and news/website updates after 90. The confirmation limit is 90 days. Project and tender half-lives are 90 and 21 days; other signals use 60. These are demo defaults, configurable through Python or --freshness-policy JSON. Publication age and last-confirmation age reduce effective weights. Expired, stale, future and conflicting records cannot provide an active project match. Conflicting claims remain visible and halve associated external/project scoring contributions. Source availability also reduces weights. Independent source groups corroborate the external activity component. These weights and opportunity scores are uncalibrated ranking measures.

Each opportunity yields a suggested salesperson question. Future recommendations are stored separately from transactions. No LLM or network connection is needed at runtime.

Identity matching

Name normalization handles common company suffixes and spacing. GSTIN agreement remains a strong anchor with a 0.85 acceptance threshold. A highly similar name plus agreeing phone and exact address provides an alternative anchor with a 0.60 threshold, fixing the original missing-GSTIN matching limitation. Generic domains, shared PINs, IPs and devices cannot establish identity by themselves. Conflicting GSTINs on plausible candidates require review. Phone normalization also handles the Indian +91 prefix for 12-digit phone strings. Synthetic phone labels remain synthetic.

Identity decisions now reference source observations through identity_match_evidence. record_links and graph_edges carry verified, probable, uncertain or rejected confidence states. Graph lifecycle status remains separate so historical and superseded relationships survive. review_relationship(session, edge_id, confidence_status, explanation, confidence=None) records an explained manual relationship review. Rejected project relationships are excluded from active project recommendations. review_match retains its existing callable interface and records decision evidence. A changed source observation re-evaluates affected decisions. Conflicting existing links become uncertain and are excluded from current purchase-value and recommendation analytics. Original record mappings remain available for historical review. Accepted mappings are never silently reassigned to another established canonical company.

The original identity benchmark remains 24 positive and six negative pairs. Additional regression cases verify missing GSTINs, weak shared attributes and source corrections. These synthetic checks measure the supplied scenarios. Explicit company splitting/reassignment and complex multi-GSTIN corporate hierarchies still require an administrative workflow.

Ingestion and graph freshness

Use nextrace.ingest.ingest_batch(engine, source_id, table, payloads, as_of=None, policy=None). Supported tables are company_records, orders, sessions, activity_events and business_signals. Payload keys follow models.py. A source external_key identifies records, orders, sessions and signals. Events use session_id plus external_key. A new order payload must include items with product_id, line_number, quantity, unit_price_paise, discount_paise and subtotal_paise. Header and lines commit together. A replay reuses existing IDs and creates no duplicate order or activity. A conflicting replay of an immutable order/event fails for explicit reconciliation. Source account records and signals can change with an audit log. Older observations are rejected for explicit historical reconciliation. Batches roll back atomically and failed run status survives. WAL and a 20-second busy timeout support modest concurrent local access.

The importer resolves new raw company records and refreshes relationships for affected entities. Session changes refresh event-interest edges. Pass as_of to ingest_batch to refresh recommendations within the same successful transaction. Existing callers may continue importing without an automatic recommendation refresh, then call refresh_opportunities explicitly. set_source_status(session, source_id, status, as_of, policy=None) changes availability and refreshes the derived recommendations. Build the NetworkX projection on demand with build_graph(session), or update the application's cached graph from changed graph_edges. Incremental persistent updates do not require rebuilding the database. The original Python graph helpers use a global in-memory projection. Phase 2C.1 HTTP graph requests use the scoped, bounded adapter documented in docs/KNOWLEDGE_GRAPH_API.md. Matching scans linked records and should use candidate blocking at larger scales.

    from sqlalchemy.orm import Session
    from nextrace.db import connect
    from nextrace.analytics import search, brief
    from nextrace.graph import neighborhood
    engine = connect('data/nextrace.sqlite')
    with Session(engine) as session:
        print(search(session, 'SYNTH-GST-0000'))
        print(brief(session, 1, '2026-11-26T00:00:00+00:00'))
        graph = neighborhood(session, 1)
        print(list(graph.out_edges(1, data=True)))

The NetworkX MultiDiGraph includes project requirement nodes, SIGNAL_HAS_REQUIREMENT and REQUIREMENT_MATCHES_PRODUCT edges, and evidence-backed identity candidates. build_graph accepts as_of, include_uncertain, include_rejected and policy. Rejected edges are excluded by default. The graph filters aged or expired business-signal relationships using the supplied cutoff or current time. The NetworkX MultiDiGraph preserves multiple evidence-backed relationships between two entities. Edges contain relationship type, confidence, evidence reference, first/last seen and status. Companies connect to original records, contacts, locations, orders, sessions, product interests and business signals. Orders connect to products and sessions to activity events. Transitive neighbors reveal purchase and interest context. Similarity explanations are computed by the lead workflow rather than adding arbitrary graph edges.

Individual data lookup and deletion

    python -m nextrace find-contact --query contact@c00.example
    python -m nextrace delete-contact --contact-id 4

Use a copy for deletion demonstrations. The first company has contact ID 4 in the shipped dataset. Deletion removes the contact, linked sessions and events, their registry/evidence/graph rows, and matching personal values in raw records and evidence/change logs. It clears stored recommendations so they can be recomputed. Company purchases remain available. privacy_requests keeps aggregate counts without retaining subject identifiers. The regression script verifies this on a temporary copy. Purpose and retain_until fields support retention processing. Automatic retention scheduling, identity verification for requests, access control, upstream copies, backups and exports need integration before handling real personal data. The supplied dataset and all contact strings are synthetic.

Alignment to PS1 and the presentation

01 Connected extensible model is implemented by relational entities and evidence-backed graph relationships.
02 Account briefs are returned by search/brief with source trace and chronological context.
03 Territory queries support the requested geographic and segment filters with value/recency ranking.
04 Lead discovery uses never-ordered accounts, same-industry high-value customers and external signals.
05 Next-need recommendations combine orders, product interest, peers and external signals.
06 Every canonical link includes confidence, method and explanation; candidates and reviews are retained.
07 Provenance includes source, observation/collection times, confidence, visible conflicts and independence groups.
08 Incremental imports, replay deduplication, change logs, atomic rollback and source degradation are implemented.
09 The read-only FastAPI adapter and React dashboard expose health, company search, pagination and company profiles. The original intelligence functions remain available through Python; their advanced HTTP routes and visualizations are future application work.

The PowerPoint's Past/Present/Future experience maps to chronological transactions, current sessions/signals and inferred opportunities. React Flow can consume the NetworkX nodes/edges and Recharts can consume grouped order/event histories. The package uses the SQLite and NetworkX choices shown on slide 3.

Files

schema.sql is the complete empty schema with foreign keys, checks and indexes. models.py defines its SQLAlchemy models. erd.mmd contains the Mermaid ERD. data_dictionary.txt lists every table and column. queries.sql contains parameterized workflow SQL. data/synthetic.json is the replayable generated input. data/nextrace.sqlite is the populated database. report.json contains counts, identity outcomes, graph metrics and full examples for all workflows. regression_results.json records additional import/deletion/outage checks. verify_regressions.py reproduces those checks on copies.

Migrations and deployment

PRAGMA user_version is 3. connect() upgrades versions 1 and 2 sequentially under BEGIN IMMEDIATE using migrations/002_project_intelligence.sql and migrations/003_opportunity_pathfinder.sql, creates missing tables, checks foreign keys and advances the version atomically. Backups use .pre-v2.bak or .pre-v3.bak according to the starting version. Reopening version 3 safely skips migration. An empty path can still be initialized for development. Unknown versions and existing unversioned databases are rejected for explicit reconciliation. Later changes should use another versioned migration. Do not replace the supplied file with an empty schema when preserving data. FastAPI handlers should obtain one Session per request and commit mutating workflows in a transaction. Authentication, team authorization and supplier/tenant isolation must be implemented in the application before a shared production deployment. The legacy product-opportunity model uses one supplier and INR. Version 3 adds explicit supplier attribution, company offerings and supplier-specific prospect discovery. See PATHFINDER_GUIDE.txt for the scope of the optional requesting_business_id interfaces. SQLite and all dependencies run on private servers without external services.

Information that would refine the implementation

Share the backend repository and the actual input/export column headers when available. Confirm whether accounts represent a legal entity, GST registration, or branch, since an Indian company can legitimately have multiple GSTINs. The current conservative resolver sends different GSTINs to review. Confirm expected company/event counts, concurrent users, one business versus several tenants, and your required contact-data retention policy. Real source access and update frequency determine the enrichment connectors. None of these are required to run the supplied demo.

Sources reviewed

Official Think Robotics PS1, retrieved 26 November 2026
https://www.codered26.xyz/tracks/track-6/think-robotics/problems/ps-1

codered.pptx, slides 2-5 describing NexTrace workflows, technology, scoring and pipeline.
The two uploaded pasted-text files supplied the proposed database architecture and implementation context. They were treated as project context. All generated records are fictional and no external company records were scraped into the database.

Version 2 temporal services and preservation

customer_timeline(session, company_id, as_of, policy=None) combines historical purchases, enquiries, interests, signals and relationship observations with current profile/active signals and future recommendations. opportunity_revisions stores append-only recommendation payloads, including previous scores, explanations, evidence allocations and sales actions. Existing opportunities keep their IDs. Current opportunity evidence rows are retained with an is_current marker. When a recommendation ages out, its status becomes inactive and its previous versions remain available. Project requirement extraction versions close when source content changes, retaining earlier categories and evidence.

update_company_profile(session, company_id, changes, source_id, observed_at) records profile changes in change_log and creates source-attributed field evidence. Temporal history records event times and collection/change times separately. The current profile in the timeline represents the latest stored canonical profile. A complete bitemporal reconstruction of every entity field, identity decision and source availability at any earlier database knowledge time is a future extension. Old pre-upgrade changes cannot be reconstructed if version 1 never recorded them.

The migration preservation report verifies equality of every original column value in all 23 existing tables immediately after migration. preservation_report.json verifies all original primary-key rows still exist after enrichment, original operational/source rows remain equal, the synthetic input file is unchanged, and legacy recommendations survive in opportunity_revisions. Derived scores and evidence allocations were refreshed with their previous versions retained. The pre-v2 backup supports rollback. Close the application before restoring that backup with version-1 code; copying it over a running WAL database is unsafe.

New schema objects are project_requirements, requirement_product_matches, identity_match_evidence and opportunity_revisions. Added columns are business_signals.expires_at, record_links.confidence_status, graph_edges.confidence_status, opportunities.is_product_gap, and opportunity_evidence.is_current/component. Additional indexes support company/type/date, expiry, confidence and new FK lookups.

The original package supplied Python functions and CLI entry points. The application includes the responsive React shell, eight Account Intelligence sections, the account constellation and read-only FastAPI account/graph endpoints. Global graph exploration, live external connectors, detailed technical product compatibility, entity split/reassignment and scheduled retention remain future work. Core functionality runs locally without an LLM or hosted service.
