"""Bounded observed product context and unchanged retained legacy intelligence."""
from collections import Counter, defaultdict
from datetime import datetime
from urllib.parse import urlencode
from fastapi import HTTPException
from sqlalchemy import LargeBinary, cast, func, select
from sqlalchemy.orm import load_only
from nextrace import models as m
from ..schemas import next_needs as n
from ..schemas.territory import TerritoryQuery, Choice
from ..schemas.leads import LeadSignal
from .territory_service import TerritoryData, bounded, money, norm
from .account_context import AccountContext
from .trajectory_context import date, number, reason_preview, components, state, LIMITS as TRAJECTORY_LIMITS
from .trajectory_opportunities import snapshot, evidence_ids, stored_action

CLASSIFICATIONS = ['repeat_purchase', 'product_gap', 'engagement', 'project_requirement', 'stored_recommendation',
                   'competitor_purchase', 'unattributed_purchase', 'insufficient_support']
NOTES = [
    'Products are unique; repeat purchases, engagement, requirements, gaps and retained inference counts overlap. Missing purchases alone never establish relevance.',
    'Only trusted canonical links and paid/fulfilled orders establish completed purchases. Supplier filtering is current catalogue scope, not proof of historical supply. Unknown sellers stay unattributed.',
    'Purchase intervals and quantities describe observed history, never an expected reorder date. Currency totals use exact matching line subtotals and stay separate.',
    'Engagement is observed, not confirmed demand or supplier-attributed browsing. Requirement matches follow original validity, freshness and endpoint-specific rejection policies; category fit remains inferred.',
    'Stored legacy product scores, components, confidence and actions remain supplier-unattributed. Low scores do not hide strong direct observations; no new numerical score or aggregate confidence is generated.',
    'Latest applicable retained snapshots use evaluation cutoff then recording time and ID. Later-recorded information is explicitly labelled; latest headers can be future-cutoff context, never newly generated forecasts.',
    'Scoring method identity is often not retained. Different snapshots are not assumed equivalent measurements; no score deltas or predictive trend lines are calculated.',
    'Historical reads use latest identity, catalogue, location and lifecycle knowledge. No full as-known-then reconstruction, stock promise, purchase probability or outreach is inferred.',
    'Lead links carry representable supplier/product/reference scope; when no supplier is selected they open broader discovery. Territory cannot represent a multi-product union.',
]
SPEC_KEYS = set('architecture axes channels control cpu current_a demo_variant diameter_mm digital_io feedback filament_mm imu inputs interface logic_v max_temperature_c mount output output_v outputs payload_kg peak_current_a ports power_w protocol ram_gb range_c range_mm rating reach_mm resolution_bits resolution_mp step_angle_deg step_deg supply_v synthetic torque_nm voltage_v'.split())


