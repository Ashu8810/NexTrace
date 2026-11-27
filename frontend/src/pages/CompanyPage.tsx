import { useCallback } from 'react'
import { ArrowLeft, ArrowUpRight, Building2 } from 'lucide-react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { getCompany } from '../api/client'
import { useApi } from '../hooks/useApi'
import { useWorkspace } from '../hooks/useWorkspace'
import { Badge, ErrorState, LoadingState } from '../components/Feedback'
import { initials, label, websiteUrl } from '../lib/format'
import type { CompanyDetail } from '../api/types'
import { CompanyInformation } from '../components/profile/CompanyInformation'
import { CompanyIdentifiers } from '../components/profile/CompanyIdentifiers'
import { CompanyLocations } from '../components/profile/CompanyLocations'
import { CompanyContacts } from '../components/profile/CompanyContacts'
import { CompanyIdentity } from '../components/profile/CompanyIdentity'

export function CompanyPage() {
  const { companyId = '' } = useParams()
  const location = useLocation()
  const { refreshVersion, refresh } = useWorkspace()
  const load = useCallback(
    (signal: AbortSignal) => getCompany(companyId, signal),
    [companyId],
  )
  const result = useApi(`company:${companyId}:${refreshVersion}`, load)
  const from: unknown = location.state?.from
  const back =
    typeof from === 'string' &&
    (from === '/accounts' || from.startsWith('/accounts?'))
      ? from
      : '/accounts'
  return (
    <>
      <Link className="back-link" to={back}>
        <ArrowLeft size={16} />
        Back to account directory
      </Link>
      {result.loading ? (
        <section className="panel">
          <LoadingState message="Loading company profile…" />
        </section>
      ) : result.error ? (
        <section className="panel">
          <ErrorState
            title={
              result.error.status === 404
                ? 'Company not found'
                : result.error.status === 422
                  ? 'Invalid company ID'
                  : 'Unable to load company profile'
            }
            message={
              result.error.status === 404
                ? 'This company ID does not exist in the current directory.'
                : result.error.message
            }
            onRetry={refresh}
          />
        </section>
      ) : result.data ? (
        <Profile company={result.data} />
      ) : null}
    </>
  )
}

function Profile({ company }: { company: CompanyDetail }) {
  const website = websiteUrl(company.website)
  return (
    <>
      <section className="profile-header panel">
        <span className="company-avatar large">
          {initials(company.legal_name)}
        </span>
        <div className="profile-heading">
          <div className="eyebrow">
            COMPANY PROFILE <span>/</span> ID{' '}
            {String(company.id).padStart(4, '0')}
          </div>
          <h1>{company.legal_name}</h1>
          <div className="profile-meta">
            <span>
              <Building2 size={14} />
              {company.industry || 'Industry not provided'}
            </span>
            <Badge>{label(company.status)}</Badge>
            <Badge
              tone={
                company.verification_status === 'synthetic'
                  ? 'amber'
                  : 'neutral'
              }
            >
              {label(company.verification_status)}
            </Badge>
          </div>
        </div>
        {website && (
          <a
            className="button secondary profile-website"
            href={website}
            target="_blank"
            rel="noreferrer"
          >
            Visit website <ArrowUpRight size={15} />
          </a>
        )}
      </section>
      <nav
        className="profile-section-nav"
        aria-label="Company profile sections"
      >
        <a href="#company-profile">Profile</a>
        <a href="#identifiers">
          Identifiers <span>{company.identifiers.length}</span>
        </a>
        <a href="#locations">
          Locations <span>{company.locations.length}</span>
        </a>
        <a href="#contacts">
          Contacts <span>{company.contacts.length}</span>
        </a>
      </nav>
      <div className="profile-grid">
        <div className="profile-sections">
          <CompanyInformation company={company} />
          <CompanyIdentifiers identifiers={company.identifiers} />
          <CompanyLocations locations={company.locations} />
          <CompanyContacts contacts={company.contacts} />
        </div>
        <CompanyIdentity company={company} />
      </div>
    </>
  )
}
