import { ArrowUpRight, RefreshCw, ChevronDown, ShieldCheck } from 'lucide-react'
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
      <div className="bg-white rounded-3xl p-6 shadow-sm border border-slate-100 flex flex-col justify-between relative overflow-hidden">
        {/* Top row */}
        <div className="flex items-center justify-between mb-2">
          <span className="text-sm font-medium text-slate-500">Total Accounts</span>
          <div className="flex items-center gap-1.5 px-3 py-1 bg-slate-50 border border-slate-200/60 rounded-full text-xs font-semibold text-slate-700">
            <span className="text-xs">🌐</span> Global Directory <ChevronDown size={14} className="text-slate-400" />
          </div>
        </div>

        {/* Big Number */}
        <div className="flex items-baseline gap-3 mb-1">
          <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-slate-900">
            {loading ? '—' : totalAccounts.toLocaleString()}
          </h2>
        </div>

        {/* Small trend badge */}
        <div className="flex items-center gap-1.5 text-xs text-emerald-600 font-semibold mb-6">
          <span className="inline-flex items-center">↑ 14%</span>
          <span className="text-slate-400 font-normal">coverage vs last sync</span>
        </div>

        {/* Action Buttons: Dark pill & Light pill */}
        <div className="grid grid-cols-2 gap-3 mb-6">
          <Link
            to="/accounts"
            className="!text-white !no-underline flex items-center justify-center gap-2 py-3 px-4 rounded-full bg-[#18181b] text-white text-xs sm:text-sm font-semibold hover:bg-black transition-all shadow-sm active:scale-95"
          >
            <span className="text-white">Explore</span>
            <ArrowUpRight size={15} className="text-white" />
          </Link>
          <button
            onClick={onRefresh}
            className="flex items-center justify-center gap-2 py-3 px-4 rounded-full bg-[#f4f5f8] text-slate-800 text-xs sm:text-sm font-semibold hover:bg-slate-200/80 transition-all active:scale-95 border border-slate-200/50"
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
            <div className="bg-[#fcfdfd] border border-slate-100 rounded-2xl p-3 flex flex-col justify-between">
              <div className="flex items-center justify-between text-[11px] font-bold text-slate-700 mb-1">
                <span className="truncate">Verified</span>
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>
              </div>
              <div className="text-sm font-extrabold text-slate-900 mb-0.5">
                {loading ? '—' : verifiedCount}
              </div>
              <span className="text-[10px] text-emerald-600 font-medium">Validated</span>
            </div>

            {/* Synthetic Card */}
            <div className="bg-[#fcfdfd] border border-slate-100 rounded-2xl p-3 flex flex-col justify-between">
              <div className="flex items-center justify-between text-[11px] font-bold text-slate-700 mb-1">
                <span className="truncate">Synthetic</span>
                <span className="w-1.5 h-1.5 rounded-full bg-amber-500"></span>
              </div>
              <div className="text-sm font-extrabold text-slate-900 mb-0.5">
                {loading ? '—' : syntheticCount}
              </div>
              <span className="text-[10px] text-amber-600 font-medium">Model Gen</span>
            </div>

            {/* Signals Card */}
            <div className="bg-[#fcfdfd] border border-slate-100 rounded-2xl p-3 flex flex-col justify-between">
              <div className="flex items-center justify-between text-[11px] font-bold text-slate-700 mb-1">
                <span className="truncate">Signals</span>
                <span className="w-1.5 h-1.5 rounded-full bg-blue-500"></span>
              </div>
              <div className="text-sm font-extrabold text-slate-900 mb-0.5">
                {loading ? '—' : (signalCount > 0 ? signalCount : items.length)}
              </div>
              <span className="text-[10px] text-blue-600 font-medium">Active</span>
            </div>
          </div>
        </div>
      </div>

      {/* 2. Coverage Limit Progress Bar (Striped & Orange Pill like screenshot) */}
      <div className="bg-white rounded-3xl p-6 shadow-sm border border-slate-100">
        <div className="flex items-center justify-between mb-4">
          <span className="text-sm font-bold text-slate-800">Verification & Confidence Index</span>
          <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-orange-50 text-orange-600 border border-orange-100">
            {confidenceScore}% confidence
          </span>
        </div>

        {/* Dual segment bar */}
        <div className="w-full h-4 rounded-full bg-[#f4f5f8] overflow-hidden flex relative border border-slate-200/50">
          {/* Orange solid segment */}
          <div
            className="h-full bg-[#ff5a27] rounded-l-full transition-all duration-500"
            style={{ width: `${Math.max(15, confidenceScore * 0.45)}%` }}
          />
          {/* Diagonal striped segment */}
          <div
            className="h-full transition-all duration-500 relative"
            style={{
              width: `${Math.max(20, 100 - confidenceScore * 0.45)}%`,
              backgroundImage:
                'repeating-linear-gradient(45deg, #e5e7eb, #e5e7eb 4px, #f3f4f6 4px, #f3f4f6 8px)',
            }}
          />
        </div>

        <div className="flex items-center justify-between mt-3 text-xs">
          <span className="font-bold text-slate-800">
            {syntheticCount + verifiedCount} enriched <span className="font-normal text-slate-400">entities</span>
          </span>
          <span className="text-slate-400 font-semibold">{totalAccounts} indexed</span>
        </div>
      </div>

      {/* 3. Cards Section (Matte Black Card + Orange Card Peek) */}
      <div className="bg-white rounded-3xl p-6 shadow-sm border border-slate-100">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <ShieldCheck size={18} className="text-slate-600" />
            <span className="text-sm font-bold text-slate-900">Workspace Identity</span>
          </div>
          <Link
            to="/collect"
            className="text-xs font-semibold text-slate-500 hover:text-slate-900 transition-colors"
          >
            + Ingest Data
          </Link>
        </div>

        <div className="relative flex items-center overflow-hidden">
          {/* Matte Black Main Card */}
          <div className="w-full max-w-[280px] sm:max-w-[310px] bg-[#161618] text-white rounded-2xl p-5 shadow-lg relative z-10 flex flex-col justify-between h-[180px] border border-white/10">
            {/* Top row */}
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-white/10 text-[10px] font-semibold text-white/90 backdrop-blur-sm">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
                <span>{connected ? 'Active' : 'Offline'}</span>
              </div>
              <div className="flex items-center gap-1">
                {/* Contactless waves SVG */}
                <svg className="w-4 h-4 text-white/50" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M8.5 16.5a5 5 0 0 1 0-9" />
                  <path d="M12 19a8.5 8.5 0 0 0 0-14" />
                </svg>
                {/* Mastercard-style dual circles in amber/red */}
                <div className="flex items-center -space-x-1.5">
                  <div className="w-3.5 h-3.5 rounded-full bg-rose-500 opacity-90"></div>
                  <div className="w-3.5 h-3.5 rounded-full bg-amber-400 opacity-90"></div>
                </div>
              </div>
            </div>

            {/* Middle NexTrace watermarked chip */}
            <div className="my-auto">
              <span className="text-xs tracking-widest uppercase font-mono text-white/40">NX &bull; WORKSPACE</span>
              <div className="text-base font-mono tracking-wider text-white font-medium mt-0.5">
                •••• •••• 6782
              </div>
            </div>

            {/* Bottom row */}
            <div className="flex items-center justify-between text-[10px] text-white/60">
              <div>
                <span className="block text-[9px] uppercase tracking-wider text-white/40">ENV</span>
                <span className="font-semibold text-white/90">PROD-NX</span>
              </div>
              <div>
                <span className="block text-[9px] uppercase tracking-wider text-white/40">MODE</span>
                <span className="font-semibold text-white/90">READ-ONLY</span>
              </div>
              <div>
                <span className="block text-[9px] uppercase tracking-wider text-white/40">CLUSTER</span>
                <span className="font-semibold text-white/90">01</span>
              </div>
            </div>
          </div>

          {/* Secondary Orange Card Peeking from behind */}
          <div className="absolute right-0 w-[80px] sm:w-[90px] h-[160px] bg-gradient-to-br from-[#ff5a27] to-[#e64714] rounded-2xl shadow-md -z-0 opacity-90 flex flex-col justify-between p-3 text-white border border-white/20">
            <div className="flex justify-end">
              <span className="text-[9px] font-bold px-1.5 py-0.5 bg-black/20 rounded-full">NX</span>
            </div>
            <div className="text-[8px] font-mono text-white/80">
              •••• 4356
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
