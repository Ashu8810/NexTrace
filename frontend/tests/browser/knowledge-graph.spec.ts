import { expect, test } from '@playwright/test'
import type { APIRequestContext, Page } from '@playwright/test'
import type { GraphResponse } from '../../src/api/graphTypes'

const api = 'http://127.0.0.1:8000/api/companies'
async function open(
  page: Page,
  request: APIRequestContext,
  company = '1',
  query = '',
) {
  const brief = await (await request.get(`${api}/${company}/brief`)).json()
  const asOf: string = brief.as_of
  await page.goto(
    `/accounts/${company}?tab=graph&as_of=${encodeURIComponent(asOf)}&reference_mode=current${query}`,
  )
  await expect(page.getByTestId('constellation-canvas')).toBeVisible()
  await expect(page.locator('.react-flow__node').first()).toBeVisible()
  const params = new URLSearchParams({ as_of: asOf })
  const url = new URL(page.url())
  for (const [key, value] of url.searchParams) {
    const mapping: Record<string, string> = {
      g_depth: 'depth',
      g_nodes: 'max_nodes',
      g_edges: 'max_edges',
      g_relation: 'relationship_types',
      g_nature: 'relationship_natures',
    }
    if (mapping[key]) params.append(mapping[key], value)
  }
  const graph: GraphResponse = await (
    await request.get(`${api}/${company}/graph?${params}`)
  ).json()
  return { graph, asOf }
}
async function records(page: Page) {
  const button = page.getByRole('button', {
    name: 'Loaded records',
    exact: true,
  })
  if ((await button.getAttribute('aria-expanded')) !== 'true')
    await button.click()
}
async function inspectNode(page: Page, id: string) {
  await records(page)
  await page
    .getByRole('button', { name: new RegExp(`^Inspect node ${id}:`) })
    .click()
  await expect(
    page
      .getByLabel('Graph inspector', { exact: true })
      .locator('.graph-inspector-title'),
  ).toBeVisible()
}
async function inspectEdge(page: Page, id: string) {
  await records(page)
  await page
    .getByRole('button', { name: new RegExp(`^Inspect edge ${id}:`) })
    .click()
  await expect(
    page
      .getByLabel('Graph inspector', { exact: true })
      .locator('.graph-inspector-title'),
  ).toBeVisible()
}
async function shot(page: Page, name: string, viewport = false) {
  if (viewport)
    await page.screenshot({ path: test.info().outputPath(`${name}.png`) })
  else {
    // Fit the whole component in the viewport so the shell's sticky header
    // stays above it, rather than appearing across a stitched tall screenshot.
    const previous = page.viewportSize()!
    const workspace = page.locator('.graph-workspace')
    const bounds = (await workspace.boundingBox())!
    await page.setViewportSize({
      width: previous.width,
      height: Math.ceil(bounds.height + 180),
    })
    await workspace.evaluate((element) =>
      window.scrollTo(
        0,
        element.getBoundingClientRect().top + window.scrollY - 100,
      ),
    )
    await workspace.screenshot({ path: test.info().outputPath(`${name}.png`) })
    await page.setViewportSize(previous)
  }
}

let pageErrors: string[] = []
test.beforeEach(({ page }) => {
  pageErrors = []
  page.on('pageerror', (error) => pageErrors.push(error.message))
})
test.afterEach(() => expect(pageErrors).toEqual([]))

test('brief entry lazy-loads graph; URL history and pinned reference survive all sections', async ({
  page,
}) => {
  const modules: string[] = []
  const graphRequests: string[] = []
  page.on('request', (request) => {
    if (request.url().includes('/src/components/graph/'))
      modules.push(request.url())
    if (request.url().includes('/api/companies/1/graph'))
      graphRequests.push(request.url())
  })
  await page.goto('/accounts/1?tab=brief&purchases_page=2')
  await expect(
    page.getByRole('heading', {
      name: 'See how the evidence connects.',
      exact: true,
    }),
  ).toBeVisible()
  expect(modules).toHaveLength(0)
  expect(graphRequests).toHaveLength(0)
  const reference = new URL(page.url()).searchParams.get('as_of')
  await page.getByRole('button', { name: 'Open Knowledge Graph ↗' }).click()
  await expect(page.getByTestId('constellation-canvas')).toBeVisible()
  expect(modules.length).toBeGreaterThan(0)
  expect(new URL(page.url()).searchParams.get('tab')).toBe('graph')
  expect(new URL(page.url()).searchParams.get('purchases_page')).toBe('2')
  expect(
    graphRequests.every(
      (url) => new URL(url).searchParams.get('as_of') === reference,
    ),
  ).toBeTruthy()
  const count = graphRequests.length
  await page
    .locator('.account-tabs')
    .getByRole('button', { name: 'Purchases', exact: true })
    .click()
  await expect(
    page.getByRole('heading', { name: 'Order history' }),
  ).toBeVisible()
  await page.goBack()
  await expect(page.getByTestId('constellation-canvas')).toBeVisible()
  expect(graphRequests).toHaveLength(count)
  await page.reload()
  await expect(page.getByTestId('constellation-canvas')).toBeVisible()
  expect(new URL(page.url()).searchParams.get('as_of')).toBe(reference)
  await expect(page.locator('.reference-control')).toContainText(
    'Current reference',
  )
})

