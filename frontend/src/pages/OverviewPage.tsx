import { useCallback } from 'react'
import { getCompanies } from '../api/client'
import { useApi } from '../hooks/useApi'
import { useWorkspace } from '../hooks/useWorkspace'
import { CONNECTION_LABELS } from '../hooks/useConnection'
import { NexTraceAccountsSummary } from '../components/dashboard/NexTraceAccountsSummary'
import { NexTraceStatCards } from '../components/dashboard/NexTraceStatCards'
import { NexTraceAccountTable } from '../components/dashboard/NexTraceAccountTable'
import { NexTraceActivityChart } from '../components/dashboard/NexTraceActivityChart'

export function OverviewPage() {
  const { connection, refreshVersion, refresh } = useWorkspace()

  const load = useCallback(
    (signal: AbortSignal) => getCompanies({ pageSize: 6 }, signal),
    []
  )
  const companies = useApi(`overview:${refreshVersion}`, load)
  const connected = connection.phase === 'connected'
  const connectionInfo = CONNECTION_LABELS[connection.phase]

  return (
    <div className="flex flex-col gap-6 w-full">
      {/* Top Greeting Header (exactly like screenshot "Good morning, Sajibur") */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Good day, Intelligence Lead
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
            Stay on top of your industrial network, verify canonical entities, and monitor signals.
          </p>
        </div>
      </div>

      {/* Main 12-Column Responsive Bento Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Column (Accounts summary, Coverage Progress Bar, Workspace Modules) -> 4 cols */}
        <div className="lg:col-span-4 w-full min-w-0">
          <NexTraceAccountsSummary
            totalAccounts={companies.data?.total}
            items={companies.data?.items}
            loading={companies.loading}
            onRefresh={refresh}
            connected={connected}
          />
        </div>

        {/* Right Area (Stat Cards + Activity Chart above full-width Recent Accounts Table) -> 8 cols */}
        <div className="lg:col-span-8 flex flex-col gap-6 w-full min-w-0">
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-stretch">
            <div className="xl:col-span-7 flex w-full min-w-0">
              <NexTraceStatCards
                totalCompanies={companies.data?.total}
                loading={companies.loading}
                connected={connected}
                connectionLabel={connectionInfo.label}
              />
            </div>

            <div className="xl:col-span-5 flex w-full min-w-0">
              <NexTraceActivityChart />
            </div>
          </div>

          <NexTraceAccountTable
            companies={companies.data?.items ?? []}
            loading={companies.loading}
          />
        </div>
      </div>
    </div>
  )
}
