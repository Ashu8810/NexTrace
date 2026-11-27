-- Bind named parameters through SQLAlchemy text(), never interpolate user input.
-- :as_of is UTC ISO 8601, for example 2026-11-26T00:00:00+00:00.
PRAGMA foreign_keys = ON;

-- Account search. :normalized_name is normalize_name(user_input).
SELECT DISTINCT c.id, c.legal_name, c.industry, c.identity_confidence
FROM companies c
LEFT JOIN record_links l ON l.company_id=c.id
LEFT JOIN company_records r ON r.id=l.record_id
WHERE instr(c.normalized_name,:normalized_name)>0
   OR r.gstin=:gstin OR r.domain=:domain OR r.phone=:normalized_phone;

-- Territory. Aggregate orders before joining locations to avoid duplicated revenue.
WITH metrics AS (
 SELECT l.company_id,COUNT(*) order_count,SUM(o.total_paise) value_paise,MAX(o.order_date) last_purchase
 FROM orders o JOIN record_links l ON l.record_id=o.record_id
 WHERE o.status IN ('paid','fulfilled') AND o.order_date<=:as_of GROUP BY l.company_id
)
SELECT c.id,c.legal_name,c.industry,COALESCE(m.value_paise,0) value_paise,m.last_purchase
FROM companies c LEFT JOIN metrics m ON m.company_id=c.id
WHERE EXISTS (SELECT 1 FROM locations a WHERE a.company_id=c.id AND a.pin_code=:pin_code)
ORDER BY value_paise DESC,last_purchase DESC,c.id;

-- Lead discovery. Never ordered as of the supplied cutoff, with same-industry customers.
WITH customer_values AS (
 SELECT c.id,c.industry,SUM(o.total_paise) value_paise FROM companies c
 JOIN record_links l ON l.company_id=c.id JOIN orders o ON o.record_id=l.record_id
 WHERE o.status IN ('paid','fulfilled') AND o.order_date<=:as_of GROUP BY c.id
)
SELECT c.id,c.legal_name,v.id similar_customer_id,v.value_paise,b.title,b.source_url
FROM companies c JOIN customer_values v ON v.industry=c.industry
JOIN business_signals b ON b.company_id=c.id AND b.status='active'
WHERE NOT EXISTS (SELECT 1 FROM orders o JOIN record_links l ON l.record_id=o.record_id
                  WHERE l.company_id=c.id AND o.order_date<=:as_of)
  AND v.value_paise>=:high_value_threshold_paise
  AND b.published_at<=:as_of AND b.discovered_at<=:as_of
ORDER BY v.value_paise DESC;

-- Next need with full source trace. Score is a ranking measure.
SELECT c.legal_name,p.name,o.score,o.category,o.reasons,o.components,o.as_of,
       e.supporting_text,e.confidence,e.observed_at,e.last_seen,s.name source_name,s.reference,s.status source_status
FROM opportunities o JOIN companies c ON c.id=o.company_id JOIN products p ON p.id=o.product_id
JOIN opportunity_evidence oe ON oe.opportunity_id=o.id JOIN evidence e ON e.id=oe.evidence_id
JOIN sources s ON s.id=e.source_id
WHERE o.company_id=:company_id AND o.as_of=:as_of AND o.status='inferred' AND oe.is_current=1
ORDER BY o.score DESC,e.id;

-- Past and present, ordered by event time rather than ingestion time.
SELECT o.* FROM orders o JOIN record_links l ON l.record_id=o.record_id
WHERE l.company_id=:company_id AND o.order_date<=:as_of ORDER BY o.order_date DESC;

-- Conflicting and stale observations stay visible.
SELECT b.*,s.name,s.status source_status FROM business_signals b JOIN sources s ON s.id=b.source_id
WHERE b.company_id=:company_id ORDER BY b.published_at DESC;

-- Project-to-product intelligence. Python applies effective freshness and review state.
SELECT b.id signal_id,b.title,r.id requirement_id,r.category,p.sku,p.name,m.relevance,m.explanation,
       e.id evidence_id,e.supporting_text,s.name source_name,s.kind,s.reference
FROM business_signals b JOIN project_requirements r ON r.signal_id=b.id
JOIN requirement_product_matches m ON m.requirement_id=r.id
JOIN products p ON p.id=m.product_id JOIN evidence e ON e.id=m.evidence_id
JOIN sources s ON s.id=e.source_id
WHERE b.company_id=:company_id AND r.valid_from<=:as_of
AND (r.valid_to IS NULL OR r.valid_to>:as_of)
ORDER BY m.relevance DESC,p.id;

-- Current inferred product gaps. refresh_opportunities applies freshness before persistence.
SELECT o.*,p.name FROM opportunities o JOIN products p ON p.id=o.product_id
WHERE o.company_id=:company_id AND o.as_of=:as_of AND o.status='inferred' AND o.is_product_gap=1
ORDER BY o.score DESC;

-- Previous recommendation versions preserve evidence allocation and actions as JSON.
SELECT r.* FROM opportunity_revisions r JOIN opportunities o ON o.id=r.opportunity_id
WHERE o.company_id=:company_id AND r.as_of<=:as_of ORDER BY r.as_of,r.id;

-- Objective-specific prospect results and original supporting observations.
SELECT r.id recommendation_id,r.rank,r.score,c.legal_name,r.factors,r.confidence,
       r.missing_information,r.business_potential,v.as_of,v.scoring_method,q.objective,
       e.supporting_text,e.observed_at,e.last_seen,s.name source_name,s.kind source_kind
FROM prospect_recommendations r JOIN companies c ON c.id=r.company_id
JOIN prospect_evaluations v ON v.id=r.evaluation_id JOIN prospect_requests q ON q.id=v.request_id
JOIN prospect_recommendation_evidence x ON x.recommendation_id=r.id
JOIN evidence e ON e.id=x.evidence_id JOIN sources s ON s.id=e.source_id
WHERE v.id=:evaluation_id ORDER BY r.rank,x.factor,e.id;

-- Existing routes and suggested routes carry distinct relationship kinds.
SELECT g.source_entity_id,g.target_entity_id,g.relationship_type,g.relationship_kind,
       g.recommendation_id,g.confidence,g.confidence_status,g.evidence_id
FROM graph_edges g WHERE g.source_entity_id=:requesting_business_id AND g.status='active';

-- Supplier-specific purchases exclude sales received by other suppliers.
SELECT o.*,l.company_id customer_id FROM orders o JOIN record_links l ON l.record_id=o.record_id
WHERE o.seller_company_id=:requesting_business_id AND o.order_date<=:as_of;
