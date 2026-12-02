import { useState, useEffect } from 'react'
import {
  Compass,
  Database,
  HelpCircle,
  LayoutGrid,
  Lightbulb,
  Moon,
  Network,
  Radar,
  Sun,
  Building2,
  LogOut,
} from 'lucide-react'
import { NavLink } from 'react-router-dom'

export function NexTraceDock() {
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
    if (isDark) {
      document.documentElement.classList.add('dark')
    } else {
      document.documentElement.classList.remove('dark')
    }
    try {
      localStorage.setItem('nextrace-theme', isDark ? 'dark' : 'light')
    } catch {
      // ignore storage errors
    }
    window.dispatchEvent(new CustomEvent('nextrace-theme-change', { detail: isDark }))
  }, [isDark])

  useEffect(() => {
    const sync = (event: Event) => {
      const next = (event as CustomEvent<boolean>).detail
      if (typeof next === 'boolean') setIsDark(next)
    }
    window.addEventListener('nextrace-theme-change', sync)
    return () => window.removeEventListener('nextrace-theme-change', sync)
  }, [])

  // Real NexTrace core navigation items
  const navItems = [
    { to: '/', label: 'Overview', icon: LayoutGrid, end: true },
    { to: '/accounts', label: 'Account Intelligence', icon: Building2 },
    { to: '/territory', label: 'Territory Atlas', icon: Compass },
    { to: '/leads', label: 'Lead Discovery', icon: Radar },
    { to: '/next-need', label: 'Next-Need Intelligence', icon: Lightbulb },
    { to: '/pathfinder', label: 'Opportunity Pathfinder', icon: Network },
    { to: '/collect', label: 'Data Collection', icon: Database },
  ]

  return (
    <aside className="w-16 flex flex-col items-center pt-2 pb-6 justify-between select-none shrink-0 h-full">
      {/* Top: Day / Night Theme Pill Switcher */}
      <div className="flex flex-col items-center bg-[#f4f5f8] dark:bg-[#1c1c24] p-1 rounded-full border border-slate-200/60 dark:border-white/10 shadow-inner">
        <button
          type="button"
          onClick={() => setIsDark(false)}
          title="Light mode"
          aria-pressed={!isDark}
          className={`w-7 h-7 rounded-full flex items-center justify-center transition-all ${
            !isDark
              ? 'bg-white text-amber-500 shadow-sm'
              : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          <Sun size={14} strokeWidth={2.2} />
        </button>
        <button
          type="button"
          onClick={() => setIsDark(true)}
          title="Dark mode"
          aria-pressed={isDark}
          className={`w-7 h-7 rounded-full flex items-center justify-center transition-all ${
            isDark
              ? 'bg-[#ff5a27] text-white shadow-sm'
              : 'text-slate-400 hover:text-slate-600'
          }`}
        >
          <Moon size={14} strokeWidth={2.2} />
        </button>
      </div>

      {/* Middle: Icon stack starting right under the theme switcher */}
      <div className="flex flex-col items-center gap-3.5 mt-8 mb-auto">
        {navItems.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              title={item.label}
              className={({ isActive }) =>
                `dock-icon-link w-10 h-10 rounded-full flex items-center justify-center transition-all duration-200 ${
                  isActive
                    ? 'active bg-[#18181b] !text-white shadow-md'
                    : 'text-slate-400 hover:text-slate-700 hover:bg-slate-200/50'
                }`
              }
            >
              {({ isActive }) => (
                <Icon
                  size={18}
                  strokeWidth={2}
                  color={isActive ? '#ffffff' : '#94a3b8'}
                  className={isActive ? '!text-white' : '!text-slate-400'}
                />
              )}
            </NavLink>
          )
        })}
      </div>

      {/* Bottom: Help / Settings / Logout */}
      <div className="flex flex-col items-center gap-2">
        <a
          href="https://github.com/Rfxan/NexTrace"
          target="_blank"
          rel="noreferrer"
          title="Help & Documentation"
          className="dock-icon-link w-9 h-9 rounded-full flex items-center justify-center text-slate-400 hover:text-slate-700 hover:bg-slate-200/50 transition-all !no-underline"
        >
          <HelpCircle size={17} strokeWidth={1.8} color="#94a3b8" />
        </a>
        <button
          type="button"
          title="Exit / Logout"
          className="dock-icon-link w-9 h-9 rounded-full flex items-center justify-center text-slate-400 hover:text-slate-700 hover:bg-slate-200/50 transition-all"
        >
          <LogOut size={16} strokeWidth={1.8} color="#94a3b8" />
        </button>
      </div>
    </aside>
  )
}
