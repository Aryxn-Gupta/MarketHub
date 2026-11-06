import { useMemo, useState } from 'react'
import type { AdminDashboardStatsResponse } from '../../types/admin'

interface AdminOverviewTabProps {
  stats: AdminDashboardStatsResponse | null
  isLoading: boolean
  error: string | null
  dateRangeStart: string
  dateRangeEnd: string
  onDateRangeChange: (start: string, end: string) => void
  onNavigateToUsers: () => void
  onNavigateToApplications: (statusFilter?: string) => void
  onNavigateToProducts?: () => void
  onNavigateToOrders?: () => void
  onNavigateToReturns?: () => void
  onNavigateToQueries?: () => void
  onNavigateToCategories?: () => void
  onReviewApplication: (applicationId: number, decision: 'APPROVED' | 'REJECTED') => Promise<void>
  actionInProgressId: number | null
  onRetry: () => void
  onLogout?: () => void
}

/**
 * Helper to format ISO date strings into readable labels (e.g. "Oct 26, 2026").
 */
function formatDate(isoString?: string | null): string {
  if (!isoString) return '—'
  try {
    const d = new Date(isoString)
    return d.toLocaleDateString(undefined, {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    })
  } catch {
    return '—'
  }
}

function toLocalDateString(d: Date): string {
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

/**
 * Tab 1: Platform Overview & Metrics
 * Displays real-time database KPIs, SVG user registration trend charts,
 * merchant application distribution, and recent platform activity.
 */
export function AdminOverviewTab({
  stats,
  isLoading,
  error,
  dateRangeStart,
  dateRangeEnd,
  onDateRangeChange,
  onNavigateToUsers,
  onNavigateToApplications,
  onNavigateToProducts,
  onNavigateToOrders,
  onNavigateToReturns,
  onNavigateToQueries,
  onNavigateToCategories,
  onReviewApplication,
  actionInProgressId,
  onRetry,
  onLogout,
}: AdminOverviewTabProps) {
  const [rangePreset, setRangePreset] = useState('30d')
  const [customStart, setCustomStart] = useState(dateRangeStart)
  const [customEnd, setCustomEnd] = useState(dateRangeEnd)

  const handlePresetChange = (preset: string) => {
    setRangePreset(preset)
    if (preset === 'custom') {
      setCustomStart(dateRangeStart)
      setCustomEnd(dateRangeEnd)
      return
    }

    const today = new Date()
    const endStr = toLocalDateString(today)
    let startStr = endStr

    if (preset === 'today') {
      startStr = endStr
    } else if (preset === '7d') {
      const s = new Date(today)
      s.setDate(s.getDate() - 6)
      startStr = toLocalDateString(s)
    } else if (preset === '30d') {
      const s = new Date(today)
      s.setDate(s.getDate() - 29)
      startStr = toLocalDateString(s)
    } else if (preset === '90d') {
      const s = new Date(today)
      s.setDate(s.getDate() - 89)
      startStr = toLocalDateString(s)
    } else if (preset === 'year') {
      const s = new Date(today.getFullYear(), 0, 1)
      startStr = toLocalDateString(s)
    }

    setCustomStart(startStr)
    setCustomEnd(endStr)
    onDateRangeChange(startStr, endStr)
  }

  const handleCustomStartChange = (val: string) => {
    setCustomStart(val)
    if (val && customEnd && val <= customEnd) {
      onDateRangeChange(val, customEnd)
    }
  }

  const handleCustomEndChange = (val: string) => {
    setCustomEnd(val)
    if (customStart && val && customStart <= val) {
      onDateRangeChange(customStart, val)
    }
  }

  const formattedPeriod = useMemo(() => {
    const s = stats?.overview?.period_start || dateRangeStart
    const e = stats?.overview?.period_end || dateRangeEnd
    if (!s || !e) return '—'
    if (s === e) return `${formatDate(s)} (Single day)`
    return `${formatDate(s)} – ${formatDate(e)}`
  }, [stats?.overview?.period_start, stats?.overview?.period_end, dateRangeStart, dateRangeEnd])

  // Compute maximum count for SVG bar chart scaling
  const maxTrendCount = useMemo(() => {
    if (!stats?.registration_trends || stats.registration_trends.length === 0) return 10
    const counts = stats.registration_trends.map((t) => t.count)
    return Math.max(...counts, 5)
  }, [stats])
  const maxActivitySales = useMemo(
    () => Math.max(...(stats?.activity_trends || []).map((item) => item.gross_sales), 1),
    [stats]
  )

  if (error) {
    const isAuthError =
      error.toLowerCase().includes('auth') ||
      error.toLowerCase().includes('session') ||
      error.toLowerCase().includes('privilege') ||
      error.toLowerCase().includes('token')

    return (
      <div className="admin-card">
        <div className="admin-state-box">
          <div
            className="admin-state-icon"
            style={{ backgroundColor: 'rgba(239, 68, 68, 0.15)', color: '#EF4444' }}
          >
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="12" cy="12" r="10" />
              <line x1="12" y1="8" x2="12" y2="12" />
              <line x1="12" y1="16" x2="12.01" y2="16" />
            </svg>
          </div>
          <div className="admin-error-title">Failed to Load Dashboard Statistics</div>
          <div className="admin-state-msg">{error}</div>
          <div style={{ display: 'flex', gap: '0.75rem', marginTop: '1rem', justifyContent: 'center' }}>
            <button type="button" className="admin-btn-retry" onClick={onRetry}>
              Retry Request
            </button>
            {isAuthError && onLogout && (
              <button
                type="button"
                className="admin-btn-retry"
                style={{
                  backgroundColor: 'rgba(239, 68, 68, 0.15)',
                  color: '#EF4444',
                  borderColor: 'rgba(239, 68, 68, 0.4)',
                }}
                onClick={onLogout}
              >
                Sign In Again
              </button>
            )}
          </div>
        </div>
      </div>
    )
  }

  if (isLoading && !stats) {
    return (
      <div className="admin-card">
        <div className="admin-state-box">
          <div className="admin-spinner" style={{ marginBottom: '0.75rem' }} />
          <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>Loading Platform Metrics...</div>
          <div className="admin-state-msg">Retrieving operational data and merchant statistics.</div>
        </div>
      </div>
    )
  }

  return (
    <>
      <div className="admin-card admin-overview-date-filter">
        <div style={{ textAlign: 'left' }}>
          <h2 className="admin-card-title" style={{ fontSize: '0.95rem', fontWeight: 700, letterSpacing: '-0.01em', margin: '0 0 0.25rem 0' }}>
            Platform Overview
          </h2>
          <p className="admin-card-subtitle" style={{ fontSize: '0.78rem', color: 'var(--admin-text-muted, #64748B)', margin: 0 }}>
            Reporting period: <strong>{formattedPeriod}</strong>
          </p>
        </div>
        <div className="admin-overview-date-controls">
          {isLoading && (
            <div className="admin-date-updating-pill" aria-live="polite">
              <span className="admin-spinner-inline" />
              <span>Updating...</span>
            </div>
          )}
          <label>
            <span className="admin-seller-visually-hidden">Analytics date range</span>
            <select
              className="admin-search-input"
              value={rangePreset}
              onChange={(event) => handlePresetChange(event.target.value)}
              aria-label="Analytics date range"
            >
              <option value="today">Today</option>
              <option value="7d">Last 7 days</option>
              <option value="30d">Last 30 days</option>
              <option value="90d">Last 90 days</option>
              <option value="year">This year</option>
              <option value="custom">Custom range</option>
            </select>
          </label>
          {rangePreset === 'custom' && (
            <div className="admin-custom-date-row">
              <label className="admin-date-input-group">
                <span className="admin-date-input-label">From:</span>
                <input
                  type="date"
                  className="admin-search-input admin-date-input"
                  value={customStart}
                  max={customEnd || undefined}
                  onChange={(event) => handleCustomStartChange(event.target.value)}
                  aria-label="Start date"
                />
              </label>
              <label className="admin-date-input-group">
                <span className="admin-date-input-label">To:</span>
                <input
                  type="date"
                  className="admin-search-input admin-date-input"
                  value={customEnd}
                  min={customStart || undefined}
                  onChange={(event) => handleCustomEndChange(event.target.value)}
                  aria-label="End date"
                />
              </label>
            </div>
          )}
        </div>
      </div>

      <div
        className="admin-overview-data-container"
        style={{
          opacity: isLoading ? 0.6 : 1,
          transition: 'opacity 0.2s ease',
          pointerEvents: isLoading ? 'none' : 'auto',
        }}
      >
      {/* 1. Core Platform Statistics Grid */}
      <div className="admin-stats-grid">
        {/* Total Users */}
        <div
          className="admin-stat-card is-clickable"
          onClick={onNavigateToUsers}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && onNavigateToUsers()}
          title="Click to view and manage registered users"
        >
          <div className="admin-stat-card-header">
            <span className="admin-stat-label">Total Registered Users</span>
            <span className="admin-stat-action-hint" aria-hidden="true">Manage Users &rarr;</span>
          </div>
          <div className="admin-stat-value">{stats?.overview?.total_users ?? 0}</div>
          <div className="admin-stat-sub">
            <span>
              <span style={{ color: '#2563EB', fontWeight: 600 }}>{stats?.overview?.total_buyers ?? 0}</span> buyers
            </span>
            <span style={{ opacity: 0.4 }}>•</span>
            <span>
              <span style={{ color: '#059669', fontWeight: 600 }}>{stats?.overview?.approved_sellers ?? 0}</span> approved sellers
            </span>
          </div>
        </div>

        {/* Seller Submissions */}
        <div
          className="admin-stat-card is-clickable"
          onClick={() => onNavigateToApplications('ALL')}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && onNavigateToApplications('ALL')}
          title="Click to view and review seller applications"
        >
          <div className="admin-stat-card-header">
            <span className="admin-stat-label">Seller Submissions</span>
            <span className="admin-stat-action-hint" aria-hidden="true">Review &rarr;</span>
          </div>
          <div className="admin-stat-value">{stats?.overview?.total_applications ?? 0}</div>
          <div className="admin-stat-sub">
            <span>
              <span style={{ color: '#F59E0B', fontWeight: 600 }}>{stats?.overview?.pending_applications ?? 0}</span> pending
            </span>
            <span style={{ opacity: 0.4 }}>•</span>
            <span>
              <span style={{ color: '#F87171', fontWeight: 600 }}>{stats?.overview?.rejected_applications ?? 0}</span> rejected
            </span>
          </div>
        </div>

        {/* Seller Products */}
        <div
          className={`admin-stat-card ${onNavigateToProducts ? 'is-clickable' : ''}`}
          onClick={onNavigateToProducts}
          role={onNavigateToProducts ? 'button' : undefined}
          tabIndex={onNavigateToProducts ? 0 : undefined}
          onKeyDown={(e) => onNavigateToProducts && (e.key === 'Enter' || e.key === ' ') && onNavigateToProducts()}
          title="Click to view seller products catalog"
        >
          <div className="admin-stat-card-header">
            <span className="admin-stat-label">Marketplace Catalog</span>
            {onNavigateToProducts && (
              <span className="admin-stat-action-hint" aria-hidden="true">View Catalog &rarr;</span>
            )}
          </div>
          <div className="admin-stat-value">{stats?.overview?.total_products || 0}</div>
          <div className="admin-stat-sub">
            <span>
              <span style={{ color: '#34D399', fontWeight: 600 }}>{stats?.overview?.active_products ?? 0}</span> active
            </span>
            <span style={{ opacity: 0.4 }}>•</span>
            <span>
              <span style={{ color: 'var(--text-muted)', fontWeight: 600 }}>{stats?.overview?.inactive_products ?? 0}</span> inactive
            </span>
          </div>
        </div>

        {/* Orders */}
        <div
          className={`admin-stat-card ${onNavigateToOrders ? 'is-clickable' : ''}`}
          onClick={onNavigateToOrders}
          role={onNavigateToOrders ? 'button' : undefined}
          tabIndex={onNavigateToOrders ? 0 : undefined}
          onKeyDown={(e) => onNavigateToOrders && (e.key === 'Enter' || e.key === ' ') && onNavigateToOrders()}
          title="Click to view orders oversight"
        >
          <div className="admin-stat-card-header">
            <span className="admin-stat-label">Orders &bull; Selected Period</span>
            {onNavigateToOrders && (
              <span className="admin-stat-action-hint" aria-hidden="true">Oversight &rarr;</span>
            )}
          </div>
          <div className="admin-stat-value">{stats?.overview?.total_orders ?? 0}</div>
          <div className="admin-stat-sub">
            <span>
              <span style={{ color: '#FBBF24', fontWeight: 600 }}>{stats?.overview?.pending_orders ?? 0}</span> in progress
            </span>
            <span style={{ opacity: 0.4 }}>•</span>
            <span>
              <span style={{ color: '#34D399', fontWeight: 600 }}>{stats?.overview?.completed_orders ?? 0}</span> completed
            </span>
            <span style={{ opacity: 0.4 }}>•</span>
            <span>
              <span style={{ color: '#F87171', fontWeight: 600 }}>{stats?.overview?.cancelled_orders ?? 0}</span> cancelled
            </span>
          </div>
        </div>

        {/* Gross Sales */}
        <div
          className={`admin-stat-card ${onNavigateToOrders ? 'is-clickable' : ''}`}
          onClick={onNavigateToOrders}
          role={onNavigateToOrders ? 'button' : undefined}
          tabIndex={onNavigateToOrders ? 0 : undefined}
          onKeyDown={(e) => onNavigateToOrders && (e.key === 'Enter' || e.key === ' ') && onNavigateToOrders()}
          title="Click to view sales and order records"
        >
          <div className="admin-stat-card-header">
            <div
              className="admin-stat-icon-wrap"
              style={{ color: '#34D399', backgroundColor: 'rgba(52, 211, 153, 0.12)' }}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <line x1="12" y1="1" x2="12" y2="23" />
                <path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />
              </svg>
            </div>
            {onNavigateToOrders && (
              <span className="admin-stat-action-hint" aria-hidden="true">
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="7" y1="17" x2="17" y2="7" />
                  <polyline points="7 7 17 7 17 17" />
                </svg>
              </span>
            )}
          </div>
          <div className="admin-stat-label">Gross sales · selected period</div>
          <div className="admin-stat-value">
            {new Intl.NumberFormat(undefined, { style: 'currency', currency: 'INR' }).format(
              stats?.overview?.gross_sales ?? 0
            )}
          </div>
          <div className="admin-stat-sub">Paid, non-cancelled item totals before refunds</div>
        </div>

        {/* Payments */}
        <div
          className={`admin-stat-card ${onNavigateToOrders ? 'is-clickable' : ''}`}
          onClick={onNavigateToOrders}
          role={onNavigateToOrders ? 'button' : undefined}
          tabIndex={onNavigateToOrders ? 0 : undefined}
          onKeyDown={(e) => onNavigateToOrders && (e.key === 'Enter' || e.key === ' ') && onNavigateToOrders()}
          title="Click to view payments & transactions in Orders"
        >
          <div className="admin-stat-card-header">
            <div
              className="admin-stat-icon-wrap"
              style={{ color: '#818CF8', backgroundColor: 'rgba(129, 140, 248, 0.12)' }}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <rect x="1" y="4" width="22" height="16" rx="2" ry="2" />
                <line x1="1" y1="10" x2="23" y2="10" />
              </svg>
            </div>
            {onNavigateToOrders && (
              <span className="admin-stat-action-hint" aria-hidden="true">
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="7" y1="17" x2="17" y2="7" />
                  <polyline points="7 7 17 7 17 17" />
                </svg>
              </span>
            )}
          </div>
          <div className="admin-stat-label">Payments · selected period</div>
          <div className="admin-stat-value">{stats?.overview?.completed_payments ?? 0} paid</div>
          <div className="admin-stat-sub">
            <span>
              <span style={{ color: '#FBBF24', fontWeight: 600 }}>{stats?.overview?.pending_payments ?? 0}</span> pending
            </span>
            <span style={{ opacity: 0.4 }}>•</span>
            <span>
              <span style={{ color: '#F87171', fontWeight: 600 }}>{stats?.overview?.failed_payments ?? 0}</span> failed
            </span>
            <span style={{ opacity: 0.4 }}>•</span>
            <span>
              <span style={{ color: '#A78BFA', fontWeight: 600 }}>{stats?.overview?.refunded_payments ?? 0}</span> refunded
            </span>
          </div>
        </div>

        {/* Returns & Refunds */}
        <div
          className={`admin-stat-card ${onNavigateToReturns ? 'is-clickable' : ''}`}
          onClick={onNavigateToReturns}
          role={onNavigateToReturns ? 'button' : undefined}
          tabIndex={onNavigateToReturns ? 0 : undefined}
          onKeyDown={(e) => onNavigateToReturns && (e.key === 'Enter' || e.key === ' ') && onNavigateToReturns()}
          title="Click to manage customer returns & refunds"
        >
          <div className="admin-stat-card-header">
            <div
              className="admin-stat-icon-wrap"
              style={{ color: '#F43F5E', backgroundColor: 'rgba(244, 63, 94, 0.12)' }}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
                <path d="M3 3v5h5" />
              </svg>
            </div>
            {onNavigateToReturns && (
              <span className="admin-stat-action-hint" aria-hidden="true">
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="7" y1="17" x2="17" y2="7" />
                  <polyline points="7 7 17 7 17 17" />
                </svg>
              </span>
            )}
          </div>
          <div className="admin-stat-label">Returns &amp; refunds · selected period</div>
          <div className="admin-stat-value">{stats?.overview?.return_requests ?? 0} returns</div>
          <div className="admin-stat-sub">
            <span>
              <span style={{ color: '#F43F5E', fontWeight: 600 }}>{stats?.overview?.refund_requests ?? 0}</span> refund requests
            </span>
          </div>
        </div>

        {/* Customer Queries */}
        <div
          className={`admin-stat-card ${onNavigateToQueries ? 'is-clickable' : ''}`}
          onClick={onNavigateToQueries}
          role={onNavigateToQueries ? 'button' : undefined}
          tabIndex={onNavigateToQueries ? 0 : undefined}
          onKeyDown={(e) => onNavigateToQueries && (e.key === 'Enter' || e.key === ' ') && onNavigateToQueries()}
          title="Click to resolve customer queries & support tickets"
        >
          <div className="admin-stat-card-header">
            <div
              className="admin-stat-icon-wrap"
              style={{ color: '#2DD4BF', backgroundColor: 'rgba(45, 212, 191, 0.12)' }}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
              </svg>
            </div>
            {onNavigateToQueries && (
              <span className="admin-stat-action-hint" aria-hidden="true">
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="7" y1="17" x2="17" y2="7" />
                  <polyline points="7 7 17 7 17 17" />
                </svg>
              </span>
            )}
          </div>
          <div className="admin-stat-label">Customer queries · selected period</div>
          <div className="admin-stat-value">{stats?.overview?.customer_queries ?? 0}</div>
          <div className="admin-stat-sub">Support records created in this period</div>
        </div>

        {/* Net Revenue (Static / Non-clickable with clear status) */}
        <div
          className="admin-stat-card admin-stat-card-note admin-stat-card-static"
          title="Commission and settlement ledger are not yet implemented"
        >
          <div className="admin-stat-card-header">
            <div
              className="admin-stat-icon-wrap"
              style={{ color: '#94A3B8', backgroundColor: 'rgba(148, 163, 184, 0.12)' }}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
                <path d="M7 11V7a5 5 0 0 1 10 0v4" />
              </svg>
            </div>
            <span className="admin-stat-badge-static">Not Implemented</span>
          </div>
          <div className="admin-stat-label">Net revenue</div>
          <div className="admin-stat-value" style={{ color: 'var(--text-muted, #8D9088)' }}>
            Unavailable
          </div>
          <div className="admin-stat-sub">
            Platform commission and settlement ledger are not yet implemented. Gross sales reflect merchant volume, not MarketHub revenue.
          </div>
        </div>
      </div>

      {/* 2. Visual Charts Row: Registration Trends & Application Distribution */}
      <div className="admin-charts-grid">
        {/* SVG Registration Trends Bar Chart */}
        <div className="admin-card">
          <div className="admin-card-header">
            <div>
              <h3 className="admin-card-title">User Registration Trends</h3>
              <p className="admin-card-subtitle">Daily new user registrations</p>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>

              <button
                type="button"
                className="admin-section-nav-btn"
                onClick={onNavigateToUsers}
                title="View registered users"
              >
                <span>Users</span>
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="7" y1="17" x2="17" y2="7" />
                  <polyline points="7 7 17 7 17 17" />
                </svg>
              </button>
            </div>
          </div>

          <div className="admin-chart-container">
            {!stats?.registration_trends || stats.registration_trends.length === 0 ? (
              <div style={{ margin: 'auto', color: 'var(--text-muted)', fontSize: '0.85rem' }}>
                No historical trend records found.
              </div>
            ) : (
              <div className="admin-bar-chart">
                {stats.registration_trends.map((item) => {
                  const barHeight = Math.max((item.count / maxTrendCount) * 150, 6)
                  const label = item.date.slice(5) // e.g. "10-23"

                  return (
                    <div
                      key={item.date}
                      className="admin-chart-bar-group is-clickable"
                      onClick={onNavigateToUsers}
                      role="button"
                      tabIndex={0}
                      onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && onNavigateToUsers()}
                      title={`Click to view users (${item.date}: ${item.count} users)`}
                    >
                      <div className="admin-chart-tooltip">
                        {item.date}: {item.count} {item.count === 1 ? 'user' : 'users'}
                      </div>
                      <div className="admin-chart-bar-wrapper">
                        <div
                          className="admin-chart-bar"
                          style={{ height: `${barHeight}px` }}
                          aria-label={`${item.date}: ${item.count} users`}
                        />
                      </div>
                      <div className="admin-chart-date-label">{label}</div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        </div>

        {/* Seller Application Distribution Progress Breakdown */}
        <div className="admin-card">
          <div className="admin-card-header">
            <div>
              <h3 className="admin-card-title">Seller Applications Status</h3>
              <p className="admin-card-subtitle">Distribution across review stages</p>
            </div>
            <button
              type="button"
              className="admin-section-nav-btn"
              onClick={() => onNavigateToApplications('ALL')}
              title="View all seller applications"
            >
              <span>Applications</span>
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <line x1="7" y1="17" x2="17" y2="7" />
                <polyline points="7 7 17 7 17 17" />
              </svg>
            </button>
          </div>

          <div className="admin-dist-list">
            {stats?.application_distribution?.map((item) => {
              const isApproved = item.status === 'APPROVED'
              const isPending = item.status === 'PENDING'
              const color = isApproved
                ? '#34D399'
                : isPending
                ? '#F59E0B'
                : '#F87171'

              return (
                <div
                  key={item.status}
                  className="admin-dist-item is-clickable"
                  onClick={() => onNavigateToApplications(item.status)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && onNavigateToApplications(item.status)}
                  title={`View ${item.status.toLowerCase()} seller applications`}
                >
                  <div className="admin-dist-header">
                    <span className="admin-dist-label">
                      <span className="admin-dist-dot" style={{ backgroundColor: color }} />
                      {item.status.charAt(0) + item.status.slice(1).toLowerCase()}
                    </span>
                    <span style={{ fontWeight: 700, color: 'var(--text-primary)', display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}>
                      {item.count} ({item.percentage}%)
                      <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" style={{ opacity: 0.5 }}>
                        <polyline points="9 18 15 12 9 6" />
                      </svg>
                    </span>
                  </div>
                  <div className="admin-dist-bar-track">
                    <div
                      className="admin-dist-bar-fill"
                      style={{
                        width: `${item.percentage}%`,
                        backgroundColor: color,
                      }}
                    />
                  </div>
                </div>
              )
            })}
          </div>

          <div style={{ marginTop: 'auto', paddingTop: '1.25rem' }}>
            <button
              type="button"
              className="admin-btn-retry"
              style={{
                width: '100%',
                justifyContent: 'center',
                borderColor: stats?.overview?.pending_applications ? '#F59E0B' : 'var(--border-medium, rgba(0,0,0,0.15))',
                color: stats?.overview?.pending_applications ? '#F59E0B' : 'var(--text-primary, #1A1D1F)',
                backgroundColor: stats?.overview?.pending_applications
                  ? 'rgba(245, 158, 11, 0.1)'
                  : 'var(--bg-surface-hover, #F8F9FA)',
              }}
              onClick={() => onNavigateToApplications(stats?.overview?.pending_applications ? 'PENDING' : 'ALL')}
            >
              Review Pending Applications {stats?.overview?.pending_applications ? `(${stats.overview.pending_applications})` : ''} →
            </button>
          </div>
        </div>
      </div>

      <div className="admin-charts-grid">
        <div className="admin-card">
          <div className="admin-card-header">
            <div>
              <h3 className="admin-card-title">Paid Gross Sales Trend</h3>
              <p className="admin-card-subtitle">Paid, non-cancelled order item value; excludes shipping and refunds</p>
            </div>
            {onNavigateToOrders && (
              <button
                type="button"
                className="admin-section-nav-btn"
                onClick={onNavigateToOrders}
                title="View orders and sales"
              >
                <span>Orders</span>
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="7" y1="17" x2="17" y2="7" />
                  <polyline points="7 7 17 7 17 17" />
                </svg>
              </button>
            )}
          </div>
          <div className="admin-chart-container">
            {!stats?.activity_trends?.length ? (
              <div className="admin-state-msg">No activity for the selected period.</div>
            ) : (
              <div className="admin-bar-chart">
                {stats.activity_trends.map((item) => {
                  const barHeight = Math.max((item.gross_sales / maxActivitySales) * 150, item.gross_sales ? 6 : 0)
                  return (
                    <div
                      key={item.date}
                      className={`admin-chart-bar-group ${onNavigateToOrders ? 'is-clickable' : ''}`}
                      onClick={onNavigateToOrders}
                      role={onNavigateToOrders ? 'button' : undefined}
                      tabIndex={onNavigateToOrders ? 0 : undefined}
                      onKeyDown={(e) => onNavigateToOrders && (e.key === 'Enter' || e.key === ' ') && onNavigateToOrders()}
                      title={`Click to view orders for ${item.date}`}
                    >
                      <div className="admin-chart-tooltip">
                        {item.date}: {new Intl.NumberFormat(undefined, { style: 'currency', currency: 'INR' }).format(item.gross_sales)} · {item.orders} orders
                      </div>
                      <div className="admin-chart-bar-wrapper">
                        <div
                          className="admin-chart-bar"
                          style={{ height: `${barHeight}px` }}
                          aria-label={`${item.date}: ${item.gross_sales} gross sales`}
                        />
                      </div>
                      <div className="admin-chart-date-label">{item.date.slice(5)}</div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        </div>

        <div className="admin-card">
          <div className="admin-card-header">
            <div>
              <h3 className="admin-card-title">Order &amp; Payment Status</h3>
              <p className="admin-card-subtitle">Counts for the selected date range</p>
            </div>
            {onNavigateToOrders && (
              <button
                type="button"
                className="admin-section-nav-btn"
                onClick={onNavigateToOrders}
                title="View orders oversight"
              >
                <span>Orders</span>
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="7" y1="17" x2="17" y2="7" />
                  <polyline points="7 7 17 7 17 17" />
                </svg>
              </button>
            )}
          </div>
          <div className="admin-dashboard-distributions">
            <section>
              <h4>Orders</h4>
              {stats?.order_status_distribution?.length ? stats.order_status_distribution.map((item) => (
                <div
                  className={`admin-dashboard-distribution-row ${onNavigateToOrders ? 'is-clickable' : ''}`}
                  key={`order-${item.label}`}
                  onClick={onNavigateToOrders}
                  role={onNavigateToOrders ? 'button' : undefined}
                  tabIndex={onNavigateToOrders ? 0 : undefined}
                  onKeyDown={(e) => onNavigateToOrders && (e.key === 'Enter' || e.key === ' ') && onNavigateToOrders()}
                  title="Click to view orders oversight"
                >
                  <span>{item.label.replaceAll('_', ' ')}</span>
                  <strong>{item.count}</strong>
                </div>
              )) : <p className="admin-state-msg">No orders in this period.</p>}
            </section>
            <section>
              <h4>Payments</h4>
              {stats?.payment_status_distribution?.length ? stats.payment_status_distribution.map((item) => (
                <div
                  className={`admin-dashboard-distribution-row ${onNavigateToOrders ? 'is-clickable' : ''}`}
                  key={`payment-${item.label}`}
                  onClick={onNavigateToOrders}
                  role={onNavigateToOrders ? 'button' : undefined}
                  tabIndex={onNavigateToOrders ? 0 : undefined}
                  onKeyDown={(e) => onNavigateToOrders && (e.key === 'Enter' || e.key === ' ') && onNavigateToOrders()}
                  title="Click to view orders oversight"
                >
                  <span>{item.label.replaceAll('_', ' ')}</span>
                  <strong>{item.count}</strong>
                </div>
              )) : <p className="admin-state-msg">No payment records in this period.</p>}
            </section>
          </div>
        </div>
      </div>

      <div className="admin-tables-grid">
        <div className="admin-card">
          <div className="admin-card-header">
            <div>
              <h3 className="admin-card-title">Top Products</h3>
              <p className="admin-card-subtitle">By paid item value in the selected period</p>
            </div>
            {onNavigateToProducts && (
              <button
                type="button"
                className="admin-section-nav-btn"
                onClick={onNavigateToProducts}
                title="View seller products"
              >
                <span>Products</span>
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="7" y1="17" x2="17" y2="7" />
                  <polyline points="7 7 17 7 17 17" />
                </svg>
              </button>
            )}
          </div>
          <div className="admin-table-container">
            <table className="admin-table">
              <thead><tr><th>Product</th><th>Seller</th><th>Units</th><th>Gross sales</th></tr></thead>
              <tbody>
                {stats?.top_products?.length ? stats.top_products.map((item) => (
                  <tr
                    key={item.product_id}
                    className={onNavigateToProducts ? 'is-clickable' : undefined}
                    onClick={onNavigateToProducts}
                    title="Click to view seller products"
                  >
                    <td><span style={{ fontWeight: 600 }}>{item.product_name}</span></td>
                    <td>{item.seller_name}</td>
                    <td>{item.units_sold}</td>
                    <td><strong>{new Intl.NumberFormat(undefined, { style: 'currency', currency: 'INR' }).format(item.gross_sales)}</strong></td>
                  </tr>
                )) : <tr><td colSpan={4}>No paid product sales in this period.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
        <div className="admin-card">
          <div className="admin-card-header">
            <div>
              <h3 className="admin-card-title">Top Sellers</h3>
              <p className="admin-card-subtitle">By paid item value in the selected period</p>
            </div>
            <button
              type="button"
              className="admin-section-nav-btn"
              onClick={onNavigateToUsers}
              title="View registered sellers"
            >
              <span>Users</span>
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <line x1="7" y1="17" x2="17" y2="7" />
                <polyline points="7 7 17 7 17 17" />
              </svg>
            </button>
          </div>
          <div className="admin-table-container">
            <table className="admin-table">
              <thead><tr><th>Seller</th><th>Orders</th><th>Gross sales</th></tr></thead>
              <tbody>
                {stats?.top_sellers?.length ? stats.top_sellers.map((item) => (
                  <tr
                    key={item.seller_id}
                    className="is-clickable"
                    onClick={onNavigateToUsers}
                    title="Click to view seller in users management"
                  >
                    <td><div><span style={{ fontWeight: 600 }}>{item.shop_name}</span></div><small style={{ color: 'var(--text-muted)' }}>{item.seller_name}</small></td>
                    <td>{item.orders}</td>
                    <td><strong>{new Intl.NumberFormat(undefined, { style: 'currency', currency: 'INR' }).format(item.gross_sales)}</strong></td>
                  </tr>
                )) : <tr><td colSpan={3}>No paid seller sales in this period.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div className="admin-card">
        <div className="admin-card-header">
          <div>
            <h3 className="admin-card-title">Product Category Distribution</h3>
            <p className="admin-card-subtitle">Current product catalog, independent of date filter</p>
          </div>
          {onNavigateToCategories && (
            <button
              type="button"
              className="admin-section-nav-btn"
              onClick={onNavigateToCategories}
              title="Manage product categories"
            >
              <span>Categories</span>
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <line x1="7" y1="17" x2="17" y2="7" />
                <polyline points="7 7 17 7 17 17" />
              </svg>
            </button>
          )}
        </div>
        <div className="admin-dashboard-category-list">
          {(stats?.product_category_distribution || []).map((item) => (
            <div
              className={`admin-dashboard-distribution-row ${onNavigateToCategories ? 'is-clickable' : ''}`}
              key={item.label}
              onClick={onNavigateToCategories}
              role={onNavigateToCategories ? 'button' : undefined}
              tabIndex={onNavigateToCategories ? 0 : undefined}
              onKeyDown={(e) => onNavigateToCategories && (e.key === 'Enter' || e.key === ' ') && onNavigateToCategories()}
              title="Click to manage categories"
            >
              <span>{item.label}</span>
              <strong>{item.count}</strong>
            </div>
          ))}
          {!stats?.product_category_distribution?.length && <p className="admin-state-msg">No product categories found.</p>}
        </div>
      </div>

      {/* 3. Recent Activity Split Tables */}
      <div className="admin-tables-grid">
        {/* Recent Users Table */}
        <div className="admin-card">
          <div className="admin-card-header">
            <div>
              <h3 className="admin-card-title">Recent User Registrations</h3>
              <p className="admin-card-subtitle">Latest members joined</p>
            </div>
            <button type="button" className="admin-tab-btn" onClick={onNavigateToUsers}>
              View All →
            </button>
          </div>

          <div className="admin-table-container">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>User</th>
                  <th>Role</th>
                  <th>Joined</th>
                </tr>
              </thead>
              <tbody>
                {!stats?.recent_users || stats.recent_users.length === 0 ? (
                  <tr>
                    <td colSpan={3} style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>
                      No registered user records found.
                    </td>
                  </tr>
                ) : (
                  stats.recent_users.map((u) => (
                    <tr key={u.id}>
                      <td>
                        <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{u.name}</div>
                        <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>{u.email}</div>
                      </td>
                      <td>
                        <span className={`admin-role-pill admin-role-${u.role}`}>
                          {u.role}
                        </span>
                      </td>
                      <td>{formatDate(u.created_at)}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Recent Seller Applications Table */}
        <div className="admin-card">
          <div className="admin-card-header">
            <div>
              <h3 className="admin-card-title">Recent Seller Submissions</h3>
              <p className="admin-card-subtitle">Merchant storefront applications</p>
            </div>
            <button
              type="button"
              className="admin-tab-btn"
              onClick={() => onNavigateToApplications('ALL')}
            >
              Manage →
            </button>
          </div>

          <div className="admin-table-container">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>Storefront</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {!stats?.recent_applications || stats.recent_applications.length === 0 ? (
                  <tr>
                    <td colSpan={3} style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>
                      No merchant applications submitted yet.
                    </td>
                  </tr>
                ) : (
                  stats.recent_applications.map((app) => (
                    <tr key={app.id}>
                      <td>
                        <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{app.shop_name}</div>
                        <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>
                          {app.applicant_name} ({app.applicant_email})
                        </div>
                      </td>
                      <td>
                        <span className={`admin-status-pill admin-status-${app.status}`}>
                          {app.status}
                        </span>
                      </td>
                      <td>
                        {app.status === 'PENDING' ? (
                          <button
                            type="button"
                            className="admin-action-btn-approve"
                            onClick={() => onReviewApplication(app.id, 'APPROVED')}
                            disabled={actionInProgressId === app.id}
                          >
                            {actionInProgressId === app.id ? '...' : 'Approve'}
                          </button>
                        ) : (
                          <span style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>
                            {formatDate(app.created_at)}
                          </span>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
      </div>
    </>
  )
}