test('default constellation, twelve-entry legend, scoped counts and directional nature styling', async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 1536, height: 1080 })
  const errors: string[] = []
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(message.text())
  })
  const { graph } = await open(page, request)
  await expect(page.locator('.react-flow__node')).toHaveCount(
    graph.nodes.length,
  )
  await expect(page.locator('.react-flow__edge')).toHaveCount(
    graph.edges.length,
  )
  await expect(page.locator('.focal-star')).toHaveCount(1)
  await expect(page.locator('.focal-star')).toContainText(
    'RoboTech Industries Pvt Ltd',
  )
  await expect(page.locator('.entity-key input')).toHaveCount(12)
  for (const type of graph.metadata.node_types) {
    await expect(
      page.getByRole('checkbox', { name: `Show ${type.label}`, exact: true }),
    ).toBeChecked()
  }
  await expect(page.locator('.graph-scoped-stats')).toContainText(
    `${graph.nodes.length} displayed stars`,
  )
  await expect(page.locator('.graph-scoped-stats')).toContainText(
    `${graph.metadata.scope_node_count} nodes / ${graph.metadata.scope_edge_count} relationships`,
  )
  for (const edge of graph.edges) {
    const path = page.locator(
      `.react-flow__edge[data-id="${edge.id}"] .react-flow__edge-path`,
    )
    await expect(path).toHaveAttribute('marker-end', /url/)
    await expect(path.locator('..')).toHaveAttribute(
      'data-nature',
      edge.relationship_nature,
    )
  }
  await shot(page, '01-default-robotech')
  expect(errors).toEqual([])
})

test('node selection highlights actual neighbours, inspector and all twelve public detail variants', async ({
  page,
  request,
}) => {
  test.setTimeout(60_000)
  await page.setViewportSize({ width: 1600, height: 1080 })
  const { graph } = await open(
    page,
    request,
    '1',
    '&g_depth=3&g_nodes=200&g_edges=400',
  )
  const fields: Record<string, string> = {
    companies: 'Account context',
    company_records: 'Identity record state',
    contacts: 'Designation',
    locations: 'Address type',
    orders: 'Order number',
    sessions: 'Started',
    activity_events: 'Event type',
    business_signals: 'Signal type',
    project_requirements: 'Extraction method',
    products: 'SKU',
    product_categories: 'Category name',
  }
  for (const [kind, field] of Object.entries(fields)) {
    const node = graph.nodes.find((node) => node.entity_kind === kind)!
    await inspectNode(page, node.id)
    const inspector = page.getByLabel('Graph inspector', { exact: true })
    await expect(inspector.locator('dt', { hasText: field })).toBeVisible()
    await expect(inspector).toContainText(node.id)
    await expect(page.locator('.star-selected')).toHaveCount(1)
    const highlighted = new Set([node.id])
    graph.edges
      .filter((edge) => edge.source === node.id || edge.target === node.id)
      .forEach((edge) => {
        highlighted.add(edge.source)
        highlighted.add(edge.target)
      })
    await expect(page.locator('.star-dimmed')).toHaveCount(
      graph.nodes.length - highlighted.size,
    )
    if (kind === 'orders') await shot(page, '03-node-inspector')
    await page.getByRole('button', { name: 'Close graph inspector' }).click()
  }
  const capability = await open(page, request, '680')
  const node = capability.graph.nodes.find(
    (node) => node.entity_kind === 'company_capabilities',
  )!
  await inspectNode(page, node.id)
  await expect(
    page.getByLabel('Graph inspector', { exact: true }),
  ).toContainText('Capability kind')
})

