export function money(
  paise: number | string | null,
  currency: string | null,
): string {
  if (paise === null) return 'Separate currency totals'
  if (!currency)
    return paise === 0 || paise === '0'
      ? '0.00 · currency unavailable'
      : 'Currency unavailable'
  if (typeof paise === 'string' && !/^-?\d+$/.test(paise))
    return 'Value unavailable'
  const amount = BigInt(paise)
  const whole = amount / 100n
  const fraction = ((amount < 0n ? -amount : amount) % 100n)
    .toString()
    .padStart(2, '0')
  // Format the integer rupees and paise separately to preserve every stored
  // paise even near Number.MAX_SAFE_INTEGER, where division can lose precision.
  try {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })
      .formatToParts(amount < 0n && whole === 0n ? -0 : whole)
      .map((part) => (part.type === 'fraction' ? fraction : part.value))
      .join('')
  } catch {
    return `${amount < 0n ? '-' : ''}${whole < 0n ? -whole : whole}.${fraction} ${currency}`
  }
}
export function timestamp(value: string | null): string {
  if (!value) return 'Not provided'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? 'Not provided'
    : `${date.toISOString().replace('T', ' ').replace('.000Z', '')} UTC`
}
export function weight(value: number | null): string {
  return value === null
    ? 'Not provided'
    : value.toLocaleString('en-IN', { maximumFractionDigits: 4 })
}
export function safeSourceUrl(value: string | null): string | undefined {
  if (!value) return undefined
  try {
    const url = new URL(value)
    return ['http:', 'https:'].includes(url.protocol) &&
      !url.username &&
      !url.password
      ? url.href
      : undefined
  } catch {
    return undefined
  }
}
