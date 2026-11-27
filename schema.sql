PRAGMA foreign_keys=ON;
PRAGMA user_version=3;

CREATE TABLE activity_events (
	id INTEGER NOT NULL, 
	session_id INTEGER NOT NULL, 
	product_id INTEGER, 
	external_key VARCHAR NOT NULL, 
	event_type VARCHAR NOT NULL, 
	search_query VARCHAR, 
	event_time VARCHAR NOT NULL, 
	details JSON NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (session_id, external_key), 
	CHECK (event_type IN ('view','search','enquiry','add_to_cart','download','quote_request')), 
	FOREIGN KEY(id) REFERENCES entities (id), 
	FOREIGN KEY(session_id) REFERENCES sessions (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);

CREATE TABLE business_signals (
	id INTEGER NOT NULL, 
	company_id INTEGER, 
	source_id INTEGER NOT NULL, 
	external_key VARCHAR NOT NULL, 
	signal_type VARCHAR NOT NULL, 
	title VARCHAR NOT NULL, 
	description TEXT NOT NULL, 
	category VARCHAR NOT NULL, 
	source_url VARCHAR NOT NULL, 
	published_at VARCHAR NOT NULL, 
	discovered_at VARCHAR NOT NULL, 
	last_seen VARCHAR NOT NULL, 
	confidence FLOAT NOT NULL, 
	relevance FLOAT NOT NULL, 
	status VARCHAR NOT NULL, expires_at VARCHAR, location_id INTEGER REFERENCES locations(id), project_status VARCHAR NOT NULL DEFAULT 'unknown'
 CHECK (project_status IN ('unknown','planned','active','completed','withdrawn','cancelled','awarded')), 
	PRIMARY KEY (id), 
	UNIQUE (source_id, external_key), 
	CHECK (confidence BETWEEN 0 AND 1 AND relevance BETWEEN 0 AND 1), 
	CHECK (status IN ('active','conflicting','expired')), 
	FOREIGN KEY(id) REFERENCES entities (id), 
	FOREIGN KEY(company_id) REFERENCES companies (id), 
	FOREIGN KEY(source_id) REFERENCES sources (id)
);

CREATE TABLE change_log (
	id INTEGER NOT NULL, 
	entity_id INTEGER NOT NULL, 
	field_name VARCHAR NOT NULL, 
	old_value JSON, 
	new_value JSON, 
	changed_at VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(entity_id) REFERENCES entities (id) ON DELETE CASCADE
);

CREATE TABLE companies (
	id INTEGER NOT NULL, 
	legal_name VARCHAR NOT NULL, 
	normalized_name VARCHAR NOT NULL, 
	industry VARCHAR, 
	description TEXT, 
	website VARCHAR, 
	company_size VARCHAR, 
	status VARCHAR NOT NULL, 
	identity_confidence FLOAT NOT NULL, 
	verification_status VARCHAR NOT NULL, 
	updated_at VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (identity_confidence BETWEEN 0 AND 1), 
	FOREIGN KEY(id) REFERENCES entities (id)
);

CREATE TABLE company_capabilities (
	id INTEGER NOT NULL, 
	company_id INTEGER NOT NULL, 
	kind VARCHAR NOT NULL, 
	name VARCHAR NOT NULL, 
	details TEXT, 
	evidence_id INTEGER NOT NULL, 
	confidence FLOAT NOT NULL, 
	state VARCHAR NOT NULL, 
	last_verified VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (company_id, kind, name, evidence_id), 
	CHECK (kind IN ('specialisation','technical','manufacturing','service','coverage','certification','experience')), 
	CHECK (state IN ('supported','denied','conflicting','unknown')), 
	CHECK (confidence BETWEEN 0 AND 1), 
	FOREIGN KEY(id) REFERENCES entities (id), 
	FOREIGN KEY(company_id) REFERENCES companies (id), 
	FOREIGN KEY(evidence_id) REFERENCES evidence (id)
);

CREATE TABLE company_identifiers (
	id INTEGER NOT NULL, 
	company_id INTEGER NOT NULL, 
	source_id INTEGER NOT NULL, 
	kind VARCHAR NOT NULL, 
	original_value VARCHAR NOT NULL, 
	normalized_value VARCHAR NOT NULL, 
	verified BOOLEAN NOT NULL, 
	first_seen VARCHAR NOT NULL, 
	last_seen VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(company_id) REFERENCES companies (id), 
	FOREIGN KEY(source_id) REFERENCES sources (id)
);

CREATE TABLE company_offerings (
	company_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	evidence_id INTEGER NOT NULL, 
	last_verified VARCHAR NOT NULL, 
	PRIMARY KEY (company_id, product_id), 
	FOREIGN KEY(company_id) REFERENCES companies (id), 
	FOREIGN KEY(product_id) REFERENCES products (id), 
	FOREIGN KEY(evidence_id) REFERENCES evidence (id)
);

CREATE TABLE company_records (
	id INTEGER NOT NULL, 
	source_id INTEGER NOT NULL, 
	external_key VARCHAR NOT NULL, 
	raw_name VARCHAR, 
	normalized_name VARCHAR, 
	raw_gstin VARCHAR, 
	gstin VARCHAR, 
	raw_email VARCHAR, 
	domain VARCHAR, 
	raw_phone VARCHAR, 
	phone VARCHAR, 
	raw_address VARCHAR, 
	pin_code VARCHAR, 
	observed_at VARCHAR NOT NULL, 
	imported_at VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (source_id, external_key), 
	FOREIGN KEY(id) REFERENCES entities (id), 
	FOREIGN KEY(source_id) REFERENCES sources (id)
);

CREATE TABLE company_roles (
	id INTEGER NOT NULL, 
	company_id INTEGER NOT NULL, 
	role VARCHAR NOT NULL, 
	evidence_id INTEGER NOT NULL, 
	confidence FLOAT NOT NULL, 
	last_verified VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (company_id, role, evidence_id), 
	CHECK (role IN ('manufacturer','oem','supplier','distributor','dealer','system_integrator','industrial_service_provider','customer')), 
	CHECK (confidence BETWEEN 0 AND 1), 
	FOREIGN KEY(company_id) REFERENCES companies (id), 
	FOREIGN KEY(evidence_id) REFERENCES evidence (id)
);

CREATE TABLE contacts (
	id INTEGER NOT NULL, 
	company_id INTEGER, 
	source_id INTEGER NOT NULL, 
	full_name VARCHAR, 
	designation VARCHAR, 
	work_email VARCHAR, 
	phone VARCHAR, 
	purpose VARCHAR NOT NULL, 
	retain_until VARCHAR NOT NULL, 
	confidence FLOAT NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (confidence BETWEEN 0 AND 1), 
	FOREIGN KEY(id) REFERENCES entities (id), 
	FOREIGN KEY(company_id) REFERENCES companies (id), 
	FOREIGN KEY(source_id) REFERENCES sources (id)
);

CREATE TABLE entities (
	id INTEGER NOT NULL, 
	kind VARCHAR NOT NULL, 
	created_at VARCHAR NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE evidence (
	id INTEGER NOT NULL, 
	entity_id INTEGER NOT NULL, 
	source_id INTEGER NOT NULL, 
	attribute_name VARCHAR NOT NULL, 
	observed_value VARCHAR NOT NULL, 
	supporting_text TEXT NOT NULL, 
	confidence FLOAT NOT NULL, 
	verification_status VARCHAR NOT NULL, 
	observed_at VARCHAR NOT NULL, 
	first_seen VARCHAR NOT NULL, 
	last_seen VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (confidence BETWEEN 0 AND 1), 
	CHECK (last_seen >= first_seen), 
	FOREIGN KEY(entity_id) REFERENCES entities (id) ON DELETE CASCADE, 
	FOREIGN KEY(source_id) REFERENCES sources (id)
);

CREATE TABLE graph_edges (
	id INTEGER NOT NULL, 
	source_entity_id INTEGER NOT NULL, 
	target_entity_id INTEGER NOT NULL, 
	relationship_type VARCHAR NOT NULL, 
	evidence_id INTEGER NOT NULL, 
	confidence FLOAT NOT NULL, 
	first_seen VARCHAR NOT NULL, 
	last_seen VARCHAR NOT NULL, 
	valid_to VARCHAR, 
	status VARCHAR NOT NULL, confidence_status VARCHAR NOT NULL DEFAULT 'probable'
 CHECK (confidence_status IN ('verified','probable','uncertain','rejected')), relationship_kind VARCHAR NOT NULL DEFAULT 'observed'
 CHECK (relationship_kind IN ('observed','suggested')), recommendation_id INTEGER REFERENCES prospect_recommendations(id), 
	PRIMARY KEY (id), 
	UNIQUE (source_entity_id, target_entity_id, relationship_type, evidence_id), 
	CHECK (confidence BETWEEN 0 AND 1), 
	CHECK (last_seen >= first_seen), 
	FOREIGN KEY(source_entity_id) REFERENCES entities (id) ON DELETE CASCADE, 
	FOREIGN KEY(target_entity_id) REFERENCES entities (id) ON DELETE CASCADE, 
	FOREIGN KEY(evidence_id) REFERENCES evidence (id) ON DELETE CASCADE
);

CREATE TABLE identity_match_evidence (
	match_id INTEGER NOT NULL, 
	evidence_id INTEGER NOT NULL, 
	PRIMARY KEY (match_id, evidence_id), 
	FOREIGN KEY(match_id) REFERENCES identity_matches (id), 
	FOREIGN KEY(evidence_id) REFERENCES evidence (id) ON DELETE CASCADE
);

CREATE TABLE identity_matches (
	id INTEGER NOT NULL, 
	record_a INTEGER NOT NULL, 
	record_b INTEGER NOT NULL, 
	score FLOAT NOT NULL, 
	status VARCHAR NOT NULL, 
	reasons JSON NOT NULL, 
	created_at VARCHAR NOT NULL, 
	reviewed_at VARCHAR, 
	PRIMARY KEY (id), 
	UNIQUE (record_a, record_b), 
	CHECK (record_a < record_b), 
	CHECK (score BETWEEN 0 AND 1), 
	CHECK (status IN ('accepted','rejected','needs_review','suggested')), 
	FOREIGN KEY(record_a) REFERENCES company_records (id), 
	FOREIGN KEY(record_b) REFERENCES company_records (id)
);

CREATE TABLE ingestion_runs (
	id INTEGER NOT NULL, 
	source_id INTEGER NOT NULL, 
	started_at VARCHAR NOT NULL, 
	completed_at VARCHAR, 
	status VARCHAR NOT NULL, 
	processed INTEGER NOT NULL, 
	error TEXT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(source_id) REFERENCES sources (id)
);

CREATE TABLE locations (
	id INTEGER NOT NULL, 
	company_id INTEGER NOT NULL, 
	source_id INTEGER NOT NULL, 
	address_type VARCHAR NOT NULL, 
	address_line VARCHAR, 
	city VARCHAR, 
	district VARCHAR, 
	state VARCHAR, 
	country VARCHAR NOT NULL, 
	pin_code VARCHAR, 
	latitude FLOAT, 
	longitude FLOAT, 
	is_primary BOOLEAN NOT NULL, 
	confidence FLOAT NOT NULL, 
	observed_at VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (confidence BETWEEN 0 AND 1), 
	CHECK (pin_code IS NULL OR (length(pin_code)=6 AND pin_code NOT GLOB '*[^0-9]*')), 
	FOREIGN KEY(id) REFERENCES entities (id), 
	FOREIGN KEY(company_id) REFERENCES companies (id), 
	FOREIGN KEY(source_id) REFERENCES sources (id)
);

CREATE TABLE opportunities (
	id INTEGER NOT NULL, 
	company_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	score FLOAT NOT NULL, 
	category VARCHAR NOT NULL, 
	confidence FLOAT NOT NULL, 
	reasons JSON NOT NULL, 
	components JSON NOT NULL, 
	generated_at VARCHAR NOT NULL, 
	as_of VARCHAR NOT NULL, 
	status VARCHAR NOT NULL, is_product_gap BOOLEAN NOT NULL DEFAULT 0, 
	PRIMARY KEY (id), 
	UNIQUE (company_id, product_id), 
	CHECK (score BETWEEN 0 AND 100), 
	CHECK (confidence BETWEEN 0 AND 1), 
	FOREIGN KEY(company_id) REFERENCES companies (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);

CREATE TABLE opportunity_evidence (
	opportunity_id INTEGER NOT NULL, 
	evidence_id INTEGER NOT NULL, 
	contribution FLOAT NOT NULL, 
	explanation VARCHAR NOT NULL, is_current BOOLEAN NOT NULL DEFAULT 1, component VARCHAR NOT NULL DEFAULT 'legacy', 
	PRIMARY KEY (opportunity_id, evidence_id), 
	FOREIGN KEY(opportunity_id) REFERENCES opportunities (id) ON DELETE CASCADE, 
	FOREIGN KEY(evidence_id) REFERENCES evidence (id) ON DELETE CASCADE
);

CREATE TABLE opportunity_revisions (
	id INTEGER NOT NULL, 
	opportunity_id INTEGER NOT NULL, 
	as_of VARCHAR NOT NULL, 
	recorded_at VARCHAR NOT NULL, 
	fingerprint VARCHAR NOT NULL, 
	payload JSON NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (opportunity_id, fingerprint), 
	FOREIGN KEY(opportunity_id) REFERENCES opportunities (id) ON DELETE CASCADE
);

CREATE TABLE order_items (
	id INTEGER NOT NULL, 
	order_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	line_number INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	unit_price_paise INTEGER NOT NULL, 
	discount_paise INTEGER NOT NULL, 
	subtotal_paise INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (order_id, line_number), 
	CHECK (quantity > 0), 
	CHECK (unit_price_paise >= 0 AND discount_paise >= 0), 
	CHECK (subtotal_paise = quantity * unit_price_paise - discount_paise AND subtotal_paise >= 0), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);

CREATE TABLE orders (
	id INTEGER NOT NULL, 
	record_id INTEGER NOT NULL, 
	source_id INTEGER NOT NULL, 
	external_key VARCHAR NOT NULL, 
	order_number VARCHAR NOT NULL, 
	invoice_gstin VARCHAR, 
	billing_location_id INTEGER, 
	shipping_location_id INTEGER, 
	order_date VARCHAR NOT NULL, 
	observed_at VARCHAR NOT NULL, 
	status VARCHAR NOT NULL, 
	total_paise INTEGER NOT NULL, 
	currency VARCHAR NOT NULL, seller_company_id INTEGER REFERENCES companies(id), 
	PRIMARY KEY (id), 
	UNIQUE (source_id, external_key), 
	CHECK (total_paise >= 0), 
	CHECK (status IN ('paid','fulfilled','cancelled','draft')), 
	FOREIGN KEY(id) REFERENCES entities (id), 
	FOREIGN KEY(record_id) REFERENCES company_records (id), 
	FOREIGN KEY(source_id) REFERENCES sources (id), 
	FOREIGN KEY(billing_location_id) REFERENCES locations (id), 
	FOREIGN KEY(shipping_location_id) REFERENCES locations (id)
);

CREATE TABLE privacy_requests (
	id INTEGER NOT NULL, 
	completed_at VARCHAR NOT NULL, 
	deleted_contacts INTEGER NOT NULL, 
	redacted_sessions INTEGER NOT NULL, 
	purpose VARCHAR NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE product_categories (
	id INTEGER NOT NULL, 
	name VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(id) REFERENCES entities (id), 
	UNIQUE (name)
);

CREATE TABLE products (
	id INTEGER NOT NULL, 
	sku VARCHAR NOT NULL, 
	name VARCHAR NOT NULL, 
	category VARCHAR NOT NULL, 
	subcategory VARCHAR, 
	brand VARCHAR, 
	description TEXT, 
	specifications JSON NOT NULL, 
	hsn_code VARCHAR, 
	unit_price_paise INTEGER NOT NULL, 
	stock_status VARCHAR NOT NULL, category_id INTEGER REFERENCES product_categories(id), 
	PRIMARY KEY (id), 
	CHECK (unit_price_paise >= 0), 
	FOREIGN KEY(id) REFERENCES entities (id), 
	UNIQUE (sku)
);

CREATE TABLE project_requirements (
	id INTEGER NOT NULL, 
	signal_id INTEGER NOT NULL, 
	category VARCHAR NOT NULL, 
	requirement_text TEXT NOT NULL, 
	extraction_method VARCHAR NOT NULL, 
	content_hash VARCHAR NOT NULL, 
	relevance FLOAT NOT NULL, 
	evidence_id INTEGER NOT NULL, 
	valid_from VARCHAR NOT NULL, 
	valid_to VARCHAR, 
	PRIMARY KEY (id), 
	UNIQUE (signal_id, category, content_hash), 
	CHECK (relevance BETWEEN 0 AND 1), 
	FOREIGN KEY(id) REFERENCES entities (id), 
	FOREIGN KEY(signal_id) REFERENCES business_signals (id), 
	FOREIGN KEY(evidence_id) REFERENCES evidence (id)
);

CREATE TABLE prospect_evaluations (
	id INTEGER NOT NULL, 
	request_id INTEGER NOT NULL, 
	evaluation_key VARCHAR NOT NULL, 
	evaluated_at VARCHAR NOT NULL, 
	as_of VARCHAR NOT NULL, 
	scoring_method VARCHAR NOT NULL, 
	weights JSON NOT NULL, 
	freshness_policy JSON NOT NULL, 
	request_snapshot JSON NOT NULL, 
	exclusions JSON NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (request_id, evaluation_key), 
	FOREIGN KEY(request_id) REFERENCES prospect_requests (id)
);

CREATE TABLE prospect_recommendation_evidence (
	recommendation_id INTEGER NOT NULL, 
	evidence_id INTEGER NOT NULL, 
	factor VARCHAR NOT NULL, 
	PRIMARY KEY (recommendation_id, evidence_id, factor), 
	FOREIGN KEY(recommendation_id) REFERENCES prospect_recommendations (id), 
	FOREIGN KEY(evidence_id) REFERENCES evidence (id)
);

CREATE TABLE prospect_recommendations (
	id INTEGER NOT NULL, 
	evaluation_id INTEGER NOT NULL, 
	company_id INTEGER NOT NULL, 
	rank INTEGER NOT NULL, 
	score FLOAT NOT NULL, 
	factors JSON NOT NULL, 
	strengths JSON NOT NULL, 
	limitations JSON NOT NULL, 
	missing_information JSON NOT NULL, 
	explanation TEXT NOT NULL, 
	business_potential JSON, 
	confidence FLOAT NOT NULL, 
	freshness JSON NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (evaluation_id, company_id), 
	UNIQUE (evaluation_id, rank), 
	CHECK (rank > 0 AND score BETWEEN 0 AND 100 AND confidence BETWEEN 0 AND 1), 
	FOREIGN KEY(id) REFERENCES entities (id), 
	FOREIGN KEY(evaluation_id) REFERENCES prospect_evaluations (id), 
	FOREIGN KEY(company_id) REFERENCES companies (id)
);

CREATE TABLE prospect_request_companies (
	request_id INTEGER NOT NULL, 
	company_id INTEGER NOT NULL, 
	purpose VARCHAR NOT NULL, 
	PRIMARY KEY (request_id, company_id, purpose), 
	CHECK (purpose IN ('excluded','reference_customer')), 
	FOREIGN KEY(request_id) REFERENCES prospect_requests (id), 
	FOREIGN KEY(company_id) REFERENCES companies (id)
);

CREATE TABLE prospect_request_products (
	request_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	PRIMARY KEY (request_id, product_id), 
	FOREIGN KEY(request_id) REFERENCES prospect_requests (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);

CREATE TABLE prospect_requests (
	id INTEGER NOT NULL, 
	requesting_company_id INTEGER NOT NULL, 
	external_key VARCHAR NOT NULL, 
	objective TEXT NOT NULL, 
	target_industries JSON NOT NULL, 
	target_regions JSON NOT NULL, 
	product_categories JSON NOT NULL, 
	desired_profiles JSON NOT NULL, 
	required_criteria JSON NOT NULL, 
	excluded_criteria JSON NOT NULL, 
	search_filters JSON NOT NULL, 
	created_at VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (requesting_company_id, external_key), 
	FOREIGN KEY(id) REFERENCES entities (id), 
	FOREIGN KEY(requesting_company_id) REFERENCES companies (id)
);

CREATE TABLE record_links (
	record_id INTEGER NOT NULL, 
	company_id INTEGER NOT NULL, 
	confidence FLOAT NOT NULL, 
	method VARCHAR NOT NULL, 
	explanation TEXT NOT NULL, 
	decided_at VARCHAR NOT NULL, confidence_status VARCHAR NOT NULL DEFAULT 'probable'
 CHECK (confidence_status IN ('verified','probable','uncertain','rejected')), 
	PRIMARY KEY (record_id), 
	CHECK (confidence BETWEEN 0 AND 1), 
	FOREIGN KEY(record_id) REFERENCES company_records (id), 
	FOREIGN KEY(company_id) REFERENCES companies (id)
);

CREATE TABLE requirement_product_matches (
	id INTEGER NOT NULL, 
	requirement_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	relevance FLOAT NOT NULL, 
	explanation TEXT NOT NULL, 
	evidence_id INTEGER NOT NULL, 
	created_at VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (requirement_id, product_id), 
	CHECK (relevance BETWEEN 0 AND 1), 
	FOREIGN KEY(requirement_id) REFERENCES project_requirements (id), 
	FOREIGN KEY(product_id) REFERENCES products (id), 
	FOREIGN KEY(evidence_id) REFERENCES evidence (id)
);

CREATE TABLE sales_actions (
	id INTEGER NOT NULL, 
	opportunity_id INTEGER NOT NULL, 
	action TEXT NOT NULL, 
	status VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (opportunity_id), 
	FOREIGN KEY(opportunity_id) REFERENCES opportunities (id) ON DELETE CASCADE
);

CREATE TABLE sessions (
	id INTEGER NOT NULL, 
	company_id INTEGER, 
	contact_id INTEGER, 
	source_id INTEGER NOT NULL, 
	external_key VARCHAR NOT NULL, 
	domain VARCHAR, 
	device_identifier VARCHAR, 
	source_ip VARCHAR, 
	device_type VARCHAR, 
	user_agent VARCHAR, 
	started_at VARCHAR NOT NULL, 
	ended_at VARCHAR NOT NULL, 
	resolution_status VARCHAR NOT NULL, 
	resolution_reason TEXT, 
	confidence FLOAT NOT NULL, 
	purpose VARCHAR NOT NULL, 
	retain_until VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (source_id, external_key), 
	CHECK (ended_at >= started_at), 
	CHECK (confidence BETWEEN 0 AND 1), 
	CHECK ((company_id IS NULL AND resolution_status='unresolved') OR (company_id IS NOT NULL AND resolution_status='resolved' AND resolution_reason IS NOT NULL)), 
	FOREIGN KEY(id) REFERENCES entities (id), 
	FOREIGN KEY(company_id) REFERENCES companies (id), 
	FOREIGN KEY(contact_id) REFERENCES contacts (id) ON DELETE SET NULL, 
	FOREIGN KEY(source_id) REFERENCES sources (id)
);

CREATE TABLE sources (
	id INTEGER NOT NULL, 
	name VARCHAR NOT NULL, 
	kind VARCHAR NOT NULL, 
	reference VARCHAR, 
	independence_group VARCHAR NOT NULL, 
	reliability FLOAT NOT NULL, 
	status VARCHAR NOT NULL, 
	collected_at VARCHAR NOT NULL, 
	purpose VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (reliability BETWEEN 0 AND 1), 
	CHECK (kind IN ('internal','public','synthetic')), 
	CHECK (status IN ('available','unreachable','retired'))
);

CREATE INDEX ix_activity_events_event_time ON activity_events (event_time);

CREATE INDEX ix_activity_events_session_id ON activity_events (session_id);

CREATE INDEX ix_business_signals_company_id ON business_signals (company_id);

CREATE INDEX ix_companies_normalized_name ON companies (normalized_name);

CREATE INDEX ix_company_capabilities_company_id ON company_capabilities (company_id);

CREATE INDEX ix_company_identifiers_company_id ON company_identifiers (company_id);

CREATE INDEX ix_company_identifiers_normalized_value ON company_identifiers (normalized_value);

CREATE INDEX ix_company_records_domain ON company_records (domain);

CREATE INDEX ix_company_records_gstin ON company_records (gstin);

CREATE INDEX ix_company_records_normalized_name ON company_records (normalized_name);

CREATE INDEX ix_company_records_phone ON company_records (phone);

CREATE INDEX ix_company_records_pin_code ON company_records (pin_code);

CREATE INDEX ix_company_roles_company_id ON company_roles (company_id);

CREATE INDEX ix_contacts_company_id ON contacts (company_id);

CREATE INDEX ix_contacts_phone ON contacts (phone);

CREATE INDEX ix_contacts_work_email ON contacts (work_email);

CREATE INDEX ix_entities_kind ON entities (kind);

CREATE INDEX ix_evidence_entity_id ON evidence (entity_id);

CREATE INDEX ix_graph_confidence_status ON graph_edges(confidence_status,status);

CREATE INDEX ix_graph_edges_recommendation_id ON graph_edges(recommendation_id);

CREATE INDEX ix_graph_edges_source_entity_id ON graph_edges (source_entity_id);

CREATE INDEX ix_graph_edges_target_entity_id ON graph_edges (target_entity_id);

CREATE INDEX ix_locations_city ON locations (city);

CREATE INDEX ix_locations_company_id ON locations (company_id);

CREATE INDEX ix_locations_district ON locations (district);

CREATE INDEX ix_locations_pin_code ON locations (pin_code);

CREATE INDEX ix_locations_state ON locations (state);

CREATE INDEX ix_opportunity_revisions_as_of ON opportunity_revisions (as_of);

CREATE INDEX ix_opportunity_revisions_opportunity_id ON opportunity_revisions (opportunity_id);

CREATE INDEX ix_order_items_order_id ON order_items (order_id);

CREATE INDEX ix_orders_order_date ON orders (order_date);

CREATE INDEX ix_orders_seller_company_id ON orders(seller_company_id);

CREATE INDEX ix_products_category ON products (category);

CREATE INDEX ix_project_requirements_signal_id ON project_requirements (signal_id);

CREATE INDEX ix_prospect_evaluations_request_id ON prospect_evaluations (request_id);

CREATE INDEX ix_prospect_recommendations_company_id ON prospect_recommendations (company_id);

CREATE INDEX ix_prospect_recommendations_evaluation_id ON prospect_recommendations (evaluation_id);

CREATE INDEX ix_prospect_requests_requesting_company_id ON prospect_requests (requesting_company_id);

CREATE INDEX ix_record_links_company_id ON record_links (company_id);

CREATE INDEX ix_requirement_product_matches_product_id ON requirement_product_matches (product_id);

CREATE INDEX ix_requirement_product_matches_requirement_id ON requirement_product_matches (requirement_id);

CREATE INDEX ix_sessions_company_id ON sessions (company_id);

CREATE INDEX ix_signals_company_type_date ON business_signals(company_id,signal_type,published_at);

CREATE INDEX ix_signals_expiry ON business_signals(expires_at);

CREATE UNIQUE INDEX one_primary_location ON locations (company_id) WHERE is_primary = 1;

CREATE TRIGGER suggested_edges_insert BEFORE INSERT ON graph_edges
 WHEN NEW.relationship_kind='suggested' AND (NEW.recommendation_id IS NULL OR NEW.confidence_status='verified')
 BEGIN SELECT RAISE(ABORT,'Suggested edges require a recommendation and cannot be verified'); END;

CREATE TRIGGER suggested_edges_update BEFORE UPDATE ON graph_edges
 WHEN (NEW.relationship_kind='suggested' AND (NEW.recommendation_id IS NULL OR NEW.confidence_status='verified'))
 OR (OLD.relationship_kind='suggested' AND NEW.relationship_kind!='suggested')
 BEGIN SELECT RAISE(ABORT,'Record observed relationships separately from suggestions'); END;
