import type { MoneyTotal } from '../api/territoryTypes'
export function exactMoney(totals:MoneyTotal[]) {
  return totals.length?totals.map(t=>{
    const value=BigInt(t.completed_value_paise)
    return `${t.currency} ${(value/100n).toLocaleString('en-IN')}.${(value%100n).toString().padStart(2,'0')}`
  }).join(' · '):'No completed value recorded'
}