test('parallel and reverse edges remain individually inspectable with exact state and labels', async ({
  page,
  request,
}) => {
  const { graph } = await open(
    page,
    request,
    '1',
    '&g_depth=3&g_nodes=200&g_edges=400',
  )
  const bundles = new Map<string, string[]>()
  for (const edge of graph.edges) {
    const pair = JSON.stringify([edge.source, edge.target].sort())
    bundles.set(pair, [...(bundles.get(pair) || []), edge.id])
  }
  const bundle = [...bundles.values()].find((ids) => ids.length >= 3)!
  expect(bundle).toBeTruthy()
  const paths = []
  for (const id of bundle)
    paths.push(
      await page
        .locator(`.react-flow__edge[data-id="${id}"] .react-flow__edge-path`)
        .getAttribute('d'),
    )
  expect(new Set(paths).size).toBe(bundle.length)
  const opportunity = graph.edges.find(
    (edge) => edge.relationship_type === 'STORED_OPPORTUNITY',
  )!
  await inspectEdge(page, opportunity.id)
  const inspector = page.getByLabel('Graph inspector', { exact: true })
  await expect(inspector).toContainText(/Historical evaluation/i)
  await expect(inspector).toContainText('supplier unattributed')
  await expect(inspector).toContainText('not a purchase probability')
  await expect(page.locator('.relationship-selected')).toHaveCount(1)
  await shot(page, '04-relationship-inspector')
  await page.getByRole('button', { name: 'Close graph inspector' }).click()
  const structural = graph.edges.find(
    (edge) => edge.relationship_nature === 'structural',
  )!
  await inspectEdge(page, structural.id)
  await expect(inspector).toContainText(
    'not defined for this structural connection',
  )
  await expect(
    page.locator(`[data-id="${structural.id}"] .react-flow__edge-path`),
  ).toHaveCSS('stroke-dasharray', '2px, 5px')
})

test('progressive expansion deduplicates and preserves existing positions and pinned filters', async ({
  page,
  request,
}) => {
  const { graph, asOf } = await open(page, request)
  const requests: string[] = []
  page.on('request', (request) => {
    if (request.url().includes('/neighbors?')) requests.push(request.url())
  })
  const before = new Map<string, string | null>()
  for (const node of graph.nodes)
    before.set(
      node.id,
      await page
        .locator(`.react-flow__node[data-id="${node.id}"]`)
        .evaluate((el) => getComputedStyle(el).transform),
    )
  const anchor = graph.nodes.find(
    (node) => node.entity_kind === 'business_signals' && node.can_expand,
  )!
  await inspectNode(page, anchor.id)
  await page.getByRole('button', { name: 'Expand node', exact: true }).click()
  await expect(
    page.locator('.graph-notice').filter({ hasText: /^Added/ }),
  ).toBeVisible()
  expect(requests).toHaveLength(1)
  expect(new URL(requests[0]).searchParams.get('as_of')).toBe(asOf)
  expect(await page.locator('.react-flow__node').count()).toBeGreaterThan(
    graph.nodes.length,
  )
  for (const [id, style] of before)
    expect(
      await page
        .locator(`.react-flow__node[data-id="${id}"]`)
        .evaluate((el) => getComputedStyle(el).transform),
    ).toBe(style)
  const ids = await page
    .locator('.react-flow__edge')
    .evaluateAll((edges) => edges.map((edge) => edge.getAttribute('data-id')))
  expect(new Set(ids).size).toBe(ids.length)
  await expect(
    page.getByRole('button', { name: 'Expanded at these settings' }),
  ).toBeDisabled()
  await page.getByRole('button', { name: 'Close graph inspector' }).click()
  await shot(page, '02-expanded-robotech')
})

test('interactive legend applies server entity, nature and exact relationship filters with root retention', async ({
  page,
  request,
}) => {
  const { graph } = await open(page, request)
  const orderLabel = graph.metadata.node_types.find(
    (type) => type.entity_kind === 'orders',
  )!.label
  await page
    .getByRole('checkbox', { name: `Show ${orderLabel}`, exact: true })
    .click()
  await expect(
    page.locator('.constellation-star[data-entity-kind="orders"]'),
  ).toHaveCount(0)
  expect(new URL(page.url()).searchParams.getAll('g_node')).not.toContain(
    'orders',
  )
  await expect(page.locator('.focal-star')).toHaveCount(1)
  await page.getByRole('button', { name: 'All types', exact: true }).click()
  await expect(
    page.locator('.constellation-star[data-entity-kind="orders"]'),
  ).toHaveCount(3)
  await page
    .getByRole('checkbox', { name: 'Show inferred relationships', exact: true })
    .click()
  await expect(page.locator('[data-nature="inferred"]')).toHaveCount(0)
  await page.getByRole('button', { name: 'All natures' }).click()
  await page
    .locator('summary')
    .filter({ hasText: 'Exact relationship types' })
    .click()
  await page
    .getByRole('checkbox', { name: 'Include COMPANY_HAS_RECORD', exact: true })
    .click()
  await expect(page.locator('.graph-response-status')).toBeVisible()
  await expect(
    page.getByRole('checkbox', {
      name: 'Include COMPANY_HAS_RECORD',
      exact: true,
    }),
  ).not.toBeChecked()
  expect(new URL(page.url()).searchParams.getAll('g_relation')).not.toContain(
    'COMPANY_HAS_RECORD',
  )
  await shot(page, '05-interactive-legend-filters')
  await page.getByRole('button', { name: 'Reset all filters' }).click()
  await expect(page.locator('.react-flow__node')).toHaveCount(
    graph.nodes.length,
  )
  await page
    .getByRole('button', { name: 'Collapse legend and filters' })
    .click()
  await expect(
    page.getByLabel('Legend and filters', { exact: true }),
  ).toHaveCount(0)
  await page.getByRole('button', { name: 'Toggle legend and filters' }).click()
  await expect(
    page.getByLabel('Legend and filters', { exact: true }),
  ).toBeVisible()
})

