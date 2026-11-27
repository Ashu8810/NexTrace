"""Relational source of truth. Amounts are integer paise, timestamps are UTC."""
from datetime import datetime, timezone
from sqlalchemy import (Column, Integer, String, Text, Float, Boolean, ForeignKey,
                        CheckConstraint, UniqueConstraint, Index, JSON)
from sqlalchemy.orm import declarative_base

Base = declarative_base()

def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

class Source(Base):
    __tablename__ = 'sources'
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    kind = Column(String, nullable=False)
    reference = Column(String)
    independence_group = Column(String, nullable=False)
    reliability = Column(Float, nullable=False)
    status = Column(String, nullable=False, default='available')
    collected_at = Column(String, nullable=False, default=now)
    purpose = Column(String, nullable=False, default='Hackathon customer intelligence demonstration')
    __table_args__ = (CheckConstraint('reliability BETWEEN 0 AND 1'),
                     CheckConstraint("kind IN ('internal','public','synthetic')"),
                     CheckConstraint("status IN ('available','unreachable','retired')"))

class Entity(Base):
    """FK target for extensible evidence and graph references."""
    __tablename__ = 'entities'
    id = Column(Integer, primary_key=True)
    kind = Column(String, nullable=False, index=True)
    created_at = Column(String, nullable=False, default=now)

class Company(Base):
    __tablename__ = 'companies'
    id = Column(Integer, ForeignKey('entities.id'), primary_key=True)
    legal_name = Column(String, nullable=False)
    normalized_name = Column(String, nullable=False, index=True)
    industry = Column(String)
    description = Column(Text)
    website = Column(String)
    company_size = Column(String)
    status = Column(String, nullable=False, default='active')
    identity_confidence = Column(Float, nullable=False)
    verification_status = Column(String, nullable=False, default='synthetic')
    updated_at = Column(String, nullable=False, default=now)
    __table_args__ = (CheckConstraint('identity_confidence BETWEEN 0 AND 1'),)

class CompanyRecord(Base):
    __tablename__ = 'company_records'
    id = Column(Integer, ForeignKey('entities.id'), primary_key=True)
    source_id = Column(Integer, ForeignKey('sources.id'), nullable=False)
    external_key = Column(String, nullable=False)
    raw_name = Column(String)
    normalized_name = Column(String, index=True)
    raw_gstin = Column(String)
    gstin = Column(String, index=True)
    raw_email = Column(String)
    domain = Column(String, index=True)
    raw_phone = Column(String)
    phone = Column(String, index=True)
    raw_address = Column(String)
    pin_code = Column(String, index=True)
    observed_at = Column(String, nullable=False)
    imported_at = Column(String, nullable=False, default=now)
    __table_args__ = (UniqueConstraint('source_id','external_key'),)

class RecordLink(Base):
    __tablename__ = 'record_links'
    record_id = Column(Integer, ForeignKey('company_records.id'), primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    method = Column(String, nullable=False)
    explanation = Column(Text, nullable=False)
    decided_at = Column(String, nullable=False, default=now)
    confidence_status = Column(String, nullable=False, default='probable')
    __table_args__ = (CheckConstraint('confidence BETWEEN 0 AND 1'),
                     CheckConstraint("confidence_status IN ('verified','probable','uncertain','rejected')"))

class IdentityMatch(Base):
    __tablename__ = 'identity_matches'
    id = Column(Integer, primary_key=True)
    record_a = Column(Integer, ForeignKey('company_records.id'), nullable=False)
    record_b = Column(Integer, ForeignKey('company_records.id'), nullable=False)
    score = Column(Float, nullable=False)
    status = Column(String, nullable=False)
    reasons = Column(JSON, nullable=False)
    created_at = Column(String, nullable=False, default=now)
    reviewed_at = Column(String)
    __table_args__ = (UniqueConstraint('record_a','record_b'), CheckConstraint('record_a < record_b'),
                     CheckConstraint('score BETWEEN 0 AND 1'),
                     CheckConstraint("status IN ('accepted','rejected','needs_review','suggested')"))

class Identifier(Base):
    __tablename__ = 'company_identifiers'
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False, index=True)
    source_id = Column(Integer, ForeignKey('sources.id'), nullable=False)
    kind = Column(String, nullable=False)
    original_value = Column(String, nullable=False)
    normalized_value = Column(String, nullable=False, index=True)
    verified = Column(Boolean, nullable=False, default=False)
    first_seen = Column(String, nullable=False)
    last_seen = Column(String, nullable=False)

