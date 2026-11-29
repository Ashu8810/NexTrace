import './account.css'
import { lazy, Suspense, useCallback, useRef, useState } from 'react'
import { useLocation, useSearchParams } from 'react-router-dom'
import { Building2, Clock3, RefreshCw } from 'lucide-react'
import type { BriefResponse } from '../../api/accountTypes'
import { initials, label } from '../../lib/format'
import { money, timestamp, weight } from '../../lib/accountFormat'
import { StatusBadge } from './Shared'
import { EvidenceContext } from './evidenceContext'
import { BriefSection } from './BriefSection'
import { PurchasesSection } from './PurchasesSection'
import { ActivitySection } from './ActivitySection'
import { SignalsSection } from './SignalsSection'
import { IdentitySection } from './IdentitySection'
import { OpportunitiesSection } from './OpportunitiesSection'
import { EvidenceSection } from './EvidenceSection'
import { EvidenceInspector } from './EvidenceInspector'
import { LoadingState } from '../Feedback'
import { TemporalReferenceControl } from '../trajectory/TemporalReferenceControl'
import { referenceParams } from '../../lib/trajectoryQuery'
import type { TrajectoryGraphReference } from '../../api/trajectoryTypes'
const GraphWorkspace = lazy(() => import('../graph/GraphWorkspace'))
const TrajectoryWorkspace = lazy(() => import('../trajectory/TrajectoryWorkspace'))

