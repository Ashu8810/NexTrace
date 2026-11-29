import { apiRequest } from './client'
import { assertAwareTime, assertTrajectoryId } from './trajectoryIntelligence'
import type { LeadQuery, LeadMetadata, LeadOverview, LeadPage, LeadDetail } from './leadTypes'
export type LeadFilters = Partial<LeadQuery>
export function leadQuery(filters: LeadFilters) {
  if (filters.as_of) assertAwareTime(filters.as_of)
  if (filters.supplier_id) assertTrajectoryId(filters.supplier_id)
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value == null || value === '') continue
    for (const item of Array.isArray(value) ? value : [value]) params.append(key, String(item))
  }
  return params.toString()
}
export const getLeadMetadata = (filters: LeadFilters, signal?: AbortSignal) => apiRequest<LeadMetadata>('/leads/metadata?' + leadQuery(filters), signal)
export const getLeadOverview = (filters: LeadFilters, signal?: AbortSignal) => apiRequest<LeadOverview>('/leads/overview?' + leadQuery(filters), signal)
export const getLeads = (filters: LeadFilters, signal?: AbortSignal) => apiRequest<LeadPage>('/leads?' + leadQuery(filters), signal)
export const getLeadDetail = (id: string, filters: LeadFilters, signal?: AbortSignal) => {
  assertTrajectoryId(id)
  return apiRequest<LeadDetail>(`/leads/${id}?` + leadQuery(filters), signal)
}