test('confidence, undefined eligibility, freshness and root-only filters follow backend semantics', async ({
  page,
  request,
}) => {
  await open(page, request, '1', '&g_depth=3&g_nodes=200&g_edges=400')
  await page
    .locator('summary')
    .filter({ hasText: 'Confidence, state & freshness' })
    .click()
  await page
    .getByRole('combobox', { name: 'Minimum graph confidence' })
    .selectOption('0')
  await expect(page.locator('[data-nature="structural"]')).toHaveCount(0)
  await page
    .getByRole('combobox', { name: 'Minimum graph confidence' })
    .selectOption('')
  await expect(page.locator('[data-nature="structural"]').first()).toBeVisible()
  await page
    .getByRole('combobox', { name: 'Graph eligibility', exact: true })
    .selectOption('false')
  await expect(page.locator('.focal-star')).toHaveCount(1)
  expect(new URL(page.url()).searchParams.get('g_eligible')).toBe('false')
  await page
    .getByRole('combobox', { name: 'Graph freshness state' })
    .selectOption('conflicting')
  await expect(page.locator('.star-caution')).toContainText('⚠')
  await page.getByRole('button', { name: 'Reset all filters' }).click()
  await page.goto(`${page.url()}&g_node=company_capabilities`)
  await expect(page.locator('.react-flow__node')).toHaveCount(1)
  await expect(page.locator('.graph-notice')).toContainText(
    'Filters remove connecting paths',
  )
  await page.getByRole('button', { name: 'Reset filters', exact: true }).click()
  await expect(page.locator('.react-flow__node')).toHaveCount(21)
})

test('requirement matches and conflicting signals expose exact cautions without changing inferred nature', async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 1600, height: 1080 })
  const { graph } = await open(
    page,
    request,
    '1',
    '&g_depth=3&g_nodes=200&g_edges=400&g_relation=COMPANY_HAS_SIGNAL&g_relation=SIGNAL_HAS_REQUIREMENT&g_relation=REQUIREMENT_MATCHES_PRODUCT',
  )
  const requirement = graph.nodes.find(
    (node) => node.entity_kind === 'project_requirements',
  )!
  await inspectNode(page, requirement.id)
  await expect(
    page.getByLabel('Graph inspector', { exact: true }),
  ).toContainText('do not establish technical suitability')
  await shot(page, '06-project-requirement')
  await page.getByRole('button', { name: 'Close graph inspector' }).click()
  const conflict = graph.edges.find(
    (edge) => edge.freshness_status === 'conflicting',
  )!
  await inspectEdge(page, conflict.id)
  const inspector = page.getByLabel('Graph inspector', { exact: true })
  await expect(inspector).toContainText('Ineligible')
  await expect(inspector).toContainText('Conflicting')
  await expect(
    page.locator(`[data-id="${conflict.id}"] [data-nature]`),
  ).toHaveAttribute('data-nature', conflict.relationship_nature)
  await shot(page, '07-conflicting-signal')
})

