import { apiRequest } from './client'
import { assertAwareTime, assertTrajectoryId } from './trajectoryIntelligence'
import type { AccountGeography, TerritoryQuery, TerritoryMetadata, TerritoryOverview, TerritoryRegions, TerritoryCompanies, TerritoryProducts } from './territoryTypes'
export type TerritoryFilters = Partial<TerritoryQuery>
export function territoryQuery(filters: TerritoryFilters) {
  const p=new URLSearchParams()
  for(const [k,v] of Object.entries(filters)) if(v!==null&&v!==undefined&&v!=='')p.set(k,String(v))
  if(filters.as_of)assertAwareTime(filters.as_of)
  if(filters.supplier_id)assertTrajectoryId(filters.supplier_id)
  if(filters.product_id)assertTrajectoryId(filters.product_id)
  return p.toString()
}
export const getTerritoryMetadata=(filters:TerritoryFilters={},signal?:AbortSignal)=>apiRequest<TerritoryMetadata>('/territories/metadata?'+territoryQuery(filters),signal)
export const getTerritoryOverview=(filters:TerritoryFilters,signal?:AbortSignal)=>apiRequest<TerritoryOverview>('/territories/overview?'+territoryQuery(filters),signal)
export const getTerritoryRegions=(filters:TerritoryFilters,signal?:AbortSignal)=>apiRequest<TerritoryRegions>('/territories/regions?'+territoryQuery(filters),signal)
export const getTerritoryCompanies=(filters:TerritoryFilters,signal?:AbortSignal)=>apiRequest<TerritoryCompanies>('/territories/companies?'+territoryQuery(filters),signal)
export const getTerritoryProducts=(filters:TerritoryFilters,signal?:AbortSignal)=>apiRequest<TerritoryProducts>('/territories/products?'+territoryQuery(filters),signal)
export function getAccountGeography(id:string,asOf:string,scope:AccountGeography['scope'],signal?:AbortSignal) {
  assertTrajectoryId(id);assertAwareTime(asOf)
  return apiRequest<AccountGeography>(`/companies/${id}/geography?${new URLSearchParams({as_of:asOf,scope})}`,signal)
}
