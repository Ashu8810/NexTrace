import { useCallback } from 'react'
import {
  Download,
  Eye,
  Mail,
  Search,
  ShoppingCart,
  FileQuestion,
} from 'lucide-react'
import { getActivity } from '../../api/accountIntelligence'
import {
  useAccountIntelligence,
  useAccountPage,
} from '../../hooks/useAccountIntelligence'
import { timestamp, weight } from '../../lib/accountFormat'
import { label } from '../../lib/format'
import {
  Panel,
  Facts,
  Empty,
  Resource,
  Pagination,
  StatusBadge,
  EvidenceButtons,
} from './Shared'
import type { SectionProps } from './Shared'

const eventIcons = {
  view: Eye,
  search: Search,
  enquiry: Mail,
  add_to_cart: ShoppingCart,
  download: Download,
  quote_request: FileQuestion,
}
export function ActivitySection({ companyId, asOf, active }: SectionProps) {
  const [page, setPage] = useAccountPage('event_page')
  const [sessionPage, setSessionPage] = useAccountPage('session_page')
  const load = useCallback(
    (signal: AbortSignal) =>
      getActivity(
        companyId,
        {
          as_of: asOf,
          page,
          page_size: 5,
          session_page: sessionPage,
          session_page_size: 2,
        },
        signal,
      ),
    [companyId, asOf, page, sessionPage],
  )
  const result = useAccountIntelligence(
    `activity:${page}:${sessionPage}`,
    active,
    load,
  )
  return (
    <Resource result={result}>
      {(data) => (
        <div className="account-stack">
          <Panel title="Observed engagement" note={data.interpretation}>
            <Facts
              entries={[
                ['Observed sessions', data.summary.session_count],
                ['Observed events', data.summary.event_count],
                [
                  'Most recent activity',
                  timestamp(data.summary.most_recent_event),
                ],
              ]}
            />
            <div className="event-breakdown">
              {Object.entries(data.summary.events_by_type).map(
                ([type, count]) => (
                  <span key={type}>
                    <StatusBadge value={type} /> <strong>{count}</strong>
                  </span>
                ),
              )}
            </div>
          </Panel>
          <Panel
            title="Activity timeline"
            note="Events retain backend chronological order. Confidence is a resolution weight."
          >
            {data.events.items.length ? (
              <ol className="activity-timeline">
                {data.events.items.map((event) => {
                  const Icon = eventIcons[event.event_type]
                  return (
                    <li key={event.id}>
                      <span className="event-icon">
                        <Icon size={17} />
                      </span>
                      <div>
                        <div className="timeline-heading">
                          <h3>{label(event.event_type)}</h3>
                          <time dateTime={event.event_time}>
                            {timestamp(event.event_time)}
                          </time>
                        </div>
                        <p>
                          {event.product?.name || 'No product associated'}
                          {event.search_query && (
                            <> · Search: “{event.search_query}”</>
                          )}
                        </p>
                        {event.product && (
                          <small>
                            {event.product.sku} · {event.product.category}
                          </small>
                        )}
                        <p className="muted">
                          Resolution weight{' '}
                          {weight(event.resolution_confidence)} · Session #
                          {event.session_id} · Source #{event.source_id}
                        </p>
                        <EvidenceButtons ids={event.evidence_ids} />
                      </div>
                    </li>
                  )
                })}
              </ol>
            ) : (
              <Empty name="activity events" />
            )}
            <Pagination data={data.events} name="events" onPage={setPage} />
          </Panel>
          <Panel
            title="Observed product interests"
            note="Complete event counts across the account, not purchase intent probabilities."
          >
            {data.product_interests.length ? (
              <div className="table-scroll">
                <table className="detail-table">
                  <thead>
                    <tr>
                      <th>Product / SKU</th>
                      <th>Category</th>
                      <th>Event count</th>
                      <th>Most recent event</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.product_interests.map((item) => (
                      <tr key={item.product.id}>
                        <td>
                          {item.product.name}
                          <small>{item.product.sku}</small>
                        </td>
                        <td>{item.product.category}</td>
                        <td>{item.event_count}</td>
                        <td>{timestamp(item.most_recent_event)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <Empty name="product interests" />
            )}
          </Panel>
          <Panel
            title="Browsing sessions"
            note="Sessions paginate independently from events. Private session details are not exposed."
          >
            {data.sessions.items.length ? (
              <div className="table-scroll">
                <table className="detail-table">
                  <thead>
                    <tr>
                      <th>Session / source</th>
                      <th>Started / ended</th>
                      <th>Resolution</th>
                      <th>Confidence weight</th>
                      <th>Evidence</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.sessions.items.map((session) => (
                      <tr key={session.id}>
                        <td>
                          #{session.id}
                          <small>Source #{session.source_id}</small>
                        </td>
                        <td>
                          {timestamp(session.started_at)}
                          <small>{timestamp(session.ended_at)}</small>
                        </td>
                        <td>
                          <StatusBadge value={session.resolution_status} />
                        </td>
                        <td>{weight(session.confidence)}</td>
                        <td>
                          <EvidenceButtons ids={session.evidence_ids} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <Empty name="browsing sessions" />
            )}
            <Pagination
              data={data.sessions}
              name="sessions"
              onPage={setSessionPage}
            />
          </Panel>
        </div>
      )}
    </Resource>
  )
}
