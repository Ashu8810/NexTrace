import { Fragment, useCallback, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { getPurchases } from '../../api/accountIntelligence'
import {
  useAccountIntelligence,
  useAccountPage,
} from '../../hooks/useAccountIntelligence'
import type { PurchaseSummary } from '../../api/accountTypes'
import { money, timestamp } from '../../lib/accountFormat'
import {
  Panel,
  Facts,
  Empty,
  Resource,
  Pagination,
  StatusBadge,
  EvidenceButtons,
} from './Shared'
import type { SectionProps } from './Shared'

function MonthlyPurchases({ summary }: { summary: PurchaseSummary }) {
  const currencies = [
    ...new Set(summary.monthly_completed_purchases.map((row) => row.currency)),
  ]
  return (
    <Panel
      title="Monthly completed purchases"
      note="Observed months only. Paid and fulfilled purchase value; this is not revenue."
    >
      {currencies.length ? (
        currencies.map((currency) => {
          const rows = summary.monthly_completed_purchases.filter(
            (row) => row.currency === currency,
          )
          return (
            <div key={currency}>
              <h3>{currency} · separate supplier buckets</h3>
              <div
                className="purchase-chart"
                role="img"
                aria-label={`Monthly completed purchases in ${currency}; exact values follow in the table`}
              >
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={rows}
                    margin={{ top: 16, right: 16, left: 12, bottom: 8 }}
                  >
                    <CartesianGrid stroke="#2a2933" vertical={false} />
                    <XAxis dataKey="month" stroke="#96949f" />
                    <YAxis
                      stroke="#96949f"
                      tickFormatter={(value) => String(Number(value) / 100)}
                      width={75}
                    />
                    <Tooltip
                      content={({ active, payload }) =>
                        active && payload?.length ? (
                          <div className="chart-tooltip">
                            {payload.map((item, index) => (
                              <p key={index}>
                                {money(
                                  typeof item.value === 'number'
                                    ? item.value
                                    : null,
                                  currency,
                                )}
                              </p>
                            ))}
                          </div>
                        ) : null
                      }
                    />
                    <Bar
                      isAnimationActive={false}
                      dataKey="completed_value_paise"
                      fill="#a68add"
                      radius={[3, 3, 0, 0]}
                      maxBarSize={60}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="table-scroll">
                <table className="detail-table">
                  <caption className="sr-only">
                    Exact monthly values in {currency}
                  </caption>
                  <thead>
                    <tr>
                      <th>Month</th>
                      <th>Supplier ID</th>
                      <th>Completed orders</th>
                      <th>Purchase value</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((row) => (
                      <tr key={`${row.month}:${row.seller_company_id}`}>
                        <td>{row.month}</td>
                        <td>{row.seller_company_id ?? 'Unattributed'}</td>
                        <td>{row.completed_order_count}</td>
                        <td>
                          {money(row.completed_value_paise, row.currency)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )
        })
      ) : (
        <Empty name="completed monthly purchases" />
      )}
    </Panel>
  )
}

export function PurchasesSection({ companyId, asOf, active }: SectionProps) {
  const [page, setPage] = useAccountPage('purchase_page')
  const [expanded, setExpanded] = useState<number | null>(null)
  const load = useCallback(
    (signal: AbortSignal) =>
      getPurchases(companyId, { as_of: asOf, page, page_size: 2 }, signal),
    [companyId, asOf, page],
  )
  const result = useAccountIntelligence(`purchases:${page}`, active, load)
  return (
    <Resource result={result}>
      {(data) => (
        <div className="account-stack">
          <Panel title="Purchase summary" note={data.summary.interpretation}>
            <Facts
              entries={[
                ['Stored orders', data.summary.order_count],
                ['Completed orders', data.summary.completed_order_count],
                [
                  'Completed purchase value',
                  money(
                    data.summary.completed_value_paise,
                    data.summary.currency,
                  ),
                ],
                [
                  'Most recent completed purchase',
                  timestamp(data.summary.most_recent_completed_purchase),
                ],
              ]}
            />
            {data.summary.completed_value_paise === null && (
              <p className="caution-note">
                Multiple currencies are present. Separate currency totals are
                shown below; no conversion or combined total is available.
              </p>
            )}
          </Panel>
          <MonthlyPurchases summary={data.summary} />
          <Panel
            title="Supplier & currency breakdown"
            note="Unknown sellers remain unattributed. Supplier IDs are actual account identifiers."
          >
            {data.summary.by_supplier_and_currency.length ? (
              <div className="table-scroll">
                <table className="detail-table">
                  <thead>
                    <tr>
                      <th>Supplier</th>
                      <th>Currency</th>
                      <th>Completed orders</th>
                      <th>Completed value</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.summary.by_supplier_and_currency.map((row) => (
                      <tr key={`${row.seller_company_id}:${row.currency}`}>
                        <td>
                          {row.seller_company_id === null
                            ? 'Unattributed'
                            : `Account #${row.seller_company_id}`}
                        </td>
                        <td>{row.currency}</td>
                        <td>{row.completed_order_count}</td>
                        <td>
                          {money(row.completed_value_paise, row.currency)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <Empty name="supplier aggregates" />
            )}
          </Panel>
          <Panel
            title="Order history"
            note="Draft and cancelled orders remain visible and do not contribute to completed metrics."
          >
            {data.orders.items.length ? (
              <div className="table-scroll">
                <table className="detail-table orders-table">
                  <thead>
                    <tr>
                      <th>Order / date</th>
                      <th>Seller</th>
                      <th>Status</th>
                      <th>Value</th>
                      <th>Line items</th>
                      <th>Details</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.orders.items.map((order) => (
                      <Fragment key={order.id}>
                        <tr>
                          <td>
                            <strong>{order.order_number}</strong>
                            <small>{timestamp(order.order_date)}</small>
                          </td>
                          <td>
                            {order.seller?.legal_name || 'Unattributed'}
                            {order.seller && (
                              <small>Account #{order.seller.id}</small>
                            )}
                          </td>
                          <td>
                            <StatusBadge value={order.status} />
                          </td>
                          <td>{money(order.total_paise, order.currency)}</td>
                          <td>{order.items.length}</td>
                          <td>
                            <button
                              className="button secondary"
                              aria-expanded={expanded === order.id}
                              aria-controls={`order-${order.id}`}
                              onClick={() =>
                                setExpanded(
                                  expanded === order.id ? null : order.id,
                                )
                              }
                            >
                              {expanded === order.id ? 'Collapse' : 'Expand'}{' '}
                              {order.order_number}
                            </button>
                          </td>
                        </tr>
                        {expanded === order.id && (
                          <tr id={`order-${order.id}`}>
                            <td colSpan={6}>
                              <div className="order-details">
                                <h3>Order line items</h3>
                                <table className="detail-table">
                                  <thead>
                                    <tr>
                                      <th>Product / SKU</th>
                                      <th>Category</th>
                                      <th>Quantity</th>
                                      <th>Unit price</th>
                                      <th>Discount</th>
                                      <th>Subtotal</th>
                                    </tr>
                                  </thead>
                                  <tbody>
                                    {order.items.map((item) => (
                                      <tr key={item.id}>
                                        <td>
                                          {item.product.name}
                                          <small>{item.product.sku}</small>
                                        </td>
                                        <td>{item.product.category}</td>
                                        <td>{item.quantity}</td>
                                        <td>
                                          {money(
                                            item.unit_price_paise,
                                            order.currency,
                                          )}
                                        </td>
                                        <td>
                                          {money(
                                            item.discount_paise,
                                            order.currency,
                                          )}
                                        </td>
                                        <td>
                                          {money(
                                            item.subtotal_paise,
                                            order.currency,
                                          )}
                                        </td>
                                      </tr>
                                    ))}
                                  </tbody>
                                </table>
                                <p className="muted">
                                  Source #{order.source_id} · Record #
                                  {order.record_id} · Observed{' '}
                                  {timestamp(order.observed_at)}
                                </p>
                                <EvidenceButtons ids={order.evidence_ids} />
                              </div>
                            </td>
                          </tr>
                        )}
                      </Fragment>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <Empty name="orders" />
            )}
            <Pagination data={data.orders} name="orders" onPage={setPage} />
          </Panel>
        </div>
      )}
    </Resource>
  )
}