test('supplier observed customers and inferred suggestions retain public-summary scope and unavailable evidence', async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 1600, height: 1080 })
  const { graph } = await open(
    page,
    request,
    '677',
    '&g_depth=3&g_nodes=200&g_edges=400',
  )
  await expect(page.locator('[data-nature="observed"]').first()).toBeVisible()
  await expect(page.locator('[data-nature="inferred"]').first()).toBeVisible()
  const suggestion = graph.edges.find(
    (edge) =>
      edge.relationship_type === 'SUGGESTED_CUSTOMER' &&
      edge.confidence_status === 'uncertain',
  )!
  await inspectEdge(page, suggestion.id)
  const inspector = page.getByLabel('Graph inspector', { exact: true })
  await expect(inspector).toContainText('SUGGESTED_CUSTOMER')
  await expect(inspector).toContainText(/Historical evaluation/i)
  await expect(inspector).toContainText('unavailable evidence reference')
  await expect(
    inspector.getByRole('button', { name: /Inspect evidence/ }),
  ).toHaveCount(0)
  await shot(page, '08-supplier-customers-suggestions')
  await page.getByRole('button', { name: 'Close graph inspector' }).click()
  const peer = graph.nodes.find(
    (node) => node.entity_kind === 'companies' && !node.is_root,
  )!
  await inspectNode(page, peer.id)
  await expect(inspector).toContainText('Public summary of a related company')
  await expect(
    inspector.getByRole('button', { name: 'Expand node', exact: true }),
  ).toHaveCount(0)
})

test('graph evidence uses existing redacted inspector, exact reference, escape and focus restoration', async ({
  page,
  request,
}) => {
  const { graph, asOf } = await open(page, request)
  const node = graph.nodes.find((node) => node.entity_kind === 'contacts')!
  await inspectNode(page, node.id)
  const button = page
    .getByLabel('Graph inspector', { exact: true })
    .getByRole('button', { name: /Inspect evidence/ })
    .first()
  const evidenceId = (await button.getAttribute('aria-label'))!.replace(
    'Inspect evidence ',
    '',
  )
  const response = page.waitForResponse((response) =>
    new URL(response.url()).pathname.endsWith('/1/evidence'),
  )
  await button.click()
  const lookup = await response
  expect(new URL(lookup.url()).searchParams.get('evidence_id')).toBe(evidenceId)
  expect(new URL(lookup.url()).searchParams.get('as_of')).toBe(asOf)
  const dialog = page.getByRole('dialog', { name: `Evidence #${evidenceId}` })
  await expect(dialog.locator('.evidence-detail')).toBeVisible()
  await expect(dialog).toContainText(/redact/i)
  await shot(page, '09-evidence-inspector', true)
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
  await expect(button).toBeFocused()
})

test('zoom, pan, drag, fit, layout reset, local search, expanded view and metadata refresh work', async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 1536, height: 1080 })
  const { graph } = await open(page, request)
  const viewport = page.locator('.react-flow__viewport')
  const initial = await viewport.getAttribute('style')
  await page.getByRole('button', { name: 'Zoom in graph' }).click()
  await expect(viewport).not.toHaveAttribute('style', initial!)
  await page.getByRole('button', { name: 'Zoom out graph' }).click()
  const node = page.locator('.react-flow__node[data-id="entity:1"]')
  const before = await node.evaluate((el) => getComputedStyle(el).transform)
  await node.scrollIntoViewIfNeeded()
  const box = (await node.boundingBox())!
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
  await page.mouse.down()
  await page.mouse.move(
    box.x + box.width / 2 + 65,
    box.y + box.height / 2 + 35,
    { steps: 5 },
  )
  await page.mouse.up()
  await expect
    .poll(() => node.evaluate((el) => getComputedStyle(el).transform))
    .not.toBe(before)
  await page.getByRole('button', { name: 'Reset graph layout' }).click()
  await expect
    .poll(() => node.evaluate((el) => getComputedStyle(el).transform))
    .toBe(before)
  await page.getByRole('button', { name: 'Fit graph to view' }).click()
  const oldView = await viewport.getAttribute('style')
  const canvas = (await page.getByTestId('constellation-canvas').boundingBox())!
  await page.mouse.move(canvas.x + 40, canvas.y + 150)
  await page.mouse.down()
  await page.mouse.move(canvas.x + 95, canvas.y + 195, { steps: 5 })
  await page.mouse.up()
  await expect(viewport).not.toHaveAttribute('style', oldView!)
  await page
    .getByRole('textbox', { name: 'Search loaded graph' })
    .fill(graph.nodes[0].id)
  await page
    .getByRole('search')
    .getByRole('textbox', { name: 'Search loaded graph' })
    .press('Enter')
  await expect(
    page.getByLabel('Graph inspector', { exact: true }),
  ).toContainText(graph.nodes[0].label)
  await page.getByRole('button', { name: 'Close graph inspector' }).click()
  await page.getByRole('button', { name: 'Clear loaded graph search' }).click()
  const response = page.waitForResponse((response) =>
    response.url().includes('/graph/metadata?'),
  )
  await page.getByRole('button', { name: 'Refresh legend metadata' }).click()
  expect((await response).status()).toBe(200)
  await page.getByRole('button', { name: 'Expand graph workspace' }).click()
  await expect(page.locator('.graph-expanded')).toBeVisible()
  await shot(page, '10-expanded-workspace', true)
  await page.keyboard.press('Escape')
  await expect(page.locator('.graph-expanded')).toHaveCount(0)
})