class NextNeedData:
    def __init__(self, session, query, reference, mode, company_id=None):
        self.s, self.q, self.time = session, query, reference
        self.cid = company_id if company_id is not None else int(query.company_id) if query.company_id else None
        if company_id and query.company_id and int(query.company_id) != company_id:
            raise HTTPException(422, 'Company filter must match the selected account')
        self.d = TerritoryData(session, TerritoryQuery(supplier_id=query.supplier_id), reference, mode)
        if self.cid is not None and self.cid not in self.d.companies: raise HTTPException(404, 'Company not found')
        self.supplier = int(query.supplier_id) if query.supplier_id else None
        catalogue = {r.product_id for r in self.d.offerings if r.company_id == self.supplier} if self.supplier else set(self.d.products)
        chosen = {int(x) for x in query.product_ids}
        categories = {self.d.products[p].category for p in catalogue}
        if len(chosen) != len(query.product_ids) or len(set(query.categories)) != len(query.categories):
            raise HTTPException(422, 'Product and category selections must be unique')
        if chosen-catalogue or set(query.categories)-categories:
            raise HTTPException(422, 'Choose products or categories in the selected catalogue')
        self.catalogue = catalogue
        self.pids = chosen | {p for p in catalogue if self.d.products[p].category in query.categories}
        if not query.product_ids and not query.categories: self.pids = catalogue
        if len(self.pids) > 200: raise HTTPException(503, 'Selection exceeds the 200-product work budget')
        company = self.d.companies.get(self.cid)
        self.scope = dict(**self.d.reference, company=n.NeedCompany(id=str(company.id), legal_name=company.legal_name, industry=company.industry) if company else None,
                          supplier_id=query.supplier_id, effective_product_ids=[str(p) for p in sorted(self.pids)])
        self.orders = defaultdict(list); self.events = defaultdict(list); self.matches = defaultdict(list)
        self.headers = {}; self.revisions = defaultdict(list); self.revision_rows = {}; self.actions = {}
        if self.cid is None: return
        for order in self.d.orders:
            if self.d.links[order.record_id] == self.cid:
                for pid in {i.product_id for i in self.d.items_by_order[order.id]}: self.orders[pid].append(order)
        for event in self.d.events:
            if self.d.sessions[event.session_id].company_id == self.cid and event.product_id in self.pids: self.events[event.product_id].append(event)
        self.event_types = dict(self.s.execute(select(m.ActivityEvent.id,m.ActivityEvent.event_type).join(m.WebSession,m.WebSession.id==m.ActivityEvent.session_id).where(
            m.WebSession.company_id==self.cid,func.julianday(m.WebSession.started_at)<=func.julianday(self.d.cutoff),
            func.julianday(m.ActivityEvent.event_time)<=func.julianday(self.d.cutoff)).limit(100001)).all())
        for match in self.d.matches:
            req = self.d.requirements[match.requirement_id]
            if self.cid in self.d.signal_owners[req.signal_id]: self.matches[match.product_id].append(match)
        self.header_rows = list(session.scalars(select(m.Opportunity).where(m.Opportunity.company_id==self.cid).limit(5001)))
        if len(self.header_rows)>5000: raise HTTPException(503,'Too many account opportunity headers')
        header_ids = {r.id for r in self.header_rows}
        owners = {r.id:r.product_id for r in self.header_rows}
        self.actions = {r.opportunity_id: r for r in bounded(session, m.SalesAction, 5000, m.SalesAction.opportunity_id.in_(header_ids))}
        for row in self.header_rows:
            if row.product_id in self.pids: self.headers[row.product_id] = self.header(row)
        revision_condition = m.OpportunityRevision.opportunity_id.in_(header_ids)
        size = func.length(cast(m.OpportunityRevision.payload,LargeBinary))
        largest,total = session.execute(select(func.max(size),func.sum(size)).where(revision_condition)).one()
        if (largest or 0)>TRAJECTORY_LIMITS.maximum_revision_payload_bytes or (total or 0)>TRAJECTORY_LIMITS.maximum_account_revision_payload_bytes:
            raise HTTPException(503,'Account next-need exceeds the existing revision payload budget')
        for row in bounded(session, m.OpportunityRevision, 20000, revision_condition):
            self.revision_rows[row.id] = row
            payload = snapshot(row); pid = payload.get('product_id')
            if type(payload.get('company_id')) is int and payload['company_id']!=self.cid: continue
            if query.recording_scope=='at_or_before_reference' and date(row.recorded_at)>self.time: continue
            # Missing historical product identity remains unavailable, never silently replaced.
            display_pid = pid if type(pid) is int else owners[row.opportunity_id]
            if display_pid not in self.pids: continue
            self.revisions[display_pid].append(self.revision(row))
        for rows in self.revisions.values(): rows.sort(key=lambda r: (r.evaluation_as_of, r.recorded_at, int(r.id)), reverse=True)

    def header(self, row):
        reasons, omitted = reason_preview(row.reasons)
        return n.NeedEvaluation(id=str(row.id), opportunity_id=str(row.id), origin='header', product_id=str(row.product_id),
            score=row.score, confidence=row.confidence, category=row.category, evaluation_as_of=row.as_of,
            generated_at=row.generated_at, recorded_at=None, recorded_after_reference=None,
            evaluation_state=state(row.as_of, self.d.cutoff, row.status), stored_status=row.status, scoring_method=None,
            components=components(row.components), reasons=reasons, reasons_omitted=omitted, action=stored_action(self.actions.get(row.id)))

    def revision(self, row):
        p = snapshot(row); reasons, omitted = reason_preview(p.get('reasons'))
        generated = p.get('generated_at')
        try: generated = date(generated) if generated else None
        except HTTPException: generated = None
        return n.NeedEvaluation(id=str(row.id), opportunity_id=str(row.opportunity_id), origin='revision',
            product_id=str(p['product_id']) if type(p.get('product_id')) is int else None,
            score=number(p.get('score'), 100), confidence=number(p.get('confidence')), category=p.get('category') if isinstance(p.get('category'), str) else None,
            evaluation_as_of=row.as_of, generated_at=generated, recorded_at=row.recorded_at,
            recorded_after_reference=date(row.recorded_at)>self.time, evaluation_state=state(row.as_of, self.d.cutoff, p.get('status')),
            stored_status=p.get('status') if isinstance(p.get('status'), str) else None,
            scoring_method=p.get('scoring_method')[:100] if isinstance(p.get('scoring_method'), str) else None,
            components=components(p.get('components')), reasons=reasons, reasons_omitted=omitted, action=stored_action(p.get('action')))

    def metadata(self):
        return n.NextNeedMetadata(**self.scope, companies=[n.NeedCompany(id=str(c.id), legal_name=c.legal_name, industry=c.industry) for c in sorted(self.d.companies.values(), key=lambda c: (norm(c.legal_name), c.id))],
            suppliers=self.d.metadata().suppliers, products=[Choice(id=str(p.id), label=p.name, category=p.category) for p in self.d.products.values() if p.id in self.catalogue],
            categories=sorted({self.d.products[p].category for p in self.catalogue}), classifications=CLASSIFICATIONS, interpretation=NOTES)

    def latest(self, pid):
        applicable = [r for r in self.revisions[pid] if r.evaluation_as_of <= self.time and r.product_id==str(pid)]
        if applicable: return applicable[0]
        header = self.headers.get(pid)
        return header if header and header.evaluation_as_of <= self.time and (self.q.recording_scope=='all' or header.generated_at<=self.time) else None

    def product(self, pid):
        p = self.d.products[pid]; orders = self.orders[pid]
        completed = [r for r in orders if r.status in ('paid', 'fulfilled')]
        known = [r for r in completed if r.seller_company_id is not None]
        scoped = [r for r in completed if self.supplier is None or r.seller_company_id == self.supplier]
        others = [r for r in known if self.supplier is not None and r.seller_company_id != self.supplier]
        unknown = [r for r in completed if r.seller_company_id is None]
        events, matches, evaluation = self.events[pid], self.matches[pid], self.latest(pid)
        retained_support = bool(evaluation and evaluation.stored_status == 'inferred')
        supported = bool(scoped or others or unknown or events or matches or retained_support)
        gap = supported and not scoped and not unknown
        classes = []
        if scoped: classes.append('repeat_purchase')
        if gap: classes.append('product_gap')
        if events: classes.append('engagement')
        if matches: classes.append('project_requirement')
        if retained_support: classes.append('stored_recommendation')
        if others: classes.append('competitor_purchase')
        if unknown: classes.append('unattributed_purchase')
        if not supported: classes.append('insufficient_support')
        reasons = []
        if scoped: reasons.append(f'{len(scoped)} completed purchases in the selected attribution context; historical pattern only.')
        if others: reasons.append(f'{len(others)} completed purchases from other known suppliers; current catalogue ownership is separate.')
        if events: reasons.append(f'{len(events)} recorded product interactions; browsing is not confirmed demand.')
        if matches: reasons.append(f'{len(matches)} applicable requirement matches; inferred category fit requires technical confirmation.')
        if retained_support: reasons.append('An applicable retained legacy evaluation provides historical inference context; its original score is unchanged and supplier-unattributed.')
        if gap: reasons.append('No completed purchase in the selected attribution scope; relevance is supported independently, not by absence alone.')
        if unknown: reasons.append('Completed records with unknown sellers exist; do not claim the product was never purchased or absent from supplier history.')
        if not supported: reasons.append('Insufficient selected-product support. No recommendation or demand was generated.')
        dates = sorted(date(r.order_date) for r in scoped)
        intervals = [(b-a).total_seconds()/86400 for a, b in zip(dates, dates[1:])]
        amounts = {r.id: sum(i.subtotal_paise for i in self.d.items_by_order[r.id] if i.product_id==pid) for r in scoped}
        quantity = sum(i.quantity for r in scoped for i in self.d.items_by_order[r.id] if i.product_id==pid)
        action = self.review(classes, evaluation)
        pin = {'as_of': self.d.cutoff, 'reference_mode': self.d.reference['reference_mode']}
        account = f'/accounts/{self.cid}?'+urlencode(pin)
        target = {**pin, 'q': self.d.companies[self.cid].legal_name[:200], 'population': 'all'}
        if self.supplier:
            target.update(supplier_id=str(self.supplier),product_ids=str(pid))
            if self.cid!=self.supplier: target['lead']=str(self.cid)
        geo = {**pin, 'product_id': str(pid)}
        if self.supplier: geo['supplier_id'] = str(self.supplier)
        return n.NeedProduct(id=str(pid), name=p.name, sku=p.sku, category=p.category, classifications=classes, supported=supported, reasons=reasons,
            purchases=n.PurchaseContext(completed_order_count=len(scoped), quantity=str(quantity), last_completed_at=max(dates) if dates else None,
                intervals_days=[round(x,6) for x in intervals[-50:]], intervals_total=len(intervals), other_supplier_completed_count=len(others),
                unknown_seller_completed_count=len(unknown), recorded_only_order_count=sum(r.status not in ('paid','fulfilled') for r in orders),
                known_supplier_ids=[str(x) for x in sorted({r.seller_company_id for r in known})], purchase_totals=money(scoped, amounts)),
            engagement=n.EngagementContext(event_count=len(events), event_types=dict(Counter(self.event_types[r.id] for r in events)), last_event_at=max((date(r.event_time) for r in events), default=None)),
            applicable_requirement_count=len(matches), retained_revision_count=len(self.revisions[pid]),
            future_evaluation_count=sum(r.evaluation_as_of>self.time for r in self.revisions[pid])+int(bool(self.headers.get(pid) and self.headers[pid].evaluation_as_of>self.time)),
            latest_applicable_evaluation=evaluation, current_header=self.headers.get(pid), review_action=action,
            navigation=n.NeedNavigation(account=account, graph=account+'&tab=graph', trajectory=account+'&tab=trajectory&t_view=future', leads='/leads?'+urlencode(target), territory='/territory?'+urlencode(geo)))

    def review(self, classes, evaluation):
        if evaluation and evaluation.action:
            return n.ReviewAction(text=evaluation.action.action[:1200], origin='stored_recommendation', evaluation_state=evaluation.evaluation_state)
        action = 'Review the available information and confirm current product relevance before outreach.'
        if 'unattributed_purchase' in classes: action = 'Verify the recorded seller attribution and product application before proposing supplier-specific follow-up.'
        if 'engagement' in classes: action = 'Follow up on the recorded product interest; confirm the application and technical specifications.'
        if 'repeat_purchase' in classes: action = 'Check whether the historically purchased product is still needed; do not infer a reorder date.'
        if 'project_requirement' in classes: action = 'Review the applicable requirement and verify project status, technical suitability, quantity and budget.'
        return n.ReviewAction(text=action, origin='evidence_review_rule')

    def products(self, population=True):
        if self.cid is None: raise HTTPException(422, 'Select an existing company')
        rows = [self.product(pid) for pid in self.pids if not self.q.q or norm(self.q.q) in norm(self.d.products[pid].name+' '+self.d.products[pid].category)]
        return [r for r in rows if (self.q.classification=='all' or self.q.classification in r.classifications) and (not population or self.q.population=='all' or r.supported)]

    def overview(self):
        rows = self.products(False)
        count = lambda c: sum(c in r.classifications for r in rows)
        return n.NextNeedOverview(**self.scope, filters=self.q, metrics=n.NeedMetrics(products_considered=len(rows), products_with_support=sum(r.supported for r in rows),
            engaged_products=count('engagement'), requirement_matched_products=count('project_requirement'), previously_purchased_products=count('repeat_purchase'),
            product_gaps=count('product_gap'), retained_recommendation_products=count('stored_recommendation'),
            future_evaluation_products=sum(r.future_evaluation_count>0 for r in rows), insufficient_support_products=count('insufficient_support')), interpretation=NOTES)

    def page(self):
        rows = self.products()
        def key(r):
            name = (norm(r.name), int(r.id))
            if self.q.sort=='name': return name
            if self.q.sort=='recent_purchase': return (-(r.purchases.last_completed_at.timestamp() if r.purchases.last_completed_at else 0), *name)
            if self.q.sort=='stored_score': return (not bool(r.latest_applicable_evaluation and r.latest_applicable_evaluation.score is not None), -(r.latest_applicable_evaluation.score or 0) if r.latest_applicable_evaluation else 0, *name)
            return (not r.supported, not bool(r.applicable_requirement_count), not bool(r.engagement.event_count), not bool(r.purchases.completed_order_count), *name)
        rows.sort(key=key)
        return n.NextNeedPage(**self.scope, items=rows[(self.q.page-1)*self.q.page_size:self.q.page*self.q.page_size], total=len(rows), page=self.q.page,
                              page_size=self.q.page_size, total_pages=(len(rows)+self.q.page_size-1)//self.q.page_size)

    def detail(self, pid):
        product = next((r for r in self.products() if r.id==str(pid)), None)
        if not product: raise HTTPException(404, 'Product is outside the selected opportunity results')
        for model, limit in [(m.Evidence,200000),(m.GraphEdge,500000),(m.IdentityMatch,100000),(m.ProjectRequirement,20000)]:
            if self.s.scalar(select(func.count()).select_from(model))>limit: raise HTTPException(503,'Selected-product evidence exceeds the work budget')
        c = AccountContext(self.s, self.cid, self.time, self.d.reference['reference_mode'])
        # A legacy contribution link alone must not expose another buyer's history.
        permitted = {r.id for r in c.evidence_rows.values() if r.entity_id in c.owned_entities or r.entity_id==pid}
        refs = lambda ids: sorted(set(c.refs(ids)) & permitted)
        candidates = set()
        entity_ids = {r.id for r in self.events[pid]} | {r.id for r in self.orders[pid]}
        candidates.update(r.id for r in c.evidence_rows.values() if r.entity_id in entity_ids)
        owned_signal_ids = {r.id for r in self.d.signals if self.cid in self.d.signal_owners[r.id]}
        requirements = list(self.s.execute(select(m.ProjectRequirement,m.RequirementProductMatch)
            .join(m.RequirementProductMatch,m.RequirementProductMatch.requirement_id==m.ProjectRequirement.id)
            .where(m.ProjectRequirement.signal_id.in_(owned_signal_ids),m.RequirementProductMatch.product_id==pid,
                   func.julianday(m.ProjectRequirement.valid_from)<=func.julianday(self.d.cutoff)).limit(1001)))
        if len(requirements)>1000: raise HTTPException(503,'Too many selected-product requirement versions')
        matched_signal_ids = {req.signal_id for req,match in requirements}
        signal_ids = {r.id for r in self.d.signals if r.id in owned_signal_ids and (r.category==self.d.products[pid].category or r.id in matched_signal_ids)}
        edges = bounded(self.s,m.GraphEdge,20000,m.GraphEdge.evidence_id.in_([match.evidence_id for req,match in requirements]))
        matches = []
        active_ids = {r.id for r in self.matches[pid]}
        for req,match in requirements[:100]:
            related = [e for e in edges if e.evidence_id==match.evidence_id and (e.source_entity_id,e.target_entity_id) in [(req.id,pid),(req.signal_id,req.id)]]
            status = 'rejected' if any(e.confidence_status=='rejected' for e in related) else 'uncertain' if any(e.confidence_status=='uncertain' for e in related) else 'verified' if related and all(e.confidence_status=='verified' for e in related) else 'probable'
            ids = [req.evidence_id,match.evidence_id]; candidates.update(ids)
            matches.append(n.NeedRequirement(id=str(req.id),signal_id=str(req.signal_id),category=req.category,reason=req.requirement_text[:600],
                valid_from=req.valid_from,valid_to=req.valid_to,version_active=req.valid_to is None or date(req.valid_to)>self.time,
                eligible=match.id in active_ids,relationship_status=status,relevance=match.relevance,evidence_ids=[str(i) for i in refs(ids)]))
        public_signals = []
        for row in self.s.scalars(select(m.BusinessSignal).options(load_only(m.BusinessSignal.id,m.BusinessSignal.title,m.BusinessSignal.category,m.BusinessSignal.published_at,m.BusinessSignal.confidence)).where(m.BusinessSignal.id.in_(signal_ids)).limit(50)):
            ids = refs(c.entity_refs(row.id)); candidates.update(ids); fresh=self.d.signal_states[row.id]
            public_signals.append(LeadSignal(id=str(row.id),title=row.title[:300],category=row.category,published_at=row.published_at,
                effective_status=fresh['effective_status'],eligible=fresh['eligible'],confidence=row.confidence,source_status=fresh['source_status'],evidence_ids=[str(i) for i in ids]))
        revisions = self.revisions[pid]
        for record in revisions: candidates.update(evidence_ids(snapshot(self.revision_rows[int(record.id)])))
        header = self.headers.get(pid)
        if header: candidates.update(self.s.scalars(select(m.OpportunityEvidence.evidence_id).where(m.OpportunityEvidence.opportunity_id==int(header.id))))
        visible = refs(candidates)
        events = list(self.s.scalars(select(m.ActivityEvent).options(load_only(m.ActivityEvent.id,m.ActivityEvent.event_type,m.ActivityEvent.event_time)).where(
            m.ActivityEvent.id.in_([r.id for r in self.events[pid]])).order_by(m.ActivityEvent.event_time.desc(),m.ActivityEvent.id.desc()).limit(30)))
        rawspec = self.s.get(m.Product,pid).specifications
        specifications = {k: v[:300] if isinstance(v,str) else v for k,v in rawspec.items() if k in SPEC_KEYS and (v is None or type(v) in (str,int,float,bool))} if isinstance(rawspec,dict) else {}
        applicable = product.latest_applicable_evaluation
        return n.NextNeedDetail(**self.scope,product=product,specifications=specifications,
            current_catalogue_suppliers=[Choice(id=str(cid),label=self.d.companies[cid].legal_name) for cid in sorted({r.company_id for r in self.d.offerings if r.product_id==pid})],
            signals=public_signals,requirements=matches,events=[n.NeedEvent(id=str(r.id),event_type=r.event_type,occurred_at=r.event_time,evidence_ids=[str(i) for i in refs(c.entity_refs(r.id))]) for r in events],
            events_total=len(self.events[pid]),revisions=revisions[(self.q.revision_page-1)*self.q.revision_page_size:self.q.revision_page*self.q.revision_page_size],
            revisions_total=len(revisions),revision_page=self.q.revision_page,revision_page_size=self.q.revision_page_size,
            evidence_ids=[str(i) for i in visible[:100]],unavailable_evidence_count=len(candidates-set(visible)),omitted_evidence_count=max(0,len(visible)-100),
            stored_peer_component=applicable.components.peers if applicable else None,interpretation=NOTES)
