"""Original-engine execution isolation and bounded, authoritative public context."""
from collections import defaultdict, OrderedDict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlencode
from uuid import uuid4
from fastapi import HTTPException
from sqlalchemy import select, func, cast, LargeBinary
from sqlalchemy.orm import load_only
from nextrace import models as m, pathfinder
from .. import PROJECT_ROOT
from ..schemas import pathfinder as p
from ..schemas.territory import TerritoryQuery, Choice
from ..schemas.leads import LeadProduct, LeadSignal, LeadRequirement
from .territory_service import TerritoryData, bounded, norm
from .account_context import AccountContext
from .pathfinder_worker import identity, evidence_fingerprints, public_scope

NOTES = [
    'Original objective_rules_v1 heuristic ranks, not purchase probabilities. One free-text objective refines project keyword overlap; no separate expansion algorithm exists.',
    'The protected engine excludes ANY prior order from this supplier, including draft/cancelled or uncertain links, and ANY unresolved-seller order. Stricter paid/fulfilled transaction labels are shown separately. Absence is not proof of a new customer.',
    'Supplier choice controls catalogue, exclusions and reference customers. Recorded supplier capabilities are profile context; required capabilities describe desired CANDIDATE capabilities.',
    'Scores are weighted means over known applicable factors. Missing factors stay null. Confidence combines identity, evidence coverage and source reliability; it is not conversion likelihood. Legacy Next-Need scores are a different, supplier-unattributed method.',
    'Industry and region targets are engine preference factors, not hard eligibility constraints. Optional result geography filters the ranked pool without rescoring or changing original ranks.',
    'Product/category choices use the original engine restriction: explicit products must be inside selected categories. Category matches are inferred possibilities, never technical approval.',
    'Original engine event-time semantics are preserved, including its event cutoff without an additional session-start condition. Latest identity, catalogue, lifecycle and location knowledge is not full historical reconstruction.',
    'Live results are computed now against the selected cutoff in an isolated SQLite backup. Temporary recommendations/graph/evidence are not authoritative records and are not written back.',
    'Only selected detail resolves authoritative, focal-account evidence identities. Reference-customer private purchases and temporary derived evidence are unavailable. Reasons are evaluation output, not original source observations.',
    'Session results expire after 15 minutes, eviction (maximum eight results per app) or restart. The frontend keeps at most three session summaries. Changing inputs does not recompute until submitted.',
    'The engine returns at most 100 ranked rows before result filtering/limit; this is not a complete pre-limit eligible-company count. Explicit exclusions omit some engine skips such as below-minimum-score candidates.',
]


def reference(settings, explicit):
    value=explicit or (datetime.fromisoformat(settings.reference_time) if settings.reference_time else datetime.now(timezone.utc))
    value=value.astimezone(timezone.utc).replace(microsecond=0)
    if not 1990<=value.year<=2100: raise HTTPException(422,'Use a reference between 1990 and 2100 UTC')
    return value,'explicit' if explicit else 'configured' if settings.reference_time else 'current'


class EvaluationRuntime:
    def __init__(self):
        self.slots=threading.BoundedSemaphore(2); self.lock=threading.Lock(); self.results=OrderedDict()

    def remember(self, entry):
        token=uuid4().hex
        with self.lock:
            self.results[token]=(time.monotonic(),entry)
            while len(self.results)>8: self.results.popitem(last=False)
        return token

    def retrieve(self, token):
        with self.lock:
            row=self.results.get(token)
            if not row or time.monotonic()-row[0]>900:
                self.results.pop(token,None);raise HTTPException(404,'Session evaluation expired or unavailable; run a new evaluation')
            return row[1]


