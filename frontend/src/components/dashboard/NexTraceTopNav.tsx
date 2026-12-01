import { useState } from 'react'
import {
  ChevronDown,
  Info,
  Network,
  RefreshCw,
  Search,
} from 'lucide-react'
import { NavLink, useNavigate } from 'react-router-dom'
import type { ConnectionState } from '../../hooks/useConnection'

interface NexTraceTopNavProps {
  connection?: ConnectionState
  onRefresh?: () => void
}

export function NexTraceTopNav({ connection, onRefresh }: NexTraceTopNavProps) {
  const navigate = useNavigate()
  const [searchQuery, setSearchQuery] = useState('')
  const [searchOpen, setSearchOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)

  const navLinks = [
    { to: '/', label: 'Overview', end: true },
    { to: '/accounts', label: 'Accounts' },
    { to: '/territory', label: 'Territory' },
    { to: '/leads', label: 'Leads' },
    { to: '/next-need', label: 'Next-Need' },
    { to: '/pathfinder', label: 'Pathfinder' },
    { to: '/trajectory', label: 'Trajectory' },
  ]

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    if (searchQuery.trim()) {
      navigate(`/accounts?q=${encodeURIComponent(searchQuery.trim())}`)
    }
  }

  const isConnected = connection?.phase === 'connected'

  return (
    <header className="w-full flex items-center justify-between py-3 px-3 select-none border-b border-gray-100 dark:border-white/5">
      {/* Left: Brand Logo styled like screenshot */}
      <div className="flex items-center gap-2.5">
        <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-[#ff5a27] to-[#ff4114] flex items-center justify-center shadow-xs shrink-0">
          <Network className="w-5 h-5 text-white" strokeWidth={2.2} />
        </div>
        <span className="text-xl font-bold tracking-tight text-slate-900 dark:text-white font-sans">
          Nex<span className="text-[#ff5a27]">Trace</span>
        </span>
      </div>

      {/* Center: Navigation Pills matching screenshot */}
      <nav className="hidden md:flex items-center gap-1 bg-[#f4f5f8] dark:bg-white/5 p-1 rounded-full border border-gray-200/50 dark:border-white/5">
        {navLinks.map((link) => (
          <NavLink
            key={link.to}
            to={link.to}
            end={link.end}
            className={({ isActive }) =>
              `px-3.5 py-1.5 rounded-full text-xs transition-all ${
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

      {/* Right: Search, Refresh, Connection, & Profile */}
      <div className="flex items-center gap-2.5">
        {/* Search Bar / Modal Toggle */}
        <form onSubmit={handleSearch} className="relative flex items-center">
          {searchOpen ? (
            <input
              type="text"
              autoFocus
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onBlur={() => !searchQuery && setSearchOpen(false)}
              placeholder="Search companies, GSTIN, domain..."
              className="pl-8 pr-3 py-1.5 rounded-full border border-gray-200 dark:border-white/10 text-xs bg-white dark:bg-[#1f1f26] text-gray-900 dark:text-white w-48 sm:w-60 focus:outline-none focus:border-[#ff5a27]"
            />
          ) : (
            <button
              type="button"
              onClick={() => setSearchOpen(true)}
              title="Search directory (Ctrl+K)"
              className="w-8 h-8 rounded-full border border-gray-200/70 dark:border-white/10 bg-white dark:bg-[#1a1a20] flex items-center justify-center text-gray-600 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-white/5 transition-all shadow-2xs"
            >
              <Search size={14} strokeWidth={2} />
            </button>
          )}
          {searchOpen && (
            <Search size={13} className="absolute left-2.5 text-gray-400" />
          )}
        </form>

        {/* Sync / Refresh Button */}
        <button
          type="button"
          onClick={onRefresh}
          title="Refresh workspace connection"
          className="w-8 h-8 rounded-full border border-gray-200/70 dark:border-white/10 bg-white dark:bg-[#1a1a20] flex items-center justify-center text-gray-600 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-white/5 transition-all shadow-2xs"
        >
          <RefreshCw size={14} strokeWidth={2} />
        </button>

        {/* Connection Status Icon */}
        <div
          title={`Database: ${connection?.phase ?? 'connecting'}`}
          className="w-8 h-8 rounded-full border border-gray-200/70 dark:border-white/10 bg-white dark:bg-[#1a1a20] flex items-center justify-center relative shadow-2xs"
        >
          <Info size={14} strokeWidth={2} className="text-gray-600 dark:text-gray-300" />
          <span
            className={`absolute top-1.5 right-1.5 w-2 h-2 rounded-full ring-1 ring-white dark:ring-black ${
              isConnected ? 'bg-emerald-500' : 'bg-amber-400 animate-pulse'
            }`}
          />
        </div>

        {/* Profile Chip matching screenshot */}
        <div className="relative">
          <button
            type="button"
            onClick={() => setProfileOpen(!profileOpen)}
            className="flex items-center gap-2 pl-1.5 pr-2.5 py-1 bg-white dark:bg-[#1a1a20] border border-gray-200/80 dark:border-white/10 rounded-full hover:border-gray-300 transition-all shadow-2xs"
          >
            <div className="w-7 h-7 rounded-full bg-gradient-to-tr from-[#ff5a27] to-[#ff7d45] flex items-center justify-center text-white font-bold text-xs shadow-inner">
              NX
            </div>
            <div className="text-left flex flex-col justify-center hidden sm:flex">
              <span className="text-xs font-semibold text-gray-900 dark:text-white leading-tight">
                Intelligence Workspace
              </span>
              <span className="text-[10px] text-gray-400 font-normal leading-tight">
                admin@nextrace.io
              </span>
            </div>
            <ChevronDown size={13} className="text-gray-400 ml-0.5" />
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
      </div>
    </header>
  )
}
