import { Mail, Phone, Users } from 'lucide-react'
import type { CompanyContact } from '../../api/types'
import { dateLabel, initials } from '../../lib/format'
import { Badge, EmptyState } from '../Feedback'
import { Field } from './Field'

export function CompanyContacts({ contacts }: { contacts: CompanyContact[] }) {
  return (
    <section className="panel" id="contacts">
      <div className="panel-heading">
        <div>
          <h2>
            <Users size={17} />
            Business contacts <Badge>{contacts.length}</Badge>
          </h2>
          <p>Contact details and their recorded purpose.</p>
        </div>
      </div>
      {contacts.length ? (
        <div className="related-card-grid">
          {contacts.map((contact) => (
            <article className="related-card" key={contact.id}>
              <div className="contact-name">
                <span className="company-avatar">
                  {initials(contact.full_name || 'Contact')}
                </span>
                <div>
                  <h3>{contact.full_name || 'Name not provided'}</h3>
                  <span>
                    {contact.designation || 'Designation not provided'}
                  </span>
                </div>
              </div>
              <div className="contact-lines">
                <div>
                  <Mail size={14} />
                  <span className="break-anywhere">
                    {contact.work_email || 'Email not provided'}
                  </span>
                </div>
                <div>
                  <Phone size={14} />
                  <span>{contact.phone || 'Phone not provided'}</span>
                </div>
              </div>
              <dl className="compact-fields">
                <Field name="Purpose">{contact.purpose}</Field>
                <Field name="Retain until">
                  {dateLabel(contact.retain_until)}
                </Field>
                <Field name="Confidence">
                  {Math.round(contact.confidence * 100)}%
                </Field>
                <Field name="Source / contact">
                  {contact.source_id} / {contact.id}
                </Field>
              </dl>
            </article>
          ))}
        </div>
      ) : (
        <EmptyState
          title="No contacts available"
          description="No business contacts were returned for this company."
        />
      )}
    </section>
  )
}
