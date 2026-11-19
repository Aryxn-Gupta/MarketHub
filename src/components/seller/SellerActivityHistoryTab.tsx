import React, { useState, useEffect, useCallback } from 'react'
import type { SellerAuditLogItem } from '../../types/seller'
import { getSellerAuditLogs } from '../../services/sellerService'
import { formatDateTime } from '../../utils/date'

export const SellerActivityHistoryTab: React.FC = () => {
  const [logs, setLogs] = useState<SellerAuditLogItem[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [limit] = useState(20)
  const [selectedCategory, setSelectedCategory] = useState('ALL')
  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [expandedLogId, setExpandedLogId] = useState<number | null>(null)

  // Debounce search input (300ms) to prevent excessive requests
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(search.trim())
      setPage(1)
    }, 300)
    return () => clearTimeout(timer)
  }, [search])

  const loadLogs = useCallback(async () => {
    try {
      setIsLoading(true)
      setError(null)
      const res = await getSellerAuditLogs(
        selectedCategory === 'ALL' ? undefined : selectedCategory,
        undefined,
        debouncedSearch || undefined,
        page,
        limit
      )
      setLogs(res.items || [])
      setTotal(res.total || 0)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load activity logs')
    } finally {
      setIsLoading(false)
    }
  }, [selectedCategory, debouncedSearch, page, limit])

  useEffect(() => {
    let active = true
    getSellerAuditLogs(
      selectedCategory === 'ALL' ? undefined : selectedCategory,
      undefined,
      debouncedSearch || undefined,
      page,
      limit
    )
      .then((res) => {
        if (active) {
          setLogs(res.items || [])
          setTotal(res.total || 0)
          setIsLoading(false)
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Failed to load activity logs')
          setIsLoading(false)
        }
      })

    return () => {
      active = false
    }
  }, [selectedCategory, debouncedSearch, page, limit])

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    setPage(1)
    loadLogs()
  }

  const toggleExpand = (id: number) => {
    setExpandedLogId((prev) => (prev === id ? null : id))
  }

  const getCategoryColor = (cat: string) => {
    switch (cat.toUpperCase()) {
      case 'PRODUCT':
        return '#3b82f6'
      case 'INVENTORY':
        return '#f59e0b'
      case 'ORDER':
        return '#10b981'
      case 'RETURN':
        return '#8b5cf6'
      case 'DISCOUNT':
        return '#ec4899'
      default:
        return '#6b7280'
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / limit))

  return (
    <div className="seller-tab-container seller-activity-tab">
      <div className="seller-tab-header" style={{ marginBottom: '1.5rem' }}>
        <h2 style={{ fontSize: '1.25rem', fontWeight: 700, margin: 0, color: 'var(--text-primary)' }}>
          Store Audit &amp; Activity History
        </h2>
        <p style={{ margin: '0.25rem 0 0', fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
          Complete, immutable chronological log of actions, product revisions, stock adjustments, orders, and promotions.
        </p>
      </div>

      {/* Filter and Search Bar */}
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          gap: '1rem',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: '1.25rem',
          padding: '1rem',
          background: 'var(--bg-primary)',
          borderRadius: '10px',
          border: '1px solid var(--border-subtle)',
        }}
      >
        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
          {['ALL', 'PRODUCT', 'INVENTORY', 'ORDER', 'RETURN', 'DISCOUNT'].map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => {
                setSelectedCategory(cat)
                setPage(1)
              }}
              style={{
                padding: '0.35rem 0.85rem',
                fontSize: '0.8rem',
                fontWeight: 600,
                borderRadius: '6px',
                border: '1px solid var(--seller-border-subtle, #E2E8F0)',
                backgroundColor:
                  selectedCategory === cat
                    ? 'var(--seller-sidebar-active-bg, #0F172A)'
                    : 'var(--seller-surface-hover, #F1F5F9)',
                color: selectedCategory === cat ? '#ffffff' : 'var(--seller-text-secondary, #475569)',
                cursor: 'pointer',
                transition: 'all 0.15s ease',
              }}
            >
              {cat === 'ALL' ? 'All Activities' : cat.charAt(0) + cat.slice(1).toLowerCase()}
            </button>
          ))}
        </div>

        <form onSubmit={handleSearchSubmit} style={{ display: 'flex', gap: '0.5rem' }}>
          <input
            type="text"
            id="activity-search-input"
            aria-label="Search action or entity"
            placeholder="Search action or entity..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="seller-form-input"
            style={{ width: '220px', fontSize: '0.82rem', padding: '0.35rem 0.65rem' }}
          />
          <button
            type="submit"
            className="seller-btn-primary"
            style={{ padding: '0.35rem 0.85rem', fontSize: '0.82rem' }}
          >
            Search
          </button>
        </form>
      </div>

      {error && (
        <div className="seller-error-banner" style={{ marginBottom: '1rem' }}>
          {error}
        </div>
      )}

      {isLoading ? (
        <div style={{ textAlign: 'center', padding: '3rem', color: 'var(--seller-text-muted, #64748B)' }}>
          <div className="seller-spinner" style={{ margin: '0 auto 1rem' }} />
          Loading audit trails...
        </div>
      ) : logs.length === 0 ? (
        <div className="seller-empty-card" style={{ textAlign: 'center', padding: '3rem', border: '1px dashed var(--seller-border-subtle, #E2E8F0)', borderRadius: '12px' }}>
          <p style={{ margin: 0, fontSize: '0.92rem', color: 'var(--seller-text-secondary, #475569)' }}>
            No activity logs found matching the selected criteria.
          </p>
        </div>
      ) : (
        <div className="seller-table-wrapper" style={{ overflowX: 'auto', background: 'var(--seller-surface-bg, #FFFFFF)', borderRadius: '12px', border: '1px solid var(--seller-border-subtle, #E2E8F0)' }}>
          <table className="seller-table" style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.86rem' }}>
            <thead>
              <tr style={{ background: 'var(--seller-surface-hover, #F1F5F9)', borderBottom: '1px solid var(--seller-border-subtle, #E2E8F0)', textAlign: 'left' }}>
                <th style={{ padding: '0.85rem 1rem' }}>Timestamp</th>
                <th style={{ padding: '0.85rem 1rem' }}>Category</th>
                <th style={{ padding: '0.85rem 1rem' }}>Action</th>
                <th style={{ padding: '0.85rem 1rem' }}>Entity</th>
                <th style={{ padding: '0.85rem 1rem' }}>Actor</th>
                <th style={{ padding: '0.85rem 1rem', textAlign: 'right' }}>Details</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((log) => {
                const isExpanded = expandedLogId === log.id
                const hasChanges = Boolean(log.previous_values || log.new_values)
                return (
                  <React.Fragment key={log.id}>
                    <tr
                      style={{
                        borderBottom: isExpanded ? 'none' : '1px solid var(--seller-border-subtle, #E2E8F0)',
                        backgroundColor: isExpanded ? 'var(--seller-surface-hover, #F1F5F9)' : 'transparent',
                      }}
                    >
                      <td style={{ padding: '0.85rem 1rem', color: 'var(--seller-text-secondary, #475569)', whiteSpace: 'nowrap' }}>
                        {log.created_at ? formatDateTime(log.created_at) : '-'}
                      </td>
                      <td style={{ padding: '0.85rem 1rem' }}>
                        <span
                          style={{
                            padding: '0.18rem 0.55rem',
                            borderRadius: '4px',
                            fontSize: '0.72rem',
                            fontWeight: 700,
                            backgroundColor: `${getCategoryColor(log.category)}18`,
                            color: getCategoryColor(log.category),
                          }}
                        >
                          {log.category}
                        </span>
                      </td>
                      <td style={{ padding: '0.85rem 1rem', fontWeight: 600, color: 'var(--seller-text-primary, #0F172A)' }}>
                        {log.action}
                      </td>
                      <td style={{ padding: '0.85rem 1rem' }}>
                        <span style={{ fontWeight: 600, color: 'var(--seller-text-primary, #0F172A)' }}>
                          {log.entity_name || log.entity_type || '-'}
                        </span>
                        {log.entity_id && (
                          <span style={{ fontSize: '0.75rem', color: 'var(--seller-text-muted, #64748B)', marginLeft: '0.35rem' }}>
                            ({log.entity_id})
                          </span>
                        )}
                      </td>
                      <td style={{ padding: '0.85rem 1rem', color: 'var(--seller-text-secondary, #475569)' }}>
                        {log.actor_name || 'System'}
                      </td>
                      <td style={{ padding: '0.85rem 1rem', textAlign: 'right' }}>
                        {hasChanges ? (
                          <button
                            type="button"
                            onClick={() => toggleExpand(log.id)}
                            style={{
                              background: 'none',
                              border: 'none',
                              color: 'var(--color-purple, #7C3AED)',
                              cursor: 'pointer',
                              fontWeight: 600,
                              fontSize: '0.78rem',
                            }}
                          >
                            {isExpanded ? 'Hide Changes ▲' : 'View Changes ▼'}
                          </button>
                        ) : (
                          <span style={{ fontSize: '0.75rem', color: 'var(--seller-text-muted, #64748B)' }}>—</span>
                        )}
                      </td>
                    </tr>

                    {isExpanded && (
                      <tr style={{ borderBottom: '1px solid var(--seller-border-subtle, #E2E8F0)', background: 'var(--seller-surface-hover, #F1F5F9)' }}>
                        <td colSpan={6} style={{ padding: '0.5rem 1rem 1rem' }}>
                          <div className="seller-diff-grid">
                            {log.previous_values && (
                              <div style={{ background: 'var(--seller-surface-bg, #FFFFFF)', padding: '0.75rem', borderRadius: '8px', border: '1px solid var(--seller-border-subtle, #E2E8F0)' }}>
                                <div style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--status-danger-text, #DC2626)', marginBottom: '0.35rem' }}>
                                  PREVIOUS VALUES
                                </div>
                                <pre style={{ margin: 0, fontSize: '0.75rem', overflowX: 'auto', color: 'var(--seller-text-secondary, #475569)' }}>
                                  {JSON.stringify(log.previous_values, null, 2)}
                                </pre>
                              </div>
                            )}
                            {log.new_values && (
                              <div style={{ background: 'var(--seller-surface-bg, #FFFFFF)', padding: '0.75rem', borderRadius: '8px', border: '1px solid var(--seller-border-subtle, #E2E8F0)' }}>
                                <div style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--status-success-text, #059669)', marginBottom: '0.35rem' }}>
                                  UPDATED VALUES
                                </div>
                                <pre style={{ margin: 0, fontSize: '0.75rem', overflowX: 'auto', color: 'var(--seller-text-secondary, #475569)' }}>
                                  {JSON.stringify(log.new_values, null, 2)}
                                </pre>
                              </div>
                            )}
                          </div>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                )
              })}
            </tbody>
          </table>

          {/* Pagination */}
          {totalPages > 1 && (
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '1rem', borderTop: '1px solid var(--border-subtle)' }}>
              <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                Page {page} of {totalPages} ({total} events)
              </span>
              <div style={{ display: 'flex', gap: '0.5rem' }}>
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                  className="seller-btn seller-btn-secondary"
                  style={{ padding: '0.3rem 0.75rem', fontSize: '0.78rem' }}
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => p + 1)}
                  className="seller-btn seller-btn-secondary"
                  style={{ padding: '0.3rem 0.75rem', fontSize: '0.78rem' }}
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
