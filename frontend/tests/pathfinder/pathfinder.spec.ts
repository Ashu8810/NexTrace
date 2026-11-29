import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'
const pin='as_of=2026-11-28T00%3A00%3A00Z'
const base='/pathfinder?supplier_id=677&'+pin
test.beforeEach(async({page})=>{page.on('pageerror',error=>{throw error})})
async function review(page:Page){await page.getByRole('button',{name:/Review & evaluate/}).click()}
async function run(page:Page){await review(page);await page.getByRole('button',{name:'Find Opportunities',exact:true}).click();await expect(page.getByTestId('pathfinder-results')).toBeVisible({timeout:50000})}
async function inspect(page:Page){await page.locator('.pf-results .lead-result').first().getByRole('button',{name:'Inspect opportunity',exact:false}).click();await expect(page.getByTestId('pathfinder-inspection')).toBeVisible()}

test('guided builder uses actual supplier metadata and does not evaluate on input changes',async({page})=>{
 let posts=0;page.on('request',r=>{if(r.method()==='POST')posts++})
 await page.goto('/pathfinder?'+pin);await expect(page.getByTestId('pathfinder-builder')).toBeVisible()
 await page.getByLabel('Search Pathfinder suppliers').fill('NexTrace')
 await page.getByLabel('Pathfinder supplier',{exact:true}).selectOption('677')
 await expect(page.locator('.pf-business')).toContainText('13 current offered products')
 await page.getByRole('button',{name:'Continue',exact:false}).click()
 await expect(page.getByText('13 effective products.',{exact:false})).toBeVisible();expect(posts).toBe(0)
 await page.getByRole('button',{name:'Back',exact:false}).click();await expect(page.getByLabel('Pathfinder supplier',{exact:true})).toHaveValue('677')
})
test('actual evaluation submits reviewed scope and renders original ranked results',async({page})=>{
 await page.goto(base);await expect(page.locator('.pf-business')).toBeVisible()
 await review(page);const response=page.waitForResponse(r=>r.url().endsWith('/pathfinder/evaluate')&&r.request().method()==='POST')
 await page.getByRole('button',{name:'Find Opportunities',exact:true}).click();await expect(page.getByText('Evaluating your selected business brief')).toBeVisible()
 const actual=await(await response).json();await expect(page.getByTestId('pathfinder-results')).toBeVisible()
 await expect(page.locator('.pf-results .lead-result').first()).toContainText(actual.candidates[0].name)
 await expect(page.locator('.pf-results .need-score strong').first()).toHaveText(actual.candidates[0].score.toFixed(2))
 await page.getByLabel('Pathfinder display order').selectOption('name');await expect(page.locator('.pf-rank').first()).toContainText('ORIGINAL RANK')
})
test('searchable products and category restrictions preserve actual request selections',async({page})=>{
 await page.goto(base);await expect(page.locator('.pf-business')).toBeVisible()
 await page.getByRole('button',{name:/Products & capabilities/}).click()
 await page.getByText('Catalogue products · All available',{exact:true}).click()
 await page.getByLabel('Search catalogue products',{exact:true}).fill('robot arm')
 const selected=page.getByRole('checkbox',{name:'Select catalogue products 6-axis educational robot arm',exact:true})
 await selected.click();await expect(selected).toBeChecked();await review(page)
 await expect(page.getByText('1 products · All categories',{exact:true})).toBeVisible()
 const request=page.waitForRequest(r=>r.method()==='POST'&&r.url().endsWith('/pathfinder/evaluate'))
 await page.getByRole('button',{name:'Find Opportunities',exact:true}).click();expect((await request).postDataJSON().product_ids).toEqual(['97'])
 await expect(page.getByTestId('pathfinder-results')).toBeVisible({timeout:50000})
})
test('opportunity detail shows original factors connection explanation and scoped evidence',async({page})=>{
 await page.goto(base);await expect(page.locator('.pf-business')).toBeVisible();await run(page);await inspect(page)
 const panel=page.getByTestId('pathfinder-inspection');await expect(panel.getByRole('table')).toBeVisible()
 await expect(panel).toContainText('Weighted mean over known factors');await expect(panel.locator('.pf-connection')).toBeVisible()
 const button=panel.locator('.lead-evidence-list button').first();await button.click()
 await expect(page.getByRole('dialog')).toBeVisible();await page.keyboard.press('Escape');await expect(page.getByRole('dialog')).toHaveCount(0);await expect(button).toBeFocused()
})
test('stored history remains separate and preserves recording cutoff and original method',async({page})=>{
 let posts=0;page.on('request',r=>{if(r.method()==='POST')posts++})
 await page.goto(base);await page.getByRole('button',{name:'Stored evaluations',exact:true}).click()
 await expect(page.locator('.pf-history-item')).toHaveCount(6)
 await page.locator('.pf-history-item').first().click();await expect(page.getByTestId('pathfinder-results')).toContainText('STORED AUTHORITATIVE EVALUATION')
 await expect(page.getByTestId('pathfinder-results')).toContainText('objective_rules_v1');expect(posts).toBe(0)
})
test('Next-Need and account navigation preserve actual candidate supplier and reference',async({page})=>{
 await page.goto(base);await expect(page.locator('.pf-business')).toBeVisible();await run(page);await inspect(page)
 const nav=page.getByRole('navigation',{name:'Pathfinder connected workspaces'})
 await expect(nav.getByRole('link',{name:'Account Constellation'})).toHaveAttribute('href',/tab=graph/)
 await nav.getByRole('link',{name:'Next-Need Intelligence',exact:false}).click()
 await expect(page.getByRole('heading',{level:1})).toHaveText('Next-Need Intelligence');await expect(page.getByLabel('Next-need supplier')).toHaveValue('677')
 expect(Date.parse(new URL(page.url()).searchParams.get('as_of')!)).toBe(Date.parse('2026-11-28T00:00:00Z'))
})
test('hypothetical mode evaluates recognized products without an authoritative supplier identity',async({page})=>{
 await page.goto('/pathfinder?'+pin);await page.getByLabel('Pathfinder business mode').selectOption('custom')
 await page.getByLabel('Hypothetical business name').fill('Hypothetical supply workshop')
 await review(page);await page.getByRole('button',{name:'Find Opportunities',exact:true}).click()
 await expect(page.getByTestId('pathfinder-results')).toBeVisible({timeout:50000});await expect(page.getByTestId('pathfinder-results')).toContainText('Hypothetical supply workshop')
 await inspect(page);await expect(page.locator('.pf-connection')).toContainText('hypothetical')
})
test('historical and insufficient-evidence results are truthful empty states',async({page})=>{
 await page.goto('/pathfinder?supplier_id=677&as_of=2020-01-01T00%3A00%3A00Z');await expect(page.locator('.pf-business')).toBeVisible();await run(page)
 await expect(page.getByRole('heading',{name:'No ranked opportunities in this request'})).toBeVisible()
})
test('invalid selections prevent submission and service errors support a real retry',async({page})=>{
 await page.goto('/pathfinder?'+pin);await expect(page.getByTestId('pathfinder-builder')).toBeVisible();await review(page)
 await expect(page.getByRole('button',{name:'Find Opportunities',exact:true})).toBeDisabled()
 await page.goto(base);await expect(page.locator('.pf-business')).toBeVisible()
 let fail=true;await page.route('**/api/pathfinder/evaluate',async route=>{if(fail){fail=false;await route.fulfill({status:503,json:{detail:'Evaluation busy; try again'}})}else await route.continue()})
 await review(page);await page.getByRole('button',{name:'Find Opportunities',exact:true}).click();await expect(page.getByRole('alert')).toContainText('Evaluation busy')
 await page.getByRole('button',{name:/try again/i}).click();await expect(page.getByTestId('pathfinder-results')).toBeVisible({timeout:50000})
})
test('late evaluation responses cannot replace changed supplier inputs',async({page})=>{
 let ready!:()=>void;const fetched=new Promise<void>(resolve=>{ready=resolve})
 await page.route('**/api/pathfinder/evaluate',async route=>{const response=await route.fetch();ready();await new Promise(resolve=>setTimeout(resolve,900));try{await route.fulfill({response})}catch{/* superseded request */}})
 await page.goto(base);await expect(page.locator('.pf-business')).toBeVisible();await review(page)
 await page.getByRole('button',{name:'Find Opportunities',exact:true}).click();await fetched
 await page.getByRole('button',{name:/Business profile/}).click();await page.getByLabel('Pathfinder supplier',{exact:true}).selectOption('680')
 await page.waitForTimeout(1200);await expect(page.getByTestId('pathfinder-results')).toHaveCount(0);await expect(page.locator('.pf-business')).toContainText('Bayline')
})
test('Lead Discovery entry preserves supplier and shared reference',async({page})=>{
 await page.goto('/leads?supplier_id=677&lead=17&'+pin)
 await page.getByRole('link',{name:'Evaluate supplier opportunities',exact:false}).click()
 await expect(page.getByLabel('Pathfinder supplier',{exact:true})).toHaveValue('677');await expect(page.locator('.pf-business')).toBeVisible()
 expect(new URL(page.url()).searchParams.get('as_of')).toBeTruthy()
 expect(new URL(page.url()).searchParams.getAll('product_ids')).toHaveLength(13)
})
test('geographic exploration reuses actual result city markers and works without restricted outline',async({page})=>{
 await page.route('**/api/pathfinder/metadata*',async route=>{const response=await route.fetch();const body=await response.json();body.map_asset={...body.map_asset,available:false,url:null};await route.fulfill({response,json:body})})
 await page.goto(base);await page.getByRole('button',{name:'Stored evaluations',exact:true}).click();await page.locator('.pf-history-item').first().click()
 await expect(page.getByTestId('pathfinder-results')).toBeVisible();await page.getByRole('button',{name:'Explore geographic results',exact:true}).click()
 await expect(page.locator('.pf-city-links a').first()).toBeVisible();await expect(page.locator('[data-testid="official-india-outline"]')).toHaveCount(0)
 await page.locator('.pf-city-links a').first().click();await expect(page.getByRole('heading',{level:1})).toHaveText('Territory Intelligence');expect(new URL(page.url()).searchParams.get('city_id')).toBeTruthy()
})
test('mobile builder results and score inspector fit the viewport',async({page})=>{
 await page.setViewportSize({width:390,height:844});await page.goto(base);await expect(page.locator('.pf-business')).toBeVisible();await run(page);await inspect(page)
 await expect(page.getByTestId('pathfinder-inspection').getByRole('table')).toBeVisible();expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
})
test('session history restores submitted scope and invalid reference renders an explicit error',async({page})=>{
 await page.goto(base);await expect(page.locator('.pf-business')).toBeVisible();await run(page)
 await page.getByRole('button',{name:/Business profile/}).click();await page.getByLabel('Pathfinder supplier',{exact:true}).selectOption('680')
 await expect(page.getByTestId('pathfinder-results')).toHaveCount(0)
 await page.getByText('Recent session evaluations · 1/3',{exact:true}).click();await page.locator('.lead-notes').last().getByRole('button').first().click()
 await expect(page.getByTestId('pathfinder-results')).toContainText('NexTrace Component Supply')
 await page.goto('/pathfinder?as_of=invalid');await expect(page.getByRole('alert')).toBeVisible()
})