class Contact(Base):
    __tablename__ = 'contacts'
    id = Column(Integer, ForeignKey('entities.id'), primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id'), index=True)
    source_id = Column(Integer, ForeignKey('sources.id'), nullable=False)
    full_name = Column(String)
    designation = Column(String)
    work_email = Column(String, index=True)
    phone = Column(String, index=True)
    purpose = Column(String, nullable=False)
    retain_until = Column(String, nullable=False)
    confidence = Column(Float, nullable=False)
    __table_args__ = (CheckConstraint('confidence BETWEEN 0 AND 1'),)

class Location(Base):
    __tablename__ = 'locations'
    id = Column(Integer, ForeignKey('entities.id'), primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False, index=True)
    source_id = Column(Integer, ForeignKey('sources.id'), nullable=False)
    address_type = Column(String, nullable=False)
    address_line = Column(String)
    city = Column(String, index=True)
    district = Column(String, index=True)
    state = Column(String, index=True)
    country = Column(String, nullable=False, default='India')
    pin_code = Column(String, index=True)
    latitude = Column(Float)
    longitude = Column(Float)
    is_primary = Column(Boolean, nullable=False, default=False)
    confidence = Column(Float, nullable=False)
    observed_at = Column(String, nullable=False)
    __table_args__ = (CheckConstraint('confidence BETWEEN 0 AND 1'),
                     CheckConstraint('pin_code IS NULL OR (length(pin_code)=6 AND pin_code NOT GLOB \'*[^0-9]*\')'),
                     Index('one_primary_location','company_id', unique=True, sqlite_where=(is_primary == True)))

class Product(Base):
    __tablename__ = 'products'
    id = Column(Integer, ForeignKey('entities.id'), primary_key=True)
    sku = Column(String, nullable=False, unique=True)
    name = Column(String, nullable=False)
    category = Column(String, nullable=False, index=True)
    category_id = Column(Integer, ForeignKey('product_categories.id'))
    subcategory = Column(String)
    brand = Column(String)
    description = Column(Text)
    specifications = Column(JSON, nullable=False)
    hsn_code = Column(String)
    unit_price_paise = Column(Integer, nullable=False)
    stock_status = Column(String, nullable=False, default='in_stock')
    __table_args__ = (CheckConstraint('unit_price_paise >= 0'),)

class Order(Base):
    __tablename__ = 'orders'
    id = Column(Integer, ForeignKey('entities.id'), primary_key=True)
    record_id = Column(Integer, ForeignKey('company_records.id'), nullable=False)
    seller_company_id = Column(Integer, ForeignKey('companies.id'), index=True)
    source_id = Column(Integer, ForeignKey('sources.id'), nullable=False)
    external_key = Column(String, nullable=False)
    order_number = Column(String, nullable=False)
    invoice_gstin = Column(String)
    billing_location_id = Column(Integer, ForeignKey('locations.id'))
    shipping_location_id = Column(Integer, ForeignKey('locations.id'))
    order_date = Column(String, nullable=False, index=True)
    observed_at = Column(String, nullable=False)
    status = Column(String, nullable=False)
    total_paise = Column(Integer, nullable=False)
    currency = Column(String, nullable=False, default='INR')
    __table_args__ = (UniqueConstraint('source_id','external_key'), CheckConstraint('total_paise >= 0'),
                     CheckConstraint("status IN ('paid','fulfilled','cancelled','draft')"))

class OrderItem(Base):
    __tablename__ = 'order_items'
    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey('orders.id'), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    line_number = Column(Integer, nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price_paise = Column(Integer, nullable=False)
    discount_paise = Column(Integer, nullable=False, default=0)
    subtotal_paise = Column(Integer, nullable=False)
    __table_args__ = (UniqueConstraint('order_id','line_number'), CheckConstraint('quantity > 0'),
                     CheckConstraint('unit_price_paise >= 0 AND discount_paise >= 0'),
                     CheckConstraint('subtotal_paise = quantity * unit_price_paise - discount_paise AND subtotal_paise >= 0'))

class WebSession(Base):
    __tablename__ = 'sessions'
    id = Column(Integer, ForeignKey('entities.id'), primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id'), index=True)
    contact_id = Column(Integer, ForeignKey('contacts.id', ondelete='SET NULL'))
    source_id = Column(Integer, ForeignKey('sources.id'), nullable=False)
    external_key = Column(String, nullable=False)
    domain = Column(String)
    device_identifier = Column(String)
    source_ip = Column(String)
    device_type = Column(String)
    user_agent = Column(String)
    started_at = Column(String, nullable=False)
    ended_at = Column(String, nullable=False)
    resolution_status = Column(String, nullable=False, default='unresolved')
    resolution_reason = Column(Text)
    confidence = Column(Float, nullable=False, default=0)
    purpose = Column(String, nullable=False, default='Synthetic buying-interest demonstration')
    retain_until = Column(String, nullable=False)
    __table_args__ = (UniqueConstraint('source_id','external_key'), CheckConstraint('ended_at >= started_at'),
                     CheckConstraint('confidence BETWEEN 0 AND 1'),
                     CheckConstraint("(company_id IS NULL AND resolution_status='unresolved') OR (company_id IS NOT NULL AND resolution_status='resolved' AND resolution_reason IS NOT NULL)"))

class ActivityEvent(Base):
    __tablename__ = 'activity_events'
    id = Column(Integer, ForeignKey('entities.id'), primary_key=True)
    session_id = Column(Integer, ForeignKey('sessions.id'), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey('products.id'))
    external_key = Column(String, nullable=False)
    event_type = Column(String, nullable=False)
    search_query = Column(String)
    event_time = Column(String, nullable=False, index=True)
    details = Column(JSON, nullable=False, default=dict)
    __table_args__ = (UniqueConstraint('session_id','external_key'),
                     CheckConstraint("event_type IN ('view','search','enquiry','add_to_cart','download','quote_request')"))

class BusinessSignal(Base):
    __tablename__ = 'business_signals'
    id = Column(Integer, ForeignKey('entities.id'), primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id'), index=True)
    source_id = Column(Integer, ForeignKey('sources.id'), nullable=False)
    external_key = Column(String, nullable=False)
    signal_type = Column(String, nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String, nullable=False)
    source_url = Column(String, nullable=False)
    published_at = Column(String, nullable=False)
    discovered_at = Column(String, nullable=False)
    last_seen = Column(String, nullable=False)
    confidence = Column(Float, nullable=False)
    relevance = Column(Float, nullable=False)
    status = Column(String, nullable=False, default='active')
    expires_at = Column(String)
    location_id = Column(Integer, ForeignKey('locations.id'))
    project_status = Column(String, nullable=False, default='unknown')
    __table_args__ = (CheckConstraint("project_status IN ('unknown','planned','active','completed','withdrawn','cancelled','awarded')"),
                     Index('ix_signals_company_type_date','company_id','signal_type','published_at'),
                     Index('ix_signals_expiry','expires_at'),UniqueConstraint('source_id','external_key'),
                     CheckConstraint('confidence BETWEEN 0 AND 1 AND relevance BETWEEN 0 AND 1'),
                     CheckConstraint("status IN ('active','conflicting','expired')"))

class Evidence(Base):
    __tablename__ = 'evidence'
    id = Column(Integer, primary_key=True)
    entity_id = Column(Integer, ForeignKey('entities.id', ondelete='CASCADE'), nullable=False, index=True)
    source_id = Column(Integer, ForeignKey('sources.id'), nullable=False)
    attribute_name = Column(String, nullable=False)
    observed_value = Column(String, nullable=False)
    supporting_text = Column(Text, nullable=False)
    confidence = Column(Float, nullable=False)
    verification_status = Column(String, nullable=False, default='synthetic')
    observed_at = Column(String, nullable=False)
    first_seen = Column(String, nullable=False)
    last_seen = Column(String, nullable=False)
    __table_args__ = (CheckConstraint('confidence BETWEEN 0 AND 1'), CheckConstraint('last_seen >= first_seen'))

class GraphEdge(Base):
    __tablename__ = 'graph_edges'
    id = Column(Integer, primary_key=True)
    source_entity_id = Column(Integer, ForeignKey('entities.id', ondelete='CASCADE'), nullable=False, index=True)
    target_entity_id = Column(Integer, ForeignKey('entities.id', ondelete='CASCADE'), nullable=False, index=True)
    relationship_type = Column(String, nullable=False)
    evidence_id = Column(Integer, ForeignKey('evidence.id', ondelete='CASCADE'), nullable=False)
    confidence = Column(Float, nullable=False)
    first_seen = Column(String, nullable=False)
    last_seen = Column(String, nullable=False)
    valid_to = Column(String)
    status = Column(String, nullable=False, default='active')
    confidence_status = Column(String, nullable=False, default='probable')
    relationship_kind = Column(String, nullable=False, default='observed')
    recommendation_id = Column(Integer, ForeignKey('prospect_recommendations.id'), index=True)
    __table_args__ = (CheckConstraint("relationship_kind IN ('observed','suggested')"),
                     CheckConstraint("relationship_kind!='suggested' OR (recommendation_id IS NOT NULL AND confidence_status!='verified')"),
                     Index('ix_graph_confidence_status','confidence_status','status'),
                     CheckConstraint("confidence_status IN ('verified','probable','uncertain','rejected')"),
                     UniqueConstraint('source_entity_id','target_entity_id','relationship_type','evidence_id'),
                     CheckConstraint('confidence BETWEEN 0 AND 1'), CheckConstraint('last_seen >= first_seen'))

class Opportunity(Base):
    __tablename__ = 'opportunities'
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    score = Column(Float, nullable=False)
    category = Column(String, nullable=False)
    confidence = Column(Float, nullable=False)
    reasons = Column(JSON, nullable=False)
    components = Column(JSON, nullable=False)
    generated_at = Column(String, nullable=False)
    as_of = Column(String, nullable=False)
    status = Column(String, nullable=False, default='inferred')
    is_product_gap = Column(Boolean, nullable=False, default=False)
    __table_args__ = (UniqueConstraint('company_id','product_id'), CheckConstraint('score BETWEEN 0 AND 100'),
                     CheckConstraint('confidence BETWEEN 0 AND 1'))

class OpportunityEvidence(Base):
    __tablename__ = 'opportunity_evidence'
    opportunity_id = Column(Integer, ForeignKey('opportunities.id', ondelete='CASCADE'), primary_key=True)
    evidence_id = Column(Integer, ForeignKey('evidence.id', ondelete='CASCADE'), primary_key=True)
    contribution = Column(Float, nullable=False)
    is_current = Column(Boolean, nullable=False, default=True)
    component = Column(String, nullable=False, default='legacy')
    explanation = Column(String, nullable=False)

class SalesAction(Base):
    __tablename__ = 'sales_actions'
    id = Column(Integer, primary_key=True)
    opportunity_id = Column(Integer, ForeignKey('opportunities.id', ondelete='CASCADE'), nullable=False, unique=True)
    action = Column(Text, nullable=False)
    status = Column(String, nullable=False, default='suggested')

class IngestionRun(Base):
    __tablename__ = 'ingestion_runs'
    id = Column(Integer, primary_key=True)
    source_id = Column(Integer, ForeignKey('sources.id'), nullable=False)
    started_at = Column(String, nullable=False, default=now)
    completed_at = Column(String)
    status = Column(String, nullable=False)
    processed = Column(Integer, nullable=False, default=0)
    error = Column(Text)

class ChangeLog(Base):
    __tablename__ = 'change_log'
    id = Column(Integer, primary_key=True)
    entity_id = Column(Integer, ForeignKey('entities.id', ondelete='CASCADE'), nullable=False)
    field_name = Column(String, nullable=False)
    old_value = Column(JSON)
    new_value = Column(JSON)
    changed_at = Column(String, nullable=False, default=now)

class PrivacyRequest(Base):
    __tablename__ = 'privacy_requests'
    id = Column(Integer, primary_key=True)
    completed_at = Column(String, nullable=False, default=now)
    deleted_contacts = Column(Integer, nullable=False)
    redacted_sessions = Column(Integer, nullable=False)
    purpose = Column(String, nullable=False, default='Individual deletion request; no subject identifiers retained')


class ProjectRequirement(Base):
    """Versioned extracted requirements attached to existing project/tender signals."""
    __tablename__ = 'project_requirements'
    id = Column(Integer, ForeignKey('entities.id'), primary_key=True)
    signal_id = Column(Integer, ForeignKey('business_signals.id'), nullable=False, index=True)
    category = Column(String, nullable=False)
    requirement_text = Column(Text, nullable=False)
    extraction_method = Column(String, nullable=False)
    content_hash = Column(String, nullable=False)
    relevance = Column(Float, nullable=False)
    evidence_id = Column(Integer, ForeignKey('evidence.id'), nullable=False)
    valid_from = Column(String, nullable=False)
    valid_to = Column(String)
    __table_args__ = (UniqueConstraint('signal_id','category','content_hash'),
                     CheckConstraint('relevance BETWEEN 0 AND 1'))

class RequirementProductMatch(Base):
    __tablename__ = 'requirement_product_matches'
    id = Column(Integer, primary_key=True)
    requirement_id = Column(Integer, ForeignKey('project_requirements.id'), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False, index=True)
    relevance = Column(Float, nullable=False)
    explanation = Column(Text, nullable=False)
    evidence_id = Column(Integer, ForeignKey('evidence.id'), nullable=False)
    created_at = Column(String, nullable=False, default=now)
    __table_args__ = (UniqueConstraint('requirement_id','product_id'), CheckConstraint('relevance BETWEEN 0 AND 1'))

class IdentityMatchEvidence(Base):
    __tablename__ = 'identity_match_evidence'
    match_id = Column(Integer, ForeignKey('identity_matches.id'), primary_key=True)
    evidence_id = Column(Integer, ForeignKey('evidence.id', ondelete='CASCADE'), primary_key=True)

class OpportunityRevision(Base):
    """Append-only recommendation versions, including reasons, evidence and actions."""
    __tablename__ = 'opportunity_revisions'
    id = Column(Integer, primary_key=True)
    opportunity_id = Column(Integer, ForeignKey('opportunities.id', ondelete='CASCADE'), nullable=False, index=True)
    as_of = Column(String, nullable=False, index=True)
    recorded_at = Column(String, nullable=False, default=now)
    fingerprint = Column(String, nullable=False)
    payload = Column(JSON, nullable=False)
    __table_args__ = (UniqueConstraint('opportunity_id','fingerprint'),)


class CompanyRole(Base):
    __tablename__ = 'company_roles'
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False, index=True)
    role = Column(String, nullable=False)
    evidence_id = Column(Integer, ForeignKey('evidence.id'), nullable=False)
    confidence = Column(Float, nullable=False)
    last_verified = Column(String, nullable=False)
    __table_args__ = (UniqueConstraint('company_id','role','evidence_id'),
        CheckConstraint("role IN ('manufacturer','oem','supplier','distributor','dealer','system_integrator','industrial_service_provider','customer')"),
        CheckConstraint('confidence BETWEEN 0 AND 1'))

class CompanyCapability(Base):
    __tablename__ = 'company_capabilities'
    id = Column(Integer, ForeignKey('entities.id'), primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False, index=True)
    kind = Column(String, nullable=False)
    name = Column(String, nullable=False)
    details = Column(Text)
    evidence_id = Column(Integer, ForeignKey('evidence.id'), nullable=False)
    confidence = Column(Float, nullable=False)
    state = Column(String, nullable=False, default='supported')
    last_verified = Column(String, nullable=False)
    __table_args__ = (UniqueConstraint('company_id','kind','name','evidence_id'),
        CheckConstraint("kind IN ('specialisation','technical','manufacturing','service','coverage','certification','experience')"),
        CheckConstraint("state IN ('supported','denied','conflicting','unknown')"),CheckConstraint('confidence BETWEEN 0 AND 1'))

class CompanyOffering(Base):
    __tablename__ = 'company_offerings'
    company_id = Column(Integer, ForeignKey('companies.id'), primary_key=True)
    product_id = Column(Integer, ForeignKey('products.id'), primary_key=True)
    evidence_id = Column(Integer, ForeignKey('evidence.id'), nullable=False)
    last_verified = Column(String, nullable=False)

class ProductCategory(Base):
    __tablename__ = 'product_categories'
    id = Column(Integer, ForeignKey('entities.id'), primary_key=True)
    name = Column(String, nullable=False, unique=True)

class ProspectRequest(Base):
    __tablename__ = 'prospect_requests'
    id = Column(Integer, ForeignKey('entities.id'), primary_key=True)
    requesting_company_id = Column(Integer, ForeignKey('companies.id'), nullable=False, index=True)
    external_key = Column(String, nullable=False)
    objective = Column(Text, nullable=False)
    target_industries = Column(JSON, nullable=False)
    target_regions = Column(JSON, nullable=False)
    product_categories = Column(JSON, nullable=False)
    desired_profiles = Column(JSON, nullable=False)
    required_criteria = Column(JSON, nullable=False)
    excluded_criteria = Column(JSON, nullable=False)
    search_filters = Column(JSON, nullable=False)
    created_at = Column(String, nullable=False, default=now)
    __table_args__ = (UniqueConstraint('requesting_company_id','external_key'),)

class ProspectRequestProduct(Base):
    __tablename__ = 'prospect_request_products'
    request_id = Column(Integer, ForeignKey('prospect_requests.id'), primary_key=True)
    product_id = Column(Integer, ForeignKey('products.id'), primary_key=True)

class ProspectRequestCompany(Base):
    __tablename__ = 'prospect_request_companies'
    request_id = Column(Integer, ForeignKey('prospect_requests.id'), primary_key=True)
    company_id = Column(Integer, ForeignKey('companies.id'), primary_key=True)
    purpose = Column(String, primary_key=True)
    __table_args__ = (CheckConstraint("purpose IN ('excluded','reference_customer')"),)

class ProspectEvaluation(Base):
    __tablename__ = 'prospect_evaluations'
    id = Column(Integer, primary_key=True)
    request_id = Column(Integer, ForeignKey('prospect_requests.id'), nullable=False, index=True)
    evaluation_key = Column(String, nullable=False)
    evaluated_at = Column(String, nullable=False, default=now)
    as_of = Column(String, nullable=False)
    scoring_method = Column(String, nullable=False)
    weights = Column(JSON, nullable=False)
    freshness_policy = Column(JSON, nullable=False)
    request_snapshot = Column(JSON, nullable=False)
    exclusions = Column(JSON, nullable=False)
    __table_args__ = (UniqueConstraint('request_id','evaluation_key'),)

class ProspectRecommendation(Base):
    __tablename__ = 'prospect_recommendations'
    id = Column(Integer, ForeignKey('entities.id'), primary_key=True)
    evaluation_id = Column(Integer, ForeignKey('prospect_evaluations.id'), nullable=False, index=True)
    company_id = Column(Integer, ForeignKey('companies.id'), nullable=False, index=True)
    rank = Column(Integer, nullable=False)
    score = Column(Float, nullable=False)
    factors = Column(JSON, nullable=False)
    strengths = Column(JSON, nullable=False)
    limitations = Column(JSON, nullable=False)
    missing_information = Column(JSON, nullable=False)
    explanation = Column(Text, nullable=False)
    business_potential = Column(JSON)
    confidence = Column(Float, nullable=False)
    freshness = Column(JSON, nullable=False)
    __table_args__ = (UniqueConstraint('evaluation_id','company_id'),UniqueConstraint('evaluation_id','rank'),
        CheckConstraint('rank > 0 AND score BETWEEN 0 AND 100 AND confidence BETWEEN 0 AND 1'))

class ProspectRecommendationEvidence(Base):
    __tablename__ = 'prospect_recommendation_evidence'
    recommendation_id = Column(Integer, ForeignKey('prospect_recommendations.id'), primary_key=True)
    evidence_id = Column(Integer, ForeignKey('evidence.id'), primary_key=True)
    factor = Column(String, primary_key=True)
