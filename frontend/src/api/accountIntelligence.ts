import { apiRequest, ApiError } from './client'
import type {
  BriefResponse,
  PurchasesResponse,
  ActivityResponse,
  SignalsResponse,
  IdentityResponse,
  OpportunitiesResponse,
  EvidenceResponse,
} from './accountTypes'

export interface AccountQuery {
  as_of?: string
  page?: number
  page_size?: number
  session_page?: number
  session_page_size?: number
  seller_company_id?: number
  evidence_id?: number | string
}

function read<T>(
  id: string,
  section: string,
  query: AccountQuery,
  signal?: AbortSignal,
) {
  if (
    query.as_of &&
    (!/(Z|[+-]\d{2}:\d{2})$/i.test(query.as_of) ||
      Number.isNaN(Date.parse(query.as_of)))
  ) {
    return Promise.reject(
      new ApiError(
        'Reference time must be a valid timezone-aware ISO timestamp.',
        422,
      ),
    )
  }
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query))
    if (value !== undefined) params.set(key, String(value))
  return apiRequest<T>(
    `/companies/${encodeURIComponent(id)}/${section}?${params}`,
    signal,
  )
}

export const getBrief = (
  id: string,
  query: AccountQuery = {},
  signal?: AbortSignal,
) => read<BriefResponse>(id, 'brief', query, signal)
export const getPurchases = (
  id: string,
  query: AccountQuery,
  signal?: AbortSignal,
) => read<PurchasesResponse>(id, 'purchases', query, signal)
export const getActivity = (
  id: string,
  query: AccountQuery,
  signal?: AbortSignal,
) => read<ActivityResponse>(id, 'activity', query, signal)
export const getSignals = (
  id: string,
  query: AccountQuery,
  signal?: AbortSignal,
) => read<SignalsResponse>(id, 'signals', query, signal)
export const getIdentity = (
  id: string,
  query: AccountQuery,
  signal?: AbortSignal,
) => read<IdentityResponse>(id, 'identity', query, signal)
export const getOpportunities = (
  id: string,
  query: AccountQuery,
  signal?: AbortSignal,
) => read<OpportunitiesResponse>(id, 'opportunities', query, signal)
export const getEvidence = (
  id: string,
  query: AccountQuery,
  signal?: AbortSignal,
) => read<EvidenceResponse>(id, 'evidence', query, signal)
