import React, { useState, useEffect, useCallback } from 'react'
import type { SellerAnalyticsData } from '../../types/seller'
import { getSellerAnalytics } from '../../services/sellerService'
import { SellerNotification } from './SellerNotification'
import { useAutoDismissNotification } from './useAutoDismissNotification'

interface SellerAnalyticsTabProps {
  onNavigateTab?: (tab: 'products' | 'orders' | 'inventory' | 'returns') => void
}

export const SellerAnalyticsTab: React.FC<SellerAnalyticsTabProps> = ({ onNavigateTab }) => {
  const [period, setPeriod] = useState<'7d' | '30d' | '90d' | 'all'>('30d')
  const [data, setData] = useState<SellerAnalyticsData | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(true)
  const { notification, showSuccess, showError, clearNotification } = useAutoDismissNotification(3000)

  const loadAnalytics = useCallback(async (selectedPeriod: string) => {
    setIsLoading(true)
    try {
      const res = await getSellerAnalytics(selectedPeriod)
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

    return () => {
      active = false
    }
  }, [period, showError])

  const handlePeriodChange = (newPeriod: '7d' | '30d' | '90d' | 'all') => {
    setPeriod(newPeriod)
  }

  const handleRefresh = async () => {
    await loadAnalytics(period)
    showSuccess('Analytics refreshed with latest store metrics.')
  }

  // Calculate highest revenue in trend for relative bar heights
  const maxTrendSales = data?.sales_trend?.reduce((max, pt) => Math.max(max, pt.sales), 0) || 1

  return (
    <div className="seller-analytics-tab">
      <SellerNotification
        message={notification?.message}
        type={notification?.type}
        onClose={clearNotification}
      />

      {/* Header with Title and Period Filter */}
      <div
        className="seller-card"
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '1rem',
          marginBottom: '1.5rem',
        }}
      >
        <div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 700, margin: 0, color: 'var(--text-primary, #F8F9FA)' }}>
            Sales &amp; Storefront Analytics
          </h2>
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted, #9CA3AF)', marginTop: '0.25rem', marginBottom: 0 }}>
            Performance metrics, sales trends, and order fulfillment summary.
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          {/* Period selector pills */}
          <div
            style={{
              display: 'inline-flex',
              backgroundColor: 'var(--bg-muted, #1F2937)',
              borderRadius: '8px',
              padding: '3px',
              border: '1px solid var(--border-color, #374151)',
            }}
          >
            {(['7d', '30d', '90d', 'all'] as const).map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => handlePeriodChange(p)}
                style={{
                  padding: '0.35rem 0.85rem',
                  fontSize: '0.8rem',
                  fontWeight: 600,
                  borderRadius: '6px',
                  border: 'none',
                  cursor: 'pointer',
                  backgroundColor: period === p ? '#111827' : 'transparent',
                  color: period === p ? '#FFFFFF' : 'var(--text-muted, #9CA3AF)',
                  transition: 'all 0.15s ease',
                }}
              >
                {p === '7d' ? '7 Days' : p === '30d' ? '30 Days' : p === '90d' ? '90 Days' : 'All Time'}
              </button>
            ))}
          </div>

          <button
            type="button"
            className="seller-btn-secondary"
            onClick={handleRefresh}
            title="Refresh analytics data"
            style={{ padding: '0.45rem 0.85rem', fontSize: '0.82rem' }}
          >
            Refresh
          </button>
        </div>
      </div>

      {isLoading && !data ? (
        <div className="seller-loading-state" style={{ minHeight: '40vh' }}>
          <div className="seller-spinner" />
          <p>Calculating store performance &amp; sales data...</p>
        </div>
      ) : !data ? (
        <div className="seller-card" style={{ textAlign: 'center', padding: '3rem' }}>
          <p style={{ color: 'var(--text-muted)' }}>Unable to load analytics data at this time.</p>
          <button type="button" className="seller-btn-primary" onClick={() => loadAnalytics(period)} style={{ marginTop: '1rem' }}>
            Try Again
          </button>
        </div>
      ) : (
        <>
          {/* Top KPI Cards */}
          <div className="seller-kpi-grid" style={{ marginBottom: '1.5rem' }}>
            {/* Total Sales */}
            <div className="seller-kpi-card">
              <div className="seller-kpi-header">
                <span className="seller-kpi-label">Gross Revenue</span>
                <div className="seller-kpi-icon">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <line x1="12" x2="12" y1="2" y2="22" />
                    <path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />
                  </svg>
                </div>
              </div>
              <div className="seller-kpi-value" style={{ color: '#059669' }}>
                ${data.total_sales.toFixed(2)}
              </div>
              <div className="seller-kpi-subtext">
                Across {data.total_orders} total orders placed
              </div>
            </div>

            {/* Average Order Value */}
            <div className="seller-kpi-card">
              <div className="seller-kpi-header">
                <span className="seller-kpi-label">Average Order Value</span>
                <div className="seller-kpi-icon">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <circle cx="12" cy="12" r="10" />
                    <path d="M16 8h-6a2 2 0 1 0 0 4h4a2 2 0 1 1 0 4H8" />
                    <path d="M12 18V6" />
                  </svg>
                </div>
              </div>
              <div className="seller-kpi-value">
                ${data.average_order_value.toFixed(2)}
              </div>
              <div className="seller-kpi-subtext">
                Revenue divided by completed transactions
              </div>
            </div>

            {/* Total Orders */}
            <div
              className="seller-kpi-card"
              onClick={() => onNavigateTab?.('orders')}
              style={{ cursor: onNavigateTab ? 'pointer' : 'default' }}
            >
              <div className="seller-kpi-header">
                <span className="seller-kpi-label">Orders Received</span>
                <div className="seller-kpi-icon">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <circle cx="8" cy="21" r="1" />
                    <circle cx="19" cy="21" r="1" />
                    <path d="M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12" />
                  </svg>
                </div>
              </div>
              <div className="seller-kpi-value">
                {data.total_orders}
              </div>
              <div className="seller-kpi-subtext">
                {data.delivered_orders} delivered &bull; {data.processing_orders + data.ready_to_ship_orders} in progress
              </div>
            </div>

            {/* Return Claims */}
            <div
              className="seller-kpi-card"
              onClick={() => onNavigateTab?.('returns')}
              style={{ cursor: onNavigateTab ? 'pointer' : 'default' }}
            >
              <div className="seller-kpi-header">
                <span className="seller-kpi-label">Return Claims</span>
                <div className="seller-kpi-icon" style={{ backgroundColor: data.pending_returns > 0 ? 'rgba(239, 68, 68, 0.15)' : undefined, color: data.pending_returns > 0 ? '#EF4444' : undefined }}>
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
                    <path d="M3 3v5h5" />
                  </svg>
                </div>
              </div>
              <div className="seller-kpi-value" style={{ color: data.pending_returns > 0 ? '#EF4444' : 'var(--text-primary)' }}>
                {data.total_returns}
              </div>
              <div className="seller-kpi-subtext">
                {data.pending_returns} pending merchant review
              </div>
            </div>
          </div>

          {/* Sales Velocity Chart */}
          <div className="seller-card" style={{ marginBottom: '1.5rem' }}>
            <div className="seller-card-header">
              <div>
                <h3 className="seller-card-title">Sales Trend</h3>
                <p className="seller-card-subtitle">Daily gross sales volume for the selected window</p>
              </div>
              <span className="status-pill info">
                {data.sales_trend?.length || 0} Days Tracked
              </span>
            </div>

            {data.sales_trend.length === 0 || maxTrendSales === 0 ? (
              <div className="seller-empty-state" style={{ padding: '2.5rem' }}>
                <p>No sales activity recorded during this period.</p>
              </div>
            ) : (
              <div style={{ marginTop: '1rem' }}>
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'flex-end',
                    gap: '6px',
                    height: '180px',
                    paddingBottom: '24px',
                    borderBottom: '1px solid var(--border-color, #374151)',
                    overflowX: 'auto',
                  }}
                >
                  {data.sales_trend.map((pt) => {
                    const heightPct = Math.max(6, Math.round((pt.sales / maxTrendSales) * 100))
                    return (
                      <div
                        key={pt.date}
                        style={{
                          flex: 1,
                          minWidth: '22px',
                          display: 'flex',
                          flexDirection: 'column',
                          alignItems: 'center',
                          height: '100%',
                          justifyContent: 'flex-end',
                        }}
                        title={`${pt.date}: $${pt.sales.toFixed(2)} (${pt.orders} orders)`}
                      >
                        <div
                          style={{
                            width: '100%',
                            height: `${heightPct}%`,
                            backgroundColor: pt.sales > 0 ? '#059669' : 'rgba(100, 116, 139, 0.15)',
                            borderRadius: '3px 3px 0 0',
                            transition: 'height 0.3s ease',
                          }}
                        />
                        <span
                          style={{
                            fontSize: '0.65rem',
                            color: 'var(--text-muted, #9CA3AF)',
                            marginTop: '6px',
                            whiteSpace: 'nowrap',
                          }}
                        >
                          {pt.date.slice(5)}
                        </span>
                      </div>
                    )
                  })}
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: '0.5rem', fontSize: '0.75rem', color: 'var(--text-muted, #9CA3AF)' }}>
                  <span>Earlier</span>
                  <span>Peak Day: ${maxTrendSales.toFixed(2)}</span>
                  <span>Today</span>
                </div>
              </div>
            )}
          </div>

          {/* Two-Column Grid: Fulfillment Breakdown & Top Products */}
          <div className="seller-two-col-grid">
            {/* Fulfillment Status Breakdown */}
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
                  View Orders
                </button>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', marginTop: '0.5rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.65rem 0.85rem', backgroundColor: 'var(--bg-muted, #1F2937)', borderRadius: '8px' }}>
                  <span style={{ fontSize: '0.85rem', color: 'var(--text-primary)' }}>Pending Dispatch</span>
                  <span className="status-pill warning">{data.pending_orders} items</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.65rem 0.85rem', backgroundColor: 'var(--bg-muted, #1F2937)', borderRadius: '8px' }}>
                  <span style={{ fontSize: '0.85rem', color: 'var(--text-primary)' }}>Processing / Packing</span>
                  <span className="status-pill info">{data.processing_orders} items</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.65rem 0.85rem', backgroundColor: 'var(--bg-muted, #1F2937)', borderRadius: '8px' }}>
                  <span style={{ fontSize: '0.85rem', color: 'var(--text-primary)' }}>Ready To Ship</span>
                  <span className="status-pill info">{data.ready_to_ship_orders} items</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.65rem 0.85rem', backgroundColor: 'var(--bg-muted, #1F2937)', borderRadius: '8px' }}>
                  <span style={{ fontSize: '0.85rem', color: 'var(--text-primary)' }}>In Transit (Shipped)</span>
                  <span className="status-pill info">{data.shipped_orders} items</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.65rem 0.85rem', backgroundColor: 'var(--bg-muted, #1F2937)', borderRadius: '8px' }}>
                  <span style={{ fontSize: '0.85rem', color: 'var(--text-primary)' }}>Delivered Successfully</span>
                  <span className="status-pill success">{data.delivered_orders} items</span>
                </div>
                {data.cancelled_orders > 0 && (
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.65rem 0.85rem', backgroundColor: 'var(--bg-muted, #1F2937)', borderRadius: '8px' }}>
                    <span style={{ fontSize: '0.85rem', color: 'var(--text-primary)' }}>Cancelled Orders</span>
                    <span className="status-pill danger">{data.cancelled_orders} items</span>
                  </div>
                )}
              </div>
            </div>

            {/* Top Products */}
            <div className="seller-card" style={{ margin: 0 }}>
              <div className="seller-card-header">
                <div>
                  <h3 className="seller-card-title">Top Performing Listings</h3>
                  <p className="seller-card-subtitle">Highest grossing items in your boutique</p>
                </div>
                <button
                  type="button"
                  className="seller-btn-secondary seller-btn-sm"
                  onClick={() => onNavigateTab?.('products')}
                >
                  Catalog
                </button>
              </div>

              {data.top_products.length === 0 ? (
                <div className="seller-empty-state" style={{ padding: '2.5rem' }}>
                  <p>No product sales recorded in this window.</p>
                </div>
              ) : (
                <div className="seller-table-container">
                  <table className="seller-table">
                    <thead>
                      <tr>
                        <th>Product</th>
                        <th style={{ textAlign: 'right' }}>Units</th>
                        <th style={{ textAlign: 'right' }}>Revenue</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.top_products.map((tp, idx) => (
                        <tr key={tp.product_id}>
                          <td>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                              <span style={{ fontWeight: 700, color: '#059669', fontSize: '0.85rem', fontFamily: 'ui-monospace, monospace' }}>
                                #{idx + 1}
                              </span>
                              <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                                {tp.name}
                              </span>
                            </div>
                          </td>
                          <td style={{ textAlign: 'right', fontWeight: 600 }}>
                            {tp.units_sold}
                          </td>
                          <td style={{ textAlign: 'right', fontWeight: 600, color: '#059669', fontFamily: 'ui-monospace, monospace' }}>
                            ${tp.revenue.toFixed(2)}
                          </td>
                        </tr>
                      ))}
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
