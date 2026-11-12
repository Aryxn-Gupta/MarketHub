import React, { useState, useEffect, useCallback, useMemo } from 'react'
import type { SellerAnalyticsData } from '../../types/seller'
import { getSellerAnalytics } from '../../services/sellerService'
import { formatPrice, formatCompactCurrency as formatCurrencyShort } from '../../utils/currency'
import { SellerNotification } from './SellerNotification'
import { useAutoDismissNotification } from './useAutoDismissNotification'

interface SellerAnalyticsTabProps {
  onNavigateTab?: (tab: 'products' | 'orders' | 'inventory' | 'returns') => void
}

type AnalyticsPeriod = 'today' | '7d' | '30d' | '90d' | 'year' | 'all' | 'custom'

/**
 * Format currency in Indian Rupees (INR / ₹) with comma grouping.
 */
function formatCurrency(amount: number, showDecimals = false): string {
  return formatPrice(amount, { showDecimals })
}

/**
 * Format ISO date string (YYYY-MM-DD) to chart axis label (e.g. "Nov 06").
 */
function formatChartDate(isoDate: string): string {
  if (!isoDate) return ''
  try {
    const parts = isoDate.split('-')
    if (parts.length === 3) {
      const year = parseInt(parts[0], 10)
      const month = parseInt(parts[1], 10) - 1
      const day = parseInt(parts[2], 10)
      const d = new Date(year, month, day)
      return d.toLocaleDateString('en-US', { month: 'short', day: '2-digit' })
    }
    const d = new Date(isoDate)
    return d.toLocaleDateString('en-US', { month: 'short', day: '2-digit' })
  } catch {
    return isoDate.slice(5)
  }
}

/**
 * Format ISO date string (YYYY-MM-DD) to full readable label for tooltip (e.g. "Nov 06, 2026").
 */
function formatTooltipDate(isoDate: string): string {
  if (!isoDate) return ''
  try {
    const parts = isoDate.split('-')
    if (parts.length === 3) {
      const year = parseInt(parts[0], 10)
      const month = parseInt(parts[1], 10) - 1
      const day = parseInt(parts[2], 10)
      const d = new Date(year, month, day)
      return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
    }
    const d = new Date(isoDate)
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
  } catch {
    return isoDate
  }
}

/**
 * Determine which X-axis date label indices should show text to avoid overlap and clipping.
 */
function getVisibleLabelIndices(total: number): Set<number> {
  const visible = new Set<number>()
  if (total <= 7) {
    for (let i = 0; i < total; i++) visible.add(i)
    return visible
  }
  const step = Math.ceil(total / 6)
  for (let i = 0; i < total; i += step) {
    visible.add(i)
  }
  if (!visible.has(total - 1)) {
    if (visible.has(total - 2) && total > 3) {
      visible.delete(total - 2)
    }
    visible.add(total - 1)
  }
  return visible
}

