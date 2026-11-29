export function pathfinderHref(asOf: string, supplierId: string | null, productIds: string[]) {
  const query = new URLSearchParams({ as_of: asOf })
  if (supplierId) query.set('supplier_id', supplierId)
  if (productIds.length <= 50) for (const id of productIds) query.append('product_ids', id)
  return '/pathfinder?' + query
}
