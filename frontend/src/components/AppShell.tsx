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
    <div className="min-h-screen bg-[#dce0e8] text-slate-900 p-2 sm:p-4 md:p-6 flex items-center justify-center font-sans antialiased">
      {/* Outer Rounded Container Canvas (matching the exact aesthetic frame from the reference screenshot) */}
      <div className="w-full max-w-[1520px] min-h-[92vh] bg-[#f4f5f8] rounded-[36px] shadow-2xl border border-white/70 overflow-hidden flex flex-col">
        {/* Top Header Navbar */}
        <div className="px-6 pt-4 pb-2">
          <NexTraceTopNav connection={connection} onRefresh={refresh} />
        </div>

        {/* Content Body with Left Dock and Main Area */}
        <div className="flex-1 flex overflow-hidden">
          {/* Left Navigation Dock */}
          <div className="hidden md:flex pl-4 pr-1 py-2">
            <NexTraceDock />
          </div>

          {/* Main Workspace Outlet */}
          <main className="flex-1 overflow-y-auto px-4 sm:px-6 lg:px-8 pb-8 pt-2">
            <Outlet context={workspace} />
          </main>
        </div>
      </div>
    </div>
  )
}
