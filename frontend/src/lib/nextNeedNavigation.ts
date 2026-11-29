export function nextNeedHref(companyId: string, asOf: string, context: { supplier_id?: string; product_ids?: string[]; categories?: string[]; population?: 'all' | 'supported' } = {}) {
  const p = new URLSearchParams({ company_id: companyId, as_of: asOf, reference_mode: 'explicit' })
  if (context.supplier_id) p.set('supplier_id', context.supplier_id)
  if (context.population) p.set('population', context.population)
  if ((context.product_ids?.length || 0) <= 50) for (const id of context.product_ids || []) p.append('product_ids', id)
  if (context.product_ids?.length === 1) p.set('product', context.product_ids[0])
  for (const category of context.categories || []) p.append('categories', category)
  return '/next-need?' + p
}
