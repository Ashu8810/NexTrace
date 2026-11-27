import { Fingerprint, Globe } from 'lucide-react'
import type { CompanyDetail } from '../../api/types'
import { label } from '../../lib/format'
import { Field } from './Field'

export function CompanyIdentity({ company }: { company: CompanyDetail }) {
  return (
    <aside className="profile-aside">
      <section className="panel identity-panel">
        <div className="section-symbol">
          <Fingerprint size={22} />
        </div>
        <div className="eyebrow">ACCOUNT IDENTITY</div>
        <strong className="identity-score">
          {Math.round(company.identity_confidence * 100)}
          <span>%</span>
        </strong>
        <h3>Identity confidence</h3>
        <p>
          Stored confidence in this canonical company identity. This is an
          evidence weight, not a probability.
        </p>
        <div className="identity-divider" />
        <dl>
          <Field name="Verification">
            {label(company.verification_status)}
          </Field>
          <Field name="Account status">{label(company.status)}</Field>
          <Field name="Entity ID">{company.id}</Field>
        </dl>
      </section>
      <div className="profile-note">
        <Globe size={16} />
        <p>
          Profiles reflect existing backend records. Missing information is
          shown as not provided.
        </p>
      </div>
    </aside>
  )
}
