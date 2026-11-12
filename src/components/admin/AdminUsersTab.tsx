import { useState } from 'react'
import type { AdminOverviewStats, AdminUserItem, AdminUsersListResponse } from '../../types/admin'
import { AdminSellerDetailsModal } from './AdminSellerDetailsModal'
import { AdminNotification } from './AdminNotification'

interface AdminUsersTabProps {
  usersData: AdminUsersListResponse | null
  isLoading: boolean
  error: string | null
  roleFilter: string
  onRoleFilterChange: (role: string) => void
  approvalFilter: string
  onApprovalFilterChange: (status: string) => void
  sortBy: string
  onSortByChange: (sort: string) => void
  stats: AdminOverviewStats | null
  searchTerm: string
  onSearchTermChange: (term: string) => void
  currentPage: number
  pageSize: number
  onPageSizeChange: (pageSize: number) => void
  onPageChange: (page: number) => void
  onReview: (
    applicationId: number,
    decision: 'APPROVED' | 'REJECTED',
    rejectionReason?: string
  ) => Promise<void>
  actionInProgressId: number | null
  onViewSellerProducts: (sellerId: number) => void
  onRetry: () => void
  onSellerStatusChanged?: () => void
}

/**
 * Format ISO datetime string into readable date.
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

/**
 * Tab 2: Users Management
 * Displays real-time registered platform members with role filtering,
 * name/email search, pagination, and seller application status.
 */
