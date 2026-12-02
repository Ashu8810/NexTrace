import { useCallback, useMemo, useState } from 'react'
import { Outlet } from 'react-router-dom'
import { useConnection } from '../hooks/useConnection'
import type { WorkspaceContext } from '../hooks/useWorkspace'
import { NexTraceDock } from './dashboard/NexTraceDock'
import { NexTraceTopNav } from './dashboard/NexTraceTopNav'

export function AppShell() {
  const [refreshVersion, setRefreshVersion] = useState(0)
  const { connection, refreshConnection } = useConnection()

  const refresh = useCallback(() => {
    refreshConnection()
    setRefreshVersion((value) => value + 1)
  }, [refreshConnection])

  const workspace = useMemo(
    () => ({ connection, refreshVersion, refresh }) satisfies WorkspaceContext,
    [connection, refreshVersion, refresh]
  )

  return (
    <div className="min-h-screen bg-[#dce0e8] dark:bg-[#09090b] text-slate-900 dark:text-slate-100 p-0 sm:p-4 md:p-6 flex items-stretch sm:items-center justify-center font-sans antialiased transition-colors duration-200 overflow-x-clip">
      {/* Outer Rounded Container Canvas */}
      <div className="w-full min-w-0 max-w-[1520px] min-h-screen sm:min-h-[92vh] bg-[#f4f5f8] dark:bg-[#111116] rounded-none sm:rounded-[36px] shadow-2xl border-0 sm:border border-white/70 dark:border-white/10 overflow-hidden flex flex-col transition-colors duration-200">
        {/* Top Header Navbar */}
        <div className="px-3 sm:px-6 pt-3 sm:pt-4 pb-2">
          <NexTraceTopNav connection={connection} onRefresh={refresh} />
        </div>

        {/* Content Body with Left Dock (Desktop) and Main Area */}
        <div className="flex-1 flex min-w-0 overflow-hidden">
          {/* Left Navigation Dock */}
          <div className="hidden lg:flex pl-4 pr-1 py-2">
            <NexTraceDock />
          </div>

          {/* Main Workspace Outlet */}
          <main className="flex-1 min-w-0 overflow-y-auto px-3 sm:px-6 lg:px-8 pb-8 pt-2">
            <Outlet context={workspace} />
          </main>
        </div>
      </div>
    </div>
  )
}
