import { Building2, ArrowUpRight } from 'lucide-react'
import type { CompanyDetail } from '../../api/types'
import { dateLabel, websiteUrl } from '../../lib/format'
import { Field } from './Field'

export function CompanyInformation({ company }: { company: CompanyDetail }) {
  const website = websiteUrl(company.website)
  // Update the product reference in shipped demo copy without changing stored evidence.
  const description =
    company.verification_status === 'synthetic'
      ? company.description?.replaceAll(
          'NexTrace demonstration',
          'NexTrack demonstration',
        )
      : company.description
  return (
    <section className="panel" id="company-profile">
      <div className="panel-heading">
        <div>
          <h2>
            <Building2 size={17} />
            Company profile
          </h2>
          <p>Current canonical account information.</p>
        </div>
      </div>
      {description && <p className="company-description">{description}</p>}
      <dl className="detail-grid">
        <Field name="Legal name">{company.legal_name}</Field>
        <Field name="Industry">{company.industry}</Field>
        <Field name="Company size">{company.company_size}</Field>
        <Field name="Website">
          {website ? (
            <a
              className="text-link break-anywhere"
              href={website}
              target="_blank"
              rel="noreferrer"
            >
              {company.website}
              <ArrowUpRight size={13} />
            </a>
          ) : (
            company.website
          )}
        </Field>
        <Field name="Normalized name">{company.normalized_name}</Field>
        <Field name="Last profile update">
          {dateLabel(company.updated_at)}
        </Field>
      </dl>
    </section>
  )
}
