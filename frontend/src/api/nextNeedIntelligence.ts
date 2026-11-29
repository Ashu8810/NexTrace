import { apiRequest } from './client'
import { assertAwareTime, assertTrajectoryId } from './trajectoryIntelligence'
import type { NextNeedQuery, NextNeedMetadata, NextNeedOverview, NextNeedPage, NextNeedDetail } from './nextNeedTypes'
export type NextNeedFilters = Partial<NextNeedQuery>
export function nextNeedQuery(filters: NextNeedFilters) {
  if (filters.as_of) assertAwareTime(filters.as_of)
  for (const id of [filters.company_id, filters.supplier_id, ...(filters.product_ids || [])]) if (id) assertTrajectoryId(id)
  const p = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) if (value !== undefined && value !== null && value !== '') {
    for (const item of Array.isArray(value) ? value : [value]) p.append(key, String(item))
  }
  return p.toString()
}
export const getNextNeedMetadata = async (filters: NextNeedFilters, signal?: AbortSignal) => apiRequest<NextNeedMetadata>('/next-needs/metadata?' + nextNeedQuery(filters), signal)
export const getNextNeedOverview = async (id: string, filters: NextNeedFilters, signal?: AbortSignal) => {
  assertTrajectoryId(id); return apiRequest<NextNeedOverview>(`/companies/${id}/next-needs/overview?` + nextNeedQuery(filters), signal)
}
export const getNextNeeds = async (id: string, filters: NextNeedFilters, signal?: AbortSignal) => {
  assertTrajectoryId(id); return apiRequest<NextNeedPage>(`/companies/${id}/next-needs?` + nextNeedQuery(filters), signal)
}
export const getNextNeedDetail = async (id: string, product: string, filters: NextNeedFilters, signal?: AbortSignal) => {
  assertTrajectoryId(id); assertTrajectoryId(product)
  return apiRequest<NextNeedDetail>(`/companies/${id}/next-needs/${product}?` + nextNeedQuery(filters), signal)
}