export const SellerAnalyticsTab: React.FC<SellerAnalyticsTabProps> = ({ onNavigateTab }) => {
  const [period, setPeriod] = useState<AnalyticsPeriod>('30d')
  const [customStart, setCustomStart] = useState<string>('')
  const [customEnd, setCustomEnd] = useState<string>('')
  const [isCustomActive, setIsCustomActive] = useState<boolean>(false)
  const [data, setData] = useState<SellerAnalyticsData | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(true)
  const { notification, showSuccess, showError, clearNotification } = useAutoDismissNotification(3000)

  const loadAnalytics = useCallback(async (selectedPeriod: AnalyticsPeriod, start?: string, end?: string) => {
    setIsLoading(true)
    try {
      const res = await getSellerAnalytics(selectedPeriod, start, end)
      setData(res)
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed to load merchant analytics'
      showError(msg)
    } finally {
      setIsLoading(false)
    }
  }, [showError])

  useEffect(() => {
    let active = true
    if (period !== 'custom') {
      getSellerAnalytics(period)
        .then((res) => {
          if (active) {
            setData(res)
            setIsLoading(false)
          }
        })
        .catch((err: unknown) => {
          if (active) {
            const msg = err instanceof Error ? err.message : 'Failed to load merchant analytics'
            showError(msg)
            setIsLoading(false)
          }
        })
    }

    return () => {
      active = false
    }
  }, [period, showError])

  const handlePeriodChange = (newPeriod: AnalyticsPeriod) => {
    if (newPeriod === 'custom') {
      setIsCustomActive(true)
      setPeriod('custom')
    } else {
      setIsCustomActive(false)
      setPeriod(newPeriod)
    }
  }

  const handleApplyCustomRange = async () => {
    if (!customStart || !customEnd) {
      showError('Please select both start and end dates')
      return
    }
    if (new Date(customStart) > new Date(customEnd)) {
      showError('Start date cannot be after end date')
      return
    }
    await loadAnalytics('custom', customStart, customEnd)
    showSuccess(`Filtered from ${customStart} to ${customEnd}`)
  }

  const handleRefresh = async () => {
    if (period === 'custom') {
      await loadAnalytics('custom', customStart, customEnd)
    } else {
      await loadAnalytics(period)
    }
    showSuccess('Analytics refreshed with latest store metrics.')
  }

  // Visual scaling helpers for Sales Trend
  const salesTrend = useMemo(() => data?.sales_trend || [], [data?.sales_trend])
  const maxTrendSales = useMemo(() => {
    return salesTrend.reduce((max, pt) => Math.max(max, pt.sales), 0) || 1
  }, [salesTrend])

  const totalPeriodSales = useMemo(() => {
    return salesTrend.reduce((sum, pt) => sum + pt.sales, 0)
  }, [salesTrend])

  const avgDailySales = useMemo(() => {
    return salesTrend.length > 0 ? totalPeriodSales / salesTrend.length : 0
  }, [salesTrend, totalPeriodSales])

  const visibleSalesIndices = useMemo(() => {
    return getVisibleLabelIndices(salesTrend.length)
  }, [salesTrend.length])

  // Visual scaling helpers for Orders Trend
  const ordersTrend = useMemo(() => data?.orders_trend || [], [data?.orders_trend])
  const maxTrendOrders = useMemo(() => {
    return ordersTrend.reduce((max, pt) => Math.max(max, pt.orders), 0) || 1
  }, [ordersTrend])

  const totalPeriodOrders = useMemo(() => {
    return ordersTrend.reduce((sum, pt) => sum + pt.orders, 0)
  }, [ordersTrend])

  const visibleOrdersIndices = useMemo(() => {
    return getVisibleLabelIndices(ordersTrend.length)
  }, [ordersTrend.length])

  // Max product revenue for progress bar scaling
  const maxProductRevenue = useMemo(() => {
    return data?.top_products?.reduce((max, p) => Math.max(max, p.revenue), 0) || 1
  }, [data?.top_products])

  const grossSales = data?.gross_sales ?? data?.total_sales ?? 0
  const paidRevenue = data?.paid_revenue ?? 0
  const netEarnings = data?.seller_earnings ?? Math.max(0, paidRevenue - (data?.refunds_amount ?? 0))

  return (
    <div className="seller-analytics-tab">
      <SellerNotification
        message={notification?.message}
        type={notification?.type}
        onClose={clearNotification}
      />

      {/* Header with Title and Period Filter */}
      <div className="seller-analytics-header">
        <div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 700, margin: 0, color: 'var(--seller-text-primary, #0F172A)' }}>
            Storefront Analytics &amp; Sales Performance
          </h2>
          <p style={{ fontSize: '0.84rem', color: 'var(--seller-text-muted, #64748B)', marginTop: '0.25rem', marginBottom: 0 }}>
            Real-time revenue, order velocity, and inventory metrics strictly scoped to your store.
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          {/* Period selector pills */}
          <div className="seller-period-pills">
            {(
              [
                { id: 'today', label: 'Today' },
                { id: '7d', label: '7 Days' },
                { id: '30d', label: '30 Days' },
                { id: '90d', label: '90 Days' },
                { id: 'year', label: 'This Year' },
                { id: 'all', label: 'All Time' },
                { id: 'custom', label: 'Custom' },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => handlePeriodChange(opt.id)}
                className={`seller-period-btn ${period === opt.id ? 'is-active' : ''}`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <button
            type="button"
            className="seller-btn-secondary"
            onClick={handleRefresh}
            title="Refresh analytics data"
            disabled={isLoading}
            style={{ padding: '0.45rem 0.85rem', fontSize: '0.82rem' }}
          >
            {isLoading ? 'Loading...' : 'Refresh'}
          </button>
        </div>
      </div>

      {/* Custom Date Range Picker Strip */}
      {isCustomActive && (
        <div className="seller-custom-date-box" style={{ marginTop: '-0.5rem', marginBottom: '0.5rem' }}>
          <span style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--seller-text-secondary)' }}>
            Custom Range:
          </span>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.78rem' }}>
            <span>From:</span>
            <input
              type="date"
              className="seller-custom-date-input"
              value={customStart}
              onChange={(e) => setCustomStart(e.target.value)}
            />
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.78rem' }}>
            <span>To:</span>
            <input
              type="date"
              className="seller-custom-date-input"
              value={customEnd}
              onChange={(e) => setCustomEnd(e.target.value)}
            />
          </label>
          <button
            type="button"
            className="seller-btn-primary"
            onClick={handleApplyCustomRange}
            style={{ padding: '0.35rem 0.75rem', fontSize: '0.78rem', borderRadius: '4px' }}
          >
            Apply Range
          </button>
        </div>
      )}

      {isLoading && !data ? (
        <div className="seller-loading-state" style={{ minHeight: '40vh' }}>
          <div className="seller-spinner" />
          <p>Calculating store performance &amp; sales data from database...</p>
        </div>
      ) : !data ? (
        <div className="seller-card" style={{ textAlign: 'center', padding: '3rem' }}>
          <p style={{ color: 'var(--seller-text-muted)' }}>Unable to load analytics data at this time.</p>
          <button
            type="button"
            className="seller-btn-primary"
            onClick={() => loadAnalytics(period)}
            style={{ marginTop: '1rem' }}
          >
            Try Again
          </button>
        </div>
      ) : (
        <>
          {/* Top KPI Cards */}
          <div className="seller-kpi-grid" style={{ marginBottom: '1.25rem' }}>
            {/* Gross Revenue */}
            <div className="seller-kpi-card">
              <div className="seller-kpi-header">
                <span className="seller-kpi-label">Gross Sales</span>
                <div className="seller-kpi-icon" style={{ backgroundColor: 'var(--status-success-bg, rgba(16, 185, 129, 0.12))', color: 'var(--status-success-text, #10B981)' }}>
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <line x1="12" x2="12" y1="2" y2="22" />
                    <path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />
                  </svg>
                </div>
              </div>
              <div className="seller-kpi-value" style={{ color: 'var(--status-success-text, #10B981)', fontFamily: 'ui-monospace, monospace' }}>
                {formatCurrency(grossSales)}
              </div>
              <div className="seller-kpi-subtext" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span>Across {data.total_orders} total orders</span>
                <span style={{ fontWeight: 600, color: 'var(--seller-text-secondary)' }}>
                  Paid: {formatCurrencyShort(paidRevenue)}
                </span>
              </div>
            </div>

            {/* Seller Earnings */}
            <div className="seller-kpi-card">
              <div className="seller-kpi-header">
                <span className="seller-kpi-label">Net Seller Earnings</span>
                <div className="seller-kpi-icon" style={{ backgroundColor: 'var(--status-info-bg, rgba(59, 130, 246, 0.12))', color: 'var(--status-info-text, #3B82F6)' }}>
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <rect x="2" y="4" width="20" height="16" rx="2" />
                    <line x1="2" y1="10" x2="22" y2="10" />
                  </svg>
                </div>
              </div>
              <div className="seller-kpi-value" style={{ color: 'var(--status-success-text, #059669)', fontFamily: 'ui-monospace, monospace' }}>
                {formatCurrency(netEarnings)}
              </div>
              <div className="seller-kpi-subtext">
                {data.refunds_amount > 0 ? (
                  <span style={{ color: 'var(--status-danger-text, #EF4444)' }}>
                    Refunds deducted: -{formatCurrency(data.refunds_amount)}
                  </span>
                ) : (
                  <span>Zero refund deductions in period</span>
                )}
              </div>
            </div>

            {/* Total Orders & AOV */}
            <div
              className="seller-kpi-card"
              onClick={() => onNavigateTab?.('orders')}
              style={{ cursor: onNavigateTab ? 'pointer' : 'default' }}
            >
              <div className="seller-kpi-header">
                <span className="seller-kpi-label">Orders &amp; AOV</span>
                <div className="seller-kpi-icon" style={{ backgroundColor: 'rgba(99, 102, 241, 0.12)', color: '#6366F1' }}>
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <circle cx="8" cy="21" r="1" />
                    <circle cx="19" cy="21" r="1" />
                    <path d="M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12" />
                  </svg>
                </div>
              </div>
              <div className="seller-kpi-value">
                {data.total_orders}{' '}
                <span style={{ fontSize: '0.85rem', fontWeight: 500, color: 'var(--seller-text-muted)' }}>
                  (AOV: {formatCurrency(data.average_order_value)})
                </span>
              </div>
              <div className="seller-kpi-subtext">
                {data.delivered_orders} delivered &bull; {data.processing_orders + data.ready_to_ship_orders} in progress
              </div>
            </div>

            {/* Catalog & Inventory Units */}
            <div
              className="seller-kpi-card"
              onClick={() => onNavigateTab?.('inventory')}
              style={{ cursor: onNavigateTab ? 'pointer' : 'default' }}
            >
              <div className="seller-kpi-header">
                <span className="seller-kpi-label">Stock &amp; Catalog</span>
                <div className="seller-kpi-icon" style={{ backgroundColor: 'rgba(245, 158, 11, 0.12)', color: '#F59E0B' }}>
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z" />
                    <polyline points="3.27 6.96 12 12.01 20.73 6.96" />
                    <line x1="12" y1="22.08" x2="12" y2="12" />
                  </svg>
                </div>
              </div>
              <div className="seller-kpi-value">
                {data.total_inventory ?? 0}{' '}
                <span style={{ fontSize: '0.85rem', fontWeight: 500, color: 'var(--seller-text-muted)' }}>
                  units
                </span>
              </div>
              <div className="seller-kpi-subtext">
                {data.active_products} active listings
                {data.low_stock_products > 0 && (
                  <span style={{ color: 'var(--status-warning-text, #F59E0B)', fontWeight: 600 }}>
                    {' '}&bull; {data.low_stock_products} low stock
                  </span>
                )}
                {data.out_of_stock_products > 0 && (
                  <span style={{ color: 'var(--status-danger-text, #EF4444)', fontWeight: 600 }}>
                    {' '}&bull; {data.out_of_stock_products} out
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* Dual Charts Grid: Sales Velocity & Orders Velocity */}
          <div className="seller-charts-grid">
            {/* Sales Velocity Chart */}
            <div className="seller-card" style={{ margin: 0 }}>
              <div className="seller-card-header" style={{ flexWrap: 'wrap', gap: '0.5rem' }}>
                <div>
                  <h3 className="seller-card-title">Sales Trend</h3>
                  <p className="seller-card-subtitle">Daily gross sales volume across selected period</p>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                  <div className="seller-chart-legend-badge">
                    <span className="seller-chart-legend-dot" style={{ backgroundColor: '#10B981' }} />
                    Gross Sales
                  </div>
                  <div className="seller-chart-summary-pills">
                    <div className="seller-chart-summary-pill">
                      <span className="pill-label">Total:</span>
                      <span className="pill-val">{formatCurrencyShort(totalPeriodSales)}</span>
                    </div>
                    <div className="seller-chart-summary-pill">
                      <span className="pill-label">Avg/Day:</span>
                      <span className="pill-val">{formatCurrencyShort(avgDailySales)}</span>
                    </div>
                  </div>
                </div>
              </div>

              {salesTrend.length === 0 || maxTrendSales === 0 ? (
                <div className="seller-empty-state" style={{ padding: '3rem 1rem' }}>
                  <p>No sales activity recorded during this period.</p>
                </div>
              ) : (
                <div className="seller-chart-container">
                  <div className="seller-bar-chart">
                    {salesTrend.map((pt, idx, arr) => {
                      const barHeight = pt.sales > 0
                        ? Math.max(Math.round((pt.sales / maxTrendSales) * 140), 6)
                        : 0
                      const isVisibleLabel = visibleSalesIndices.has(idx)
                      const formattedDate = formatChartDate(pt.date)
                      const tooltipDate = formatTooltipDate(pt.date)
                      const isFirst = idx <= 1
                      const isLast = idx >= arr.length - 2

                      return (
                        <div
                          key={pt.date}
                          className="seller-chart-bar-group"
                          onClick={() => onNavigateTab?.('orders')}
                          title={`${tooltipDate}: ${formatCurrency(pt.sales)} (${pt.orders} orders)`}
                        >
                          <div
                            className="seller-chart-tooltip"
                            style={{
                              left: isFirst ? '0' : isLast ? 'auto' : '50%',
                              right: isLast ? '0' : 'auto',
                              transform: isFirst || isLast ? 'none' : 'translateX(-50%)',
                            }}
                          >
                            <div style={{ fontWeight: 700, marginBottom: '2px' }}>{tooltipDate}</div>
                            <div>Gross: {formatCurrency(pt.sales)}</div>
                            <div style={{ color: 'var(--seller-text-muted)' }}>Orders: {pt.orders}</div>
                          </div>
                          <div className="seller-chart-bar-wrapper">
                            <div
                              className="seller-chart-bar is-sales"
                              style={{ height: `${barHeight}px` }}
                              aria-label={`${tooltipDate}: ${formatCurrency(pt.sales)}`}
                            />
                          </div>
                          <div className="seller-chart-date-label">
                            {isVisibleLabel ? formattedDate : '\u00A0'}
                          </div>
                        </div>
                      )
                    })}
                  </div>
                </div>
              )}
            </div>

            {/* Orders Volume Chart */}
            <div className="seller-card" style={{ margin: 0 }}>
              <div className="seller-card-header" style={{ flexWrap: 'wrap', gap: '0.5rem' }}>
                <div>
                  <h3 className="seller-card-title">Orders Trend</h3>
                  <p className="seller-card-subtitle">Daily order volume &amp; fulfillment progress</p>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                  <div className="seller-chart-legend-badge">
                    <span className="seller-chart-legend-dot" style={{ backgroundColor: '#6366F1' }} />
                    Orders Placed
                  </div>
                  <div className="seller-chart-summary-pills">
                    <div className="seller-chart-summary-pill">
                      <span className="pill-label">Total:</span>
                      <span className="pill-val">{totalPeriodOrders}</span>
                    </div>
                    <div className="seller-chart-summary-pill">
                      <span className="pill-label">Delivered:</span>
                      <span className="pill-val">{data.delivered_orders}</span>
                    </div>
                  </div>
                </div>
              </div>

              {ordersTrend.length === 0 || maxTrendOrders === 0 ? (
                <div className="seller-empty-state" style={{ padding: '3rem 1rem' }}>
                  <p>No order transactions placed during this period.</p>
                </div>
              ) : (
                <div className="seller-chart-container">
                  <div className="seller-bar-chart">
                    {ordersTrend.map((pt, idx, arr) => {
                      const barHeight = pt.orders > 0
                        ? Math.max(Math.round((pt.orders / maxTrendOrders) * 140), 6)
                        : 0
                      const isVisibleLabel = visibleOrdersIndices.has(idx)
                      const formattedDate = formatChartDate(pt.date)
                      const tooltipDate = formatTooltipDate(pt.date)
                      const isFirst = idx <= 1
                      const isLast = idx >= arr.length - 2

                      const deliveredCount = pt.delivered ?? pt.delivered_orders ?? 0
                      const inProgressCount = pt.in_progress ?? pt.in_progress_orders ?? 0

                      return (
                        <div
                          key={pt.date}
                          className="seller-chart-bar-group"
                          onClick={() => onNavigateTab?.('orders')}
                          title={`${tooltipDate}: ${pt.orders} orders (${deliveredCount} delivered)`}
                        >
                          <div
                            className="seller-chart-tooltip"
                            style={{
                              left: isFirst ? '0' : isLast ? 'auto' : '50%',
                              right: isLast ? '0' : 'auto',
                              transform: isFirst || isLast ? 'none' : 'translateX(-50%)',
                            }}
                          >
                            <div style={{ fontWeight: 700, marginBottom: '2px' }}>{tooltipDate}</div>
                            <div>Total Orders: {pt.orders}</div>
                            <div style={{ color: '#10B981' }}>Delivered: {deliveredCount}</div>
                            {inProgressCount > 0 && (
                              <div style={{ color: '#F59E0B' }}>In Progress: {inProgressCount}</div>
                            )}
                          </div>
                          <div className="seller-chart-bar-wrapper">
                            <div
                              className="seller-chart-bar is-orders"
                              style={{ height: `${barHeight}px` }}
                              aria-label={`${tooltipDate}: ${pt.orders} orders`}
                            />
                          </div>
                          <div className="seller-chart-date-label">
                            {isVisibleLabel ? formattedDate : '\u00A0'}
                          </div>
                        </div>
                      )
                    })}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Two-Column Grid: Fulfillment Breakdown & Top Products */}
          <div className="seller-two-col-grid">
            {/* Fulfillment Pipeline Breakdown */}
            <div className="seller-card" style={{ margin: 0 }}>
              <div className="seller-card-header">
                <div>
                  <h3 className="seller-card-title">Fulfillment Pipeline</h3>
                  <p className="seller-card-subtitle">Active distribution of merchant order items</p>
                </div>
                <button
                  type="button"
                  className="seller-btn-secondary seller-btn-sm"
                  onClick={() => onNavigateTab?.('orders')}
                >
                  Manage Orders
                </button>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem', marginTop: '0.5rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.65rem 0.85rem', backgroundColor: 'var(--bg-surface-hover, #F8FAFC)', borderRadius: '8px', border: '1px solid var(--seller-border-subtle, #E2E8F0)' }}>
                  <span style={{ fontSize: '0.85rem', color: 'var(--seller-text-primary)' }}>Pending Dispatch</span>
                  <span className="status-pill warning">{data.pending_orders} orders</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.65rem 0.85rem', backgroundColor: 'var(--bg-surface-hover, #F8FAFC)', borderRadius: '8px', border: '1px solid var(--seller-border-subtle, #E2E8F0)' }}>
                  <span style={{ fontSize: '0.85rem', color: 'var(--seller-text-primary)' }}>Processing / Packing</span>
                  <span className="status-pill info">{data.processing_orders} orders</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.65rem 0.85rem', backgroundColor: 'var(--bg-surface-hover, #F8FAFC)', borderRadius: '8px', border: '1px solid var(--seller-border-subtle, #E2E8F0)' }}>
                  <span style={{ fontSize: '0.85rem', color: 'var(--seller-text-primary)' }}>Ready To Ship</span>
                  <span className="status-pill info">{data.ready_to_ship_orders} orders</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.65rem 0.85rem', backgroundColor: 'var(--bg-surface-hover, #F8FAFC)', borderRadius: '8px', border: '1px solid var(--seller-border-subtle, #E2E8F0)' }}>
                  <span style={{ fontSize: '0.85rem', color: 'var(--seller-text-primary)' }}>In Transit (Shipped)</span>
                  <span className="status-pill info">{data.shipped_orders} orders</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.65rem 0.85rem', backgroundColor: 'var(--bg-surface-hover, #F8FAFC)', borderRadius: '8px', border: '1px solid var(--seller-border-subtle, #E2E8F0)' }}>
                  <span style={{ fontSize: '0.85rem', color: 'var(--seller-text-primary)' }}>Delivered Successfully</span>
                  <span className="status-pill success">{data.delivered_orders} orders</span>
                </div>
                {data.cancelled_orders > 0 && (
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.65rem 0.85rem', backgroundColor: 'var(--bg-surface-hover, #F8FAFC)', borderRadius: '8px', border: '1px solid var(--seller-border-subtle, #E2E8F0)' }}>
                    <span style={{ fontSize: '0.85rem', color: 'var(--seller-text-primary)' }}>Cancelled Orders</span>
                    <span className="status-pill danger">{data.cancelled_orders} orders</span>
                  </div>
                )}
              </div>

              {/* Return Claims Mini Box */}
              <div
                style={{
                  marginTop: '1rem',
                  padding: '0.85rem',
                  borderRadius: '8px',
                  backgroundColor: data.pending_returns > 0 ? 'rgba(239, 68, 68, 0.08)' : 'var(--bg-surface-hover, #F8FAFC)',
                  border: `1px solid ${data.pending_returns > 0 ? 'rgba(239, 68, 68, 0.25)' : 'var(--seller-border-subtle, #E2E8F0)'}`,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  cursor: 'pointer',
                }}
                onClick={() => onNavigateTab?.('returns')}
              >
                <div>
                  <div style={{ fontWeight: 600, fontSize: '0.85rem', color: data.pending_returns > 0 ? '#EF4444' : 'var(--seller-text-primary)' }}>
                    Return Claims ({data.total_returns})
                  </div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--seller-text-muted)', marginTop: '2px' }}>
                    {data.pending_returns} pending merchant inspection
                  </div>
                </div>
                <span className={`status-pill ${data.pending_returns > 0 ? 'danger' : 'neutral'}`}>
                  {data.pending_returns > 0 ? `${data.pending_returns} Action Required` : 'Up To Date'}
                </span>
              </div>
            </div>

            {/* Top Products Performance with Visual Progress Bars */}
            <div className="seller-card" style={{ margin: 0 }}>
              <div className="seller-card-header">
                <div>
                  <h3 className="seller-card-title">Top Performing Listings</h3>
                  <p className="seller-card-subtitle">Highest grossing items in your store</p>
                </div>
                <button
                  type="button"
                  className="seller-btn-secondary seller-btn-sm"
                  onClick={() => onNavigateTab?.('products')}
                >
                  View Catalog
                </button>
              </div>

              {data.top_products.length === 0 ? (
                <div className="seller-empty-state" style={{ padding: '3rem 1rem' }}>
                  <p>No product sales recorded in this window.</p>
                </div>
              ) : (
                <div className="seller-table-container">
                  <table className="seller-perf-table">
                    <thead>
                      <tr style={{ borderBottom: '1px solid var(--seller-border-subtle, #E2E8F0)' }}>
                        <th style={{ textAlign: 'left', padding: '0.65rem 0.5rem', fontSize: '0.74rem', textTransform: 'uppercase', color: 'var(--seller-text-muted)' }}>
                          Listing
                        </th>
                        <th style={{ textAlign: 'center', padding: '0.65rem 0.5rem', fontSize: '0.74rem', textTransform: 'uppercase', color: 'var(--seller-text-muted)', width: '60px' }}>
                          Units
                        </th>
                        <th style={{ textAlign: 'right', padding: '0.65rem 0.5rem', fontSize: '0.74rem', textTransform: 'uppercase', color: 'var(--seller-text-muted)', width: '130px' }}>
                          Revenue &amp; Share
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.top_products.map((tp, idx) => {
                        const rankClass = idx === 0 ? 'top-1' : idx === 1 ? 'top-2' : idx === 2 ? 'top-3' : ''
                        const sharePct = maxProductRevenue > 0
                          ? Math.round((tp.revenue / maxProductRevenue) * 100)
                          : 0

                        return (
                          <tr key={tp.product_id} className="seller-perf-row" style={{ borderBottom: '1px solid var(--seller-border-subtle, #E2E8F0)' }}>
                            <td style={{ padding: '0.65rem 0.5rem' }}>
                              <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
                                <span className={`seller-perf-rank ${rankClass}`}>
                                  #{idx + 1}
                                </span>
                                {tp.image_url ? (
                                  <img
                                    src={tp.image_url}
                                    alt={tp.name}
                                    className="seller-perf-thumb"
                                    onError={(e) => {
                                      e.currentTarget.style.display = 'none'
                                    }}
                                  />
                                ) : (
                                  <div className="seller-perf-thumb-placeholder">
                                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                                      <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z" />
                                    </svg>
                                  </div>
                                )}
                                <div style={{ minWidth: 0, flex: 1 }}>
                                  <div
                                    style={{
                                      fontWeight: 600,
                                      fontSize: '0.84rem',
                                      color: 'var(--seller-text-primary)',
                                      whiteSpace: 'nowrap',
                                      overflow: 'hidden',
                                      textOverflow: 'ellipsis',
                                      maxWidth: '220px',
                                    }}
                                    title={tp.name}
                                  >
                                    {tp.name}
                                  </div>
                                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginTop: '2px', fontSize: '0.72rem', color: 'var(--seller-text-muted)' }}>
                                    {tp.sku && <span>SKU: {tp.sku}</span>}
                                    {tp.current_stock !== undefined && (
                                      <span>&bull; Stock: {tp.current_stock}</span>
                                    )}
                                  </div>
                                </div>
                              </div>
                            </td>
                            <td style={{ textAlign: 'center', fontWeight: 600, fontSize: '0.85rem' }}>
                              {tp.units_sold}
                            </td>
                            <td style={{ textAlign: 'right', padding: '0.65rem 0.5rem' }}>
                              <div style={{ fontWeight: 700, color: '#10B981', fontSize: '0.85rem', fontFamily: 'ui-monospace, monospace' }}>
                                {formatCurrency(tp.revenue)}
                              </div>
                              <div className="seller-perf-bar-track" title={`${sharePct}% of top listing volume`}>
                                <div className="seller-perf-bar-fill" style={{ width: `${sharePct}%` }} />
                              </div>
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  )
}
