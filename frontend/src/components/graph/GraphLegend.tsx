import { useState } from 'react'
import { ChevronDown, Filter, RefreshCw, X } from 'lucide-react'
import type { GraphMetadata } from '../../api/graphTypes'
import type { GraphQuery } from '../../api/knowledgeGraph'
import {
  ENTITY_VISUALS,
  entityVisual,
  NATURE_VISUALS,
} from '../../lib/graphMapping'
import { GRAPH_PARAMS } from '../../lib/graphQuery'

export function GraphLegend({
  metadata,
  query,
  change,
  reset,
  close,
  refresh,
  refreshing,
  metadataError,
}: {
  metadata: GraphMetadata
  query: GraphQuery
  change: (parameter: string, values: string[]) => void
  reset: () => void
  close: () => void
  refresh: () => void
  refreshing: boolean
  metadataError?: string
}) {
  const [note, setNote] = useState('')
  const toggle = (
    parameter: string,
    active: string[] | undefined,
    all: string[],
    value: string,
  ) => {
    const checked = active?.length ? active : all
    const next = checked.includes(value)
      ? checked.filter((item) => item !== value)
      : [...checked, value]
    if (!next.length) {
      setNote('Keep at least one choice, or use All to remove this filter.')
      return
    }
    setNote('')
    change(parameter, next.length === all.length ? [] : next)
  }
  return (
    <aside className="graph-legend" aria-label="Legend and filters">
      <div className="graph-panel-heading">
        <h3>
          <Filter size={13} /> FILTERS &amp; TOGGLES
        </h3>
        <button
          className="graph-icon-button"
          onClick={close}
          aria-label="Collapse legend and filters"
        >
          <X size={14} />
        </button>
      </div>
      <div className="graph-key-heading">
        <h4>Edges Display</h4>
        <button onClick={() => change(GRAPH_PARAMS.relationship_natures, [])}>
          All natures
        </button>
      </div>
      <div className="edge-toggle-pills">
        {Object.entries(NATURE_VISUALS).map(([nature, visual]) => {
          const checked =
            !query.relationship_natures?.length ||
            query.relationship_natures.includes(nature)
          return (
            <label
              className={`edge-toggle-pill ${checked ? 'active' : ''}`}
              key={nature}
              style={{ '--pill-color': visual.color } as React.CSSProperties}
            >
              <input
                className="sr-only"
                type="checkbox"
                aria-label={`Show ${visual.label.toLowerCase()} relationships`}
                checked={checked}
                onChange={() =>
                  toggle(
                    GRAPH_PARAMS.relationship_natures,
                    query.relationship_natures,
                    Object.keys(NATURE_VISUALS),
                    nature,
                  )
                }
              />
              <span className="edge-toggle-dot" />
              <span>{visual.label}</span>
            </label>
          )
        })}
      </div>
      <div className="graph-key-heading">
        <h4>Entity Types</h4>
        <button onClick={() => change(GRAPH_PARAMS.node_types, [])}>
          All types
        </button>
      </div>
      <div className="entity-key">
        {metadata.node_types.map((type) => {
          const visual = entityVisual(type.entity_kind),
            Icon = visual.icon
          return (
            <label
              key={type.entity_kind}
              className={type.available_count ? '' : 'key-zero'}
              title={type.entity_kind}
            >
              <input
                type="checkbox"
                aria-label={`Show ${type.label}`}
                checked={
                  !query.node_types?.length ||
                  query.node_types.includes(type.entity_kind)
                }
                onChange={() =>
                  toggle(
                    GRAPH_PARAMS.node_types,
                    query.node_types,
                    metadata.node_types.map((item) => item.entity_kind),
                    type.entity_kind,
                  )
                }
              />
              <span className="legend-star" style={{ color: visual.color }} />
              <Icon size={12} style={{ color: visual.color }} />
              <span>{type.label}</span>
              <strong>{type.available_count}</strong>
            </label>
          )
        })}
      </div>
      <p className="graph-small">
        Counts show permitted account projection before filters; arrows match
        stored direction.
      </p>
      <details className="graph-filter-details">
        <summary>
          Exact relationship types <ChevronDown size={12} />
        </summary>
        <button
          className="graph-reset-link"
          onClick={() => change(GRAPH_PARAMS.relationship_types, [])}
        >
          All relationship types
        </button>
        {metadata.relationship_types.map((type) => (
          <label
            className="graph-type-check"
            key={type.relationship_type}
            title={`${type.relationship_type}: ${type.interpretation}`}
          >
            <input
              type="checkbox"
              aria-label={`Include ${type.relationship_type}`}
              checked={
                !query.relationship_types?.length ||
                query.relationship_types.includes(type.relationship_type)
              }
              onChange={() =>
                toggle(
                  GRAPH_PARAMS.relationship_types,
                  query.relationship_types,
                  metadata.relationship_types.map(
                    (item) => item.relationship_type,
                  ),
                  type.relationship_type,
                )
              }
            />
            <span>
              {type.label}
              <small>
                {type.available_count} available · {type.relationship_nature}
              </small>
            </span>
          </label>
        ))}
      </details>
      <details className="graph-filter-details">
        <summary>
          Confidence, state & freshness <ChevronDown size={12} />
        </summary>
        <label className="graph-select-label">
          Minimum edge confidence
          <select
            aria-label="Minimum graph confidence"
            value={query.min_confidence ?? ''}
            onChange={(event) =>
              change(
                'g_confidence',
                event.target.value === '' ? [] : [event.target.value],
              )
            }
          >
            <option value="">Any — includes unknown</option>
            {[
              ...new Set([
                0,
                0.25,
                0.5,
                0.75,
                0.9,
                1,
                ...(query.min_confidence === undefined
                  ? []
                  : [query.min_confidence]),
              ]),
            ]
              .sort((a, b) => a - b)
              .map((value) => (
                <option key={value} value={value}>
                  {value.toFixed(2)}
                </option>
              ))}
          </select>
        </label>
        <p className="graph-small">
          Any threshold, including 0, excludes unknown confidence. Weights are
          not probabilities.
        </p>
        <label className="graph-select-label">
          Eligibility
          <select
            aria-label="Graph eligibility"
            value={query.eligible === undefined ? '' : String(query.eligible)}
            onChange={(event) =>
              change(
                'g_eligible',
                event.target.value ? [event.target.value] : [],
              )
            }
          >
            <option value="">Any — includes undefined</option>
            <option value="true">Eligible</option>
            <option value="false">Ineligible</option>
          </select>
        </label>
        {[
          {
            name: 'Confidence state',
            param: GRAPH_PARAMS.confidence_states,
            selected: query.confidence_states,
            values: metadata.confidence_states,
          },
          {
            name: 'Stored lifecycle',
            param: GRAPH_PARAMS.lifecycle_states,
            selected: query.lifecycle_states,
            values: metadata.lifecycle_states,
          },
          {
            name: 'Freshness state',
            param: GRAPH_PARAMS.freshness_states,
            selected: query.freshness_states,
            values: metadata.freshness_states,
          },
        ].map((field) => (
          <label key={field.param} className="graph-select-label">
            {field.name}
            <select
              aria-label={`Graph ${field.name.toLowerCase()}`}
              value={field.selected?.[0] ?? ''}
              onChange={(event) =>
                change(
                  field.param,
                  event.target.value ? [event.target.value] : [],
                )
              }
            >
              <option value="">Any</option>
              {field.values.map((value) => (
                <option key={value} value={value}>
                  {value.replaceAll('_', ' ')}
                </option>
              ))}
            </select>
            {field.selected && field.selected.length > 1 && (
              <small className="graph-small">
                Active URL choices: {field.selected.join(', ')}. Choosing a
                value replaces this group.
              </small>
            )}
          </label>
        ))}
      </details>
      <details className="graph-filter-details">
        <summary>
          Status & interaction key <ChevronDown size={12} />
        </summary>
        <ul>
          <li>Outlined halo: selected record.</li>
          <li>Larger central star: focal company.</li>
          <li>+ marker: more permitted connections in this response.</li>
          <li>
            ⚠: uncertain, conflicting, ineligible, historical, future, inactive
            or rejected state; inspect for exact details.
          </li>
          <li>
            Unknown / unavailable values stay distinct from false or zero.
          </li>
          <li>
            Brightness, position and star size are presentation, never
            confidence or importance.
          </li>
        </ul>
      </details>
      <p className="graph-small">
        Filters apply before traversal. Removed connecting paths can leave only
        the focal company. An empty filter list means All.
      </p>
      {note && (
        <p role="status" className="graph-notice">
          {note}
        </p>
      )}
      <div className="graph-legend-actions">
        <button className="button secondary" onClick={reset}>
          Reset all filters
        </button>
        <button
          className="graph-icon-button"
          onClick={refresh}
          disabled={refreshing}
          aria-label="Refresh legend metadata"
        >
          <RefreshCw size={14} />
        </button>
      </div>
      {metadataError && (
        <p className="graph-notice" role="alert">
          {metadataError} Use Refresh legend metadata to retry.
        </p>
      )}
      <span className="sr-only">
        {Object.keys(ENTITY_VISUALS).length} entity colours are presentation
        mappings.
      </span>
    </aside>
  )
}
