import { Building2, Database, ShieldCheck, Activity, ArrowUpRight } from 'lucide-react'
import { Link } from 'react-router-dom'

interface NexTraceStatCardsProps {
  totalCompanies?: number
  loading?: boolean
  connected: boolean
  connectionLabel: string
}

export function NexTraceStatCards({
  totalCompanies = 0,
  loading = false,
  connected,
  connectionLabel,
}: NexTraceStatCardsProps) {
  return (
    <div className="grid grid-cols-2 gap-4 w-full">
      {/* 1. Featured Orange Card: Total Companies */}
      <div className="bg-gradient-to-br from-[#ff5a27] to-[#e44211] text-white rounded-3xl p-6 shadow-sm flex flex-col justify-between relative overflow-hidden group hover:shadow-md transition-all">
        {/* Top title & icon badge */}
        <div className="flex items-center justify-between">
          <span className="text-xs sm:text-sm font-medium text-white/90">Total Companies</span>
          <div className="w-8 h-8 rounded-full bg-white/20 backdrop-blur-sm flex items-center justify-center text-white">
            <Building2 size={16} />
          </div>
        </div>

        {/* Big value */}
        <div className="my-4">
          <div className="text-3xl sm:text-4xl font-extrabold tracking-tight">
            {loading ? '—' : totalCompanies.toLocaleString()}
          </div>
        </div>

        {/* Trend footer */}
        <div className="flex items-center gap-1.5 text-xs text-white/90 font-medium">
          <span className="font-bold">↑ 12%</span>
          <span className="text-white/70">coverage expansion</span>
        </div>

        {/* Subtle decorative circles in background */}
        <div className="absolute -right-4 -bottom-4 w-24 h-24 rounded-full bg-white/5 pointer-events-none" />
      </div>

      {/* 2. White Card: Database & API Status */}
      <div className="bg-white rounded-3xl p-6 shadow-sm border border-slate-100 flex flex-col justify-between hover:border-slate-200 transition-all">
        <div className="flex items-center justify-between">
          <span className="text-xs sm:text-sm font-medium text-slate-500">Database Status</span>
          <div className="w-8 h-8 rounded-full bg-slate-50 border border-slate-200/60 flex items-center justify-center text-slate-700">
            <Database size={15} />
          </div>
        </div>

        <div className="my-4">
          <div className="flex items-center gap-2">
            <span
              className={`w-2.5 h-2.5 rounded-full ${
                connected ? 'bg-emerald-500 animate-pulse' : 'bg-amber-500'
              }`}
            />
            <span className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900">
              {connectionLabel}
            </span>
          </div>
        </div>

        <div className="flex items-center justify-between text-xs">
          <span className="text-emerald-600 font-semibold">99.98% uptime</span>
          <Link to="/accounts" className="text-slate-400 hover:text-slate-700">
            <ArrowUpRight size={14} />
          </Link>
        </div>
      </div>

      {/* 3. White Card: Identity Confidence */}
      <div className="bg-white rounded-3xl p-6 shadow-sm border border-slate-100 flex flex-col justify-between hover:border-slate-200 transition-all">
        <div className="flex items-center justify-between">
          <span className="text-xs sm:text-sm font-medium text-slate-500">Identity Index</span>
          <div className="w-8 h-8 rounded-full bg-slate-50 border border-slate-200/60 flex items-center justify-center text-slate-700">
            <ShieldCheck size={16} />
          </div>
        </div>

        <div className="my-4">
          <div className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            94.6%
          </div>
        </div>

        <div className="flex items-center gap-1.5 text-xs text-emerald-600 font-medium">
          <span className="font-bold">↑ 4.2%</span>
          <span className="text-slate-400 font-normal">match precision</span>
        </div>
      </div>

      {/* 4. White Card: Active Signals */}
      <div className="bg-white rounded-3xl p-6 shadow-sm border border-slate-100 flex flex-col justify-between hover:border-slate-200 transition-all">
        <div className="flex items-center justify-between">
          <span className="text-xs sm:text-sm font-medium text-slate-500">Active Signals</span>
          <div className="w-8 h-8 rounded-full bg-slate-50 border border-slate-200/60 flex items-center justify-center text-slate-700">
            <Activity size={16} />
          </div>
        </div>

        <div className="my-4">
          <div className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            850+
          </div>
        </div>

        <div className="flex items-center gap-1.5 text-xs text-emerald-600 font-medium">
          <span className="font-bold">↑ 8%</span>
          <span className="text-slate-400 font-normal">this cycle</span>
        </div>
      </div>
    </div>
  )
}
