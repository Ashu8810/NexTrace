"""Read-only supplier catalogue discovery using existing bounded attribution rules."""
from collections import defaultdict
from datetime import datetime
from urllib.parse import urlencode
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import load_only
from nextrace import models as m
from ..schemas import leads as l
from ..schemas.territory import TerritoryQuery, Choice
from .territory_service import TerritoryData, bounded, money, norm
from .account_context import AccountContext

NOTES = [
    'Relevant means a completed selected-catalogue purchase from a known supplier, observed product engagement, applicable requirement match or a retained supplier-specific suggestion. Missing purchases alone never qualify a company.',
    'Completed customers require paid/fulfilled attributed orders. Relationship labels use all product history; matching-product counts and values are separately scoped. Labels overlap.',
    'Unknown sellers leave commercial relationships unconfirmed; they do not establish a new customer. Draft/cancelled orders are recorded context, not completed sales.',
    'Engagement is observed browsing, not confirmed demand or supplier-attributed traffic. Requirement matches are inferred category possibilities, not technical compatibility.',
    'Stored scores/confidence/rank are unchanged supplier-specific Pathfinder inference for the full retained request, not new scores for selected subsets. Evaluation cutoff and later recording time are separate.',
    'Legacy product opportunity scores are supplier-unattributed and are not lead ranks. Sparse/decayed factors explain their low classifications; no thresholds or scores are changed.',
    'Ordering uses evidence groups, then stable company name/ID. No new numerical lead score or aggregate confidence is generated.',
    'Dates use existing event/freshness semantics and latest stored identity/catalogue/location knowledge, not a full historical reconstruction. No evaluations are persisted.',
]
RELATIONSHIPS = ['completed_customer', 'recorded_order_only', 'competitor_customer', 'engagement',
                 'project_requirement', 'stored_suggestion', 'unconfirmed_customer', 'insufficient_evidence']


