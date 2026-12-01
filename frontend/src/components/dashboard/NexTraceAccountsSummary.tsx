import {
  ArrowUpRight,
  RefreshCw,
  ChevronDown,
  ShieldCheck,
  Compass,
  Radar,
  Lightbulb,
  Network,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import type { CompanySummary } from '../../api/types'

interface NexTraceAccountsSummaryProps {
  totalAccounts?: number
  items?: CompanySummary[]
  loading?: boolean
  onRefresh: () => void
  connected: boolean
}

export function NexTraceAccountsSummary({
  totalAccounts = 0,
  items = [],
  loading = false,
  onRefresh,
  connected,
}: NexTraceAccountsSummaryProps) {
  // Count verification breakdown correctly using verification_status
  const verifiedCount = items.filter(
    (c) => c.verification_status === 'verified' || c.status === 'verified'
  ).length
  const syntheticCount = items.filter(
    (c) => c.verification_status === 'synthetic' || c.status === 'synthetic'
  ).length
  const signalCount = Math.max(0, items.length - verifiedCount - syntheticCount)

  // Calculate percentage of coverage
  const confidenceScore =
    items.length > 0
      ? Math.round(
          (items.reduce((acc, c) => acc + (c.identity_confidence ?? 0.85), 0) /
            items.length) *
            100
        )
      : 84

  return (
    <div className="flex flex-col gap-5 w-full">
      {/* 1. Primary Accounts Card */}
      <div className="bg-white dark:bg-[#181820] rounded-3xl p-6 shadow-sm border border-slate-100 dark:border-white/10 flex flex-col justify-between relative overflow-hidden">
        {/* Top row */}
        <div className="flex items-center justify-between mb-2">
          <span className="text-sm font-medium text-slate-500 dark:text-slate-400">Total Accounts</span>
          <div className="flex items-center gap-1.5 px-3 py-1 bg-slate-50 dark:bg-white/5 border border-slate-200/60 dark:border-white/10 rounded-full text-xs font-semibold text-slate-700 dark:text-slate-200">
            <span className="text-xs">🌐</span> Global Directory <ChevronDown size={14} className="text-slate-400" />
          </div>
        </div>

        {/* Big Number */}
        <div className="flex items-baseline gap-3 mb-1">
          <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            {loading ? '—' : totalAccounts.toLocaleString()}
          </h2>
        </div>

        {/* Small trend badge */}
        <div className="flex items-center gap-1.5 text-xs text-emerald-600 dark:text-emerald-400 font-semibold mb-6">
          <span className="inline-flex items-center">↑ 14%</span>
          <span className="text-slate-400 font-normal">coverage vs last sync</span>
        </div>

        {/* Action Buttons: Dark pill & Light pill */}
        <div className="grid grid-cols-2 gap-3 mb-6">
          <Link
            to="/accounts"
            className="!text-white dark:!text-slate-900 !no-underline flex items-center justify-center gap-2 py-3 px-4 rounded-full bg-[#18181b] dark:bg-white text-white dark:text-slate-900 text-xs sm:text-sm font-semibold hover:bg-black dark:hover:bg-slate-200 transition-all shadow-sm active:scale-95"
          >
            <span>Explore</span>
            <ArrowUpRight size={15} />
          </Link>
          <button
            onClick={onRefresh}
            className="flex items-center justify-center gap-2 py-3 px-4 rounded-full bg-[#f4f5f8] dark:bg-white/5 text-slate-800 dark:text-slate-200 text-xs sm:text-sm font-semibold hover:bg-slate-200/80 dark:hover:bg-white/10 transition-all active:scale-95 border border-slate-200/50 dark:border-white/10"
          >
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            <span>Sync Data</span>
          </button>
        </div>

        {/* Sub-cards row: Breakdown of 3 states */}
        <div>
          <div className="text-xs font-medium text-slate-400 mb-3">
            Accounts &bull; Total {items.length} loaded
          </div>
          <div className="grid grid-cols-3 gap-2">
            {/* Verified Card */}
            <div className="bg-[#fcfdfd] dark:bg-[#1f1f29] border border-slate-100 dark:border-white/10 rounded-2xl p-3 flex flex-col justify-between">
              <div className="flex items-center justify-between text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1">
                <span className="truncate">Verified</span>
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>
              </div>
              <div className="text-sm font-extrabold text-slate-900 dark:text-white mb-0.5">
                {loading ? '—' : verifiedCount}
              </div>
              <span className="text-[10px] text-emerald-600 dark:text-emerald-400 font-medium">Validated</span>
            </div>

            {/* Synthetic Card */}
            <div className="bg-[#fcfdfd] dark:bg-[#1f1f29] border border-slate-100 dark:border-white/10 rounded-2xl p-3 flex flex-col justify-between">
              <div className="flex items-center justify-between text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1">
                <span className="truncate">Synthetic</span>
                <span className="w-1.5 h-1.5 rounded-full bg-amber-500"></span>
              </div>
              <div className="text-sm font-extrabold text-slate-900 dark:text-white mb-0.5">
                {loading ? '—' : syntheticCount}
              </div>
              <span className="text-[10px] text-amber-600 dark:text-amber-400 font-medium">Model Gen</span>
            </div>

            {/* Signals Card */}
            <div className="bg-[#fcfdfd] dark:bg-[#1f1f29] border border-slate-100 dark:border-white/10 rounded-2xl p-3 flex flex-col justify-between">
              <div className="flex items-center justify-between text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1">
                <span className="truncate">Signals</span>
                <span className="w-1.5 h-1.5 rounded-full bg-blue-500"></span>
              </div>
              <div className="text-sm font-extrabold text-slate-900 dark:text-white mb-0.5">
                {loading ? '—' : (signalCount > 0 ? signalCount : items.length)}
              </div>
              <span className="text-[10px] text-blue-600 dark:text-blue-400 font-medium">Active</span>
            </div>
          </div>
        </div>
      </div>

      {/* 2. Coverage Limit Progress Bar */}
      <div className="bg-white dark:bg-[#181820] rounded-3xl p-6 shadow-sm border border-slate-100 dark:border-white/10">
        <div className="flex items-center justify-between gap-2 mb-4">
          <span className="text-sm font-bold text-slate-800 dark:text-slate-100">Verification & Confidence Index</span>
          <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-orange-50 dark:bg-orange-500/15 text-orange-600 dark:text-orange-400 border border-orange-100 dark:border-orange-500/30 whitespace-nowrap shrink-0">
            {confidenceScore}% confidence
          </span>
        </div>

        {/* Dual segment bar */}
        <div className="w-full h-4 rounded-full bg-[#f4f5f8] dark:bg-[#23232e] overflow-hidden flex relative border border-slate-200/50 dark:border-white/10">
          {/* Orange solid segment */}
          <div
            className="h-full bg-[#ff5a27] rounded-l-full transition-all duration-500"
            style={{ width: `${Math.max(15, confidenceScore * 0.45)}%` }}
          />
          {/* Diagonal striped segment */}
          <div
            className="h-full transition-all duration-500 relative opacity-80 dark:opacity-25"
            style={{
              width: `${Math.max(20, 100 - confidenceScore * 0.45)}%`,
              backgroundImage:
                'repeating-linear-gradient(45deg, #e5e7eb, #e5e7eb 4px, #f3f4f6 4px, #f3f4f6 8px)',
            }}
          />
        </div>

        <div className="flex items-center justify-between mt-3 text-xs">
          <span className="font-bold text-slate-800 dark:text-slate-200">
            {syntheticCount + verifiedCount} enriched <span className="font-normal text-slate-400">entities</span>
          </span>
          <span className="text-slate-400 font-semibold">{totalAccounts} indexed</span>
        </div>
      </div>

      {/* 3. Workspace Scope & Intelligence Modules */}
      <div className="bg-white dark:bg-[#181820] rounded-3xl p-6 shadow-sm border border-slate-100 dark:border-white/10">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <ShieldCheck size={18} className="text-slate-600 dark:text-slate-300" />
            <span className="text-sm font-bold text-slate-900 dark:text-white">Workspace Modules</span>
          </div>
          <Link
            to="/collect"
            className="text-xs font-semibold text-[#ff5a27] hover:text-[#e44211] transition-colors !no-underline"
          >
            + Ingest Data
          </Link>
        </div>

        {/* Workspace Environment Status Strip */}
        <div className="flex items-center justify-between px-3.5 py-2.5 rounded-2xl bg-[#18181b] dark:bg-[#23232e] text-white mb-4 border border-transparent dark:border-white/10">
          <div className="flex items-center gap-2">
            <span
              className={`w-2 h-2 rounded-full ${
                connected ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400'
              }`}
            />
            <span className="text-xs font-semibold">
              {connected ? 'Live Intelligence DB' : 'DB Offline'}
            </span>
          </div>
          <span className="text-[10px] font-mono tracking-wider uppercase text-white/70 bg-white/10 px-2 py-0.5 rounded-full">
            Read-Only
          </span>
        </div>

        {/* 2x2 Quick Module Navigation */}
        <div className="grid grid-cols-2 gap-2.5">
          <Link
            to="/territory"
            className="group p-3 rounded-2xl bg-[#f8fafc] dark:bg-[#1f1f29] border border-slate-100 dark:border-white/10 hover:bg-white dark:hover:bg-[#262633] hover:border-slate-200 dark:hover:border-white/20 hover:shadow-xs transition-all !no-underline"
          >
            <div className="flex items-center justify-between mb-1.5">
              <div className="w-7 h-7 rounded-xl bg-white dark:bg-[#14141b] border border-slate-200/70 dark:border-white/10 flex items-center justify-center text-slate-700 dark:text-slate-300 group-hover:text-[#ff5a27] transition-colors">
                <Compass size={14} />
              </div>
              <ArrowUpRight size={13} className="text-slate-400 group-hover:text-[#ff5a27] transition-colors" />
            </div>
            <div className="text-xs font-bold text-slate-900 dark:text-white">Territory</div>
            <div className="text-[10px] text-slate-400 truncate">Regional footprint</div>
          </Link>

          <Link
            to="/leads"
            className="group p-3 rounded-2xl bg-[#f8fafc] dark:bg-[#1f1f29] border border-slate-100 dark:border-white/10 hover:bg-white dark:hover:bg-[#262633] hover:border-slate-200 dark:hover:border-white/20 hover:shadow-xs transition-all !no-underline"
          >
            <div className="flex items-center justify-between mb-1.5">
              <div className="w-7 h-7 rounded-xl bg-white dark:bg-[#14141b] border border-slate-200/70 dark:border-white/10 flex items-center justify-center text-slate-700 dark:text-slate-300 group-hover:text-[#ff5a27] transition-colors">
                <Radar size={14} />
              </div>
              <ArrowUpRight size={13} className="text-slate-400 group-hover:text-[#ff5a27] transition-colors" />
            </div>
            <div className="text-xs font-bold text-slate-900 dark:text-white">Lead Discovery</div>
            <div className="text-[10px] text-slate-400 truncate">Account signals</div>
          </Link>

          <Link
            to="/next-need"
            className="group p-3 rounded-2xl bg-[#f8fafc] dark:bg-[#1f1f29] border border-slate-100 dark:border-white/10 hover:bg-white dark:hover:bg-[#262633] hover:border-slate-200 dark:hover:border-white/20 hover:shadow-xs transition-all !no-underline"
          >
            <div className="flex items-center justify-between mb-1.5">
              <div className="w-7 h-7 rounded-xl bg-white dark:bg-[#14141b] border border-slate-200/70 dark:border-white/10 flex items-center justify-center text-slate-700 dark:text-slate-300 group-hover:text-[#ff5a27] transition-colors">
                <Lightbulb size={14} />
              </div>
              <ArrowUpRight size={13} className="text-slate-400 group-hover:text-[#ff5a27] transition-colors" />
            </div>
            <div className="text-xs font-bold text-slate-900 dark:text-white">Next-Need</div>
            <div className="text-[10px] text-slate-400 truncate">Product gaps</div>
          </Link>

          <Link
            to="/pathfinder"
            className="group p-3 rounded-2xl bg-[#f8fafc] dark:bg-[#1f1f29] border border-slate-100 dark:border-white/10 hover:bg-white dark:hover:bg-[#262633] hover:border-slate-200 dark:hover:border-white/20 hover:shadow-xs transition-all !no-underline"
          >
            <div className="flex items-center justify-between mb-1.5">
              <div className="w-7 h-7 rounded-xl bg-white dark:bg-[#14141b] border border-slate-200/70 dark:border-white/10 flex items-center justify-center text-slate-700 dark:text-slate-300 group-hover:text-[#ff5a27] transition-colors">
                <Network size={14} />
              </div>
              <ArrowUpRight size={13} className="text-slate-400 group-hover:text-[#ff5a27] transition-colors" />
            </div>
            <div className="text-xs font-bold text-slate-900 dark:text-white">Pathfinder</div>
            <div className="text-[10px] text-slate-400 truncate">Opportunity match</div>
          </Link>
        </div>
      </div>
    </div>
  )
}
