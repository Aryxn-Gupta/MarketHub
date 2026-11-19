import { useState, useEffect, useMemo } from 'react'
import type { SellerOverviewStats, SellerActiveTab, SellerNavigateOptions, SalesTrendPoint } from '../../types/seller'
import type { AuthUser } from '../../types/auth'
import { formatPrice } from '../../utils/currency'
import { getSellerAnalytics } from '../../services/sellerService'

export interface SellerOverviewTabProps {
  stats: SellerOverviewStats | null
  isLoading: boolean
  error: string | null
  onNavigateTab: (tab: SellerActiveTab, options?: SellerNavigateOptions) => void
  onOpenAddProductModal: () => void
  currentUser?: AuthUser
}

type TrendPeriod = '30d' | '7d' | 'quarter'

export function SellerOverviewTab({
  stats,
  isLoading,
  error,
  onNavigateTab,
  onOpenAddProductModal,
  currentUser,
}: SellerOverviewTabProps) {
  // Sales Trend State
  const [trendPeriod, setTrendPeriod] = useState<TrendPeriod>('30d')
  const [trendPoints, setTrendPoints] = useState<SalesTrendPoint[]>([])
  const [hoveredPointIndex, setHoveredPointIndex] = useState<number | null>(null)
  const [periodGrossRevenue, setPeriodGrossRevenue] = useState<number>(0)
  const [periodTotalOrders, setPeriodTotalOrders] = useState<number>(0)
  const [periodAov, setPeriodAov] = useState<number>(0)

  // Fetch real analytics trend data
  useEffect(() => {
    let isMounted = true
    const apiPeriod = trendPeriod === 'quarter' ? '90d' : trendPeriod

    getSellerAnalytics(apiPeriod)
      .then((data) => {
        if (!isMounted) return
        if (data && Array.isArray(data.sales_trend) && data.sales_trend.length > 0) {
          setTrendPoints(data.sales_trend)
          setPeriodGrossRevenue(data.gross_sales ?? data.total_sales ?? 0)
          setPeriodTotalOrders(data.total_orders ?? 0)
          setPeriodAov(data.average_order_value ?? 0)
        } else {
          setTrendPoints([])
          setPeriodGrossRevenue(0)
          setPeriodTotalOrders(0)
          setPeriodAov(0)
        }
      })
      .catch(() => {
        if (isMounted) {
          setTrendPoints([])
          setPeriodGrossRevenue(0)
          setPeriodTotalOrders(0)
          setPeriodAov(0)
        }
      })

    return () => {
      isMounted = false
    }
  }, [trendPeriod])

  // Display trend points with fallback baseline
  const displayTrendData = useMemo(() => {
    if (trendPoints.length > 0) {
      return trendPoints
    }
    const count = trendPeriod === '7d' ? 7 : trendPeriod === 'quarter' ? 12 : 10
    const now = new Date()
    const baseline: SalesTrendPoint[] = []

    for (let i = count - 1; i >= 0; i--) {
      const d = new Date()
      d.setDate(now.getDate() - i * (trendPeriod === 'quarter' ? 7 : 3))
      baseline.push({
        date: d.toISOString().split('T')[0],
        sales: 0,
        orders: 0,
      })
    }
    return baseline
  }, [trendPoints, trendPeriod])

  // SVG Chart Geometry Calculation
  const chartGeometry = useMemo(() => {
    if (displayTrendData.length === 0) return null

    const width = 640
    const height = 180
    const padTop = 24
    const padBottom = 28
    const usableHeight = height - padTop - padBottom

    const maxSales = Math.max(...displayTrendData.map((p) => p.sales), 1000)
    const minSales = 0

    const points = displayTrendData.map((p, idx) => {
      const x = (idx / (displayTrendData.length - 1)) * width
      const ratio = (p.sales - minSales) / (maxSales - minSales)
      const y = height - padBottom - ratio * usableHeight
      return { x, y, ...p }
    })

    const linePointsString = points.map((pt) => `${pt.x.toFixed(1)},${pt.y.toFixed(1)}`).join(' ')
    const areaPointsString = `0,${height - padBottom} ${linePointsString} ${width},${height - padBottom}`

    let peakIndex = 0
    let peakValue = -1
    points.forEach((pt, idx) => {
      if (pt.sales > peakValue) {
        peakValue = pt.sales
        peakIndex = idx
      }
    })

    return {
      width,
      height,
      points,
      linePointsString,
      areaPointsString,
      peakIndex,
      maxSales,
    }
  }, [displayTrendData])

  if (isLoading) {
    return (
      <div className="seller-loading-state">
        <div className="seller-spinner" />
        <p>Loading real storefront statistics...</p>
      </div>
    )
  }

  if (error || !stats) {
    return (
      <div className="seller-card" style={{ borderColor: 'var(--status-danger-border, rgba(239, 68, 68, 0.3))' }}>
        <h3 style={{ color: 'var(--status-danger-text, #EF4444)', marginBottom: '0.5rem' }}>Unable to load dashboard data</h3>
        <p style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>{error || 'No stats received from backend.'}</p>
      </div>
    )
  }

  const shopInitial = stats.shop_name
    ? stats.shop_name.charAt(0).toUpperCase()
    : currentUser?.name
      ? currentUser.name.charAt(0).toUpperCase()
      : 'M'

  const awaitingShipment = stats.awaiting_shipment ?? (stats.processing_orders + stats.new_orders)
  const totalReturnsRefunds = stats.pending_returns + stats.pending_refunds
  const grossSalesVal = stats.gross_sales ?? stats.total_sales ?? 0
  const activeTooltipIndex = hoveredPointIndex !== null ? hoveredPointIndex : chartGeometry?.peakIndex ?? 0
  const activeTooltipPoint = chartGeometry?.points[activeTooltipIndex]

  return (
    <div className="seller-overview">
      {/* Merchant Store Header Panel */}
      <div className="seller-card seller-workspace-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
          <div
            style={{
              width: 48,
              height: 48,
              borderRadius: 8,
              backgroundColor: '#0F172A',
              color: '#FFFFFF',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontSize: '1.25rem',
              fontWeight: 700,
              flexShrink: 0,
            }}
          >
            {shopInitial}
          </div>
          <div className="seller-workspace-info">
            <h2 className="seller-workspace-title">{stats.shop_name || 'My Storefront'}</h2>
            <p className="seller-workspace-desc">
              Manage catalog products, inventory levels, orders, and customer queries.
            </p>
          </div>
        </div>

        <div className="seller-workspace-actions">
          <button
            type="button"
            className="seller-btn-primary"
            onClick={onOpenAddProductModal}
          >
            + Add Product
          </button>
          <button
            type="button"
            className="seller-btn-secondary"
            onClick={() => onNavigateTab('inventory', { stockFilter: 'ALL' })}
          >
            Manage Stock
          </button>
        </div>
      </div>

      {/* KPI Cards Grid */}
      <div className="seller-kpi-grid">
        {/* 1. Products KPI Card */}
        <div
          className="seller-kpi-card"
          onClick={() => onNavigateTab('products', { productStatus: 'ALL' })}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              onNavigateTab('products', { productStatus: 'ALL' })
            }
          }}
          title="Click to view all products"
          style={{ cursor: 'pointer' }}
        >
          <div className="seller-kpi-header">
            <span className="seller-kpi-label">Products</span>
            <div className="seller-kpi-icon">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="m7.5 4.27 9 5.15" />
                <path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z" />
              </svg>
            </div>
          </div>
          <div className="seller-kpi-value">{stats.total_products}</div>
          <div className="seller-kpi-subtext">
            <span
              className="seller-kpi-sublink"
              onClick={(e) => {
                e.stopPropagation()
                onNavigateTab('products', { productStatus: 'ACTIVE' })
              }}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.stopPropagation()
                  onNavigateTab('products', { productStatus: 'ACTIVE' })
                }
              }}
              title="Click to filter active products"
            >
              {stats.active_products} active
            </span>
            <span>&bull;</span>
            <span
              className="seller-kpi-sublink"
              onClick={(e) => {
                e.stopPropagation()
                onNavigateTab('products', { productStatus: 'INACTIVE' })
              }}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.stopPropagation()
                  onNavigateTab('products', { productStatus: 'INACTIVE' })
                }
              }}
              title="Click to filter inactive/draft products"
            >
              {stats.inactive_products} inactive
            </span>
            <span>&bull;</span>
            <span
              className="seller-kpi-sublink"
              onClick={(e) => {
                e.stopPropagation()
                onNavigateTab('inventory', { stockFilter: 'ALL' })
              }}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.stopPropagation()
                  onNavigateTab('inventory', { stockFilter: 'ALL' })
                }
              }}
              title="Click to view total inventory units"
            >
              {stats.total_inventory ?? 0} units
            </span>
          </div>
        </div>

        {/* 2. Low Stock Alerts Card */}
        <div
          className="seller-kpi-card"
          onClick={() => onNavigateTab('inventory', { stockFilter: 'LOW_STOCK' })}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              onNavigateTab('inventory', { stockFilter: 'LOW_STOCK' })
            }
          }}
          title="Click to view low stock inventory"
          style={{ cursor: 'pointer' }}
        >
          <div className="seller-kpi-header">
            <span className="seller-kpi-label">Low Stock Alerts</span>
            <div
              className="seller-kpi-icon"
              style={{
                backgroundColor: stats.low_stock_products > 0 ? 'var(--status-warning-bg, rgba(245, 158, 11, 0.15))' : undefined,
                color: stats.low_stock_products > 0 ? 'var(--status-warning-text, #FBBF24)' : undefined,
              }}
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
                <line x1="12" y1="9" x2="12" y2="13" />
                <line x1="12" y1="17" x2="12.01" y2="17" />
              </svg>
            </div>
          </div>
          <div className="seller-kpi-value" style={{ color: stats.low_stock_products > 0 ? 'var(--status-warning-text, #FBBF24)' : 'var(--text-primary)' }}>
            {stats.low_stock_products}
          </div>
          <div className="seller-kpi-subtext">
            <span
              className="seller-kpi-sublink"
              onClick={(e) => {
                e.stopPropagation()
                onNavigateTab('inventory', { stockFilter: 'LOW_STOCK' })
              }}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.stopPropagation()
                  onNavigateTab('inventory', { stockFilter: 'LOW_STOCK' })
                }
              }}
              title="Click to view items needing restock"
            >
              {stats.low_stock_products} restock needed
            </span>
            <span>&bull;</span>
            <span
              className="seller-kpi-sublink"
              onClick={(e) => {
                e.stopPropagation()
                onNavigateTab('inventory', { stockFilter: 'OUT_OF_STOCK' })
              }}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.stopPropagation()
                  onNavigateTab('inventory', { stockFilter: 'OUT_OF_STOCK' })
                }
              }}
              title="Click to view completely out of stock items"
            >
              {stats.out_of_stock_products} out of stock
            </span>
          </div>
        </div>

        {/* 3. Orders Awaiting Shipment Card */}
        <div
          className="seller-kpi-card"
          onClick={() => onNavigateTab('orders', { orderStatus: 'AWAITING_FULFILLMENT' })}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              onNavigateTab('orders', { orderStatus: 'AWAITING_FULFILLMENT' })
            }
          }}
          title="Click to view orders awaiting shipment"
          style={{ cursor: 'pointer' }}
        >
          <div className="seller-kpi-header">
            <span className="seller-kpi-label">Awaiting Shipment</span>
            <div className="seller-kpi-icon">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="8" cy="21" r="1" />
                <circle cx="19" cy="21" r="1" />
                <path d="M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12" />
              </svg>
            </div>
          </div>
          <div className="seller-kpi-value">{awaitingShipment}</div>
          <div className="seller-kpi-subtext">
            <span
              className="seller-kpi-sublink"
              onClick={(e) => {
                e.stopPropagation()
                onNavigateTab('orders', { orderStatus: 'AWAITING_FULFILLMENT' })
              }}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.stopPropagation()
                  onNavigateTab('orders', { orderStatus: 'AWAITING_FULFILLMENT' })
                }
              }}
              title="Click to view new unfulfilled orders"
            >
              {stats.new_orders} new
            </span>
            <span>&bull;</span>
            <span
              className="seller-kpi-sublink"
              onClick={(e) => {
                e.stopPropagation()
                onNavigateTab('orders', { orderStatus: 'PROCESSING' })
              }}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.stopPropagation()
                  onNavigateTab('orders', { orderStatus: 'PROCESSING' })
                }
              }}
              title="Click to view packing in progress orders"
            >
              {stats.processing_orders} packing
            </span>
            <span>&bull;</span>
            <span
              className="seller-kpi-sublink"
              onClick={(e) => {
                e.stopPropagation()
                onNavigateTab('orders', { orderStatus: 'SHIPPED' })
              }}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.stopPropagation()
                  onNavigateTab('orders', { orderStatus: 'SHIPPED' })
                }
              }}
              title="Click to view shipped orders"
            >
              {stats.shipped_orders ?? 0} shipped
            </span>
          </div>
        </div>

        {/* 4. Gross Sales Card */}
        <div
          className="seller-kpi-card"
          onClick={() => onNavigateTab('orders', { orderStatus: 'ALL' })}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              onNavigateTab('orders', { orderStatus: 'ALL' })
            }
          }}
          title="Click to view orders matching sales"
          style={{ cursor: 'pointer' }}
        >
          <div className="seller-kpi-header">
            <span className="seller-kpi-label">Gross Sales (MTD)</span>
            <div className="seller-kpi-icon">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <line x1="12" x2="12" y1="2" y2="22" />
                <path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />
              </svg>
            </div>
          </div>
          <div className="seller-kpi-value" style={{ color: 'var(--status-success-text, #10B981)' }}>
            {formatPrice(grossSalesVal)}
          </div>
          <div className="seller-kpi-subtext">
            <span
              className="seller-kpi-sublink"
              onClick={(e) => {
                e.stopPropagation()
                onNavigateTab('orders', { orderStatus: 'DELIVERED' })
              }}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.stopPropagation()
                  onNavigateTab('orders', { orderStatus: 'DELIVERED' })
                }
              }}
              title="Click to view paid & delivered orders"
            >
              Paid: {formatPrice(stats.paid_revenue ?? 0)}
            </span>
            <span>&bull;</span>
            <span
              className="seller-kpi-sublink"
              onClick={(e) => {
                e.stopPropagation()
                onNavigateTab('orders', { orderStatus: 'DELIVERED' })
              }}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.stopPropagation()
                  onNavigateTab('orders', { orderStatus: 'DELIVERED' })
                }
              }}
              title="Click to view completed delivered orders"
            >
              {stats.completed_orders} delivered
            </span>
            {Boolean(stats.cancelled_orders && stats.cancelled_orders > 0) && (
              <>
                <span>&bull;</span>
                <span
                  className="seller-kpi-sublink"
                  onClick={(e) => {
                    e.stopPropagation()
                    onNavigateTab('orders', { orderStatus: 'CANCELLED' })
                  }}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.stopPropagation()
                      onNavigateTab('orders', { orderStatus: 'CANCELLED' })
                    }
                  }}
                  title="Click to view cancelled orders"
                >
                  {stats.cancelled_orders} cancelled
                </span>
              </>
            )}
          </div>
        </div>

        {/* 5. Returns & Refunds Card */}
        <div
          className="seller-kpi-card"
          onClick={() => onNavigateTab('returns', { subTab: 'returns', returnStatus: 'PENDING' })}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              onNavigateTab('returns', { subTab: 'returns', returnStatus: 'PENDING' })
            }
          }}
          title="Click to review pending returns"
          style={{ cursor: 'pointer' }}
        >
          <div className="seller-kpi-header">
            <span className="seller-kpi-label">Returns &amp; Refunds</span>
            <div className="seller-kpi-icon">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
                <path d="M3 3v5h5" />
              </svg>
            </div>
          </div>
          <div className="seller-kpi-value">{totalReturnsRefunds}</div>
          <div className="seller-kpi-subtext">
            <span
              className="seller-kpi-sublink"
              onClick={(e) => {
                e.stopPropagation()
                onNavigateTab('returns', { subTab: 'returns', returnStatus: 'PENDING' })
              }}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.stopPropagation()
                  onNavigateTab('returns', { subTab: 'returns', returnStatus: 'PENDING' })
                }
              }}
              title="Click to view pending return requests"
            >
              {stats.pending_returns} returns
            </span>
            <span>&bull;</span>
            <span
              className="seller-kpi-sublink"
              onClick={(e) => {
                e.stopPropagation()
                onNavigateTab('returns', { subTab: 'returns', returnStatus: 'PICKUP_IN_PROGRESS' })
              }}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.stopPropagation()
                  onNavigateTab('returns', { subTab: 'returns', returnStatus: 'PICKUP_IN_PROGRESS' })
                }
              }}
              title="Click to view returns in transit"
            >
              in transit
            </span>
            <span>&bull;</span>
            <span
              className="seller-kpi-sublink"
              onClick={(e) => {
                e.stopPropagation()
                onNavigateTab('returns', { subTab: 'refunds' })
              }}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.stopPropagation()
                  onNavigateTab('returns', { subTab: 'refunds' })
                }
              }}
              title="Click to view refunds under review"
            >
              {stats.pending_refunds} refunds
            </span>
          </div>
        </div>
      </div>

      {/* Sales Trend Interactive Section (Pre-Stitch clean layout) */}
      <div className="seller-card">
        <div className="seller-card-header">
          <div>
            <h3 className="seller-card-title">Sales Trend</h3>
            <p className="seller-card-subtitle">Real-time revenue run rate &amp; performance</p>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
            <div className="seller-filter-tabs">
              <button
                type="button"
                className={`seller-filter-tab ${trendPeriod === '30d' ? 'is-active' : ''}`}
                onClick={() => setTrendPeriod('30d')}
              >
                Last 30 Days
              </button>
              <button
                type="button"
                className={`seller-filter-tab ${trendPeriod === '7d' ? 'is-active' : ''}`}
                onClick={() => setTrendPeriod('7d')}
              >
                Last 7 Days
              </button>
              <button
                type="button"
                className={`seller-filter-tab ${trendPeriod === 'quarter' ? 'is-active' : ''}`}
                onClick={() => setTrendPeriod('quarter')}
              >
                This Quarter
              </button>
            </div>
            <button
              type="button"
              className="seller-btn-secondary seller-btn-sm"
              onClick={() => onNavigateTab('analytics')}
            >
              View Analytics &rarr;
            </button>
          </div>
        </div>

        {/* Trend Summary Metric Badges */}
        <div style={{ display: 'flex', gap: '1.25rem', marginBottom: '1.25rem', flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Period Gross Revenue</span>
            <span style={{ fontSize: '1.25rem', fontWeight: 700, color: 'var(--status-success-text, #10B981)' }}>
              {formatPrice(periodGrossRevenue)}
            </span>
          </div>
          <div style={{ width: 1, backgroundColor: 'var(--border-subtle, rgba(0,0,0,0.08))' }} />
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Average Order Value</span>
            <span style={{ fontSize: '1.25rem', fontWeight: 700, color: 'var(--text-primary)' }}>
              {formatPrice(periodAov)}
            </span>
          </div>
          <div style={{ width: 1, backgroundColor: 'var(--border-subtle, rgba(0,0,0,0.08))' }} />
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Period Orders</span>
            <span style={{ fontSize: '1.25rem', fontWeight: 700, color: 'var(--text-primary)' }}>
              {periodTotalOrders}
            </span>
          </div>
        </div>

        {/* SVG Area & Line Chart */}
        {chartGeometry && (
          <div style={{ position: 'relative', width: '100%', height: '200px' }}>
            <svg
              viewBox={`0 0 ${chartGeometry.width} ${chartGeometry.height}`}
              preserveAspectRatio="none"
              style={{ width: '100%', height: '100%', overflow: 'visible' }}
            >
              <defs>
                <linearGradient id="sellerOverviewAreaGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#10B981" stopOpacity="0.28" />
                  <stop offset="100%" stopColor="#10B981" stopOpacity="0.0" />
                </linearGradient>
              </defs>

              {/* Area */}
              <polygon
                points={chartGeometry.areaPointsString}
                fill="url(#sellerOverviewAreaGrad)"
              />

              {/* Line */}
              <polyline
                points={chartGeometry.linePointsString}
                fill="none"
                stroke="#10B981"
                strokeWidth="2.5"
                strokeLinecap="round"
                strokeLinejoin="round"
              />

              {/* Interactive Point Markers */}
              {chartGeometry.points.map((pt, idx) => {
                const isHovered = hoveredPointIndex === idx
                return (
                  <g key={pt.date}>
                    <circle
                      cx={pt.x}
                      cy={pt.y}
                      r={isHovered ? 6 : 3}
                      fill={isHovered ? '#10B981' : '#FFFFFF'}
                      stroke="#10B981"
                      strokeWidth={isHovered ? 3 : 2}
                      style={{ cursor: 'pointer', transition: 'r 0.15s ease' }}
                      onMouseEnter={() => setHoveredPointIndex(idx)}
                      onMouseLeave={() => setHoveredPointIndex(null)}
                    />
                  </g>
                )
              })}
            </svg>

            {/* Active Hover Tooltip */}
            {activeTooltipPoint && (
              <div
                style={{
                  position: 'absolute',
                  top: '8px',
                  right: '12px',
                  backgroundColor: 'var(--bg-surface, #FFFFFF)',
                  border: '1px solid var(--border-subtle, rgba(0,0,0,0.1))',
                  borderRadius: '6px',
                  padding: '0.4rem 0.75rem',
                  boxShadow: '0 4px 12px rgba(0,0,0,0.08)',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.75rem',
                  fontSize: '0.78rem',
                }}
              >
                <span style={{ color: 'var(--text-muted)' }}>{activeTooltipPoint.date}:</span>
                <span style={{ fontWeight: 700, color: 'var(--status-success-text, #10B981)' }}>
                  {formatPrice(activeTooltipPoint.sales)}
                </span>
                <span style={{ color: 'var(--text-muted)' }}>
                  ({activeTooltipPoint.orders} {activeTooltipPoint.orders === 1 ? 'order' : 'orders'})
                </span>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Grid: Recent Orders & Low Stock Alerts */}
      <div className="seller-two-col-grid">
        {/* Recent Orders */}
        <div className="seller-card" style={{ margin: 0 }}>
          <div className="seller-card-header">
            <div>
              <h3 className="seller-card-title">Recent Shop Orders</h3>
              <p className="seller-card-subtitle">Orders containing items from your boutique</p>
            </div>
            <button
              type="button"
              className="seller-btn-secondary seller-btn-sm"
              onClick={() => onNavigateTab('orders', { orderStatus: 'ALL' })}
            >
              View All
            </button>
          </div>

          {stats.recent_orders.length === 0 ? (
            <div className="seller-empty-state" style={{ padding: '2rem' }}>
              <p>No orders received yet. Once customers place orders, they will appear here.</p>
            </div>
          ) : (
            <div className="seller-table-container">
              <table className="seller-table">
                <thead>
                  <tr>
                    <th>Item</th>
                    <th>Customer</th>
                    <th>Total</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {stats.recent_orders.map((item) => (
                    <tr
                      key={item.id}
                      className="seller-table-row-clickable"
                      onClick={() => onNavigateTab('orders', { orderStatus: item.fulfillment_status })}
                      title={`Click to view ${item.fulfillment_status} orders`}
                    >
                      <td>
                        <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{item.product_name}</div>
                        <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Qty: {item.quantity}</div>
                      </td>
                      <td>
                        <div style={{ fontSize: '0.82rem' }}>{item.customer_name}</div>
                        <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{item.customer_email}</div>
                      </td>
                      <td style={{ fontWeight: 700, color: 'var(--color-primary-dark)' }}>
                        {formatPrice(item.total_item_price)}
                      </td>
                      <td>
                        <span
                          className={`status-pill ${item.fulfillment_status === 'DELIVERED' ? 'success' : item.fulfillment_status === 'SHIPPED' ? 'info' : item.fulfillment_status === 'CANCELLED' ? 'danger' : 'warning'}`}
                          onClick={(e) => {
                            e.stopPropagation()
                            onNavigateTab('orders', { orderStatus: item.fulfillment_status })
                          }}
                          role="button"
                          tabIndex={0}
                          style={{ cursor: 'pointer' }}
                          title={`Click to filter orders by ${item.fulfillment_status}`}
                        >
                          {item.fulfillment_status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Low Stock Alerts */}
        <div className="seller-card" style={{ margin: 0 }}>
          <div className="seller-card-header">
            <div>
              <h3 className="seller-card-title">Low Stock Warning</h3>
              <p className="seller-card-subtitle">Items requiring inventory replenishment</p>
            </div>
            <button
              type="button"
              className="seller-btn-secondary seller-btn-sm"
              onClick={() => onNavigateTab('inventory', { stockFilter: 'LOW_STOCK' })}
            >
              Manage Inventory
            </button>
          </div>

          {stats.low_stock_items.length === 0 ? (
            <div className="seller-empty-state" style={{ padding: '2rem' }}>
              <p style={{ color: 'var(--status-success-text, #10B981)' }}>All products currently have healthy inventory levels!</p>
            </div>
          ) : (
            <div className="seller-table-container">
              <table className="seller-table">
                <thead>
                  <tr>
                    <th>Product</th>
                    <th>Category</th>
                    <th>Stock</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {stats.low_stock_items.map((prod) => (
                    <tr
                      key={prod.id}
                      className="seller-table-row-clickable"
                      onClick={() => onNavigateTab('inventory', { stockFilter: prod.stock_quantity === 0 ? 'OUT_OF_STOCK' : 'LOW_STOCK' })}
                      title={`Click to view ${prod.stock_quantity === 0 ? 'out of stock' : 'low stock'} inventory`}
                    >
                      <td style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{prod.name}</td>
                      <td style={{ color: 'var(--text-muted)' }}>{prod.category_name || 'N/A'}</td>
                      <td style={{ fontWeight: 800, color: prod.stock_quantity === 0 ? '#EF4444' : '#F59E0B' }}>
                        {prod.stock_quantity}
                      </td>
                      <td>
                        <span
                          className={`status-pill ${prod.stock_quantity === 0 ? 'danger' : 'warning'}`}
                          onClick={(e) => {
                            e.stopPropagation()
                            onNavigateTab('inventory', { stockFilter: prod.stock_quantity === 0 ? 'OUT_OF_STOCK' : 'LOW_STOCK' })
                          }}
                          role="button"
                          tabIndex={0}
                          style={{ cursor: 'pointer' }}
                          title={`Click to filter inventory by ${prod.stock_quantity === 0 ? 'OUT_OF_STOCK' : 'LOW_STOCK'}`}
                        >
                          {prod.stock_quantity === 0 ? 'Out of Stock' : 'Low Stock'}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
