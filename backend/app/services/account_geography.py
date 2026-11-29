"""Geography of permitted account entities; never invent locations for records."""
from collections import defaultdict
from fastapi import HTTPException
from sqlalchemy import or_
from nextrace import models as m
from nextrace.freshness import signal_state
from ..schemas import territory as t
from .territory_service import bounded,location_place,map_asset,NOTES
from .graph_projection import GraphProjection


def geography(context,scope):
    c=context;s=c.s
    locations=bounded(s,m.Location,1000,m.Location.company_id==c.id)
    marks=[t.GeographicLocation(**location_place(r).model_dump(),location_id=str(r.id),company_id=str(c.id),address_type=r.address_type,
        is_primary=r.is_primary,synthetic=c.company.verification_status=='synthetic') for r in locations]
    entities=[];observations=[];unavailable=0
    if scope!='locations':
        projection=GraphProjection(c)
        visible=set(projection.graph.nodes)
        company_ids={identifier for identifier,(kind,row) in projection.rows.items() if kind=='companies' and identifier in visible}
        explicit_locations={loc for identifier,(kind,row) in projection.rows.items() if identifier in visible
            for loc in ([row.shipping_location_id,row.billing_location_id] if kind=='orders' else [row.location_id] if kind=='business_signals' else []) if loc is not None}
        located=bounded(s,m.Location,1000,or_(m.Location.company_id.in_(company_ids),m.Location.id.in_(explicit_locations)))
        loc_by_id={r.id:r for r in located};by_company=defaultdict(list)
        for row in located:by_company[row.company_id].append(location_place(row))
        def points(kind,row):
            if kind=='companies':return by_company[row.id],'Current company-location context'
            if kind=='locations':return [location_place(row)],'Stored location reference; not independently verified premises'
            if kind=='orders':
                location=loc_by_id.get(row.shipping_location_id) or loc_by_id.get(row.billing_location_id)
                return ([location_place(location)] if location else []),'Order shipping location, then billing; not a verified transaction site'
            if kind=='business_signals':
                location=loc_by_id.get(row.location_id)
                return ([location_place(location)] if location else by_company[row.company_id]),('Explicit signal location reference' if location else 'Associated company-location context, not a verified project site')
            return [],'No meaningful stored geographic association'
        for identifier,(kind,row) in projection.rows.items():
            if identifier not in visible:continue
            places,attribution=points(kind,row)
            places=[p for p in places if p.latitude is not None and p.longitude is not None]
            if not places:
                unavailable+=1
                continue
            cid=row.id if kind=='companies' else getattr(row,'company_id',None) or c.id
            title=getattr(row,'legal_name',None) or getattr(row,'title',None) or getattr(row,'order_number',None) or ('Location '+(getattr(row,'city',None) or 'Unknown'))
            entities.append(t.GeographicEntity(entity_id=str(identifier),entity_kind=kind,graph_node_id='entity:'+str(identifier),company_id=str(cid),label=title,places=places,attribution=attribution))
            if scope=='trajectory' and (kind=='orders' or kind=='business_signals' or kind=='locations'):
                occurred=getattr(row,'order_date',None) or getattr(row,'published_at',None) or row.observed_at
                if occurred>c.cutoff:continue
                status=signal_state(row,s.get(m.Source,row.source_id),c.cutoff)['effective_status'] if kind=='business_signals' else getattr(row,'status',None)
                observations.append(t.GeographicObservation(id=kind+':'+str(identifier),entity_id=str(identifier),kind=kind,title=title,occurred_at=occurred,
                    nature='structural' if kind=='locations' else 'observed',status=status,places=places,attribution=attribution,
                    evidence_ids=[str(x) for x in c.entity_refs(identifier)],account_section='purchases' if kind=='orders' else 'signals' if kind=='business_signals' else 'brief'))
        if scope=='trajectory':
            # Only persisted suggestions already admitted by the account projection.
            for edge in projection.edges.values():
                if edge.relationship_type!='SUGGESTED_CUSTOMER' or edge.recommendation is None:continue
                target=int(edge.target.split(':')[1]);places=by_company.get(target,[])
                observations.append(t.GeographicObservation(id=edge.id,entity_id=str(target),kind='stored_customer_suggestion',title='Stored suggested customer',
                    occurred_at=edge.recommendation.as_of,nature='inferred',status=edge.temporal_state,places=places,
                    attribution='Current associated company locations; stored evaluation, not predicted movement or future event.',
                    evidence_ids=[str(x) for x in c.refs(int(x) for x in edge.evidence_ids)],account_section='opportunities'))
        if len(observations)>1000:raise HTTPException(503,'Account geography exceeds supported observation budget')
    return t.AccountGeography(**{'as_of':c.time,'reference_mode':c.mode},company_id=str(c.id),scope=scope,locations=marks,
        entities=entities,observations=sorted(observations,key=lambda r:(str(r.occurred_at),r.id),reverse=True),unavailable_entity_count=unavailable,
        interpretation=NOTES,map_asset=map_asset())
