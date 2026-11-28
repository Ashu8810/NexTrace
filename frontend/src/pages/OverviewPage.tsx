import { useCallback } from 'react'
import {
  ArrowRight,
  ArrowUpRight,
  Building2,
  Database,
  Fingerprint,
  Layers3,
  Search,
  ShieldCheck,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { getCompanies } from '../api/client'
import { useApi } from '../hooks/useApi'
import { useWorkspace } from '../hooks/useWorkspace'
import { CONNECTION_LABELS } from '../hooks/useConnection'
import { CompanyTable } from '../components/CompanyTable'
import {
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeading,
} from '../components/Feedback'

export function OverviewPage() {
  const { connection, refreshVersion, refresh } = useWorkspace()
  const load = useCallback(
    (signal: AbortSignal) => getCompanies({ pageSize: 6 }, signal),
    [],
  )
  const companies = useApi(`overview:${refreshVersion}`, load)
  const connected = connection.phase === 'connected'
  const connectionInfo = CONNECTION_LABELS[connection.phase]
  return (
    <>
      <PageHeading
        eyebrow="WORKSPACE / OVERVIEW"
        title="Intelligence overview"
        description="A clear view of the companies in your industrial network."
        action={
          <Link to="/accounts" className="button primary">
            Explore accounts <ArrowUpRight size={16} />
          </Link>
        }
      />
      <div className="overview-banner">
        <div className="banner-icon">
          <Layers3 size={24} strokeWidth={1.4} />
        </div>
        <div>
          <strong>Connected accounts. Clearer context.</strong>
          <p>
            Company identity, locations and contacts — together in one
            workspace.
          </p>
        </div>
        <Badge tone="purple">ACCOUNT INTELLIGENCE</Badge>
      </div>
      <div className="metric-grid">
        <article className="metric-card">
          <div className="metric-top">
            <span>Total companies</span>
            <Building2 size={18} />
          </div>
          <strong className="metric-value">
            {companies.loading
              ? '—'
              : (companies.data?.total.toLocaleString() ?? '—')}
          </strong>
          <p>
            <span className="metric-mini-icon">
              <Fingerprint size={13} />
            </span>{' '}
            Canonical accounts in the directory
          </p>
          <span className="metric-bottom">
            {companies.error
              ? 'Directory unavailable'
              : 'Live company directory'}
          </span>
        </article>
        <article className="metric-card">
          <div className="metric-top">
            <span>API & database</span>
            <Database size={18} />
          </div>
          <strong
            className={`metric-value status-value ${connected ? 'blue-text' : ''}`}
          >
            {connectionInfo.label}
            <span className={`status-dot ${connected ? 'blue' : 'amber'}`} />
          </strong>
          <p>{connectionInfo.description}</p>
          <button className="metric-bottom inline-action" onClick={refresh}>
            Check connection <ArrowRight size={13} />
          </button>
        </article>
        <article className="metric-card">
          <div className="metric-top">
            <span>Workspace access</span>
            <ShieldCheck size={18} />
          </div>
          <strong className="metric-value status-value">Read-only</strong>
          <p>Explore existing records safely</p>
          <span className="metric-bottom">Source data stays intact</span>
        </article>
      </div>
      <div className="overview-grid">
        <section className="panel directory-panel">
          <div className="panel-heading">
            <div>
              <h2>
                Company directory{' '}
                <Badge tone="purple">
                  {companies.data?.total ?? '—'} accounts
                </Badge>
              </h2>
              <p>First accounts by database ID. Open a profile to explore.</p>
            </div>
            <Link className="text-link" to="/accounts">
              View all <ArrowUpRight size={15} />
            </Link>
          </div>
          {companies.loading ? (
            <LoadingState />
          ) : companies.error ? (
            <ErrorState message={companies.error.message} onRetry={refresh} />
          ) : companies.data?.items.length ? (
            <CompanyTable companies={companies.data.items} />
          ) : (
            <EmptyState
              title="Your directory is empty"
              description="No companies were returned by the connected backend."
            />
          )}
          <div className="panel-footnote">
            <Fingerprint size={13} />
            Company identity and verification are reported as stored.
          </div>
        </section>
        <aside className="overview-aside">
          <section className="panel start-panel">
            <div className="section-symbol">
              <Search size={21} />
            </div>
            <div className="eyebrow">START WITH AN ACCOUNT</div>
            <h2>
              Find the right
              <br />
              company context.
            </h2>
            <p>
              Search the directory and bring company profiles, identifiers and
              business contacts into view.
            </p>
            <Link className="button secondary" to="/accounts">
              Search companies <ArrowRight size={15} />
            </Link>
          </section>
          <section className="panel workspace-scope">
            <div className="scope-top">
              <span className="status-dot purple" />
              <span>YOUR WORKSPACE</span>
            </div>
            <h3>Account Intelligence is live.</h3>
            <p>
              Territory, lead discovery, Next-Need, Pathfinder and trajectory
              modules are planned for a future phase.
            </p>
            <span className="subtle-label">PHASE 2B / ACCOUNT INTELLIGENCE</span>
          </section>
        </aside>
      </div>
    </>
  )
}