class LeadData:
    def __init__(self, session, query, reference, mode):
        self.q = query
        self.d = TerritoryData(session, TerritoryQuery(supplier_id=query.supplier_id, industry=query.industry,
            state_id=query.state_id, city_id=query.city_id, q=query.q), reference, mode)
        self.s = session
        self.supplier = int(query.supplier_id) if query.supplier_id else None
        catalogue = {r.product_id for r in self.d.offerings if r.company_id == self.supplier}
        selected = {int(x) for x in query.product_ids}
        available_categories = {self.d.products[p].category for p in catalogue}
        if len(selected) != len(query.product_ids) or len(set(query.categories)) != len(query.categories):
            raise HTTPException(422, 'Catalogue selections must be unique')
        if selected - catalogue or set(query.categories) - available_categories:
            raise HTTPException(422, 'Choose products and categories offered by the selected supplier')
        self.products = selected | {p for p in catalogue if self.d.products[p].category in query.categories}
        if not query.product_ids and not query.categories:
            self.products = catalogue
        if len(self.products) > 200:
            raise HTTPException(503, 'Lead selection exceeds the 200-product work budget')
        self.scope = dict(**self.d.reference, supplier_id=query.supplier_id,
                          effective_product_ids=[str(p) for p in sorted(self.products)])
        self.by_orders = defaultdict(list)
        for row in self.d.orders:
            self.by_orders[self.d.links[row.record_id]].append(row)
        self.by_events = defaultdict(list)
        for row in self.d.events:
            cid = self.d.sessions[row.session_id].company_id
            if cid and row.product_id in self.products:
                self.by_events[cid].append(row)
        self.by_matches = defaultdict(list)
        for row in self.d.matches:
            if row.product_id in self.products:
                for cid in self.d.signal_owners[self.d.requirements[row.requirement_id].signal_id]:
                    self.by_matches[cid].append(row)
        self.by_signals = defaultdict(list)
        categories = {self.d.products[p].category for p in self.products}
        match_signals = {self.d.requirements[r.requirement_id].signal_id for rows in self.by_matches.values() for r in rows}
        for row in self.d.signals:
            if row.category in categories or row.id in match_signals:
                for cid in self.d.signal_owners[row.id]:
                    self.by_signals[cid].append(row)
        # A recommendation has no product ID. Scope is the actual evaluation snapshot.
        self.by_scores = defaultdict(list)
        evaluation_ids = {r.evaluation_id for r in self.d.suggestions}
        evaluations = {r.id: r for r in bounded(session, m.ProspectEvaluation, 20000,
            m.ProspectEvaluation.id.in_(evaluation_ids))}
        for row in self.d.suggestions:
            e = evaluations[row.evaluation_id]
            snapshot = e.request_snapshot.get('effective_product_ids', [])
            matches = self.products & {p for p in snapshot if type(p) is int}
            if not matches:
                continue
            self.by_scores[row.company_id].append(l.StoredLeadScore(
                recommendation_id=str(row.id), request_id=str(e.request_id), evaluation_id=str(e.id),
                rank=row.rank, score=row.score, confidence=row.confidence, evaluated_as_of=e.as_of,
                recorded_at=e.evaluated_at, scoring_method=e.scoring_method,
                request_product_ids=[str(p) for p in snapshot if type(p) is int],
                matching_product_ids=[str(p) for p in sorted(matches)],
                qualification='Stored supplier-specific inference for the full request snapshot; not rescored for this selection.'))
        if any(len(rows) > 20 for rows in self.by_scores.values()):
            raise HTTPException(503, 'Lead results exceed the retained-score response budget')
        self.rows = {cid: self.summary(cid) for cid in self.d.visible_ids if cid != self.supplier}

    def require_supplier(self):
        if self.supplier is None:
            raise HTTPException(422, 'Select an actual catalogue supplier')

    def metadata(self):
        meta = self.d.metadata()
        catalogue = {r.product_id for r in self.d.offerings if r.company_id == self.supplier}
        return l.LeadMetadata(**self.scope, suppliers=meta.suppliers,
            products=[Choice(id=str(p.id), label=p.name, category=p.category) for p in self.d.products.values() if p.id in catalogue],
            categories=sorted({self.d.products[p].category for p in catalogue}), industries=meta.industries,
            states=meta.states, cities=meta.cities, relationships=RELATIONSHIPS, interpretation=NOTES)

    def summary(self, cid):
        company = self.d.companies[cid]
        orders = self.by_orders[cid]
        selected = [r for r in orders if r.seller_company_id == self.supplier]
        completed = [r for r in selected if r.status in ('paid', 'fulfilled')]
        competitor = [r for r in orders if r.seller_company_id is not None and r.seller_company_id != self.supplier and r.status in ('paid', 'fulfilled')]
        unknown = [r for r in orders if r.seller_company_id is None]
        matching = [r for r in completed if any(i.product_id in self.products for i in self.d.items_by_order[r.id])]
        competing_matches = [r for r in competitor if any(i.product_id in self.products for i in self.d.items_by_order[r.id])]
        events = self.by_events[cid]
        matches = self.by_matches[cid]
        scores = sorted(self.by_scores[cid], key=lambda r: (-r.score, int(r.recommendation_id)))
        classifications = []
        if completed: classifications.append('completed_customer')
        if selected and not completed: classifications.append('recorded_order_only')
        if competitor: classifications.append('competitor_customer')
        if unknown: classifications.append('unconfirmed_customer')
        if events: classifications.append('engagement')
        if matches: classifications.append('project_requirement')
        if scores: classifications.append('stored_suggestion')
        supported = bool(events or matches or scores or matching or competing_matches)
        if not supported: classifications.append('insufficient_evidence')
        relevance = 'supported' if supported else 'relationship_only' if orders else 'insufficient_evidence'
        reasons = []
        if matches: reasons.append(f'{len(matches)} applicable selected-product requirement matches; inferred category fit, confirm suitability.')
        if events: reasons.append(f'{len(events)} observed interactions with selected products; engagement is not confirmed demand.')
        if scores: reasons.append(f'{len(scores)} retained supplier-specific suggestions overlap this selection; scores keep their full request scope.')
        if matching: reasons.append(f'{len(matching)} completed selected-supplier orders include selected products.')
        if competing_matches: reasons.append(f'{len(competing_matches)} completed orders from other known suppliers include selected products; this does not exclude an existing relationship with the selected supplier.')
        if unknown: reasons.append(f'{len(unknown)} orders have an unknown seller; customer status remains unconfirmed for those orders.')
        if not supported: reasons.append('No selected-product engagement, applicable requirement, completed known-supplier purchase or retained matching suggestion. Do not treat missing purchases as qualification.')
        product_rows = []
        for pid in sorted(self.products):
            pe = sum(r.product_id == pid for r in events)
            pm = sum(r.product_id == pid for r in matches)
            po = sum(any(i.product_id == pid for i in self.d.items_by_order[r.id]) for r in matching)
            pc = sum(any(i.product_id == pid for i in self.d.items_by_order[r.id]) for r in competing_matches)
            if pe or pm or po or pc or any(str(pid) in r.matching_product_ids for r in scores):
                p = self.d.products[pid]
                product_rows.append(l.LeadProduct(id=str(pid), name=p.name, category=p.category,
                    event_count=pe, completed_order_count=po, competitor_completed_order_count=pc, requirement_match_count=pm))
        pin = {'as_of': self.d.cutoff, 'reference_mode': self.d.reference['reference_mode']}
        account = f'/accounts/{cid}?'+urlencode(pin)
        geo = {**pin, 'supplier_id': str(self.supplier)}
        for key in ('state_id', 'city_id', 'industry'):
            if value := getattr(self.q, key): geo[key] = value
        if len(self.products) == 1: geo['product_id'] = str(next(iter(self.products)))
        amounts = {r.id: sum(i.subtotal_paise for i in self.d.items_by_order[r.id] if i.product_id in self.products) for r in matching}
        return l.LeadSummary(company_id=str(cid), legal_name=company.legal_name, industry=company.industry,
            verification_status=company.verification_status, locations=[p for p in self.d.presence[cid] if self.d.geo_matches(p)],
            classifications=classifications, relevance=relevance, reasons=reasons, relevant_products=product_rows,
            event_count=len(events), eligible_signal_count=sum(self.d.signal_states[r.id]['eligible'] for r in self.by_signals[cid]),
            requirement_match_count=len(matches), selected_supplier_completed_orders=len(completed),
            competitor_completed_orders=len(competitor), unknown_seller_order_count=len(unknown),
            matching_completed_orders=len(matching), matching_competitor_orders=len(competing_matches), purchase_totals=money(matching, amounts), stored_scores=scores,
            navigation=l.LeadNavigation(account=account, graph=account+'&tab=graph', trajectory=account+'&tab=trajectory', territory='/territory?'+urlencode(geo)))

    def filtered(self, population=True):
        self.require_supplier()
        return [r for r in self.rows.values() if
            (self.q.relationship == 'all' or self.q.relationship in r.classifications) and
            (not population or self.q.population == 'all' or r.relevance == 'supported')]

    def overview(self):
        rows = self.filtered(False)
        count = lambda value: sum(value in r.classifications for r in rows)
        return l.LeadOverview(**self.scope, filters=self.q, metrics=l.LeadMetrics(companies_considered=len(rows),
            relevant_companies=sum(r.relevance == 'supported' for r in rows),
            relationship_only_companies=sum(r.relevance == 'relationship_only' for r in rows),
            insufficient_evidence_companies=sum(r.relevance == 'insufficient_evidence' for r in rows),
            completed_customers=count('completed_customer'), competitor_customers=count('competitor_customer'),
            engaged_companies=count('engagement'), applicable_requirement_companies=count('project_requirement'),
            stored_suggestion_companies=count('stored_suggestion'), unconfirmed_customers=count('unconfirmed_customer')),
            interpretation=NOTES)

    def page(self):
        rows = self.filtered()
        def order(r):
            name = (norm(r.legal_name), int(r.company_id))
            if self.q.sort == 'name': return name
            if self.q.sort == 'engagement': return (-r.event_count, *name)
            if self.q.sort == 'stored_score': return (not bool(r.stored_scores), -max((s.score for s in r.stored_scores), default=0), *name)
            return (r.relevance != 'supported', not bool(r.requirement_match_count), not bool(r.event_count),
                    not bool(r.stored_scores), not bool(r.matching_completed_orders), *name)
        rows.sort(key=order)
        return l.LeadPage(**self.scope, items=rows[(self.q.page-1)*self.q.page_size:self.q.page*self.q.page_size],
            total=len(rows), page=self.q.page, page_size=self.q.page_size,
            total_pages=(len(rows)+self.q.page_size-1)//self.q.page_size)

    def detail(self, cid):
        self.require_supplier()
        row = next((r for r in self.filtered() if r.company_id == str(cid)), None)
        if row is None: raise HTTPException(404, 'Company is outside the selected lead results')
        for model, maximum in [(m.Evidence, 200000), (m.OpportunityRevision, 100000),
                               (m.GraphEdge, 500000), (m.IdentityMatch, 100000)]:
            if self.s.scalar(select(func.count()).select_from(model)) > maximum:
                raise HTTPException(503, 'Selected lead exceeds the account evidence work budget')
        c = AccountContext(self.s, cid, datetime.fromisoformat(self.d.cutoff), self.d.reference['reference_mode'])
        # Only the selected detail invokes account evidence allowlists, never each summary.
        entity_ids = {r.id for r in self.by_events[cid]} | {r.id for r in self.by_signals[cid]}
        entity_ids.update(r.id for r in self.by_orders[cid] if any(i.product_id in self.products for i in self.d.items_by_order[r.id]))
        refs = set()
        for entity_id in entity_ids: refs.update(c.entity_refs(entity_id))
        requirements = []
        for match in self.by_matches[cid][:100]:
            req = self.d.requirements[match.requirement_id]
            ids = c.refs([req.evidence_id, match.evidence_id])
            refs.update(ids)
            requirements.append(l.LeadRequirement(id=str(req.id), signal_id=str(req.signal_id), product_id=str(match.product_id),
                category=req.category, reason=req.requirement_text[:600], relevance=match.relevance, evidence_ids=[str(i) for i in ids]))
        signal_ids = {r.id for r in self.by_signals[cid]}
        signals = []
        for signal in self.s.scalars(select(m.BusinessSignal).options(load_only(m.BusinessSignal.id, m.BusinessSignal.title,
                m.BusinessSignal.category, m.BusinessSignal.published_at, m.BusinessSignal.confidence)).where(
                m.BusinessSignal.id.in_(signal_ids)).order_by(m.BusinessSignal.published_at.desc(), m.BusinessSignal.id).limit(50)):
            state = self.d.signal_states[signal.id]
            ids = c.entity_refs(signal.id)
            refs.update(ids)
            signals.append(l.LeadSignal(id=str(signal.id), title=signal.title[:300], category=signal.category,
                published_at=signal.published_at, effective_status=state['effective_status'], eligible=state['eligible'],
                confidence=signal.confidence, source_status=state['source_status'], evidence_ids=[str(i) for i in ids]))
        recommendation_ids = [int(s.recommendation_id) for s in row.stored_scores]
        recommendation_refs = list(self.s.scalars(select(m.ProspectRecommendationEvidence.evidence_id).where(
            m.ProspectRecommendationEvidence.recommendation_id.in_(recommendation_ids)).limit(5000)))
        refs.update(c.refs(recommendation_refs))
        evidence_ids = [str(i) for i in sorted(refs)[:100]]
        return l.LeadDetail(**self.scope, company=row, supporting_reasons=[l.LeadReason(kind='selection_context', text=text,
            nature='inferred' if 'inferred' in text or 'suggestion' in text else 'observed', evidence_ids=[]) for text in row.reasons],
            signals=signals, requirements=requirements, evidence_ids=evidence_ids,
            interpretation=NOTES+['Detail is limited to 50 relevant signals, 100 requirement matches and 100 focal-account evidence references. Aggregate counts remain complete.'])