test('failed expansion retries without losing the graph and superseded filter responses are ignored', async ({
  page,
  request,
}) => {
  const { graph } = await open(page, request)
  let fail = true
  await page.route('**/graph/nodes/*/neighbors?**', (route) =>
    fail
      ? route.fulfill({
          status: 503,
          json: {
            detail: 'Account graph exceeds supported projection budget.',
          },
        })
      : route.continue(),
  )
  const anchor = graph.nodes.find(
    (node) => node.can_expand && node.entity_kind === 'business_signals',
  )!
  await inspectNode(page, anchor.id)
  await page.getByRole('button', { name: 'Expand node', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('Expansion failed')
  await expect(page.locator('.react-flow__node')).toHaveCount(
    graph.nodes.length,
  )
  fail = false
  await page.getByRole('button', { name: 'Retry selected expansion' }).click()
  await expect(
    page.locator('.graph-notice').filter({ hasText: /^Added/ }),
  ).toBeVisible()
  await page.getByRole('button', { name: 'Close graph inspector' }).click()
  let release: () => void = () => {}
  const held = new Promise<void>((resolve) => {
    release = resolve
  })
  let filteredSeen = false
  await page.route('**/api/companies/1/graph?**', async (route) => {
    const url = new URL(route.request().url())
    if (url.searchParams.has('relationship_natures')) {
      filteredSeen = true
      await held
    }
    try {
      await route.continue()
    } catch {
      /* Superseded request was aborted. */
    }
  })
  await page
    .getByRole('checkbox', { name: 'Show inferred relationships', exact: true })
    .click()
  await expect.poll(() => filteredSeen).toBeTruthy()
  await page.getByRole('button', { name: 'All natures' }).click()
  await expect(page.locator('.react-flow__node')).toHaveCount(
    graph.nodes.length,
  )
  release()
  await expect(page.locator('[data-nature="inferred"]').first()).toBeVisible()
  await expect(page.getByLabel('Graph inspector', { exact: true })).toHaveCount(
    0,
  )
})

test('base 503, network, validation and detail failures recover with truthful retry states', async ({
  page,
  request,
}) => {
  let fail = true
  await page.route('**/api/companies/1/graph?**', (route) =>
    fail
      ? route.fulfill({
          status: 503,
          json: { detail: 'Database unavailable.' },
        })
      : route.continue(),
  )
  await page.goto('/accounts/1?tab=graph')
  await expect(page.getByRole('alert')).toContainText('Database unavailable')
  fail = false
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByTestId('constellation-canvas')).toBeVisible()
  await page.unroute('**/api/companies/1/graph?**')
  await page.route('**/api/companies/1/graph?**', (route) =>
    route.abort('internetdisconnected'),
  )
  await page.getByRole('button', { name: 'Reset loaded graph' }).click()
  await expect(page.getByRole('alert')).toContainText(
    'Unable to reach NexTrace',
  )
  await page.unroute('**/api/companies/1/graph?**')
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByTestId('constellation-canvas')).toBeVisible()
  let detailsFail = true
  await page.route('**/graph/nodes/entity%3A1?**', (route) =>
    detailsFail
      ? route.fulfill({
          status: 404,
          json: { detail: 'Graph item not found in this account context.' },
        })
      : route.continue(),
  )
  await records(page)
  await page.getByRole('button', { name: /^Inspect node entity:1:/ }).click()
  await expect(
    page.getByLabel('Graph inspector', { exact: true }).getByRole('alert'),
  ).toContainText('not found')
  await expect(page.locator('.react-flow__node')).toHaveCount(21)
  detailsFail = false
  await page
    .getByLabel('Graph inspector', { exact: true })
    .getByRole('button', { name: 'Try again' })
    .click()
  await expect(page.locator('.graph-inspector-title')).toHaveText(
    'RoboTech Industries Pvt Ltd',
  )
  await open(page, request)
  await page.goto(`${page.url()}&g_depth=4`)
  await expect(page.getByRole('alert')).toContainText(
    /less than or equal to 3/i,
  )
  await page.getByRole('button', { name: 'Reset graph filters' }).click()
  await expect(page.getByTestId('constellation-canvas')).toBeVisible()
})

