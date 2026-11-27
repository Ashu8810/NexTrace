export interface CompanySummary {
  id: number
  legal_name: string
  normalized_name: string
  industry: string | null
  description: string | null
  website: string | null
  company_size: string | null
  status: string
  identity_confidence: number
  verification_status: string
  updated_at: string
}

export interface CompanyIdentifier {
  id: number
  company_id: number
  source_id: number
  kind: string
  original_value: string
  normalized_value: string
  verified: boolean
  first_seen: string
  last_seen: string
}

export interface CompanyLocation {
  id: number
  company_id: number
  source_id: number
  address_type: string
  address_line: string | null
  city: string | null
  district: string | null
  state: string | null
  country: string
  pin_code: string | null
  latitude: number | null
  longitude: number | null
  is_primary: boolean
  confidence: number
  observed_at: string
}

export interface CompanyContact {
  id: number
  company_id: number | null
  source_id: number
  full_name: string | null
  designation: string | null
  work_email: string | null
  phone: string | null
  purpose: string
  retain_until: string
  confidence: number
}

export interface CompanyDetail extends CompanySummary {
  identifiers: CompanyIdentifier[]
  locations: CompanyLocation[]
  contacts: CompanyContact[]
}

export interface CompanyList {
  items: CompanySummary[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface HealthResponse {
  status: 'ok' | 'degraded'
  database: 'connected' | 'unavailable'
  version: string
}
