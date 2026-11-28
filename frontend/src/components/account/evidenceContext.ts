import { createContext } from 'react'
export const EvidenceContext = createContext<(id: number) => void>(() => {})