test('Torquevale account and changed reference discard stale selection, evidence and graph cache', async ({
  page,
  request,
}) => {
  const first = await open(page, request)
  await inspectNode(
    page,
    first.graph.nodes.find((node) => node.evidence_ids.length)!.id,
  )
  await page
    .getByLabel('Graph inspector', { exact: true })
    .getByRole('button', { name: /Inspect evidence/ })
    .first()
    .click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await page.keyboard.press('Escape')
  await page.getByRole('button', { name: 'Close graph inspector' }).click()
  await page.getByRole('link', { name: 'Back to account directory' }).click()
  await page
    .getByRole('searchbox', { name: 'Search company directory' })
    .fill('Torquevale')
  await page
    .getByRole('button', { name: 'Search accounts', exact: true })
    .click()
  await page
    .getByRole('link', { name: /Torquevale Components/ })
    .first()
    .click()
  await page
    .locator('.account-tabs')
    .getByRole('button', { name: 'Knowledge Graph', exact: true })
    .click()
  await expect(page.locator('.focal-star')).toContainText(
    'Torquevale Components Pvt Ltd',
  )
  await expect(page.getByLabel('Graph inspector', { exact: true })).toHaveCount(
    0,
  )
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await page.goto(`/accounts/13?tab=graph&as_of=2000-01-01T00%3A00%3A00Z`)
  await expect(page.getByTestId('constellation-canvas')).toBeVisible()
  await expect(
    page.locator('.constellation-star[data-entity-kind="orders"]'),
  ).toHaveCount(0)
  await expect(page.locator('.graph-scoped-stats')).toContainText('2000-01-01')
})