def isolated(runtime, source, body, cutoff):
    if not runtime.slots.acquire(blocking=False): raise HTTPException(503,'Two evaluations are already running; try again shortly')
    try:
        with tempfile.TemporaryDirectory(prefix='nextrace-evaluation-') as folder:
            target=Path(folder)/'evaluation.sqlite'
            environment=dict(os.environ)
            environment['PYTHONPATH']=os.pathsep.join([str(PROJECT_ROOT/'backend'),str(PROJECT_ROOT)])
            try:
                result=subprocess.run([sys.executable,'-m','app.services.pathfinder_worker'],
                    input=json.dumps({'source':str(source.resolve()),'destination':str(target.resolve()),'body':body,'reference':cutoff}),
                    text=True,capture_output=True,timeout=45,cwd=PROJECT_ROOT,env=environment,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            except (subprocess.TimeoutExpired,OSError): raise HTTPException(503,'Evaluation unavailable or exceeded its 45-second execution budget') from None
            if result.returncode or len(result.stdout.encode())>4_000_000: raise HTTPException(503,'Isolated evaluation failed or exceeded its work budget')
            try: return json.loads(result.stdout)
            except ValueError: raise HTTPException(503,'Evaluation returned an unavailable result') from None
    finally: runtime.slots.release()


class PathfinderRead:
    def __init__(self, session, when, mode, supplier_id=None):
        self.s,self.when,self.mode=session,when,mode
        self.d=TerritoryData(session,TerritoryQuery(supplier_id=supplier_id),when,mode)
        self.meta=self.d.metadata()
        self.capabilities=bounded(session,m.CompanyCapability,20000)
        self.offers=defaultdict(set)
        for r in self.d.offerings:self.offers[r.company_id].add(r.product_id)
        self.orders=defaultdict(list);self.events=defaultdict(list);self.matches=defaultdict(list)
        for r in self.d.orders:self.orders[self.d.links[r.record_id]].append(r)
        for r in self.d.events:self.events[self.d.sessions[r.session_id].company_id].append(r)
        for r in self.d.matches:
            for cid in self.d.signal_owners[self.d.requirements[r.requirement_id].signal_id]:self.matches[cid].append(r)

    def business(self,cid):
        c=self.d.companies[cid]
        return p.PathfinderBusiness(id=str(cid),name=c.legal_name,industry=c.industry,hypothetical=False,
            products=[Choice(id=str(pid),label=self.d.products[pid].name,category=self.d.products[pid].category) for pid in sorted(self.offers[cid])],
            capabilities=[p.PathfinderCapability(name=r.name,kind=r.kind,state=r.state,confidence=r.confidence,last_verified=r.last_verified)
                for r in self.capabilities if r.company_id==cid][:50])

    def metadata(self):
        return p.PathfinderMetadata(as_of=self.when,reference_mode=self.mode,
            businesses=[self.business(cid) for cid in sorted(self.offers)],products=self.meta.products,
            categories=sorted({r.category for r in self.d.products.values()}),capabilities=sorted({r.name for r in self.capabilities}),
            industries=self.meta.industries,regions=sorted({x.name for x in self.meta.states+self.meta.cities}|{'South India'}),
            states=self.meta.states,cities=self.meta.cities,map_asset=self.meta.map_asset,method=pathfinder.METHOD,weights=pathfinder.DEFAULT_WEIGHTS,interpretation=NOTES)

    def validate(self,body):
        if body.mode=='existing':
            if not body.supplier_id or int(body.supplier_id) not in self.offers: raise HTTPException(422,'Select an actual catalogue supplier')
            if body.business_name or body.business_industry:raise HTTPException(422,'Custom business fields require hypothetical mode')
            catalogue=self.offers[int(body.supplier_id)]
        else:
            if body.supplier_id or not body.business_name:raise HTTPException(422,'A hypothetical business needs a name and no existing supplier identity')
            if body.business_industry and body.business_industry not in self.meta.industries:raise HTTPException(422,'Choose a recognized industry')
            catalogue=set(self.d.products)
        fields=[body.product_ids,body.categories,body.required_capabilities,body.target_industries,body.target_regions]
        if any(len(x)!=len(set(x)) for x in fields):raise HTTPException(422,'Selections must be unique')
        selected={int(x) for x in body.product_ids}
        categories={self.d.products[x].category for x in catalogue}
        if selected-catalogue or set(body.categories)-categories:raise HTTPException(422,'Choose products/categories from the selected catalogue')
        if body.categories and any(self.d.products[x].category not in body.categories for x in selected):raise HTTPException(422,'Explicit products must belong to the selected categories')
        if set(body.required_capabilities)-{r.name for r in self.capabilities}:raise HTTPException(422,'Choose recognized candidate capability criteria')
        if set(body.target_industries)-set(self.meta.industries) or set(body.target_regions)-set(self.metadata().regions):raise HTTPException(422,'Choose recognized industries and regions')
        states={x.id for x in self.meta.states};cities={x.id:x for x in self.meta.cities}
        if body.result_state_id and body.result_state_id not in states:raise HTTPException(422,'Unknown result state')
        if body.result_city_id and (body.result_city_id not in cities or body.result_state_id and cities[body.result_city_id].state_id!=body.result_state_id):raise HTTPException(422,'Choose a city within the result state')
        effective=selected or {x for x in catalogue if not body.categories or self.d.products[x].category in body.categories}
        if not effective or len(effective)>200:raise HTTPException(422,'Choose between one and 200 catalogue products')
        return sorted(effective)

    def candidate(self,row,weights,pids,supplier,href,formula_available):
        cid=int(row['company_id']);company=self.d.companies[cid]
        orders=self.orders[cid]; own=[o for o in orders if supplier is not None and o.seller_company_id==supplier]
        completed=[o for o in own if o.status in ('paid','fulfilled')]
        competing=[o for o in orders if o.seller_company_id is not None and o.seller_company_id!=supplier and o.status in ('paid','fulfilled')]
        unknown=[o for o in orders if o.seller_company_id is None]
        events=[e for e in self.events[cid] if e.product_id in pids];matches=[r for r in self.matches[cid] if r.product_id in pids]
        classes=['inferred_potential_customer']
        for present,name in [(completed,'completed_customer'),(own and not completed,'recorded_order_only'),(competing,'competitor_customer'),(unknown,'unknown_seller'),(events,'observed_engagement'),(matches,'applicable_requirements')]:
            if present:classes.append(name)
        products=[]
        for pid in sorted(pids):
            pe=sum(e.product_id==pid for e in events);pm=sum(r.product_id==pid for r in matches)
            po=sum(any(i.product_id==pid for i in self.d.items_by_order[o.id]) for o in completed)
            pc=sum(any(i.product_id==pid for i in self.d.items_by_order[o.id]) for o in competing)
            if pe or pm or po or pc:
                product=self.d.products[pid];products.append(LeadProduct(id=str(pid),name=product.name,category=product.category,event_count=pe,requirement_match_count=pm,completed_order_count=po,competitor_completed_order_count=pc))
        factors=row['factors'];denominator=sum(w for k,w in weights.items() if factors.get(k) is not None and w>0)
        parts=[p.PathfinderFactor(name=k,value=factors.get(k),weight=w,score_contribution=100*w*factors[k]/denominator if formula_available and factors.get(k) is not None and denominator else None) for k,w in weights.items() if k in pathfinder.DEFAULT_WEIGHTS]
        pin={'as_of':self.d.cutoff};account=f'/accounts/{cid}?'+urlencode(pin)
        target={**pin,'company_id':str(cid),'population':'all'}
        if len(pids)<=50:target['product_ids']=[str(x) for x in sorted(pids)]
        lead={**pin,'q':company.legal_name[:200],'population':'all'};geo={**pin}
        if supplier is not None:target['supplier_id']=str(supplier);lead['supplier_id']=str(supplier);lead['lead']=str(cid);geo['supplier_id']=str(supplier)
        return p.PathfinderCandidate(company_id=str(cid),name=company.legal_name,industry=company.industry,original_rank=row['rank'],score=row['score'],confidence=row['confidence'],
            factors=parts,explanation=row['explanation'][:2000],strengths=row['strengths'][:20],limitations=row['limitations'][:30],missing_information=row['missing_information'][:30],
            locations=self.d.presence[cid],classifications=classes,completed_customer_orders=len(completed),recorded_only_orders=len(own)-len(completed),
            competitor_completed_orders=len(competing),unknown_seller_orders=len(unknown),products=products,evidence_total=len(row['evidence']),inspection_href=href,
            navigation={'account':account,'graph':account+'&tab=graph','trajectory':account+'&tab=trajectory',
                'next_need':'/next-need?'+urlencode(target,doseq=True),'leads':'/leads?'+urlencode(lead),'territory':'/territory?'+urlencode(geo)})

    def evaluation(self,raw,body,pids,origin,identifier,elapsed=None,token=None):
        supplier=int(body.supplier_id) if body.mode=='existing' else None
        business=self.business(supplier) if supplier else p.PathfinderBusiness(id=None,name=body.business_name,industry=body.business_industry,hypothetical=True,
            products=[Choice(id=str(x),label=self.d.products[x].name,category=self.d.products[x].category) for x in pids],capabilities=[])
        prefix=f'/pathfinder/sessions/{token}' if origin=='session' else f'/pathfinder/evaluations/{identifier}'
        formula_available=raw['method']==pathfinder.METHOD
        rows=[self.candidate(r,raw['weights'],pids,supplier,prefix+'/companies/'+r['company_id'],formula_available) for r in raw['rows']]
        filtered=[r for r in rows if (not body.result_state_id or any(x.state_id==body.result_state_id for x in r.locations)) and (not body.result_city_id or any(x.city_id==body.result_city_id for x in r.locations))]
        return p.PathfinderEvaluation(id='session:'+token if token else str(identifier),origin=origin,as_of=self.when,executed_at=raw['executed_at'],
            recorded_after_reference=datetime.fromisoformat(raw['executed_at'])>self.when,reference_mode=self.mode if origin=='session' else 'stored',supplier=business,
            objective=body.objective,method=raw['method'],effective_product_ids=[str(x) for x in sorted(pids)],target_industries=body.target_industries,target_regions=body.target_regions,
            required_capabilities=body.required_capabilities,weights=raw['weights'],request_scope=raw['scope'],score_formula_available=formula_available,
            companies_in_dataset=len(self.d.companies),ranked_pool_count=len(rows),
            returned_count=min(len(filtered),body.limit),post_filter_excluded_count=len(rows)-len(filtered),
            exclusions=[p.PathfinderExclusion(company_id=str(e['company_id']),company_name=self.d.companies[e['company_id']].legal_name,reason=e['reason'][:500]) for e in raw['exclusions'] if e.get('company_id') in self.d.companies][:200],
            candidates=filtered[:body.limit],elapsed_ms=elapsed,interpretation=NOTES)

    def detail(self,evaluation,raw,cid):
        candidate=next((r for r in evaluation.candidates if r.company_id==str(cid)),None)
        if candidate is None:raise HTTPException(404,'Company is outside this evaluation result')
        record=next(r for r in raw['rows'] if r['company_id']==str(cid))
        for model,limit in [(m.Evidence,200000),(m.GraphEdge,500000),(m.IdentityMatch,100000),(m.OpportunityRevision,100000)]:
            if self.s.scalar(select(func.count()).select_from(model))>limit:raise HTTPException(503,'Selected opportunity exceeds the evidence work budget')
        size=func.length(cast(m.OpportunityRevision.payload,LargeBinary))
        largest,total=self.s.execute(select(func.max(size),func.sum(size)).join(m.Opportunity,m.Opportunity.id==m.OpportunityRevision.opportunity_id).where(m.Opportunity.company_id==cid)).one()
        if (largest or 0)>64000 or (total or 0)>2000000:raise HTTPException(503,'Selected account exceeds the revision payload budget')
        context=AccountContext(self.s,cid,self.when,self.mode)
        pids={int(x) for x in evaluation.effective_product_ids}
        original=list(self.s.scalars(select(m.Evidence).where(m.Evidence.id.in_([int(x) for x in record['evidence']]))))
        permitted={e.id for e in original if identity(e)==record['evidence'][str(e.id)] and (e.entity_id in context.owned_entities or e.entity_id in pids)}
        visible=set(context.refs(permitted));refs=lambda ids:[str(i) for i in sorted(visible&set(ids))]
        requirements=[]
        for match in self.matches[cid]:
            if match.product_id not in pids:continue
            req=self.d.requirements[match.requirement_id]
            requirements.append(LeadRequirement(id=str(req.id),signal_id=str(req.signal_id),product_id=str(match.product_id),category=req.category,
                reason=req.requirement_text[:600],relevance=match.relevance,evidence_ids=refs([req.evidence_id,match.evidence_id])))
        signals=[]
        for signal in self.d.signals:
            if cid not in self.d.signal_owners[signal.id]:continue
            row=self.s.get(m.BusinessSignal,signal.id);state=self.d.signal_states[signal.id]
            signals.append(LeadSignal(id=str(row.id),title=row.title[:300],category=row.category,published_at=row.published_at,
                effective_status=state['effective_status'],eligible=state['eligible'],confidence=row.confidence,source_status=state['source_status'],evidence_ids=refs(context.entity_refs(row.id))))
        sources={e.source_id for e in original if e.id in visible}
        return p.PathfinderDetail(evaluation_id=evaluation.id,origin=evaluation.origin,as_of=self.when,candidate=candidate,
            signals=signals[:50],requirements=requirements[:100],capabilities=[p.PathfinderCapability(name=r.name,kind=r.kind,state=r.state,confidence=r.confidence,last_verified=r.last_verified)
                for r in self.capabilities if r.company_id==cid and datetime.fromisoformat(r.last_verified)<=self.when and any(norm(x) in norm(r.name+' '+(r.details or '')) for x in evaluation.required_capabilities)][:50],
            sources=[p.PathfinderSource(id=str(r.id),name=r.name,kind=r.kind,status=r.status,reliability=r.reliability) for r in self.s.scalars(select(m.Source).where(m.Source.id.in_(sources)))],
            evidence_ids=[str(i) for i in sorted(visible)[:100]],unavailable_evidence_count=len(record['evidence'])-len(visible),omitted_evidence_count=max(0,len(visible)-100),
            review_action='Investigate the applicable project requirement and confirm current status and technical specifications.' if requirements else 'Review observed product interest and confirm procurement needs and technical specifications before outreach.',interpretation=NOTES)


def stored_raw(session,eid):
    sizes=[func.length(cast(column,LargeBinary)) for column in [m.ProspectEvaluation.request_snapshot,m.ProspectEvaluation.weights,m.ProspectEvaluation.exclusions,m.ProspectEvaluation.freshness_policy]]
    budget=session.scalar(select(sum(sizes)).where(m.ProspectEvaluation.id==eid))
    if budget and budget>64000:raise HTTPException(503,'Stored evaluation exceeds the snapshot byte budget')
    evaluation=session.get(m.ProspectEvaluation,eid)
    if evaluation is None:raise HTTPException(404,'Stored evaluation not found')
    snapshot=evaluation.request_snapshot
    supplier=int(snapshot['requesting_company_id']);pids={int(x) for x in snapshot.get('effective_product_ids',[])}
    body=p.PathfinderInput(supplier_id=str(supplier),objective=snapshot['objective'],target_industries=snapshot.get('target_industries',[]),
        target_regions=snapshot.get('target_regions',[]),required_capabilities=snapshot.get('required_criteria',[]),limit=50)
    rows=[]
    columns=[m.ProspectRecommendation.factors,m.ProspectRecommendation.strengths,m.ProspectRecommendation.limitations,m.ProspectRecommendation.missing_information,m.ProspectRecommendation.explanation]
    payload_size=session.scalar(select(func.sum(sum(func.length(cast(column,LargeBinary)) for column in columns))).where(m.ProspectRecommendation.evaluation_id==eid))
    if payload_size and payload_size>2000000:raise HTTPException(503,'Stored recommendations exceed the payload byte budget')
    recommendations=list(session.scalars(select(m.ProspectRecommendation).options(load_only(m.ProspectRecommendation.id,m.ProspectRecommendation.company_id,
        m.ProspectRecommendation.rank,m.ProspectRecommendation.score,m.ProspectRecommendation.confidence,m.ProspectRecommendation.factors,
        m.ProspectRecommendation.explanation,m.ProspectRecommendation.strengths,m.ProspectRecommendation.limitations,m.ProspectRecommendation.missing_information))
        .where(m.ProspectRecommendation.evaluation_id==eid).limit(101)))
    if len(recommendations)>100:raise HTTPException(503,'Stored recommendations exceed the result budget')
    support_count=0
    for row in recommendations:
        try:evidence=evidence_fingerprints(session,row.id)
        except ValueError:raise HTTPException(503,'Stored supporting evidence exceeds the work budget') from None
        support_count+=len(evidence)
        if support_count>15000:raise HTTPException(503,'Stored evaluation support exceeds the work budget')
        rows.append({'company_id':str(row.company_id),'rank':row.rank,'score':row.score,'confidence':row.confidence,'factors':row.factors,
            'explanation':row.explanation,'strengths':row.strengths,'limitations':row.limitations,'missing_information':row.missing_information,'evidence':evidence})
    raw={'executed_at':evaluation.evaluated_at,'method':evaluation.scoring_method,'weights':evaluation.weights,'exclusions':evaluation.exclusions,'rows':sorted(rows,key=lambda r:r['rank']),
        'scope':public_scope(evaluation.request_snapshot,evaluation.freshness_policy)}
    return evaluation,body,pids,raw
