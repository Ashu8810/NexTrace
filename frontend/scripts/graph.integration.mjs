import assert from 'node:assert/strict'
import { test } from 'node:test'

const frontend =
  process.env.NEXTRACE_FRONTEND_URL ||
  process.env.NEXTRACK_FRONTEND_URL ||
  'http://localhost:5173'
async function moduleSource(path) {
  const response = await fetch(`${frontend}/src/${path}.ts`)
  assert.equal(response.status, 200, 'Vite must be running')
  return (await response.text()).replace(/\/\/# sourceMappingURL=.*$/m, '')
}
const dataUrl = (source) =>
  `data:text/javascript;base64,${Buffer.from(source).toString('base64')}`
const clientSource = await moduleSource('api/client')
const client = await import(dataUrl(clientSource))
const graph = await import(
  dataUrl(
    (await moduleSource('api/knowledgeGraph')).replace(
      /from\s*["']\/src\/api\/client\.ts["']/g,
      `from '${dataUrl(clientSource)}'`,
    ),
  )
)
const merge = await import(dataUrl(await moduleSource('lib/graphMerge')))
const { constellationLayout } = await import(
  dataUrl(await moduleSource('lib/graphLayout'))
)
const { readGraphQuery } = await import(
  dataUrl(await moduleSource('lib/graphQuery'))
)
const { money } = await import(dataUrl(await moduleSource('lib/accountFormat')))
const brief = await client.apiRequest('/companies/1/brief')
const asOf = brief.as_of
const full = { depth: 3, max_nodes: 200, max_edges: 400 }
const initial = await graph.getGraph('1', asOf)
const complete = await graph.getGraph('1', asOf, full)

test('graph client integrates five GET endpoints with exact pinned context', async () => {
  assert.equal(initial.company_id, '1')
  assert.equal(initial.as_of, asOf)
  assert.equal(initial.root_node_id, 'entity:1')
  assert.equal(initial.returned_node_count, initial.nodes.length)
  assert.equal(initial.returned_edge_count, initial.edges.length)
  const metadata = await graph.getGraphMetadata('1', asOf)
  assert.deepEqual(metadata.metadata, initial.metadata)
  const node = initial.nodes.find((item) => item.can_expand)
  assert.ok(node)
  const expanded = await graph.expandGraphNode('1', node.id, asOf, {})
  assert.ok(expanded.nodes.some((item) => item.id === initial.root_node_id))
  assert.ok(expanded.nodes.some((item) => item.id === node.id))
  assert.equal(expanded.as_of, asOf)
  const detail = await graph.getGraphNode('1', node.id, asOf)
  assert.equal(detail.node.id, node.id)
  const edge = await graph.getGraphEdge('1', initial.edges[0].id, asOf)
  assert.equal(edge.edge.id, initial.edges[0].id)
})

test('all twelve actual entity kinds have typed public details and string identifiers', async () => {
  const capabilityAccount = await graph.getGraph('680', asOf, full)
  const contexts = [
    ...complete.nodes.map((node) => ['1', node]),
    ...capabilityAccount.nodes.map((node) => ['680', node]),
  ]
  const kinds = new Set()
  for (const [company, node] of contexts) {
    assert.equal(typeof node.id, 'string')
    assert.match(node.id, /^entity:\d+$/)
    assert.match(node.entity_id, /^\d+$/)
    assert.ok(node.evidence_ids.every((id) => typeof id === 'string'))
    if (kinds.has(node.entity_kind)) continue
    const detail = await graph.getGraphNode(company, node.id, asOf)
    assert.equal(detail.details.entity_kind, node.entity_kind)
    assert.equal(detail.as_of, asOf)
    if (node.entity_kind === 'orders')
      assert.match(detail.details.total_paise, /^\d+$/)
    if (node.entity_kind === 'sessions')
      assert.deepEqual(Object.keys(detail.details).sort(), [
        'ended_at',
        'entity_kind',
        'resolution_status',
        'started_at',
      ])
    if (node.entity_kind === 'contacts')
      assert.deepEqual(Object.keys(detail.details).sort(), [
        'designation',
        'entity_kind',
        'purpose',
      ])
    kinds.add(node.entity_kind)
  }
  assert.equal(kinds.size, 12)
  assert.deepEqual(
    [...kinds].sort(),
    initial.metadata.node_types.map((item) => item.entity_kind).sort(),
  )
})

test('live RoboTech semantics preserve all edge IDs, endpoints, natures and independent states', () => {
  const ids = new Set(complete.nodes.map((node) => node.id))
  assert.equal(
    new Set(complete.edges.map((edge) => edge.id)).size,
    complete.edges.length,
  )
  assert.ok(
    complete.edges.every(
      (edge) => ids.has(edge.source) && ids.has(edge.target) && edge.directed,
    ),
  )
  assert.deepEqual(
    [...new Set(complete.edges.map((edge) => edge.relationship_nature))].sort(),
    ['inferred', 'observed', 'structural'],
  )
  assert.ok(
    complete.edges.some((edge) => edge.id.startsWith('activity_product:')),
  )
  assert.ok(
    complete.edges.some(
      (edge) =>
        edge.id.startsWith('opportunity:') &&
        edge.relationship_type === 'STORED_OPPORTUNITY' &&
        edge.freshness_status === 'historical_evaluation',
    ),
  )
  assert.ok(
    complete.edges.some(
      (edge) =>
        edge.freshness_status === 'conflicting' && edge.eligible === false,
    ),
  )
  assert.ok(
    complete.edges.some(
      (edge) =>
        edge.relationship_nature === 'structural' &&
        edge.confidence === null &&
        edge.eligible === null,
    ),
  )
  assert.ok(
    complete.edges.some(
      (edge) => edge.relationship_type === 'IDENTITY_CANDIDATE',
    ),
  )
  assert.ok(
    complete.edges.some(
      (edge) => edge.relationship_type === 'REQUIREMENT_MATCHES_PRODUCT',
    ),
  )
  assert.equal(
    new Set(complete.nodes.map((node) => node.entity_kind)).has('evidence'),
    false,
  )
})

test('server filters retain root, distinguish null from zero and use repeated parameters', async () => {
  const query = graph.graphQueryString(asOf, {
    node_types: ['companies', 'products'],
    relationship_natures: ['observed', 'inferred'],
    eligible: false,
    min_confidence: 0,
  })
  assert.deepEqual(new URLSearchParams(query).getAll('node_types'), [
    'companies',
    'products',
  ])
  assert.equal(new URLSearchParams(query).get('eligible'), 'false')
  for (const filters of [
    { node_types: ['products'] },
    { relationship_types: ['COMPANY_PLACED_ORDER'] },
    { relationship_natures: ['inferred'] },
    { min_confidence: 0 },
    { confidence_states: ['uncertain'] },
    { eligible: false },
    { freshness_states: ['conflicting'] },
  ]) {
    const response = await graph.getGraph('1', asOf, { ...full, ...filters })
    assert.ok(response.nodes.some((node) => node.id === response.root_node_id))
    merge.graphView(response)
    if ('min_confidence' in filters)
      assert.ok(response.edges.every((edge) => edge.confidence !== null))
    if ('eligible' in filters)
      assert.ok(response.edges.every((edge) => edge.eligible === false))
    if ('relationship_types' in filters)
      assert.ok(
        response.edges.every(
          (edge) => edge.relationship_type === 'COMPANY_PLACED_ORDER',
        ),
      )
    if ('freshness_states' in filters)
      assert.ok(
        response.edges.every((edge) => edge.freshness_status === 'conflicting'),
      )
  }
  const rootOnly = await graph.getGraph('1', asOf, {
    node_types: ['company_capabilities'],
  })
  assert.equal(rootOnly.nodes.length, 1)
  assert.equal(rootOnly.edges.length, 0)
})

test('expansion merge preserves root paths, parallel edges and repeated expansion identity', async () => {
  const node = initial.nodes.find(
    (item) => item.can_expand && item.entity_kind === 'business_signals',
  )
  assert.ok(node)
  const response = await graph.expandGraphNode('1', node.id, asOf, {})
  const first = merge.mergeGraph(merge.graphView(initial), response, 200, 400)
  assert.equal(first.accepted, true)
  const second = merge.mergeGraph(first.view, response, 200, 400)
  assert.equal(second.addedNodes, 0)
  assert.equal(second.addedEdges, 0)
  assert.ok(first.view.nodes.some((item) => item.id === initial.root_node_id))
  for (const edge of first.view.edges)
    assert.ok(
      first.view.nodes.some((item) => item.id === edge.source) &&
        first.view.nodes.some((item) => item.id === edge.target),
    )
  const pairs = new Map()
  for (const edge of initial.edges) {
    const pair = JSON.stringify([edge.source, edge.target].sort())
    pairs.set(pair, (pairs.get(pair) || 0) + 1)
  }
  assert.ok([...pairs.values()].some((count) => count > 1))
})

test('merge rejects cross-context, dangling and over-budget responses atomically', () => {
  const view = merge.graphView(initial)
  for (const patch of [
    { company_id: '13' },
    { as_of: '2000-01-01T00:00:00Z' },
    { root_node_id: 'entity:13' },
  ])
    assert.throws(
      () => merge.mergeGraph(view, { ...initial, ...patch }, 200, 400),
      /context/,
    )
  assert.throws(
    () =>
      merge.graphView({
        ...initial,
        edges: [{ ...initial.edges[0], target: 'entity:999999' }],
      }),
    /inconsistent/,
  )
  assert.throws(
    () =>
      merge.graphView({
        ...initial,
        nodes: [...initial.nodes, initial.nodes[0]],
      }),
    /inconsistent/,
  )
  const excessNodes = {
    ...initial,
    nodes: [
      ...initial.nodes,
      ...Array.from({ length: 200 }, (_, i) => ({
        ...initial.nodes[0],
        id: `entity:${90071992547409930n + BigInt(i)}`,
        is_root: false,
      })),
    ],
  }
  const excessEdges = {
    ...initial,
    edges: [
      ...initial.edges,
      ...Array.from({ length: 400 }, (_, i) => ({
        ...initial.edges[0],
        id: `edge:${90071992547409930n + BigInt(i)}`,
      })),
    ],
  }
  for (const response of [excessNodes, excessEdges]) {
    const result = merge.mergeGraph(view, response, 200, 400)
    assert.equal(result.accepted, false)
    assert.equal(result.view, view)
    assert.equal(result.addedNodes, 0)
    assert.equal(result.addedEdges, 0)
  }
})

test('layout is deterministic, collision-free initially, and retains manual positions on expansion', () => {
  const view = merge.graphView(initial)
  const positions = constellationLayout(view)
  assert.deepEqual(positions, constellationLayout(view))
  assert.deepEqual(positions[view.root_node_id], { x: 0, y: 0 })
  for (const [i, node] of view.nodes.entries())
    for (const other of view.nodes.slice(i + 1)) {
      const a = positions[node.id],
        b = positions[other.id]
      assert.ok(
        Math.abs(a.x - b.x) >= 220 || Math.abs(a.y - b.y) >= 140,
        `${node.id} / ${other.id} labels collide`,
      )
    }
  const dragged = { ...positions, [view.nodes[1].id]: { x: 3000, y: -2000 } }
  const expanded = constellationLayout(
    merge.graphView(complete),
    dragged,
    view.nodes[1].id,
  )
  for (const node of view.nodes)
    assert.deepEqual(expanded[node.id], dragged[node.id])
  assert.equal(Object.keys(expanded).length, complete.nodes.length)
  assert.ok(
    Object.values(expanded).every(
      (point) => Number.isFinite(point.x) && Number.isFinite(point.y),
    ),
  )
})

test('parallel offsets are deterministic for reverse-direction and very large stable IDs', () => {
  const edge = initial.edges[0]
  const records = [
    { ...edge, id: 'edge:90071992547409931' },
    {
      ...edge,
      id: 'edge:90071992547409932',
      source: edge.target,
      target: edge.source,
    },
    { ...edge, id: 'opportunity:90071992547409933' },
  ]
  const offsets = merge.parallelOffsets(records)
  assert.equal(new Set(offsets.values()).size, 3)
  assert.deepEqual(
    [...offsets].sort(),
    [...merge.parallelOffsets([...records].reverse())].sort(),
  )
})

test('URL-backed graph query preserves exact values and explicit empty means unfiltered', () => {
  const result = readGraphQuery(
    new URLSearchParams(
      'tab=graph&g_node=products&g_node=companies&g_node=products&g_eligible=false&g_confidence=0&g_depth=3&g_nodes=200&g_edges=400&g_relation=STORED_OPPORTUNITY&g_nature=inferred&g_freshness=historical_evaluation&g_confidence_state=uncertain&g_lifecycle=active',
    ),
  )
  assert.deepEqual(result.node_types, ['companies', 'products'])
  assert.equal(result.eligible, false)
  assert.equal(result.min_confidence, 0)
  assert.equal(result.depth, 3)
  assert.deepEqual(result.freshness_states, ['historical_evaluation'])
  assert.deepEqual(readGraphQuery(new URLSearchParams()), {})
})

test('supplier and Torquevale live demonstrations preserve public summary and unavailable provenance', async () => {
  const supplier = await graph.getGraph('677', asOf, full)
  const torquevale = await graph.getGraph('13', asOf, full)
  assert.equal(
    supplier.nodes.find((node) => node.is_root).label,
    'Synthetic NexTrace Component Supply',
  )
  assert.equal(
    torquevale.nodes.find((node) => node.is_root).label,
    'Torquevale Components Pvt Ltd',
  )
  const observed = supplier.edges.filter(
    (edge) => edge.relationship_type === 'CUSTOMER_OF',
  )
  const suggested = supplier.edges.filter(
    (edge) => edge.relationship_type === 'SUGGESTED_CUSTOMER',
  )
  assert.ok(observed.length && suggested.length)
  assert.ok(observed.every((edge) => edge.relationship_nature === 'observed'))
  assert.ok(
    suggested.every(
      (edge) =>
        edge.relationship_nature === 'inferred' &&
        edge.unavailable_evidence_count > 0 &&
        edge.evidence_ids.length === 0 &&
        edge.evidence_note,
    ),
  )
  assert.ok(
    suggested.some(
      (edge) =>
        edge.confidence_status === 'uncertain' &&
        edge.freshness_status === 'historical_evaluation',
    ),
  )
  const peer = supplier.nodes.find(
    (node) => node.entity_kind === 'companies' && !node.is_root,
  )
  assert.equal(peer.can_expand, false)
  const detail = await graph.getGraphNode('677', peer.id, asOf)
  assert.equal(detail.details.context, 'related_company_public_summary')
  assert.ok(torquevale.nodes.some((node) => node.entity_kind === 'orders'))
  assert.ok(
    torquevale.nodes.some((node) => node.entity_kind === 'activity_events'),
  )
})

test('graph endpoints expose scoped 404 and validation errors through the shared client', async () => {
  for (const call of [
    () => graph.getGraph('9223372036854775807', asOf),
    () => graph.getGraphNode('1', 'entity:9223372036854775807', asOf),
    () => graph.getGraphEdge('1', 'edge:9223372036854775807', asOf),
  ])
    await assert.rejects(
      call,
      (error) => error instanceof client.ApiError && error.status === 404,
    )
  for (const query of [
    { depth: 4 },
    { node_types: ['evidence'] },
    { max_nodes: 201 },
  ])
    await assert.rejects(
      () => graph.getGraph('1', asOf, query),
      (error) => error instanceof client.ApiError && error.status === 422,
    )
  assert.throws(
    () => graph.graphQueryString('2026-11-28T00:00:00'),
    /timezone-aware/,
  )
})

test('transport preserves unsafe decimal strings, safely encodes IDs and retains numeric safeguards', async () => {
  const original = globalThis.fetch
  const urls = []
  try {
    globalThis.fetch = async (url) => {
      urls.push(String(url))
      return new Response(JSON.stringify({ exact: '9007199254740993123' }), {
        status: 200,
      })
    }
    const response = await graph.getGraphNode(
      '9007199254740993123',
      'entity:9007199254740993124',
      asOf,
    )
    assert.equal(response.exact, '9007199254740993123')
    assert.ok(
      urls[0].includes(
        '/companies/9007199254740993123/graph/nodes/entity%3A9007199254740993124?',
      ),
    )
    globalThis.fetch = async () =>
      new Response('{"id":9007199254740993}', { status: 200 })
    await assert.rejects(() => graph.getGraph('1', asOf), /safe range/)
    globalThis.fetch = async () =>
      new Response(
        '{"detail":"Account graph exceeds supported projection budget."}',
        { status: 503 },
      )
    await assert.rejects(
      () => graph.getGraph('1', asOf),
      (error) =>
        error.status === 503 && /projection budget/.test(error.message),
    )
    globalThis.fetch = async () => {
      throw new TypeError('offline')
    }
    await assert.rejects(
      () => graph.getGraph('1', asOf),
      /Unable to reach NexTrace/,
    )
  } finally {
    globalThis.fetch = original
  }
  assert.equal(
    money('9007199254740993123', 'INR'),
    '₹90,07,19,92,54,74,09,931.23',
  )
  assert.equal(money('-1', 'INR'), '-₹0.01')
  assert.equal(money('0', null), '0.00 · currency unavailable')
})