test('mobile graph, collapsible legend, keyboard list, modal focus trap and evidence stacking', async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const { graph } = await open(page, request)
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy()
  await page
    .getByRole('button', { name: 'Collapse legend and filters' })
    .click()
  await page.getByTestId('constellation-canvas').scrollIntoViewIfNeeded()
  await shot(page, '11-mobile-graph', true)
  await records(page)
  const node = graph.nodes.find((node) => node.entity_kind === 'orders')!
  const trigger = page.getByRole('button', {
    name: new RegExp(`^Inspect node ${node.id}:`),
  })
  await trigger.focus()
  await page.keyboard.press('Enter')
  const dialog = page.getByRole('dialog', {
    name: 'Graph inspector',
    exact: true,
  })
  await expect(dialog.locator('.graph-inspector-title')).toBeVisible()
  await expect(
    page.getByRole('button', { name: 'Close graph inspector' }),
  ).toBeFocused()
  await page.keyboard.press('Shift+Tab')
  expect(
    await dialog.evaluate((el) => el.contains(document.activeElement)),
  ).toBeTruthy()
  await shot(page, '12-mobile-inspector', true)
  const evidenceButton = dialog
    .getByRole('button', { name: /Inspect evidence/ })
    .first()
  await evidenceButton.click()
  await expect(
    page
      .getByRole('dialog', { name: /Evidence #/ })
      .locator('.evidence-detail'),
  ).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(evidenceButton).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
  await expect(trigger).toBeFocused()
  await page.getByRole('button', { name: 'Toggle legend and filters' }).click()
  await page
    .getByLabel('Legend and filters', { exact: true })
    .scrollIntoViewIfNeeded()
  await shot(page, '12-mobile-legend', true)
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy()
})

test('rapid company switching ignores a delayed graph and cancels an inactive expansion', async ({
  page,
  request,
}) => {
  let release: () => void = () => {}
  let seen = false
  const held = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.route('**/api/companies/1/graph?**', async (route) => {
    seen = true
    await held
    await route.continue().catch(() => {})
  })
  await page.goto('/accounts/1?tab=graph')
  await expect.poll(() => seen).toBeTruthy()
  await page.getByRole('link', { name: 'Back to account directory' }).click()
  await page
    .getByRole('searchbox', { name: 'Search company directory' })
    .fill('Torquevale')
  await page
    .getByRole('button', { name: 'Search accounts', exact: true })
    .click()
  await page
    .getByRole('link', { name: /Torquevale Components/ })
    .first()
    .click()
  await page
    .locator('.account-tabs')
    .getByRole('button', { name: 'Knowledge Graph', exact: true })
    .click()
  release()
  await expect(page.locator('.focal-star')).toContainText(
    'Torquevale Components Pvt Ltd',
  )
  await page.unroute('**/api/companies/1/graph?**')
  const { graph } = await open(page, request)
  let releaseExpansion: () => void = () => {}
  const expansionHeld = new Promise<void>((resolve) => {
    releaseExpansion = resolve
  })
  await page.route('**/graph/nodes/*/neighbors?**', async (route) => {
    await expansionHeld
    await route.continue().catch(() => {})
  })
  const anchor = graph.nodes.find((node) => node.can_expand)!
  await inspectNode(page, anchor.id)
  await page.getByRole('button', { name: 'Expand node', exact: true }).click()
  await expect(
    page.getByRole('status').filter({ hasText: /Expanding entity:/ }),
  ).toBeVisible()
  await page
    .locator('.account-tabs')
    .getByRole('button', { name: 'Purchases', exact: true })
    .click()
  releaseExpansion()
  await page
    .locator('.account-tabs')
    .getByRole('button', { name: 'Knowledge Graph', exact: true })
    .click()
  await expect(page.getByTestId('constellation-canvas')).toBeVisible()
  await expect(
    page.getByRole('status').filter({ hasText: /Expanding entity:/ }),
  ).toHaveCount(0)
  await expect(page.locator('.react-flow__node')).toHaveCount(
    graph.nodes.length,
  )
  await expect(
    page.getByRole('button', { name: 'Expand selected node' }),
  ).toBeEnabled()
})

test('navigation invalidates an expansion before a transport ignoring abort delivers its response', async ({ page, request }) => {
  await page.addInitScript(() => {
    const fetchOriginal = window.fetch.bind(window)
    window.fetch = async (input, init) => {
      if (!String(input).includes('/neighbors?')) return fetchOriginal(input, init)
      // Deliberately ignore transport cancellation and retain a real API response.
      const response = await fetchOriginal(input, { ...init, signal: undefined })
      const body = await response.text()
      document.documentElement.dataset.expansionHeld = 'ready'
      await new Promise<void>((resolve) => window.addEventListener('release-expansion', () => resolve(), { once: true }))
      return new Response(body, { status: response.status, headers: response.headers })
    }
  })
  const { graph } = await open(page, request)
  const anchor = graph.nodes.find((node) => node.can_expand)!
  await inspectNode(page, anchor.id)
  await page.getByRole('button', { name: 'Expand node', exact: true }).click()
  await expect(page.locator('html')).toHaveAttribute('data-expansion-held', 'ready')
  await page.evaluate(() => {
    const purchases = [...document.querySelectorAll<HTMLButtonElement>('.account-tabs button')].find((button) => button.textContent === 'Purchases')
    if (!purchases) throw new Error('Purchases navigation missing')
    purchases.click()
    // Deliver in the navigation event's turn, before a passive cleanup can run.
    window.dispatchEvent(new Event('release-expansion'))
  })
  await expect(page.getByRole('heading', { name: 'Order history', exact: true })).toBeVisible()
  await page.locator('.account-tabs').getByRole('button', { name: 'Knowledge Graph', exact: true }).click()
  await expect(page.locator('.react-flow__node')).toHaveCount(graph.nodes.length)
  await expect(page.getByRole('status').filter({ hasText: /Expanding entity:/ })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Expand selected node', exact: true })).toBeEnabled()
})

test('graph evidence decimal strings stay exact and unsafe account responses show a precision limitation', async ({
  page,
  request,
}) => {
  await page.route('**/graph/nodes/entity%3A1?**', async (route) => {
    const response = await route.fetch()
    const data = await response.json()
    data.node.evidence_ids = ['9007199254740993']
    await route.fulfill({ response, json: data })
  })
  await page.route('**/1/evidence?**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{"id":9007199254740993}',
    }),
  )
  await open(page, request)
  await inspectNode(page, 'entity:1')
  const lookup = page.waitForRequest((request) =>
    request.url().includes('/1/evidence?'),
  )
  await page
    .getByRole('button', {
      name: 'Inspect evidence 9007199254740993',
      exact: true,
    })
    .click()
  expect(new URL((await lookup).url()).searchParams.get('evidence_id')).toBe(
    '9007199254740993',
  )
  await expect(page.getByRole('dialog').getByRole('alert')).toContainText(
    'outside JavaScript’s safe range',
  )
  await expect(
    page.getByRole('dialog').locator('.evidence-detail'),
  ).toHaveCount(0)
})

test('stalled graph requests time out while the account context stays usable', async ({
  page,
}) => {
  let release: () => void = () => {}
  const held = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.route('**/api/companies/1/graph?**', async (route) => {
    await held
    await route.abort().catch(() => {})
  })
  await page.goto('/accounts/1?tab=graph')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(
    'RoboTech Industries Pvt Ltd',
  )
  await expect(page.getByRole('alert')).toContainText('took too long', {
    timeout: 20_000,
  })
  release()
  await page.unroute('**/api/companies/1/graph?**')
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByTestId('constellation-canvas')).toBeVisible()
})
