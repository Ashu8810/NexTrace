import { useState } from 'react'
import {
  Search,
  Filter,
  MoreHorizontal,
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
  const [selectedIds, setSelectedIds] = useState<number[]>([])

  const filteredCompanies = companies.filter((c) =>
    c.legal_name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    (c.industry && c.industry.toLowerCase().includes(searchTerm.toLowerCase()))
  )

  const toggleSelectAll = () => {
    if (selectedIds.length === filteredCompanies.length) {
      setSelectedIds([])
    } else {
      setSelectedIds(filteredCompanies.map((c) => c.id))
    }
  }

  const toggleSelectOne = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    )
  }

  return (
    <div className="bg-white rounded-3xl p-6 shadow-sm border border-slate-100 flex flex-col justify-between">
      {/* Header with Title and Search/Filter pills */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-5">
        <div>
          <h3 className="text-base sm:text-lg font-bold text-slate-900 tracking-tight">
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
              className="pl-9 pr-3 py-1.5 bg-[#f4f5f8] border border-transparent rounded-full text-xs text-slate-700 placeholder-slate-400 focus:outline-none focus:border-slate-300 focus:bg-white transition-all w-36 sm:w-48"
            />
          </div>

          {/* Filter button pill */}
          <button className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#f4f5f8] border border-slate-200/50 text-xs font-semibold text-slate-700 hover:bg-slate-200/80 transition-all">
            <span>Filter</span>
            <Filter size={13} className="text-slate-500" />
          </button>
        </div>
      </div>

      {/* Table Component */}
      <div className="overflow-x-auto -mx-6 px-6">
        <table className="w-full text-left border-collapse !bg-white">
          <thead>
            <tr className="border-b border-slate-100 text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
              <th className="py-3 px-3 w-8 !bg-transparent !border-b !border-slate-100 !text-slate-400">
                <input
                  type="checkbox"
                  checked={
                    filteredCompanies.length > 0 &&
                    selectedIds.length === filteredCompanies.length
                  }
                  onChange={toggleSelectAll}
                  className="rounded border-slate-300 text-orange-500 focus:ring-orange-400 w-3.5 h-3.5 cursor-pointer accent-[#ff5a27]"
                />
              </th>
              <th className="py-3 px-3 !bg-transparent !border-b !border-slate-100 !text-slate-400 font-semibold">Entity ID</th>
              <th className="py-3 px-3 !bg-transparent !border-b !border-slate-100 !text-slate-400 font-semibold">Company</th>
              <th className="py-3 px-3 !bg-transparent !border-b !border-slate-100 !text-slate-400 font-semibold">Industry</th>
              <th className="py-3 px-3 !bg-transparent !border-b !border-slate-100 !text-slate-400 font-semibold">Confidence</th>
              <th className="py-3 px-3 !bg-transparent !border-b !border-slate-100 !text-slate-400 font-semibold">Status</th>
              <th className="py-3 px-3 text-right !bg-transparent !border-b !border-slate-100 !text-slate-400 font-semibold">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-50 text-xs font-medium text-slate-600">
            {loading ? (
              <tr>
                <td colSpan={7} className="py-8 text-center text-slate-400 !bg-transparent !border-0">
                  Loading accounts...
                </td>
              </tr>
            ) : filteredCompanies.length === 0 ? (
              <tr>
                <td colSpan={7} className="py-8 text-center text-slate-400 !bg-transparent !border-0">
                  No accounts found
                </td>
              </tr>
            ) : (
              filteredCompanies.map((company) => {
                const isSelected = selectedIds.includes(company.id)
                const isVerified =
                  company.verification_status === 'verified' ||
                  company.status === 'verified'
                const isSynthetic =
                  company.verification_status === 'synthetic' ||
                  company.status === 'synthetic'

                return (
                  <tr
                    key={company.id}
                    className={`hover:bg-slate-50/80 transition-colors ${
                      isSelected ? 'bg-orange-50/40' : ''
                    }`}
                  >
                    {/* Checkbox */}
                    <td className="py-3.5 px-3 !bg-transparent !border-b !border-slate-100">
                      <input
                        type="checkbox"
                        checked={isSelected}
                        onChange={() => toggleSelectOne(company.id)}
                        className="rounded border-slate-300 text-orange-500 focus:ring-orange-400 w-3.5 h-3.5 cursor-pointer accent-[#ff5a27]"
                      />
                    </td>

                    {/* ID */}
                    <td className="py-3.5 px-3 font-mono text-[11px] text-slate-400 !bg-transparent !border-b !border-slate-100">
                      NX_{String(company.id).padStart(6, '0')}
                    </td>

                    {/* Company Legal Name + Avatar */}
                    <td className="py-3.5 px-3 !bg-transparent !border-b !border-slate-100">
                      <Link
                        to={`/accounts/${company.id}`}
                        className="flex items-center gap-2.5 group !text-inherit !no-underline"
                      >
                        <div
                          className={`w-7 h-7 rounded-lg flex items-center justify-center font-bold text-xs ${getAvatarBg(
                            company.legal_name
                          )} shadow-xs`}
                        >
                          {initials(company.legal_name)}
                        </div>
                        <span className="font-semibold text-slate-900 group-hover:text-[#ff5a27] transition-colors truncate max-w-[150px] sm:max-w-[200px]">
                          {company.legal_name}
                        </span>
                      </Link>
                    </td>

                    {/* Industry */}
                    <td className="py-3.5 px-3 text-slate-500 truncate max-w-[120px] !bg-transparent !border-b !border-slate-100">
                      {company.industry || 'General Industry'}
                    </td>

                    {/* Confidence percentage bar */}
                    <td className="py-3.5 px-3 !bg-transparent !border-b !border-slate-100">
                      <div className="flex items-center gap-2">
                        <div className="w-16 h-1.5 rounded-full bg-slate-100 overflow-hidden">
                          <div
                            className="h-full bg-emerald-500 rounded-full"
                            style={{
                              width: `${Math.round(
                                (company.identity_confidence ?? 0.85) * 100
                              )}%`,
                            }}
                          />
                        </div>
                        <span className="font-mono text-[11px] text-slate-500">
                          {Math.round(
                            (company.identity_confidence ?? 0.85) * 100
                          )}
                          %
                        </span>
                      </div>
                    </td>

                    {/* Status Pill */}
                    <td className="py-3.5 px-3 !bg-transparent !border-b !border-slate-100">
                      <div className="flex items-center gap-1.5">
                        <span
                          className={`w-1.5 h-1.5 rounded-full ${
                            isVerified
                              ? 'bg-emerald-500'
                              : isSynthetic
                              ? 'bg-amber-500'
                              : 'bg-rose-500'
                          }`}
                        />
                        <span
                          className={`font-semibold capitalize text-[11px] ${
                            isVerified
                              ? 'text-emerald-700'
                              : isSynthetic
                              ? 'text-amber-700'
                              : 'text-rose-700'
                          }`}
                        >
                          {isVerified
                            ? 'Completed'
                            : isSynthetic
                            ? 'In Progress'
                            : 'Pending'}
                        </span>
                      </div>
                    </td>

                    {/* Action Button */}
                    <td className="py-3.5 px-3 text-right !bg-transparent !border-b !border-slate-100">
                      <Link
                        to={`/accounts/${company.id}`}
                        className="inline-flex items-center justify-center w-7 h-7 rounded-full text-slate-400 hover:text-slate-800 hover:bg-slate-100 transition-colors !text-inherit !no-underline"
                      >
                        <MoreHorizontal size={15} />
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
      <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-xs">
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
