import { MapPin } from 'lucide-react'
import type { CompanyLocation } from '../../api/types'
import { dateLabel, label } from '../../lib/format'
import { Badge, EmptyState } from '../Feedback'
import { Field } from './Field'

export function CompanyLocations({
  locations,
}: {
  locations: CompanyLocation[]
}) {
  return (
    <section className="panel" id="locations">
      <div className="panel-heading">
        <div>
          <h2>
            <MapPin size={17} />
            Business locations <Badge>{locations.length}</Badge>
          </h2>
          <p>Registered locations and other source-reported addresses.</p>
        </div>
      </div>
      {locations.length ? (
        <div className="related-card-grid">
          {locations.map((place) => (
            <article className="related-card" key={place.id}>
              <div className="related-heading">
                <span className="related-icon">
                  <MapPin size={18} />
                </span>
                <h3>{label(place.address_type)}</h3>
                {place.is_primary && <Badge tone="purple">Primary</Badge>}
              </div>
              <p className="location-address">
                {[
                  place.address_line,
                  place.city,
                  place.district,
                  place.state,
                  place.pin_code,
                  place.country,
                ]
                  .filter(Boolean)
                  .join(', ')}
              </p>
              <dl className="compact-fields">
                <Field name="Coordinates">
                  {place.latitude != null && place.longitude != null
                    ? `${place.latitude}, ${place.longitude}`
                    : null}
                </Field>
                <Field name="Confidence">
                  {Math.round(place.confidence * 100)}%
                </Field>
                <Field name="Observed">{dateLabel(place.observed_at)}</Field>
                <Field name="Source / location">
                  {place.source_id} / {place.id}
                </Field>
              </dl>
            </article>
          ))}
        </div>
      ) : (
        <EmptyState
          title="No locations available"
          description="No business locations were returned for this company."
        />
      )}
    </section>
  )
}
