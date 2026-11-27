import { useOutletContext } from 'react-router-dom'
import type { ConnectionState } from './useConnection'

export interface WorkspaceContext {
  connection: ConnectionState
  refreshVersion: number
  refresh: () => void
}

export function useWorkspace() {
  return useOutletContext<WorkspaceContext>()
}
