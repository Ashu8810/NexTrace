import { useEffect, useState } from 'react'
import {
  ChevronDown,
  Info,
  Menu,
  Moon,
  Network,
  RefreshCw,
  Search,
  Sun,
  X,
} from 'lucide-react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import type { ConnectionState } from '../../hooks/useConnection'

interface NexTraceTopNavProps {
  connection?: ConnectionState
  onRefresh?: () => void
}

export function NexTraceTopNav({ connection, onRefresh }: NexTraceTopNavProps) {
  const navigate = useNavigate()
  const location = useLocation()
  const [searchQuery, setSearchQuery] = useState('')
  const [searchOpen, setSearchOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const [isDark, setIsDark] = useState(() => {
    try {
      const saved = localStorage.getItem('nextrace-theme')
      if (saved === 'dark') return true
      if (saved === 'light') return false
    } catch {
      // ignore storage errors
    }
    return document.documentElement.classList.contains('dark')
  })

  useEffect(() => {
    const sync = (event: Event) => {
      const next = (event as CustomEvent<boolean>).detail
      if (typeof next === 'boolean') setIsDark(next)
    }
    window.addEventListener('nextrace-theme-change', sync)
    return () => window.removeEventListener('nextrace-theme-change', sync)
  }, [])

  useEffect(() => {
    setMenuOpen(false)
    setProfileOpen(false)
  }, [location.pathname, location.search])

  const toggleTheme = () => {
    const next = !isDark
    setIsDark(next)
    if (next) document.documentElement.classList.add('dark')
    else document.documentElement.classList.remove('dark')
    try {
      localStorage.setItem('nextrace-theme', next ? 'dark' : 'light')
    } catch {
      // ignore storage errors
    }
    window.dispatchEvent(new CustomEvent('nextrace-theme-change', { detail: next }))
  }

  const navLinks = [
    { to: '/', label: 'Overview', end: true },
    { to: '/accounts', label: 'Accounts' },
    { to: '/territory', label: 'Territory' },
    { to: '/leads', label: 'Leads' },
    { to: '/next-need', label: 'Next-Need' },
    { to: '/pathfinder', label: 'Pathfinder' },
    { to: '/trajectory', label: 'Trajectory' },
  ]

  const drawerLinks = [
    ...navLinks,
    { to: '/collect', label: 'Data Collection' },
  ]

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    if (searchQuery.trim()) {
      navigate(`/accounts?q=${encodeURIComponent(searchQuery.trim())}`)
      setSearchOpen(false)
    }
  }

  const isConnected = connection?.phase === 'connected'

  return (
    <div className="w-full relative">
      <header className="w-full flex items-center justify-between gap-2 py-2.5 sm:py-3 px-1 sm:px-3 select-none border-b border-gray-100 dark:border-white/5">
        {/* Left: Brand Logo */}
        <div className="flex items-center gap-2 sm:gap-2.5 shrink-0">
          <div className="w-8 h-8 sm:w-9 sm:h-9 rounded-xl bg-gradient-to-br from-[#ff5a27] to-[#ff4114] flex items-center justify-center shadow-xs shrink-0">
            <Network className="w-4 h-4 sm:w-5 sm:h-5 text-white" strokeWidth={2.2} />
          </div>
          <span className="text-lg sm:text-xl font-bold tracking-tight text-slate-900 dark:text-white font-sans">
            Nex<span className="text-[#ff5a27]">Trace</span>
          </span>
        </div>

        {/* Center: Desktop Navigation Pills (hidden below lg to avoid tablet crowding) */}
        <nav className="hidden lg:flex items-center gap-1 bg-[#f4f5f8] dark:bg-white/5 p-1 rounded-full border border-gray-200/50 dark:border-white/5 shrink-0">
          {navLinks.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.end}
              className={({ isActive }) =>
                `px-3.5 py-1.5 rounded-full text-xs whitespace-nowrap transition-all ${
                  isActive
                    ? 'bg-[#18181b] dark:bg-white text-white dark:text-gray-900 shadow-xs font-semibold'
                    : 'text-gray-500 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white hover:bg-white/60 dark:hover:bg-white/10 font-medium'
                }`
              }
            >
              {link.label}
            </NavLink>
          ))}
        </nav>

        {/* Right: Search, Refresh, Connection, Theme (mobile/tablet), Profile & Menu */}
        <div className="flex items-center gap-1.5 sm:gap-2.5 min-w-0">
          {/* Desktop expandable search */}
          <form onSubmit={handleSearch} className="relative hidden sm:flex items-center">
            {searchOpen ? (
              <input
                type="text"
                autoFocus
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onBlur={() => !searchQuery && setSearchOpen(false)}
                placeholder="Search companies, GSTIN, domain..."
                className="pl-8 pr-3 py-1.5 rounded-full border border-gray-200 dark:border-white/10 text-xs bg-white dark:bg-[#1f1f26] text-gray-900 dark:text-white w-48 xl:w-60 focus:outline-none focus:border-[#ff5a27]"
              />
            ) : (
              <button
                type="button"
                onClick={() => setSearchOpen(true)}
                title="Search directory (Ctrl+K)"
                aria-label="Open directory search"
                className="w-8 h-8 rounded-full border border-gray-200/70 dark:border-white/10 bg-white dark:bg-[#1a1a20] flex items-center justify-center text-gray-600 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-white/5 transition-all shadow-2xs"
              >
                <Search size={14} strokeWidth={2} />
              </button>
            )}
            {searchOpen && (
              <Search size={13} className="absolute left-2.5 text-gray-400" />
            )}
          </form>

          {/* Mobile Search Icon */}
          <button
            type="button"
            onClick={() => setSearchOpen((v) => !v)}
            aria-label="Toggle mobile search"
            className="sm:hidden w-8 h-8 rounded-full border border-gray-200/70 dark:border-white/10 bg-white dark:bg-[#1a1a20] flex items-center justify-center text-gray-600 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-white/5 transition-all shadow-2xs"
          >
            <Search size={14} strokeWidth={2} />
          </button>

          {/* Mobile / Tablet Theme Switcher */}
          <button
            type="button"
            onClick={toggleTheme}
            title={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            className="lg:hidden w-8 h-8 rounded-full border border-gray-200/70 dark:border-white/10 bg-white dark:bg-[#1a1a20] flex items-center justify-center text-gray-600 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-white/5 transition-all shadow-2xs"
          >
            {isDark ? <Sun size={14} className="text-amber-400" /> : <Moon size={14} />}
          </button>

          {/* Sync / Refresh Button */}
          <button
            type="button"
            onClick={onRefresh}
            title="Refresh workspace connection"
            aria-label="Refresh workspace connection"
            className="w-8 h-8 rounded-full border border-gray-200/70 dark:border-white/10 bg-white dark:bg-[#1a1a20] flex items-center justify-center text-gray-600 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-white/5 transition-all shadow-2xs"
          >
            <RefreshCw size={14} strokeWidth={2} />
          </button>

          {/* Connection Status Icon (hidden on ultra-narrow phones to keep bar clean; shown inside mobile drawer too) */}
          <div
            title={`Database: ${connection?.phase ?? 'connecting'}`}
            className="hidden sm:flex w-8 h-8 rounded-full border border-gray-200/70 dark:border-white/10 bg-white dark:bg-[#1a1a20] items-center justify-center relative shadow-2xs"
          >
            <Info size={14} strokeWidth={2} className="text-gray-600 dark:text-gray-300" />
            <span
              className={`absolute top-1.5 right-1.5 w-2 h-2 rounded-full ring-1 ring-white dark:ring-black ${
                isConnected ? 'bg-emerald-500' : 'bg-amber-400 animate-pulse'
              }`}
            />
          </div>

          {/* Profile Chip */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setProfileOpen(!profileOpen)}
              aria-label="Workspace profile menu"
              className="flex items-center gap-2 pl-1 pr-2 py-1 bg-white dark:bg-[#1a1a20] border border-gray-200/80 dark:border-white/10 rounded-full hover:border-gray-300 transition-all shadow-2xs"
            >
              <div className="w-7 h-7 rounded-full bg-gradient-to-tr from-[#ff5a27] to-[#ff7d45] flex items-center justify-center text-white font-bold text-xs shadow-inner">
                NX
              </div>
              <div className="text-left flex-col justify-center hidden xl:flex">
                <span className="text-xs font-semibold text-gray-900 dark:text-white leading-tight">
                  Intelligence Workspace
                </span>
                <span className="text-[10px] text-gray-400 font-normal leading-tight">
                  admin@nextrace.io
                </span>
              </div>
              <ChevronDown size={13} className="text-gray-400 ml-0.5 hidden sm:block" />
            </button>

            {profileOpen && (
              <div className="absolute right-0 mt-1.5 w-48 bg-white dark:bg-[#1c1c22] border border-gray-100 dark:border-white/10 rounded-2xl shadow-lg p-2 z-50">
                <div className="px-3 py-2 border-b border-gray-100 dark:border-white/5">
                  <p className="text-xs font-semibold text-gray-900 dark:text-white">NexTrace v3</p>
                  <p className="text-[11px] text-gray-400 truncate">Read-only Intelligence DB</p>
                </div>
                <div className="py-1">
                  <NavLink
                    to="/accounts"
                    className="block px-3 py-1.5 text-xs text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-white/5 rounded-xl"
                    onClick={() => setProfileOpen(false)}
                  >
                    Explore Accounts
                  </NavLink>
                  <NavLink
                    to="/collect"
                    className="block px-3 py-1.5 text-xs text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-white/5 rounded-xl"
                    onClick={() => setProfileOpen(false)}
                  >
                    Data Collection
                  </NavLink>
                </div>
              </div>
            )}
          </div>

          {/* Mobile & Tablet Navigation Drawer Button */}
          <button
            type="button"
            onClick={() => setMenuOpen((v) => !v)}
            aria-expanded={menuOpen}
            aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            className="lg:hidden w-8 h-8 rounded-full border border-gray-200/70 dark:border-white/10 bg-white dark:bg-[#1a1a20] flex items-center justify-center text-gray-700 dark:text-gray-200 hover:bg-gray-50 dark:hover:bg-white/5 transition-all shadow-2xs"
          >
            {menuOpen ? <X size={15} /> : <Menu size={15} />}
          </button>
        </div>
      </header>

      {/* Expandable Mobile Search Row */}
      {searchOpen && (
        <form onSubmit={handleSearch} className="sm:hidden pt-2 pb-1 flex items-center gap-2">
          <div className="relative flex-1">
            <Search size={13} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              autoFocus
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search companies, GSTIN, domain…"
              className="w-full pl-8 pr-3 py-2 rounded-full border border-gray-200 dark:border-white/10 text-xs bg-white dark:bg-[#1f1f26] text-gray-900 dark:text-white focus:outline-none focus:border-[#ff5a27]"
            />
          </div>
          <button
            type="submit"
            className="px-3.5 py-2 rounded-full text-xs font-semibold bg-[#18181b] dark:bg-[#ff5a27] text-white"
          >
            Go
          </button>
        </form>
      )}

      {/* Mobile & Tablet Navigation Drawer */}
      {menuOpen && (
        <nav
          aria-label="Mobile navigation"
          className="lg:hidden mt-2 p-3 rounded-2xl bg-white dark:bg-[#181820] border border-gray-200/80 dark:border-white/10 shadow-xl grid grid-cols-2 sm:grid-cols-4 gap-1.5 z-40"
        >
          {drawerLinks.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={'end' in link ? link.end : undefined}
              onClick={() => setMenuOpen(false)}
              className={({ isActive }) =>
                `px-3 py-2 rounded-xl text-xs font-semibold text-center transition-all ${
                  isActive
                    ? 'bg-[#18181b] dark:bg-[#ff5a27] text-white'
                    : 'text-gray-600 dark:text-gray-300 bg-gray-50 dark:bg-[#1f1f29] hover:bg-gray-100 dark:hover:bg-white/10'
                }`
              }
            >
              {link.label}
            </NavLink>
          ))}
          <div className="col-span-2 sm:col-span-4 mt-1 pt-2 border-t border-gray-100 dark:border-white/10 flex items-center justify-between text-[11px] text-gray-500 dark:text-gray-400 px-1">
            <span className="flex items-center gap-1.5">
              <span
                className={`w-2 h-2 rounded-full ${
                  isConnected ? 'bg-emerald-500' : 'bg-amber-400'
                }`}
              />
              Database: {connection?.phase ?? 'connecting'}
            </span>
            <span>NexTrace · Read-only</span>
          </div>
        </nav>
      )}
    </div>
  )
}
