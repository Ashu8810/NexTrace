import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  Activity,
  ArrowUpRight,
  Building2,
  ChevronRight,
  Compass,
  Database,
  LayoutDashboard,
  Lightbulb,
  Menu,
  Network,
  Radar,
  RefreshCw,
  Search,
  Sparkles,
  X,
} from 'lucide-react'
import {
  Link,
  NavLink,
  Outlet,
  useLocation,
  useNavigate,
} from 'react-router-dom'
import { API_BASE_URL } from '../api/client'
import { CONNECTION_LABELS, useConnection } from '../hooks/useConnection'
import type { WorkspaceContext } from '../hooks/useWorkspace'
import { DemoDataBadge } from './DemoDataBadge'

const navigation = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/accounts', label: 'Account Intelligence', icon: Building2 },
  {
    to: '/territory',
    label: 'Territory Intelligence',
    icon: Compass,
    planned: true,
  },
  { to: '/leads', label: 'Lead Discovery', icon: Radar, planned: true },
  {
    to: '/next-need',
    label: 'Next-Need Intelligence',
    icon: Lightbulb,
    planned: true,
  },
  {
    to: '/pathfinder',
    label: 'Opportunity Pathfinder',
    icon: Network,
    planned: true,
  },
  {
    to: '/trajectory',
    label: 'Trajectory Intelligence',
    icon: Activity,
    planned: true,
  },
]

export function AppShell() {
  const location = useLocation()
  const navigate = useNavigate()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [refreshVersion, setRefreshVersion] = useState(0)
  const searchInput = useRef<HTMLInputElement>(null)
  const { connection, refreshConnection } = useConnection()
  const refresh = useCallback(() => {
    refreshConnection()
    setRefreshVersion((value) => value + 1)
  }, [refreshConnection])
  const workspace = useMemo(
    () => ({ connection, refreshVersion, refresh }) satisfies WorkspaceContext,
    [connection, refreshVersion, refresh],
  )
  const active = navigation.find((item) =>
    item.to === '/'
      ? location.pathname === '/'
      : location.pathname.startsWith(item.to),
  )
  const title = location.pathname.startsWith('/accounts/')
    ? 'Account workspace'
    : (active?.label ?? 'Page not found')
  const connected = connection.phase === 'connected'
  const connectionInfo = CONNECTION_LABELS[connection.phase]

  useEffect(() => {
    const listener = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        searchInput.current?.focus()
      }
      if (event.key === 'Escape') setMobileOpen(false)
    }
    window.addEventListener('keydown', listener)
    return () => window.removeEventListener('keydown', listener)
  }, [])

  useEffect(() => {
    document.title = `${title} · NexTrace`
  }, [title])
  useEffect(() => {
    window.scrollTo({ top: 0 })
  }, [location.pathname])

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      {mobileOpen && (
        <button
          className="sidebar-scrim"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
        />
      )}
      <aside
        id="workspace-navigation"
        className={`sidebar ${mobileOpen ? 'is-open' : ''}`}
      >
        <Link to="/" className="brand" onClick={() => setMobileOpen(false)}>
          <span className="brand-mark">
            <Network size={23} strokeWidth={1.7} />
          </span>
          <span>
            Nex<span className="brand-light">Trace</span>
            <small>INDUSTRIAL OPPORTUNITY INTELLIGENCE</small>
          </span>
        </Link>
        <div className="workspace-switch">
          <span className="workspace-avatar">NX</span>
          <div>
            <strong>Intelligence workspace</strong>
            <small>Local environment</small>
          </div>
          <span className="status-dot blue" />
        </div>
        <div className="nav-label">
          WORKSPACE <span>01</span>
        </div>
        <nav aria-label="Main navigation">
          {navigation.map(({ to, label, icon: Icon, planned }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `nav-item ${isActive ? 'active' : ''}`
              }
            >
              <Icon size={18} strokeWidth={1.6} />
              <span>{label}</span>
              {planned && (
                <span
                  className="planned-dot"
                  title="Planned module"
                  aria-label="Planned module"
                />
              )}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-note">
          <Sparkles size={17} />
          <strong>Built on connected evidence.</strong>
          <p>Explore the accounts behind your industrial network.</p>
          <Link to="/accounts" onClick={() => setMobileOpen(false)}>
            Open account directory <ArrowUpRight size={14} />
          </Link>
        </div>
        <div
          className="sidebar-bottom"
          role="status"
          aria-live="polite"
          data-testid="connection-status"
        >
          <Database size={17} />
          <div>
            <strong>{connectionInfo.label}</strong>
            <small title={connectionInfo.description}>
              Workspace connection
            </small>
          </div>
          <span
            className={`status-dot ${connected ? 'blue' : connection.phase === 'connecting' ? '' : 'amber'}`}
          />
        </div>
      </aside>
      <div className="workspace-main">
        <header className="topbar">
          <button
            className="icon-button mobile-menu"
            aria-label={mobileOpen ? 'Close navigation' : 'Open navigation'}
            aria-expanded={mobileOpen}
            aria-controls="workspace-navigation"
            onClick={() => setMobileOpen(!mobileOpen)}
          >
            {mobileOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
          <div className="breadcrumb">
            <span>Workspace</span>
            <ChevronRight size={13} />
            <strong>{title}</strong>
          </div>
          <form
            className="global-search"
            role="search"
            onSubmit={(event) => {
              event.preventDefault()
              const query = searchInput.current?.value.trim()
              navigate(
                `/accounts${query ? `?q=${encodeURIComponent(query)}` : ''}`,
              )
            }}
          >
            <button
              type="submit"
              className="global-search-submit"
              aria-label="Search companies"
            >
              <Search size={16} />
            </button>
            <input
              ref={searchInput}
              name="global-search"
              aria-label="Search all companies"
              placeholder="Search accounts…"
              type="search"
              title="Search company name, source name, GSTIN, domain or phone"
              maxLength={200}
            />
            <kbd>Ctrl K</kbd>
          </form>
          <DemoDataBadge refreshVersion={refreshVersion} />
          <button
            className="icon-button"
            onClick={refresh}
            aria-label="Refresh workspace data"
            title="Refresh workspace data"
          >
            <RefreshCw size={17} />
          </button>
          <span className="topbar-divider" />
          <div className="profile-avatar" title="Local workspace">
            NX
          </div>
        </header>
        <main id="main-content" className="page-content" tabIndex={-1}>
          <Outlet context={workspace} />
        </main>
        <footer className="workspace-footer">
          <span>
            <span className={`status-dot ${connected ? 'blue' : 'amber'}`} />
            NexTrace · {connectionInfo.label}
          </span>
          <span>
            PHASE 2B <span className="footer-separator">/</span> ACCOUNT
            INTELLIGENCE{' '}
            <a
              href={`${API_BASE_URL.replace(/\/api$/, '')}/docs`}
              target="_blank"
              rel="noreferrer"
              aria-label="Open backend API documentation"
            >
              <ArrowUpRight size={13} />
            </a>
          </span>
        </footer>
      </div>
    </div>
  )
}
