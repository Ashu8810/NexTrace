import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'
const pin='as_of=2026-11-28T00%3A00%3A00%2B00%3A00'
const pageErrors=new Map<Page,string[]>()
test.beforeEach(async({page})=>{const errors:string[]=[];pageErrors.set(page,errors);page.on('pageerror',e=>errors.push(e.message))})
test.afterEach(async({page})=>{expect(pageErrors.get(page)).toEqual([]);pageErrors.delete(page)})

test('atlas loads actual totals, local outline and all city markers',async({page})=>{
  await page.goto('/territory?'+pin)
  await expect(page.locator('.territory-stat').first().locator('strong')).toHaveText('110')
  await expect(page.locator('[data-testid="official-india-outline"]')).toBeVisible()
  await expect(page.locator('.city-marker')).toHaveCount(19)
  await expect(page.getByRole('heading',{level:1})).toHaveText('Territory Intelligence')
})

test('city marker keyboard selection filters accounts and retains pin on drilldown',async({page})=>{
  await page.goto('/territory?'+pin)
  const marker=page.locator('.city-marker[aria-label^="Pune:"]')
  await marker.focus();await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/city_id=IN-CITY-Q1538/)
  await expect(page.locator('.territory-region-panel h3')).toHaveText('Pune')
  const account=page.locator('.territory-company').first().locator('a').first()
  await account.click();await expect(page).toHaveURL(/\/accounts\/\d+\?as_of=/)
  await expect(page.locator('[data-testid="account-location-map"]')).toBeVisible()
})

test('four live intelligence layers and real supplier/product filters work',async({page})=>{
  await page.goto('/territory?'+pin)
  await page.getByRole('button',{name:'Supplier customer coverage',exact:true}).click()
  await expect(page.getByLabel('Territory supplier')).toHaveValue('677')
  await expect(page.locator('.territory-stat').nth(2)).toContainText('COMPLETED CUSTOMERS')
  await page.getByLabel('Territory supplier').selectOption('680')
  await expect(page.locator('.territory-company').first()).toBeVisible()
  await page.getByRole('button',{name:'Observed product engagement',exact:true}).click()
  await expect(page.locator('.map-tools>span')).toHaveText('OBSERVED EVENTS')
  await page.getByLabel('Territory category').selectOption('Sensors')
  await expect(page.locator('.territory-product-panel article').first()).toContainText('Sensors')
  await page.getByRole('button',{name:'Applicable business signals',exact:true}).click()
  await expect(page.locator('.map-tools>span')).toHaveText('ELIGIBLE SIGNALS')
  await page.getByRole('button',{name:'Account concentration',exact:true}).click()
  await expect(page.locator('.map-tools>span')).toHaveText('ACCOUNTS')
})

test('state and city filters preserve official membership and meaningful empty results',async({page})=>{
  await page.goto('/territory?'+pin)
  await page.getByLabel('Territory state').selectOption('IN-STATE-LGD-33')
  await expect(page.getByLabel('Territory city').locator('option')).toHaveCount(4)
  await page.getByLabel('Territory city').selectOption('IN-CITY-Q1352')
  await expect(page.locator('.territory-region-panel h3')).toHaveText('Chennai')
  await page.getByLabel('Search territory companies').fill('no-such-account')
  await page.getByRole('button',{name:'Search',exact:true}).click()
  await expect(page.locator('.territory-company-panel')).toContainText('No accounts match')
  await expect(page.locator('.territory-stat').first().locator('strong')).toHaveText('0')
})

test('pan, zoom, reset, marker grouping and map keyboard controls work',async({page})=>{
  await page.goto('/territory?'+pin);await page.locator('.city-marker').first().waitFor()
  const group=page.locator('.india-map>svg>g').first()
  await page.getByRole('button',{name:'Zoom in map'}).click();await expect(group).not.toHaveAttribute('transform','translate(0 0) scale(1)')
  await page.getByRole('button',{name:'Fit India view'}).click();await expect(group).toHaveAttribute('transform','translate(0 0) scale(1)')
  const svg=page.getByRole('group',{name:/Interactive India city atlas/});await svg.focus();await page.keyboard.press('ArrowRight')
  await expect(group).toHaveAttribute('transform','translate(-25 0) scale(1)')
  await page.keyboard.press('0');await expect(group).toHaveAttribute('transform','translate(0 0) scale(1)')
})

test('map asset failures retain city and regional exploration and retry',async({page})=>{
  await page.route('**/api/territories/map',r=>r.abort())
  await page.goto('/territory?'+pin)
  await expect(page.getByText('National outline unavailable')).toBeVisible()
  await expect(page.locator('.city-marker')).toHaveCount(19)
  await page.unroute('**/api/territories/map')
  await page.getByRole('button',{name:'Retry map asset'}).click()
  await expect(page.locator('.india-outline')).toBeVisible()
})

test('disabled local map never substitutes a boundary',async({page})=>{
  await page.route('**/api/territories/metadata?*',async route=>{const r=await route.fetch();const body=await r.json();body.map_asset.available=false;body.map_asset.url=null;await route.fulfill({response:r,json:body})})
  await page.goto('/territory?'+pin)
  await expect(page.getByText('National outline unavailable')).toBeVisible()
  await expect(page.locator('.india-outline')).toHaveCount(0)
  await expect(page.locator('.territory-company').first()).toBeVisible()
})

