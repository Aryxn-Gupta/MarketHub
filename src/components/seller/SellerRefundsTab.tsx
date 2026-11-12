import { useState, useId, useMemo } from 'react'
import type { SellerRefundItem, RefundReviewPayload } from '../../types/seller'
import { SellerNotification } from './SellerNotification'
import { useAutoDismissNotification } from './useAutoDismissNotification'
import { formatPrice } from '../../utils/currency'

interface SellerRefundsTabProps {
  refunds: SellerRefundItem[]
  isLoading: boolean
  error: string | null
  onReviewRefund: (refundId: number, payload: RefundReviewPayload) => Promise<void>
}

export function SellerRefundsTab({
  refunds,
  isLoading,
  error,
  onReviewRefund,
}: SellerRefundsTabProps) {
  const [statusFilter, setStatusFilter] = useState<string>('ALL')
  const [currentPage, setCurrentPage] = useState(1)
  const pageSize = 10
  const [reviewingItem, setReviewingItem] = useState<SellerRefundItem | null>(null)
  const { notification, showSuccess, showError, clearNotification } = useAutoDismissNotification(3000)

  // Review form states
  const [targetStatus, setTargetStatus] = useState<'APPROVED' | 'REJECTED'>('APPROVED')
  const [notes, setNotes] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [modalError, setModalError] = useState<string | null>(null)

  // Accessible unique IDs for form elements
  const statusSelectId = useId()
  const notesTextareaId = useId()

  const handleOpenReview = (item: SellerRefundItem) => {
    setReviewingItem(item)
    setTargetStatus('APPROVED')

    setNotes(item.notes || '')
    setModalError(null)
  }

  const handleSubmitReview = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!reviewingItem) return
    setModalError(null)
    setIsSubmitting(true)

    try {
      await onReviewRefund(reviewingItem.id, {
        status: targetStatus,
        notes: notes.trim() || undefined,
      })
      showSuccess(`Refund claim #${reviewingItem.id} marked as ${targetStatus}.`)
      setReviewingItem(null)
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to update refund status.'
      setModalError(msg)
      showError(msg)
    } finally {
      setIsSubmitting(false)
    }
  }

  const filteredRefunds = useMemo(() => {
    return refunds.filter((r) => {
      if (statusFilter !== 'ALL' && r.status !== statusFilter) return false
      return true
    })
  }, [refunds, statusFilter])

  const totalPages = Math.ceil(filteredRefunds.length / pageSize) || 1
  const pagedRefunds = useMemo(() => {
    const startIndex = (currentPage - 1) * pageSize
    return filteredRefunds.slice(startIndex, startIndex + pageSize)
  }, [filteredRefunds, currentPage, pageSize])

  return (
    <div className="seller-refunds">
      <SellerNotification
        message={notification?.message}
        type={notification?.type}
        onClose={clearNotification}
      />
      <div className="seller-card">
        {/* Filter Bar */}
        <div className="seller-filter-bar">
          <div className="seller-card-title">
            Refund Requests ({refunds.length})
          </div>

          <div className="seller-filter-tabs">
            {['ALL', 'REQUESTED', 'APPROVED', 'PROCESSED', 'REJECTED'].map((st) => (
              <button
                key={st}
                type="button"
                className={`seller-filter-tab ${statusFilter === st ? 'is-active' : ''}`}
                onClick={() => {
                  setStatusFilter(st)
                  setCurrentPage(1)
                }}
              >
                {st}
              </button>
            ))}
          </div>
        </div>

        {/* Refunds Table */}
        {isLoading ? (
          <div className="seller-loading-state">
            <div className="seller-spinner" />
            <p>Loading refund requests...</p>
          </div>
        ) : error ? (
          <div className="seller-empty-state">
            <p style={{ color: 'var(--status-danger-text, #EF4444)' }}>{error}</p>
          </div>
        ) : filteredRefunds.length === 0 ? (
          <div className="seller-empty-state">
            <svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="#8D9088" strokeWidth="1.5">
              <line x1="12" x2="12" y1="2" y2="22" />
              <path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />
            </svg>
            <h3>No refund claims</h3>
            <p>
              {refunds.length === 0
                ? 'No customer refund requests have been submitted.'
                : 'No refund claims match the selected status filter.'}
            </p>
          </div>
        ) : (
          <>
            <div className="seller-table-container">
            <table className="seller-table">
              <thead>
                <tr>
                  <th>Refund #</th>
                  <th>Order &amp; Product</th>
                  <th>Refund Amount</th>
                  <th>Customer Reason</th>
                  <th>Status</th>
                  <th>Notes</th>
                  <th style={{ textAlign: 'right' }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {pagedRefunds.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <div style={{ fontWeight: 700, color: 'var(--text-primary)' }}>Refund #{item.id}</div>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                        {item.created_at ? new Date(item.created_at).toLocaleDateString() : '—'}
                      </div>
                    </td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{item.product_name}</div>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                        Order #{item.order_id} &bull; Customer: {item.customer_name}
                      </div>
                    </td>
                    <td style={{ fontWeight: 800, color: 'var(--status-warning-text, #FBBF24)', fontSize: '0.92rem' }}>
                      {formatPrice(item.amount)}
                    </td>
                    <td style={{ maxWidth: '220px' }}>
                      <span style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>{item.reason}</span>
                    </td>
                    <td>
                      <span
                        className={`status-pill ${
                          item.status === 'PROCESSED'
                            ? 'success'
                            : item.status === 'APPROVED'
                            ? 'info'
                            : item.status === 'REJECTED'
                            ? 'danger'
                            : 'warning'
                        }`}
                      >
                        {item.status}
                      </span>
                    </td>
                    <td style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                      {item.notes || '—'}
                    </td>
                    <td style={{ textAlign: 'right' }}>
                      {item.status === 'REQUESTED' ? (
                        <button
                          type="button"
                          className="seller-btn-primary seller-btn-sm"
                          onClick={() => handleOpenReview(item)}
                        >
                          Review Refund
                        </button>
                      ) : item.status === 'APPROVED' ? (
                        <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                          Awaiting payment provider confirmation
                        </span>
                      ) : (
                        <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Finalized</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {totalPages > 1 && (
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                flexWrap: 'wrap',
                gap: '1rem',
                marginTop: '1.25rem',
                paddingTop: '1rem',
                borderTop: '1px solid var(--border-subtle, rgba(0,0,0,0.08))',
              }}
            >
              <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
                Showing {(currentPage - 1) * pageSize + 1} to{' '}
                {Math.min(currentPage * pageSize, filteredRefunds.length)} of {filteredRefunds.length} refund claims
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <button
                  type="button"
                  className="seller-btn-secondary"
                  disabled={currentPage <= 1}
                  onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                  style={{ padding: '0.35rem 0.75rem', fontSize: '0.78rem' }}
                >
                  Previous
                </button>
                <span style={{ fontSize: '0.82rem', fontWeight: 600, padding: '0 0.4rem' }}>
                  Page {currentPage} of {totalPages}
                </span>
                <button
                  type="button"
                  className="seller-btn-secondary"
                  disabled={currentPage >= totalPages}
                  onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                  style={{ padding: '0.35rem 0.75rem', fontSize: '0.78rem' }}
                >
                  Next
                </button>
              </div>
            </div>
          )}
          </>
        )}
      </div>

      {/* Review Refund Modal */}
      {reviewingItem && (
        <div className="seller-modal-overlay">
          <div className="seller-modal-dialog">
            <div className="seller-modal-header">
              <h3 className="seller-modal-title">Refund Decision: Claim #{reviewingItem.id}</h3>
              <button
                type="button"
                className="seller-modal-close"
                onClick={() => setReviewingItem(null)}
              >
                &times;
              </button>
            </div>

            <form onSubmit={handleSubmitReview}>
              <div className="seller-modal-body">
                {modalError && (
                  <div style={{ padding: '0.6rem 0.8rem', backgroundColor: 'var(--status-danger-bg, rgba(239, 68, 68, 0.15))', color: 'var(--status-danger-text, #F87171)', borderRadius: '6px', fontSize: '0.8rem' }}>
                    {modalError}
                  </div>
                )}

                <div style={{ padding: '0.85rem', backgroundColor: 'var(--bg-muted)', borderRadius: '8px', border: '1px solid var(--border-subtle)' }}>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Claim Details</div>
                  <div style={{ fontWeight: 700, color: 'var(--text-primary)', marginTop: '0.2rem' }}>
                    Order #{reviewingItem.order_id} &bull; {reviewingItem.product_name}
                  </div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 800, color: 'var(--color-primary-dark)', marginTop: '0.3rem' }}>
                    Claim Amount: {formatPrice(reviewingItem.amount)}
                  </div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                    Customer Reason: &ldquo;{reviewingItem.reason}&rdquo;
                  </div>
                </div>

                <div className="seller-form-group">
                  <label htmlFor={statusSelectId} className="seller-form-label">Decision Status *</label>
                  <select
                    id={statusSelectId}
                    className="seller-form-select"
                    value={targetStatus}
                    onChange={(e) => setTargetStatus(e.target.value as 'APPROVED' | 'REJECTED')}
                  >
                    <option value="APPROVED">Approve Refund (not yet transferred)</option>
                    <option value="REJECTED">Reject Refund</option>
                  </select>
                </div>

                <div className="seller-form-group">
                  <label htmlFor={notesTextareaId} className="seller-form-label">Internal &amp; Audit Notes</label>
                  <textarea
                    id={notesTextareaId}
                    className="seller-form-textarea"
                    placeholder="Enter approval details or reason for decline..."
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                  />
                </div>

                <p style={{ fontSize: '0.74rem', color: 'var(--text-muted)', lineHeight: 1.4 }}>
                  Approval records a decision only. A payment gateway must confirm settlement before the refund can be marked processed.
                </p>
              </div>

              <div className="seller-modal-footer">
                <button
                  type="button"
                  className="seller-btn-secondary"
                  onClick={() => setReviewingItem(null)}
                  disabled={isSubmitting}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="seller-btn-primary"
                  disabled={isSubmitting}
                >
                  {isSubmitting ? 'Saving...' : 'Update Refund'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
