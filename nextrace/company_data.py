"""Evidence-backed company roles, capabilities, catalogue and business relationships."""
from sqlalchemy import select
from .models import *
from .db import add_entity
from .freshness import utc

ROLES={'manufacturer','oem','supplier','distributor','dealer','system_integrator','industrial_service_provider','customer'}
BUSINESS_RELATIONSHIPS={'CUSTOMER_OF','SUPPLIER_TO','DISTRIBUTOR_FOR','DEALER_FOR','OEM_FOR','MANUFACTURER_FOR','SYSTEM_INTEGRATOR_FOR'}


def company_evidence(s,company_id,evidence_id):
    if s.get(Company,company_id) is None:
        raise ValueError('Unknown company')
    evidence=s.get(Evidence,evidence_id)
    if evidence is None:
        raise ValueError('Source evidence is required')
    return evidence


def add_role(s,company_id,role,evidence_id,confidence,last_verified):
    company_evidence(s,company_id,evidence_id)
    if role not in ROLES or not 0<=confidence<=1:
        raise ValueError('Unsupported role or confidence')
    utc(last_verified)
    row=s.scalar(select(CompanyRole).filter_by(company_id=company_id,role=role,evidence_id=evidence_id))
    if row is None:
        row=CompanyRole(company_id=company_id,role=role,evidence_id=evidence_id,confidence=confidence,last_verified=last_verified)
        s.add(row)
        s.flush()
    return row


def add_capability(s,company_id,kind,name,evidence_id,confidence,last_verified,details=None,state='supported'):
    company_evidence(s,company_id,evidence_id)
    if not name.strip() or not 0<=confidence<=1:
        raise ValueError('Capability name and bounded confidence are required')
    utc(last_verified)
    row=s.scalar(select(CompanyCapability).filter_by(company_id=company_id,kind=kind,name=name,evidence_id=evidence_id))
    if row is None:
        row=add_entity(s,CompanyCapability,company_id=company_id,kind=kind,name=name,evidence_id=evidence_id,
            confidence=confidence,last_verified=last_verified,details=details,state=state)
        add_edge(s,company_id,row.id,'COMPANY_HAS_CAPABILITY',evidence_id,confidence,last_verified)
    return row


def add_edge(s,a,b,relationship,evidence_id,confidence,observed_at,confidence_status='probable'):
    edge=s.scalar(select(GraphEdge).filter_by(source_entity_id=a,target_entity_id=b,
        relationship_type=relationship,evidence_id=evidence_id))
    if edge is None:
        edge=GraphEdge(source_entity_id=a,target_entity_id=b,relationship_type=relationship,evidence_id=evidence_id,
            confidence=confidence,confidence_status=confidence_status,first_seen=observed_at,last_seen=observed_at,
            relationship_kind='observed')
        s.add(edge)
        s.flush()
    return edge


def offer_product(s,company_id,product_id,evidence_id,last_verified):
    company_evidence(s,company_id,evidence_id)
    if s.get(Product,product_id) is None:
        raise ValueError('Unknown catalogue product')
    row=s.get(CompanyOffering,(company_id,product_id))
    if row is None:
        row=CompanyOffering(company_id=company_id,product_id=product_id,evidence_id=evidence_id,last_verified=last_verified)
        s.add(row)
        s.flush()
    add_edge(s,company_id,product_id,'OFFERS_PRODUCT',evidence_id,s.get(Evidence,evidence_id).confidence,last_verified)
    return row


def record_company_relationship(s,a,b,relationship,evidence_id,confidence,observed_at,confidence_status='probable'):
    company_evidence(s,a,evidence_id)
    if s.get(Company,b) is None or a==b or relationship not in BUSINESS_RELATIONSHIPS:
        raise ValueError('Two distinct companies and a supported business relationship are required')
    if confidence_status not in ('verified','probable','uncertain','rejected'):
        raise ValueError('Unsupported confidence state')
    return add_edge(s,a,b,relationship,evidence_id,confidence,observed_at,confidence_status)


def associate_project_company(s,company_id,signal_id,evidence_id,confidence,observed_at):
    company_evidence(s,company_id,evidence_id)
    signal=s.get(BusinessSignal,signal_id)
    if signal is None or signal.signal_type not in ('project','tender'):
        raise ValueError('A project or tender signal is required')
    return add_edge(s,company_id,signal_id,'COMPANY_ASSOCIATED_WITH_PROJECT',evidence_id,confidence,observed_at)


def catalogue_categories(s):
    """Backfill only the new FK column, preserving the original category text and product data."""
    for product in s.scalars(select(Product)):
        category=s.scalar(select(ProductCategory).where(ProductCategory.name==product.category))
        if category is None:
            category=add_entity(s,ProductCategory,name=product.category)
        if product.category_id is None:
            product.category_id=category.id
        evidence=s.scalar(select(Evidence).where(Evidence.entity_id==product.id).order_by(Evidence.id))
        if evidence:
            add_edge(s,product.id,category.id,'PRODUCT_IN_CATEGORY',evidence.id,evidence.confidence,evidence.observed_at)
    s.flush()
