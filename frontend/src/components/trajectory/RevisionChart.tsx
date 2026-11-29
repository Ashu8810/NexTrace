import type { TrajectoryOpportunityRevision } from '../../api/trajectoryTypes'
import { timestamp } from '../../lib/accountFormat'
import { useTrajectoryQuery } from '../../hooks/useTrajectoryQuery'

export function RevisionChart({ revisions, asOf }: { revisions: TrajectoryOpportunityRevision[]; asOf: string }) {
  const { params, change } = useTrajectoryQuery()
  const axis = params.get('t_axis') === 'evaluation' ? 'evaluation' : 'recording'
  const points = revisions.flatMap((row) => row.score === null ? [] : [{ row, score: row.score, time: Date.parse(axis === 'recording' ? row.recorded_at : row.evaluation_as_of) }])
  const pin = Date.parse(asOf), minimum = Math.min(pin, ...points.map((point) => point.time)), maximum = Math.max(pin, ...points.map((point) => point.time))
  const x = (time: number) => maximum === minimum ? 400 : 55 + (time - minimum) / (maximum - minimum) * 690
  return <figure className="trajectory-chart">
    <div className="trajectory-chart-heading"><figcaption>Discrete retained scores · this revision page only</figcaption><label>Time axis <select aria-label="Revision time axis" value={axis} onChange={(event) => change({ t_axis: event.target.value })}><option value="recording">Recording time</option><option value="evaluation">Evaluation cutoff</option></select></label></div>
    {points.length ? <div className="trajectory-chart-scroll"><svg viewBox="0 0 800 242" role="img" aria-label={`Recorded ranking scores by ${axis === 'recording' ? 'recording time' : 'evaluation cutoff'} with selected reference line`}>
      <desc>Independent stored points, without connecting lines or extrapolation. Exact records, missing scores and duplicate timestamps appear in the table below.</desc>
      {[0, 50, 100].map((score) => <g key={score}><line x1="55" x2="745" y1={180 - score * 1.35} y2={180 - score * 1.35} stroke="#29374e" /><text x="42" y={184 - score * 1.35} textAnchor="end">{score}</text></g>)}
      <line x1={x(pin)} x2={x(pin)} y1="25" y2="188" stroke="#70d9c5" strokeDasharray="4 4" /><text x={Math.min(695, Math.max(100, x(pin)))} y="16" textAnchor="middle" className="trajectory-chart-pin">Selected reference</text>
      {points.map(({ row, score, time }) => <circle key={row.id} data-revision-id={row.id} cx={x(time)} cy={180 - score * 1.35} r="4.5" fill="#c4a4ff" stroke="#ede2ff" tabIndex={0} role="img" aria-label={`Revision ${row.id}: score ${score}, evaluation ${timestamp(row.evaluation_as_of)}, recorded ${timestamp(row.recorded_at)}`}><title>{`Revision #${row.id} · Score ${score}\nEvaluation: ${timestamp(row.evaluation_as_of)}\nRecording: ${timestamp(row.recorded_at)}`}</title></circle>)}
      <text x="55" y="214">{timestamp(new Date(minimum).toISOString())}</text><text x="745" y="234" textAnchor="end">{timestamp(new Date(maximum).toISOString())}</text>
    </svg></div> : <p>No retained scores on this page. Missing values remain gaps, not zero.</p>}
    <p>Scores rank stored inferences; they are not probabilities. Overlapping points can share the same timestamp and score. Every recording remains separate in the exact table. No interpolation, score deltas or cross-method comparability is implied.</p>
  </figure>
}