const sections = [
  'brief',
  'purchases',
  'activity',
  'signals',
  'identity',
  'opportunities',
  'evidence',
  'graph',
  'trajectory',
]
export function AccountWorkspace({
  companyId,
  brief,
}: {
  companyId: string
  brief: BriefResponse
}) {
  const [params, setParams] = useSearchParams()
  const location = useLocation()
  const requested = params.get('tab') || 'brief'
  const tab = sections.includes(requested) ? requested : 'brief'
  const [evidenceId, setEvidenceId] = useState<number | string | null>(null)
  const [graphVisited, setGraphVisited] = useState(() => tab === 'graph')
  const [trajectoryVisited, setTrajectoryVisited] = useState(() => tab === 'trajectory')
  const trajectoryCancellation = useRef<(() => void) | null>(null)
  const registerTrajectoryCancellation = useCallback((cancel: (() => void) | null) => {
    trajectoryCancellation.current = cancel
  }, [])
  const graphCancellation = useRef<(() => void) | null>(null)
  const registerGraphCancellation = useCallback((cancel: (() => void) | null) => {
    graphCancellation.current = cancel
  }, [])
  const mode = params.get('reference_mode')
  const referenceLabel =
    mode === 'configured'
      ? 'Configured demonstration reference'
      : mode === 'current'
        ? 'Current reference · pinned on entry'
        : 'Explicit reference · event cutoff'
  const company = brief.company
  const primary =
    brief.locations.find((place) => place.is_primary) || brief.locations[0]
  const select = (next: string) => {
    if (next !== 'graph') graphCancellation.current?.()
    if (next !== 'trajectory') trajectoryCancellation.current?.()
    if (next === 'graph') setGraphVisited(true)
    if (next === 'trajectory') setTrajectoryVisited(true)
    setParams(
      () => {
        const copy = new URLSearchParams(window.location.search)
        copy.set('tab', next)
        return copy
      },
      { state: location.state },
    )
  }
  const openGraph = (reference?: TrajectoryGraphReference) => {
    trajectoryCancellation.current?.()
    setGraphVisited(true)
    setParams(() => {
      const copy = new URLSearchParams(window.location.search)
      copy.set('tab', 'graph')
      copy.delete('g_inspect_node'); copy.delete('g_inspect_edge')
      if (reference?.node_id) copy.set('g_inspect_node', reference.node_id)
      if (reference?.edge_id) copy.set('g_inspect_edge', reference.edge_id)
      return copy
    }, { state: location.state })
  }
  const applyReference = (asOf: string) => {
    if (asOf !== brief.as_of) { graphCancellation.current?.(); trajectoryCancellation.current?.() }
    setParams(() => referenceParams(new URLSearchParams(window.location.search), asOf), { state: location.state })
  }
  const resetReference = () => {
    graphCancellation.current?.(); trajectoryCancellation.current?.()
    setParams(
      () => {
        const copy = new URLSearchParams(window.location.search)
        for (const name of [...copy.keys()])
          if (name !== 'tab') copy.delete(name)
        return copy
      },
      { state: location.state },
    )
  }
  const shared = { companyId, asOf: brief.as_of }
  return (
    <EvidenceContext value={setEvidenceId}>
      <div className="account-workspace">
        <section className="profile-header panel account-header">
          <span className="company-avatar large">
            {initials(company.legal_name)}
          </span>
          <div className="profile-heading">
            <div className="eyebrow">
              ACCOUNT INTELLIGENCE <span>/</span> ID {company.id}
            </div>
            <h1>{company.legal_name}</h1>
            <div className="profile-meta">
              <span>
                <Building2 size={14} />
                {company.industry || 'Industry not provided'}
              </span>
              <span>{company.company_size || 'Size not provided'}</span>
              {primary && (
                <span>
                  {[primary.city, primary.state].filter(Boolean).join(', ')}
                </span>
              )}
              <StatusBadge value={company.status} />
              <StatusBadge value={company.verification_status} />
            </div>
          </div>
          <div className="header-confidence">
            <span className="eyebrow">IDENTITY WEIGHT</span>
            <strong>{weight(company.identity_confidence)}</strong>
            <small>Heuristic evidence weight</small>
          </div>
        </section>
        <div className="reference-control">
          <Clock3 size={16} />
          <div>
            <strong>{referenceLabel}</strong>
            <time dateTime={brief.as_of}>{timestamp(brief.as_of)}</time>
          </div>
          <TemporalReferenceControl companyId={companyId} asOf={brief.as_of} apply={applyReference} />
          <button className="button secondary" onClick={resetReference}>
            <RefreshCw size={14} />
            Reset reference
          </button>
        </div>
        <details className="temporal-note">
          <summary>How to interpret this reference</summary>
          <p>
            {brief.identity_semantics} {brief.temporal_semantics} Reset obtains
            the backend’s configured reference or current UTC. An explicit
            reference can be shared using the timezone-aware as_of URL
            parameter.
          </p>
        </details>
        <div className="account-metrics">
          {[
            [
              'Completed purchase value',
              money(
                brief.purchase_summary.completed_value_paise,
                brief.purchase_summary.currency,
              ),
              'Paid and fulfilled orders',
            ],
            [
              'Completed orders',
              brief.purchase_summary.completed_order_count.toLocaleString(),
              `${brief.purchase_summary.order_count} stored orders`,
            ],
            [
              'Observed activity',
              brief.activity_summary.event_count.toLocaleString(),
              `${brief.activity_summary.session_count} browsing sessions`,
            ],
            [
              'Business signals',
              brief.business_signals.total.toLocaleString(),
              'Stored observations',
            ],
            [
              'Stored opportunities',
              brief.stored_opportunities.total.toLocaleString(),
              'Includes historical evaluations',
            ],
          ].map(([name, value, note]) => (
            <div className="account-metric" key={name}>
              <span>{name}</span>
              <strong>{value}</strong>
              <small>{note}</small>
            </div>
          ))}
        </div>
        <nav
          className="account-tabs"
          aria-label="Account intelligence sections"
        >
          {sections.map((section) => (
            <button
              key={section}
              className={section === tab ? 'selected' : ''}
              aria-current={section === tab ? 'page' : undefined}
              onClick={() => select(section)}
            >
              {section === 'signals'
                ? 'Business Signals'
                : section === 'graph'
                  ? 'Knowledge Graph'
                  : section === 'trajectory'
                    ? 'Trajectory Intelligence'
                  : label(section)}
            </button>
          ))}
        </nav>
        <div className="account-content">
          <div hidden={tab !== 'brief'}>
            <BriefSection
              {...shared}
              brief={brief}
              active={tab === 'brief'}
              navigate={select}
            />
          </div>
          <div hidden={tab !== 'purchases'}>
            <PurchasesSection {...shared} active={tab === 'purchases'} />
          </div>
          <div hidden={tab !== 'activity'}>
            <ActivitySection {...shared} active={tab === 'activity'} />
          </div>
          <div hidden={tab !== 'signals'}>
            <SignalsSection {...shared} active={tab === 'signals'} />
          </div>
          <div hidden={tab !== 'identity'}>
            <IdentitySection {...shared} active={tab === 'identity'} />
          </div>
          <div hidden={tab !== 'opportunities'}>
            <OpportunitiesSection
              {...shared}
              active={tab === 'opportunities'}
            />
          </div>
          <div hidden={tab !== 'evidence'}>
            <EvidenceSection {...shared} active={tab === 'evidence'} />
          </div>
          {(graphVisited || tab === 'graph') && (
            <div hidden={tab !== 'graph'}>
              <Suspense
                fallback={
                  <LoadingState message="Opening the account constellation…" />
                }
              >
                <GraphWorkspace
                  {...shared}
                  active={tab === 'graph'}
                  navigate={select}
                  registerCancellation={registerGraphCancellation}
                />
              </Suspense>
            </div>
          )}
          {(trajectoryVisited || tab === 'trajectory') && (
            <div hidden={tab !== 'trajectory'}>
              <Suspense fallback={<LoadingState message="Opening trajectory intelligence…" />}>
                <TrajectoryWorkspace {...shared} active={tab === 'trajectory'} navigate={select} openGraph={openGraph} registerCancellation={registerTrajectoryCancellation} />
              </Suspense>
            </div>
          )}
        </div>
        {evidenceId !== null && (
          <EvidenceInspector
            {...shared}
            evidenceId={evidenceId}
            onClose={() => setEvidenceId(null)}
          />
        )}
      </div>
    </EvidenceContext>
  )
}
