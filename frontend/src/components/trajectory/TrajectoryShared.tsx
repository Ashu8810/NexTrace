import type { ReactNode } from 'react'
import { ArrowUpRight, FileSearch, Orbit } from 'lucide-react'
import type { EvidenceAvailability, TrajectoryGraphReference, TrajectoryMetadataResponse } from '../../api/trajectoryTypes'
import type { Page } from '../../api/accountTypes'
import { EvidenceButtons, Pagination } from '../account/Shared'
import { useTrajectoryQuery } from '../../hooks/useTrajectoryQuery'

export type OpenConstellation = (reference?: TrajectoryGraphReference) => void
export function TrajectoryEvidence({ evidence }: { evidence: EvidenceAvailability }) {
  return <div className="trajectory-evidence">
    <span><FileSearch size={13} /> {evidence.inspectable_count} inspectable · {evidence.unavailable_count} unavailable · {evidence.omitted_inspectable_count} omitted from preview</span>
    <EvidenceButtons ids={evidence.evidence_ids} />
    {evidence.note && <p>{evidence.note}</p>}
  </div>
}
export function ConstellationLinks({ reference, open }: { reference: TrajectoryGraphReference | null; open: OpenConstellation }) {
  return reference ? <div className="trajectory-links">
    {reference.node_id && <button className="button secondary" onClick={() => open({ node_id: reference.node_id, edge_id: null })}><Orbit size={13} /> View in constellation · node <ArrowUpRight size={13} /></button>}
    {reference.edge_id && <button className="button secondary" onClick={() => open({ node_id: null, edge_id: reference.edge_id })}><Orbit size={13} /> View in constellation · relationship <ArrowUpRight size={13} /></button>}
  </div> : <span className="trajectory-muted">No compatible graph reference</span>
}
export function TemporalPanel({ title, note, children }: { title: string; note?: ReactNode; children: ReactNode }) {
  return <section className="trajectory-panel"><header><h3>{title}</h3>{note && <p>{note}</p>}</header>{children}</section>
}
export function TrajectoryPagination({ data, name, parameter, sizeParameter, metadata }: {
  data: Page<unknown>; name: string; parameter: string; sizeParameter: string; metadata: TrajectoryMetadataResponse
}) {
  const { change } = useTrajectoryQuery()
  return <div className="trajectory-pagination"><Pagination data={data} name={name} onPage={(value) => change({ [parameter]: String(value) })} />
    <label>{name} per page <select aria-label={`${name} per page`} value={data.page_size} onChange={(event) => change({ [sizeParameter]: event.target.value, [parameter]: '1' })}>
      {[1, 5, 10, 20, 50, 100].filter((value) => value <= (metadata.limits.maximum_page_size ?? 100)).map((value) => <option key={value} value={value}>{value}</option>)}
    </select></label>
  </div>
}
