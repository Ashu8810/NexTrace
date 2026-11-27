-- Applied under BEGIN IMMEDIATE. Existing values and identifiers remain intact.
ALTER TABLE business_signals ADD COLUMN expires_at VARCHAR;
ALTER TABLE record_links ADD COLUMN confidence_status VARCHAR NOT NULL DEFAULT 'probable'
 CHECK (confidence_status IN ('verified','probable','uncertain','rejected'));
ALTER TABLE graph_edges ADD COLUMN confidence_status VARCHAR NOT NULL DEFAULT 'probable'
 CHECK (confidence_status IN ('verified','probable','uncertain','rejected'));
ALTER TABLE opportunities ADD COLUMN is_product_gap BOOLEAN NOT NULL DEFAULT 0;
ALTER TABLE opportunity_evidence ADD COLUMN is_current BOOLEAN NOT NULL DEFAULT 1;
ALTER TABLE opportunity_evidence ADD COLUMN component VARCHAR NOT NULL DEFAULT 'legacy';
CREATE INDEX ix_signals_company_type_date ON business_signals(company_id,signal_type,published_at);
CREATE INDEX ix_signals_expiry ON business_signals(expires_at);
CREATE INDEX ix_graph_confidence_status ON graph_edges(confidence_status,status);
