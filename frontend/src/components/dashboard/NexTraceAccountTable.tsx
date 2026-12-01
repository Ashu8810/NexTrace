import { useState } from 'react'
import {
  Search,
  Filter,
  ArrowUpRight,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import type { CompanySummary } from '../../api/types'
import { initials } from '../../lib/format'

interface NexTraceAccountTableProps {
  companies: CompanySummary[]
  loading?: boolean
}

// Generate pleasing consistent pastel avatar colors based on company name
function getAvatarBg(name: string): string {
  const colors = [
    'bg-blue-100 text-blue-700',
    'bg-amber-100 text-amber-800',
    'bg-emerald-100 text-emerald-800',
    'bg-purple-100 text-purple-800',
    'bg-rose-100 text-rose-800',
    'bg-indigo-100 text-indigo-800',
  ]
  let hash = 0
  for (let i = 0; i < name.length; i++) {
    hash = name.charCodeAt(i) + ((hash << 5) - hash)
  }
  return colors[Math.abs(hash) % colors.length]
}

export function NexTraceAccountTable({
  companies,
  loading = false,
}: NexTraceAccountTableProps) {
  const [searchTerm, setSearchTerm] = useState('')
  const [statusFilter, setStatusFilter] = useState<'all' | 'verified' | 'synthetic'>('all')
  const [filterMenuOpen, setFilterMenuOpen] = useState(false)

  const filteredCompanies = companies.filter((c) => {
    const matchesSearch =
      c.legal_name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (c.industry && c.industry.toLowerCase().includes(searchTerm.toLowerCase())) ||
      String(c.id).includes(searchTerm.trim())
    const isVerified = c.verification_status === 'verified' || c.status === 'verified'
    const isSynthetic = c.verification_status === 'synthetic' || c.status === 'synthetic'
    const matchesStatus =
      statusFilter === 'all' ||
      (statusFilter === 'verified' && isVerified) ||
      (statusFilter === 'synthetic' && isSynthetic)
    return matchesSearch && matchesStatus
  })

  return (
    <div className="bg-white dark:bg-[#181820] rounded-3xl p-6 shadow-sm border border-slate-100 dark:border-white/10 flex flex-col justify-between">
      {/* Header with Title and Search/Filter pills */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-5">
        <div>
          <h3 className="text-base sm:text-lg font-bold text-slate-900 dark:text-white tracking-tight">
            Recent Accounts
          </h3>
          <p className="text-xs text-slate-400">
            Canonical enterprise identities in current workspace
          </p>
        </div>

        <div className="flex items-center gap-2">
          {/* Search pill */}
          <div className="relative flex items-center">
            <Search
              size={15}
              className="absolute left-3 text-slate-400 pointer-events-none"
            />
            <input
              type="text"
              placeholder="Search..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="pl-9 pr-3 py-1.5 bg-[#f4f5f8] dark:bg-[#1f1f29] border border-transparent dark:border-white/10 rounded-full text-xs text-slate-700 dark:text-slate-200 placeholder-slate-400 focus:outline-none focus:border-slate-300 dark:focus:border-[#ff5a27] focus:bg-white dark:focus:bg-[#242430] transition-all w-36 sm:w-48"
            />
          </div>

          {/* Filter button pill */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setFilterMenuOpen((open) => !open)}
              className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-full border text-xs font-semibold transition-all ${
                statusFilter !== 'all'
                  ? 'bg-[#18181b] dark:bg-[#ff5a27] text-white border-[#18181b] dark:border-[#ff5a27]'
                  : 'bg-[#f4f5f8] dark:bg-[#1f1f29] border-slate-200/50 dark:border-white/10 text-slate-700 dark:text-slate-200 hover:bg-slate-200/80 dark:hover:bg-white/10'
              }`}
            >
              <span>
                {statusFilter === 'all'
                  ? 'Filter'
                  : statusFilter === 'verified'
                  ? 'Verified'
                  : 'Synthetic'}
              </span>
              <Filter size={13} className={statusFilter !== 'all' ? 'text-white' : 'text-slate-500 dark:text-slate-400'} />
            </button>
            {filterMenuOpen && (
              <div className="absolute right-0 mt-1.5 w-36 bg-white dark:bg-[#1f1f29] border border-slate-100 dark:border-white/10 rounded-2xl shadow-lg p-1.5 z-30">
                {(['all', 'verified', 'synthetic'] as const).map((option) => (
                  <button
                    key={option}
                    type="button"
                    onClick={() => {
                      setStatusFilter(option)
                      setFilterMenuOpen(false)
                    }}
                    className={`w-full text-left px-3 py-1.5 rounded-xl text-xs font-medium capitalize transition-colors ${
                      statusFilter === option
                        ? 'bg-orange-50 dark:bg-orange-500/20 text-[#ff5a27] font-semibold'
                        : 'text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-white/5'
                    }`}
                  >
                    {option === 'all' ? 'All accounts' : option}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Table Component */}
      <div className="overflow-x-auto">
        <table className="recent-accounts-table w-full text-left border-collapse !bg-white dark:!bg-transparent">
          <thead>
            <tr className="border-b border-slate-100 dark:border-white/10 text-[10px] font-semibold text-slate-400 uppercase tracking-wider">
              <th className="py-3 !bg-transparent !border-b !border-slate-100 dark:!border-white/10 !text-slate-400 font-semibold whitespace-nowrap">ID</th>
              <th className="py-3 !bg-transparent !border-b !border-slate-100 dark:!border-white/10 !text-slate-400 font-semibold whitespace-nowrap">Company</th>
              <th className="py-3 !bg-transparent !border-b !border-slate-100 dark:!border-white/10 !text-slate-400 font-semibold whitespace-nowrap">Industry</th>
              <th className="py-3 !bg-transparent !border-b !border-slate-100 dark:!border-white/10 !text-slate-400 font-semibold whitespace-nowrap">Confidence</th>
              <th className="py-3 !bg-transparent !border-b !border-slate-100 dark:!border-white/10 !text-slate-400 font-semibold whitespace-nowrap">Status</th>
              <th className="py-3 text-right !bg-transparent !border-b !border-slate-100 dark:!border-white/10 !text-slate-400 font-semibold whitespace-nowrap">View</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-50 dark:divide-white/5 text-xs font-medium text-slate-600 dark:text-slate-300">
            {loading ? (
              <tr>
                <td colSpan={6} className="py-8 text-center text-slate-400 !bg-transparent !border-0">
                  Loading accounts...
                </td>
              </tr>
            ) : filteredCompanies.length === 0 ? (
              <tr>
                <td colSpan={6} className="py-8 text-center text-slate-400 !bg-transparent !border-0">
                  No accounts found
                </td>
              </tr>
            ) : (
              filteredCompanies.map((company) => {
                const isVerified =
                  company.verification_status === 'verified' ||
                  company.status === 'verified'
                const isSynthetic =
                  company.verification_status === 'synthetic' ||
                  company.status === 'synthetic'
                const confidencePct = Math.round(
                  (company.identity_confidence ?? 0.85) * 100
                )

                return (
                  <tr
                    key={company.id}
                    className="hover:bg-slate-50/80 dark:hover:bg-white/5 transition-colors"
                  >
                    {/* ID */}
                    <td className="py-3 font-mono text-[11px] text-slate-400 whitespace-nowrap !bg-transparent !border-b !border-slate-100 dark:!border-white/5">
                      #{String(company.id).padStart(4, '0')}
                    </td>

                    {/* Company Legal Name + Avatar */}
                    <td className="py-3 !bg-transparent !border-b !border-slate-100 dark:!border-white/5">
                      <Link
                        to={`/accounts/${company.id}`}
                        className="flex items-center gap-2 group !text-inherit !no-underline"
                      >
                        <div
                          className={`w-7 h-7 shrink-0 rounded-lg flex items-center justify-center font-bold text-[11px] ${getAvatarBg(
                            company.legal_name
                          )} shadow-xs`}
                        >
                          {initials(company.legal_name)}
                        </div>
                        <span className="font-semibold text-slate-900 dark:text-slate-100 group-hover:text-[#ff5a27] transition-colors truncate max-w-[140px] xl:max-w-[170px] 2xl:max-w-[220px]">
                          {company.legal_name}
                        </span>
                      </Link>
                    </td>

                    {/* Industry */}
                    <td className="py-3 text-slate-500 dark:text-slate-400 !bg-transparent !border-b !border-slate-100 dark:!border-white/5">
                      <span className="block truncate max-w-[95px] xl:max-w-[120px] 2xl:max-w-[160px]">
                        {company.industry || 'General Industry'}
                      </span>
                    </td>

                    {/* Confidence percentage bar */}
                    <td className="py-3 whitespace-nowrap !bg-transparent !border-b !border-slate-100 dark:!border-white/5">
                      <div className="flex items-center gap-1.5">
                        <div className="w-10 h-1.5 rounded-full bg-slate-100 dark:bg-white/10 overflow-hidden shrink-0">
                          <div
                            className="h-full bg-emerald-500 rounded-full"
                            style={{ width: `${confidencePct}%` }}
                          />
                        </div>
                        <span className="font-mono text-[11px] text-slate-600 dark:text-slate-300 font-semibold">
                          {confidencePct}%
                        </span>
                      </div>
                    </td>

                    {/* Status Pill */}
                    <td className="py-3 whitespace-nowrap !bg-transparent !border-b !border-slate-100 dark:!border-white/5">
                      <span
                        className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                          isVerified
                            ? 'bg-emerald-50 dark:bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                            : isSynthetic
                            ? 'bg-amber-50 dark:bg-amber-500/15 text-amber-700 dark:text-amber-300'
                            : 'bg-slate-100 dark:bg-white/10 text-slate-600 dark:text-slate-300'
                        }`}
                      >
                        <span
                          className={`w-1.5 h-1.5 rounded-full ${
                            isVerified
                              ? 'bg-emerald-500'
                              : isSynthetic
                              ? 'bg-amber-500'
                              : 'bg-slate-400'
                          }`}
                        />
                        {isVerified
                          ? 'Verified'
                          : isSynthetic
                          ? 'Synthetic'
                          : 'Active'}
                      </span>
                    </td>

                    {/* Action Button */}
                    <td className="py-3 text-right whitespace-nowrap !bg-transparent !border-b !border-slate-100 dark:!border-white/5">
                      <Link
                        to={`/accounts/${company.id}`}
                        title={`Inspect ${company.legal_name}`}
                        className="inline-flex items-center justify-center w-7 h-7 rounded-full text-slate-600 dark:text-slate-300 hover:text-white hover:bg-[#18181b] dark:hover:bg-[#ff5a27] bg-slate-50 dark:bg-white/5 border border-slate-200/70 dark:border-white/10 transition-all !no-underline"
                      >
                        <ArrowUpRight size={13} />
                      </Link>
                    </td>
                  </tr>
                )
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Footer link to explore all */}
      <div className="mt-4 pt-3 border-t border-slate-100 dark:border-white/10 flex items-center justify-between text-xs">
        <span className="text-slate-400">
          Showing {filteredCompanies.length} accounts
        </span>
        <Link
          to="/accounts"
          className="inline-flex items-center gap-1 font-semibold text-[#ff5a27] hover:underline"
        >
          <span>View all directory accounts</span>
          <ArrowUpRight size={13} />
        </Link>
      </div>
    </div>
  )
}
