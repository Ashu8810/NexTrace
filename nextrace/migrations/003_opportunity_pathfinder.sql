ALTER TABLE products ADD COLUMN category_id INTEGER REFERENCES product_categories(id);
ALTER TABLE orders ADD COLUMN seller_company_id INTEGER REFERENCES companies(id);
ALTER TABLE business_signals ADD COLUMN location_id INTEGER REFERENCES locations(id);
ALTER TABLE business_signals ADD COLUMN project_status VARCHAR NOT NULL DEFAULT 'unknown'
 CHECK (project_status IN ('unknown','planned','active','completed','withdrawn','cancelled','awarded'));
ALTER TABLE graph_edges ADD COLUMN relationship_kind VARCHAR NOT NULL DEFAULT 'observed'
 CHECK (relationship_kind IN ('observed','suggested'));
ALTER TABLE graph_edges ADD COLUMN recommendation_id INTEGER REFERENCES prospect_recommendations(id);
CREATE INDEX ix_orders_seller_company_id ON orders(seller_company_id);
CREATE INDEX ix_graph_edges_recommendation_id ON graph_edges(recommendation_id);
CREATE TRIGGER suggested_edges_insert BEFORE INSERT ON graph_edges
 WHEN NEW.relationship_kind='suggested' AND (NEW.recommendation_id IS NULL OR NEW.confidence_status='verified')
 BEGIN SELECT RAISE(ABORT,'Suggested edges require a recommendation and cannot be verified'); END;
CREATE TRIGGER suggested_edges_update BEFORE UPDATE ON graph_edges
 WHEN (NEW.relationship_kind='suggested' AND (NEW.recommendation_id IS NULL OR NEW.confidence_status='verified'))
 OR (OLD.relationship_kind='suggested' AND NEW.relationship_kind!='suggested')
 BEGIN SELECT RAISE(ABORT,'Record observed relationships separately from suggestions'); END;