test('rapid supplier changes ignore late aggregate responses',async({page})=>{
  await page.route('**/api/territories/overview?*',async route=>{
    const r=await route.fetch();if(new URL(route.request().url()).searchParams.get('supplier_id')==='677')await new Promise(resolve=>setTimeout(resolve,900))
    try{await route.fulfill({response:r})}catch{/* cancelled by the newer filter */}
  })
  await page.goto('/territory?'+pin);await page.locator('.territory-company').first().waitFor()
  await page.getByLabel('Territory supplier').selectOption('677')
  await page.getByLabel('Territory supplier').selectOption('680')
  await expect(page).toHaveURL(/supplier_id=680/)
  await page.locator('.territory-company').first().waitFor()
  await page.waitForTimeout(1100)
  await expect(page.getByLabel('Territory supplier')).toHaveValue('680')
  const expected=await (await page.request.get('http://127.0.0.1:8002/api/territories/overview?'+pin+'&supplier_id=680')).json()
  await expect(page.locator('.territory-stat').nth(2).locator('strong')).toHaveText(String(expected.metrics.completed_customers))
})

test('reference changes propagate to aggregates and account links',async({page})=>{
  await page.goto('/territory?'+pin);await page.locator('.territory-company').first().waitFor()
  await page.getByLabel('Territory reference UTC').fill('2026-06-01T00:00')
  await page.getByRole('button',{name:'Apply reference'}).click()
  await expect(page).toHaveURL(/2026-06-01/)
  await expect(page.locator('.territory-company').first().locator('a').first()).toHaveAttribute('href',/2026-06-01/)
})

test('account mini-map shows actual location types and links to the atlas',async({page})=>{
  await page.goto('/accounts/1?'+pin)
  const mini=page.locator('[data-testid="account-location-map"]')
  await expect(mini.locator('.city-marker')).toHaveCount(3)
  await expect(mini).toContainText('Demo City Marker')
  await mini.getByRole('link',{name:'Explore region ↗'}).first().click()
  await expect(page).toHaveURL(/\/territory\?.*city_id=/)
})

test('constellation/geographic switching retains the existing graph viewport and inspector',async({page})=>{
  await page.goto('/accounts/13?tab=graph&g_depth=2&g_nodes=120&'+pin)
  await page.locator('.react-flow__viewport').waitFor()
  await page.getByRole('button',{name:'Zoom in graph',exact:true}).click()
  const viewport=await page.locator('.react-flow__viewport').evaluate(el=>getComputedStyle(el).transform)
  await page.getByRole('button',{name:'Geographic View',exact:true}).click()
  await expect(page.locator('[data-testid="graph-geographic-view"] .city-marker').first()).toBeVisible()
  await page.getByRole('button',{name:'Constellation View',exact:true}).click()
  await expect(page.locator('.react-flow__viewport')).toHaveCSS('transform',viewport)
  await page.getByRole('button',{name:'Geographic View',exact:true}).click()
  await page.getByRole('button',{name:'Inspect in existing graph panel'}).first().click()
  await expect(page.locator('.graph-inspector')).toBeVisible()
})

test('trajectory geographic observations reuse scoped evidence inspection',async({page})=>{
  await page.goto('/accounts/13?tab=trajectory&'+pin)
  await page.getByRole('button',{name:'Geographic View',exact:true}).click()
  const geo=page.locator('[data-testid="trajectory-geographic-view"]')
  await expect(geo).toContainText('Order shipping location')
  await geo.getByRole('button',{name:/Inspect evidence/}).first().click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await page.keyboard.press('Escape')
  await page.getByRole('button',{name:'Timeline View',exact:true}).click()
  await expect(page.getByRole('navigation',{name:'Trajectory perspectives'})).toBeVisible()
})

test('standalone trajectory entry searches and reuses the existing account workspace',async({page})=>{
  await page.goto('/trajectory?'+pin)
  await page.getByLabel('Find trajectory account').fill('RoboTech')
  await page.getByRole('button',{name:'Search accounts'}).click()
  await expect(page.locator('.territory-company')).toHaveCount(1)
  await page.getByRole('link',{name:'Open trajectory',exact:true}).click()
  await expect(page).toHaveURL(/\/accounts\/1\?tab=trajectory/)
  await expect(page.getByRole('heading',{name:'Trajectory Intelligence',exact:true})).toBeVisible()
})

test('mobile atlas and geographic views fit the viewport',async({page})=>{
  await page.setViewportSize({width:390,height:844})
  await page.goto('/territory?'+pin);await page.locator('.territory-company').first().waitFor()
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1)).toBe(true)
  await page.getByRole('button',{name:'Zoom in map'}).scrollIntoViewIfNeeded()
  await page.getByRole('button',{name:'Zoom in map'}).click()
  await page.goto('/accounts/13?tab=trajectory&'+pin)
  await page.getByRole('button',{name:'Geographic View',exact:true}).click()
  await page.locator('[data-testid="trajectory-geographic-view"] .city-marker').first().waitFor()
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1)).toBe(true)
})