export function AdminUsersTab({
  usersData,
  isLoading,
  error,
  roleFilter,
  onRoleFilterChange,
  approvalFilter,
  onApprovalFilterChange,
  sortBy,
  onSortByChange,
  stats,
  searchTerm,
  onSearchTermChange,
  currentPage,
  pageSize,
  onPageSizeChange,
  onPageChange,
  onReview,
  actionInProgressId,
  onViewSellerProducts,
  onRetry,
  onSellerStatusChanged,
}: AdminUsersTabProps) {
  const [detailSeller, setDetailSeller] = useState<AdminUserItem | null>(null)
  const [rejectingSeller, setRejectingSeller] = useState<AdminUserItem | null>(null)
  const [rejectionReason, setRejectionReason] = useState('')
  const [rejectionError, setRejectionError] = useState<string | null>(null)
  const [isSubmittingRejection, setIsSubmittingRejection] = useState(false)
  const totalUsers = usersData?.total ?? 0
  const totalPages = Math.max(1, Math.ceil(totalUsers / pageSize))
  const startRecord = usersData && usersData.users.length > 0 ? (currentPage - 1) * pageSize + 1 : 0
  const endRecord = Math.min(currentPage * pageSize, totalUsers)

  const isSellerView = roleFilter === 'SELLER'

  const handleApprove = async (seller: AdminUserItem) => {
    if (
      !seller.application_id ||
      !window.confirm(`Approve the seller application for ${seller.shop_name || seller.name}?`)
    ) {
      return
    }
    try {
      await onReview(seller.application_id, 'APPROVED')
    } catch {
      // The dashboard displays the API error in its action notice.
    }
  }

  const handleReject = async () => {
    if (!rejectingSeller?.application_id) return
    const reason = rejectionReason.trim()
    if (reason.length < 5) {
      setRejectionError('Enter a rejection reason of at least 5 characters.')
      return
    }
    setIsSubmittingRejection(true)
    setRejectionError(null)
    try {
      await onReview(rejectingSeller.application_id, 'REJECTED', reason)
      setRejectingSeller(null)
      setRejectionReason('')
    } catch (error) {
      setRejectionError(error instanceof Error ? error.message : 'Could not reject this application.')
    } finally {
      setIsSubmittingRejection(false)
    }
  }

  return (
    <>
    {isSellerView && (
      <section className="admin-seller-management">
        <div className="admin-seller-management-heading">
          <div>
            <p className="admin-seller-eyebrow">Marketplace operations</p>
            <h2>Seller management</h2>
            <p>Review seller accounts, applications, and marketplace activity.</p>
          </div>
          <span className="admin-seller-capability-note" style={{ color: 'var(--text-secondary)' }}>
            Administrative account suspension and reactivation enabled.
          </span>
        </div>
        <div className="admin-seller-stats-grid">
          {[
            { label: 'Total sellers', value: stats?.total_sellers },
            { label: 'Active sellers', value: stats?.active_sellers },
            { label: 'Pending applications', value: stats?.pending_applications },
            { label: 'Rejected applications', value: stats?.rejected_applications },
          ].map((stat) => (
            <div className="admin-seller-stat" key={stat.label}>
              <span>{stat.label}</span>
              <strong>{stat.value ?? '—'}</strong>
            </div>
          ))}
        </div>
      </section>
    )}
    <div className="admin-card">
      {/* 1. Toolbar: Role Filters, Search Input, and Results Summary */}
      <div className="admin-toolbar">
        <div className="admin-filter-tabs">
          {[
            { id: 'ALL', label: 'All Roles' },
            { id: 'BUYER', label: 'Buyers' },
            { id: 'SELLER', label: 'Sellers' },
            { id: 'ADMIN', label: 'Admins' },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              className={`admin-tab-btn ${roleFilter === tab.id ? 'is-active' : ''}`}
              onClick={() => onRoleFilterChange(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="admin-search-wrapper">
          <input
            type="text"
            className="admin-search-input"
            placeholder="Search by name, email, or shop..."
            value={searchTerm}
            onChange={(e) => onSearchTermChange(e.target.value)}
          />
          {searchTerm && (
            <button
              type="button"
              className="admin-search-clear"
              onClick={() => onSearchTermChange('')}
              title="Clear search"
              aria-label="Clear search input"
            >
              ✕
            </button>
          )}
        </div>

        {isSellerView && (
          <div className="admin-seller-list-filters">
            <label>
              <span className="admin-seller-visually-hidden">Sellers per page</span>
              <select
                className="admin-search-input admin-seller-select"
                value={pageSize}
                onChange={(event) => onPageSizeChange(Number(event.target.value))}
                aria-label="Sellers per page"
              >
                {[10, 20, 50].map((size) => <option key={size} value={size}>{size} per page</option>)}
              </select>
            </label>
            <label>
              <span className="admin-seller-visually-hidden">Application status</span>
              <select
                className="admin-search-input admin-seller-select"
                value={approvalFilter}
                onChange={(event) => onApprovalFilterChange(event.target.value)}
                aria-label="Filter sellers by application status"
              >
                <option value="ALL">All application statuses</option>
                <option value="APPROVED">Approved</option>
                <option value="PENDING">Pending</option>
                <option value="REJECTED">Rejected</option>
                <option value="DRAFT">Draft</option>
                <option value="NO_APPLICATION">No application</option>
              </select>
            </label>
            <label>
              <span className="admin-seller-visually-hidden">Sort sellers</span>
              <select
                className="admin-search-input admin-seller-select"
                value={sortBy}
                onChange={(event) => onSortByChange(event.target.value)}
                aria-label="Sort sellers"
              >
                <option value="registered_desc">Newest registration</option>
                <option value="registered_asc">Oldest registration</option>
                <option value="name_asc">Seller name A–Z</option>
                <option value="name_desc">Seller name Z–A</option>
              </select>
            </label>
          </div>
        )}

        <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
          {usersData ? (
            <span>
              Showing {startRecord} – {endRecord} of {totalUsers} {isSellerView ? 'sellers' : 'users'}
            </span>
          ) : null}
        </div>
      </div>

      {/* 2. Content Area: Error, Loading, Empty, or Data Table */}
      <div className="admin-table-container">
        {error ? (
          <div className="admin-state-box">
            <div
              className="admin-state-icon"
              style={{ backgroundColor: 'var(--status-danger-bg, rgba(239, 68, 68, 0.15))', color: 'var(--status-danger-text, #EF4444)' }}
            >
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="12" cy="10" r="10" />
                <line x1="12" y1="8" x2="12" y2="12" />
                <line x1="12" y1="16" x2="12.01" y2="16" />
              </svg>
            </div>
            <div className="admin-error-title">Failed to Retrieve Users</div>
            <div className="admin-state-msg">{error}</div>
            <button type="button" className="admin-btn-retry" onClick={onRetry}>
              Retry Request
            </button>
          </div>
        ) : isLoading ? (
          <div className="admin-state-box">
            <div className="admin-spinner" style={{ marginBottom: '0.5rem' }} />
            <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>Loading Users Directory...</div>
            <div className="admin-state-msg">
              Retrieving registered buyers, sellers, and administrators from PostgreSQL database.
            </div>
          </div>
        ) : !usersData?.users || usersData.users.length === 0 ? (
          <div className="admin-state-box">
            <div
              className="admin-state-icon"
              style={{ backgroundColor: 'var(--bg-muted)', color: 'var(--text-muted)' }}
            >
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
                <circle cx="9" cy="7" r="4" />
                <line x1="17" y1="11" x2="23" y2="11" />
              </svg>
            </div>
            <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>No Users Found</div>
            <div className="admin-state-msg">
              {searchTerm || roleFilter !== 'ALL'
                ? 'No user records match the selected role filter or search keywords.'
                : 'No user accounts currently exist in the database.'}
            </div>
            {(searchTerm || roleFilter !== 'ALL') && (
              <button
                type="button"
                className="admin-btn-retry"
                onClick={() => {
                  onRoleFilterChange('ALL')
                  onSearchTermChange('')
                }}
              >
                Reset Search &amp; Filters
              </button>
            )}
          </div>
        ) : (
          <>
            <table className="admin-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>{isSellerView ? 'Seller' : 'User Name'}</th>
                  <th>Email Address</th>
                  {!isSellerView && <th>Role</th>}
                  <th>{isSellerView ? 'Shop / Application status' : 'Seller Status / Shop'}</th>
                  <th>{isSellerView ? 'Registered / applied' : 'Registered Date'}</th>
                  {isSellerView && <><th>Products</th><th>Orders</th><th>Actions</th></>}
                </tr>
              </thead>
              <tbody>
                {usersData.users.map((u) => (
                  <tr key={u.id}>
                    <td style={{ fontWeight: 700, color: 'var(--text-muted)' }}>#{u.id}</td>
                    <td>
                      <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{u.name}</div>
                      {isSellerView && <div className="admin-seller-row-subtitle">Account #{u.id}</div>}
                    </td>
                    <td>{u.email}</td>
                    {!isSellerView && (
                      <td><span className={`admin-role-pill admin-role-${u.role}`}>{u.role}</span></td>
                    )}
                    <td>
                      {u.shop_name || u.application_status ? (
                        <div style={{ display: 'inline-flex', alignItems: 'center', gap: '0.45rem', flexWrap: 'wrap' }}>
                          <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{u.shop_name || 'No shop name'}</span>{' '}
                          {u.application_status && (
                            <span className={`admin-status-pill admin-status-${u.application_status}`}>
                              {u.application_status}
                            </span>
                          )}
                          {u.account_status === 'SUSPENDED' && (
                            <span className="admin-status-pill admin-status-REJECTED" title="Seller account suspended">
                              SUSPENDED
                            </span>
                          )}
                        </div>
                      ) : (
                        <span style={{ color: 'var(--text-muted)' }}>—</span>
                      )}
                    </td>
                    <td>
                      <div>{formatDate(u.created_at)}</div>
                      {isSellerView && u.application_created_at && (
                        <div className="admin-seller-row-subtitle">Applied {formatDate(u.application_created_at)}</div>
                      )}
                    </td>
                    {isSellerView && (
                      <>
                        <td>{u.product_count ?? 0}</td>
                        <td>{u.order_count ?? 0}</td>
                        <td>
                          <div className="admin-seller-row-actions">
                            <button type="button" className="admin-seller-action-btn" onClick={() => setDetailSeller(u)}>
                              Details
                            </button>
                            {u.application_status === 'PENDING' && u.application_id && (
                              <>
                                <button
                                  type="button"
                                  className="admin-action-btn-approve"
                                  disabled={actionInProgressId === u.application_id}
                                  onClick={() => void handleApprove(u)}
                                >
                                  {actionInProgressId === u.application_id ? '…' : 'Approve'}
                                </button>
                                <button
                                  type="button"
                                  className="admin-action-btn-reject"
                                  disabled={actionInProgressId === u.application_id}
                                  onClick={() => {
                                    setRejectingSeller(u)
                                    setRejectionReason('')
                                    setRejectionError(null)
                                  }}
                                >
                                  Reject
                                </button>
                              </>
                            )}
                          </div>
                        </td>
                      </>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>

            {/* 3. Pagination Controls */}
            {totalUsers > pageSize && (
              <div className="admin-pagination">
                <div className="admin-pagination-info">
                  Page {currentPage} of {totalPages} ({totalUsers} total records)
                </div>
                <div className="admin-pagination-controls">
                  <button
                    type="button"
                    className="admin-pagination-btn"
                    onClick={() => onPageChange(Math.max(1, currentPage - 1))}
                    disabled={currentPage <= 1 || isLoading}
                  >
                    ← Previous
                  </button>
                  <span className="admin-pagination-current">{currentPage}</span>
                  <button
                    type="button"
                    className="admin-pagination-btn"
                    onClick={() => onPageChange(Math.min(totalPages, currentPage + 1))}
                    disabled={currentPage >= totalPages || isLoading}
                  >
                    Next →
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
    {detailSeller && (
      <AdminSellerDetailsModal
        seller={detailSeller}
        onClose={() => setDetailSeller(null)}
        onViewProducts={onViewSellerProducts}
        onStatusChanged={() => {
          onSellerStatusChanged?.()
          onRetry()
        }}
      />
    )}
    {rejectingSeller && (
      <div className="admin-seller-modal-backdrop" role="presentation">
        <section
          className="admin-seller-rejection-modal"
          role="dialog"
          aria-modal="true"
          aria-labelledby="seller-rejection-title"
        >
          <h2 id="seller-rejection-title">Reject seller application</h2>
          <p>
            Provide a clear reason for {rejectingSeller.shop_name || rejectingSeller.name}. The applicant will receive the existing rejection workflow notification.
          </p>
          <label htmlFor="seller-rejection-reason">Rejection reason</label>
          <textarea
            id="seller-rejection-reason"
            value={rejectionReason}
            onChange={(event) => {
              setRejectionReason(event.target.value)
              setRejectionError(null)
            }}
            maxLength={500}
            rows={4}
            disabled={isSubmittingRejection}
          />
          <AdminNotification
            message={rejectionError}
            type="error"
            onClose={() => setRejectionError(null)}
            style={{ marginTop: '0.5rem', marginBottom: '0.5rem', padding: '0.5rem 0.75rem', fontSize: '0.8rem' }}
          />
          <div className="admin-seller-modal-footer">
            <button
              type="button"
              className="admin-pagination-btn"
              onClick={() => setRejectingSeller(null)}
              disabled={isSubmittingRejection}
            >
              Cancel
            </button>
            <button
              type="button"
              className="admin-action-btn-reject"
              onClick={() => void handleReject()}
              disabled={isSubmittingRejection || rejectionReason.trim().length < 5}
            >
              {isSubmittingRejection ? 'Rejecting…' : 'Confirm rejection'}
            </button>
          </div>
        </section>
      </div>
    )}
    </>
  )
}
