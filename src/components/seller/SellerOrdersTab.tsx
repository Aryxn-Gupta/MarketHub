import { useState, useId, useMemo } from 'react'
import type {
  SellerOrderItem,
  FulfillmentStatus,
  FulfillmentUpdatePayload,
} from '../../types/seller'
import { SellerNotification } from './SellerNotification'
import { useAutoDismissNotification } from './useAutoDismissNotification'
import { formatPrice } from '../../utils/currency'

interface SellerOrdersTabProps {
  orders: SellerOrderItem[]
  isLoading: boolean
  error: string | null
  onUpdateFulfillment: (orderItemId: number, payload: FulfillmentUpdatePayload) => Promise<void>
}

export function SellerOrdersTab({
  orders,
  isLoading,
  error,
  onUpdateFulfillment,
}: SellerOrdersTabProps) {
  const [statusFilter, setStatusFilter] = useState<string>('ALL')
  const [searchTerm, setSearchTerm] = useState('')
  const [currentPage, setCurrentPage] = useState(1)
  const pageSize = 10
  const [updatingItem, setUpdatingItem] = useState<SellerOrderItem | null>(null)
  const { notification, showSuccess, showError, clearNotification } = useAutoDismissNotification(3000)

  // Modal form states
  const [targetStatus, setTargetStatus] = useState<FulfillmentStatus>('PROCESSING')
  const [trackingNumber, setTrackingNumber] = useState('')
  const [carrierName, setCarrierName] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [modalError, setModalError] = useState<string | null>(null)

  // Accessible unique IDs for form elements
  const statusSelectId = useId()
  const trackingInputId = useId()
  const carrierInputId = useId()

  const handleOpenUpdateModal = (item: SellerOrderItem) => {
    setUpdatingItem(item)
    // Suggest logical next progression
    if (item.fulfillment_status === 'PENDING') setTargetStatus('PROCESSING')
    else if (item.fulfillment_status === 'PROCESSING') setTargetStatus('READY_TO_SHIP')
    else if (item.fulfillment_status === 'READY_TO_SHIP') setTargetStatus('SHIPPED')
    else if (item.fulfillment_status === 'SHIPPED') setTargetStatus('DELIVERED')
    else setTargetStatus(item.fulfillment_status)

    setTrackingNumber(item.tracking_number || '')
    setCarrierName(item.carrier_name || '')
    setModalError(null)
  }

  const handleFulfillmentSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!updatingItem) return
    setModalError(null)
    setIsSubmitting(true)

    try {
      await onUpdateFulfillment(updatingItem.id, {
        fulfillment_status: targetStatus,
        tracking_number: trackingNumber.trim() || undefined,
        carrier_name: carrierName.trim() || undefined,
      })
      showSuccess(`Order #${updatingItem.order_id} status updated to ${targetStatus}.`)
      setUpdatingItem(null)
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Could not update order status.'
      setModalError(msg)
      showError(msg)
    } finally {
      setIsSubmitting(false)
    }
  }

  const filteredOrders = useMemo(() => {
    return orders.filter((o) => {
      if (statusFilter !== 'ALL' && o.fulfillment_status !== statusFilter) return false
      if (searchTerm.trim()) {
        const q = searchTerm.toLowerCase()
        const matchCustomer = o.customer_name.toLowerCase().includes(q)
        const matchEmail = o.customer_email.toLowerCase().includes(q)
        const matchProd = o.product_name.toLowerCase().includes(q)
        const matchOrder = String(o.order_id).includes(q)
        if (!matchCustomer && !matchEmail && !matchProd && !matchOrder) return false
      }
      return true
    })
  }, [orders, statusFilter, searchTerm])

  const totalPages = Math.ceil(filteredOrders.length / pageSize) || 1
  const pagedOrders = useMemo(() => {
    const startIndex = (currentPage - 1) * pageSize
    return filteredOrders.slice(startIndex, startIndex + pageSize)
  }, [filteredOrders, currentPage, pageSize])

  // Permitted options based on workflow
  const getAvailableStatuses = (current: FulfillmentStatus): FulfillmentStatus[] => {
    switch (current) {
      case 'PENDING':
        return ['PROCESSING', 'CANCELLED']
      case 'PROCESSING':
        return ['READY_TO_SHIP', 'SHIPPED', 'CANCELLED']
      case 'READY_TO_SHIP':
        return ['SHIPPED', 'CANCELLED']
      case 'SHIPPED':
        return ['DELIVERED']
      default:
        return []
    }
  }

  return (
    <div className="seller-orders">
      <SellerNotification
        message={notification?.message}
        type={notification?.type}
        onClose={clearNotification}
      />
      <div className="seller-card">
        {/* Filter Bar */}
        <div className="seller-filter-bar">
          <div className="seller-search-box">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#8D9088" strokeWidth="2">
              <circle cx="11" cy="11" r="8" />
              <path d="m21 21-4.3-4.3" />
            </svg>
            <input
              type="text"
              placeholder="Search by order ID, customer name, email, product..."
              value={searchTerm}
              onChange={(e) => {
                setSearchTerm(e.target.value)
                setCurrentPage(1)
              }}
            />
          </div>

          <div className="seller-filter-tabs">
            {['ALL', 'PENDING', 'PROCESSING', 'READY_TO_SHIP', 'SHIPPED', 'DELIVERED', 'CANCELLED'].map((st) => (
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

        {/* Orders Table */}
        {isLoading ? (
          <div className="seller-loading-state">
            <div className="seller-spinner" />
            <p>Loading merchant orders...</p>
          </div>
        ) : error ? (
          <div className="seller-empty-state">
            <p style={{ color: 'var(--status-danger-text, #EF4444)' }}>{error}</p>
          </div>
        ) : filteredOrders.length === 0 ? (
          <div className="seller-empty-state">
            <svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="#8D9088" strokeWidth="1.5">
              <circle cx="8" cy="21" r="1" />
              <circle cx="19" cy="21" r="1" />
              <path d="M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12" />
            </svg>
            <h3>No orders found</h3>
            <p>
              {orders.length === 0
                ? 'Your boutique has not received any customer orders yet.'
                : 'No orders match your filter criteria.'}
            </p>
          </div>
        ) : (
          <>
            <div className="seller-table-container">
            <table className="seller-table">
              <thead>
                <tr>
                  <th>Order #</th>
                  <th>Product Item</th>
                  <th>Customer &amp; Shipping</th>
                  <th>Item Total</th>
                  <th>Payment</th>
                  <th>Fulfillment Status</th>
                  <th style={{ textAlign: 'right' }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {pagedOrders.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <div style={{ fontWeight: 700, color: 'var(--text-primary)' }}>Order #{item.order_id}</div>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                        Item #{item.id} &bull; {item.order_date ? new Date(item.order_date).toLocaleDateString() : '—'}
                      </div>
                    </td>
                    <td>
                      <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{item.product_name}</div>
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                        Qty: {item.quantity} &times; {formatPrice(item.price_at_purchase)}
                      </div>
                    </td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{item.customer_name}</div>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{item.customer_email}</div>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', maxWidth: '240px', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                        {item.shipping_address}
                      </div>
                    </td>
                    <td style={{ fontWeight: 700, color: 'var(--color-primary-dark)' }}>
                      {formatPrice(item.total_item_price)}
                    </td>
                    <td>
                      <span className={`status-pill ${item.payment_status === 'PAID' ? 'success' : 'warning'}`}>
                        {item.payment_status}
                      </span>
                    </td>
                    <td>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                        <span
                          className={`status-pill ${
                            item.fulfillment_status === 'DELIVERED'
                              ? 'success'
                              : item.fulfillment_status === 'SHIPPED'
                              ? 'info'
                              : item.fulfillment_status === 'CANCELLED'
                              ? 'danger'
                              : 'warning'
                          }`}
                        >
                          {item.fulfillment_status}
                        </span>
                        {item.tracking_number && (
                          <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                            Trk: {item.tracking_number}
                          </span>
                        )}
                      </div>
                    </td>
                    <td style={{ textAlign: 'right' }}>
                      {item.fulfillment_status !== 'DELIVERED' && item.fulfillment_status !== 'CANCELLED' ? (
                        <button
                          type="button"
                          className="seller-btn-primary seller-btn-sm"
                          onClick={() => handleOpenUpdateModal(item)}
                        >
                          Update Status
                        </button>
                      ) : (
                        <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Completed</span>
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
                {Math.min(currentPage * pageSize, filteredOrders.length)} of {filteredOrders.length} orders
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

      {/* Update Fulfillment Modal */}
      {updatingItem && (
        <div className="seller-modal-overlay">
          <div className="seller-modal-dialog">
            <div className="seller-modal-header">
              <h3 className="seller-modal-title">Update Order #{updatingItem.order_id}</h3>
              <button
                type="button"
                className="seller-modal-close"
                onClick={() => setUpdatingItem(null)}
              >
                &times;
              </button>
            </div>

            <form onSubmit={handleFulfillmentSubmit}>
              <div className="seller-modal-body">
                {modalError && (
                  <div style={{ padding: '0.6rem 0.8rem', backgroundColor: 'var(--status-danger-bg, rgba(239, 68, 68, 0.15))', color: 'var(--status-danger-text, #F87171)', borderRadius: '6px', fontSize: '0.8rem' }}>
                    {modalError}
                  </div>
                )}

                <div style={{ padding: '0.85rem', backgroundColor: 'var(--bg-muted)', borderRadius: '8px', border: '1px solid var(--border-subtle)' }}>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Item to fulfill</div>
                  <div style={{ fontWeight: 700, color: 'var(--text-primary)', marginTop: '0.2rem' }}>{updatingItem.product_name} (Qty: {updatingItem.quantity})</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                    Ship to: {updatingItem.customer_name} &bull; {updatingItem.shipping_address}
                  </div>
                </div>

                <div className="seller-form-group">
                  <label htmlFor={statusSelectId} className="seller-form-label">New Fulfillment Status *</label>
                  <select
                    id={statusSelectId}
                    className="seller-form-select"
                    value={targetStatus}
                    onChange={(e) => setTargetStatus(e.target.value as FulfillmentStatus)}
                  >
                    {getAvailableStatuses(updatingItem.fulfillment_status).map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                </div>

                {targetStatus === 'SHIPPED' && (
                  <>
                    <div className="seller-form-group">
                      <label htmlFor={carrierInputId} className="seller-form-label">Carrier / Courier Name</label>
                      <input
                        id={carrierInputId}
                        type="text"
                        className="seller-form-input"
                        placeholder="e.g. Blue Dart, FedEx, Delhivery"
                        value={carrierName}
                        onChange={(e) => setCarrierName(e.target.value)}
                      />
                    </div>
                    <div className="seller-form-group">
                      <label htmlFor={trackingInputId} className="seller-form-label">Tracking / Consignment Number</label>
                      <input
                        id={trackingInputId}
                        type="text"
                        className="seller-form-input"
                        placeholder="e.g. FEDEX-948204820"
                        value={trackingNumber}
                        onChange={(e) => setTrackingNumber(e.target.value)}
                      />
                    </div>
                  </>
                )}
              </div>

              <div className="seller-modal-footer">
                <button
                  type="button"
                  className="seller-btn-secondary"
                  onClick={() => setUpdatingItem(null)}
                  disabled={isSubmitting}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="seller-btn-primary"
                  disabled={isSubmitting}
                >
                  {isSubmitting ? 'Updating...' : 'Confirm Update'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
