import { useEffect, useState } from 'react'
import type { OrderResponse } from '../../types/order'
import * as adminService from '../../services/adminService'

const PAGE_SIZE = 20

function formatDate(value: string): string {
  const parsed = new Date(value)
  return Number.isNaN(parsed.getTime()) ? '—' : parsed.toLocaleString()
}

function formatMoney(value: number): string {
  return new Intl.NumberFormat(undefined, { style: 'currency', currency: 'INR' }).format(value)
}

export function AdminOrdersTab() {
  const [orders, setOrders] = useState<OrderResponse[]>([])
  const [total, setTotal] = useState(0)
  const [status, setStatus] = useState('ALL')
  const [paymentStatus, setPaymentStatus] = useState('ALL')
  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [page, setPage] = useState(1)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedOrder, setSelectedOrder] = useState<OrderResponse | null>(null)
  const [refreshVersion, setRefreshVersion] = useState(0)

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(search.trim())
      setPage(1)
    }, 300)
    return () => clearTimeout(timer)
  }, [search])

  useEffect(() => {
    let active = true
    adminService
      .getAdminOrders(
        PAGE_SIZE,
        (page - 1) * PAGE_SIZE,
        undefined,
        status,
        debouncedSearch,
        paymentStatus,
        startDate || undefined,
        endDate || undefined
      )
      .then((response) => {
        if (active) {
          setOrders(response.orders)
          setTotal(response.total)
          setError(null)
          setIsLoading(false)
        }
      })
      .catch((cause) => {
        if (active) {
          setError(cause instanceof Error ? cause.message : 'Could not load orders.')
          setOrders([])
          setIsLoading(false)
        }
      })
    return () => {
      active = false
    }
  }, [page, status, paymentStatus, debouncedSearch, startDate, endDate, refreshVersion])

  const updateFilter = (update: () => void) => {
    setPage(1)
    setIsLoading(true)
    setError(null)
    update()
  }

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  return (
    <>
      <section className="admin-card">
        <div className="admin-toolbar">
          <div className="admin-seller-list-filters">
            <label>
              <span className="admin-seller-visually-hidden">Search orders</span>
              <input
                className="admin-search-input"
                value={search}
                onChange={(event) => updateFilter(() => setSearch(event.target.value))}
                placeholder="Search order number, buyer or email"
                aria-label="Search orders"
              />
            </label>
            <label>
              <span className="admin-seller-visually-hidden">Order status</span>
              <select
                className="admin-search-input"
                value={status}
                onChange={(event) => updateFilter(() => setStatus(event.target.value))}
                aria-label="Filter by order status"
              >
                {['ALL', 'PENDING', 'CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED', 'CANCELLED'].map((item) => (
                  <option value={item} key={item}>{item.replaceAll('_', ' ')}</option>
                ))}
              </select>
            </label>
            <label>
              <span className="admin-seller-visually-hidden">Payment status</span>
              <select
                className="admin-search-input"
                value={paymentStatus}
                onChange={(event) => updateFilter(() => setPaymentStatus(event.target.value))}
                aria-label="Filter by payment status"
              >
                {['ALL', 'PENDING', 'PAID', 'FAILED', 'REFUNDED'].map((item) => (
                  <option value={item} key={item}>{item}</option>
                ))}
              </select>
            </label>
            <label>
              <span className="admin-seller-visually-hidden">Orders from date</span>
              <input
                className="admin-search-input"
                type="date"
                value={startDate}
                max={endDate || undefined}
                onChange={(event) => updateFilter(() => setStartDate(event.target.value))}
                aria-label="Orders from date"
              />
            </label>
            <label>
              <span className="admin-seller-visually-hidden">Orders through date</span>
              <input
                className="admin-search-input"
                type="date"
                value={endDate}
                min={startDate || undefined}
                onChange={(event) => updateFilter(() => setEndDate(event.target.value))}
                aria-label="Orders through date"
              />
            </label>
            {(search || status !== 'ALL' || paymentStatus !== 'ALL' || startDate || endDate) && (
              <button
                type="button"
                className="admin-pagination-btn"
                onClick={() => {
                  setSearch('')
                  setDebouncedSearch('')
                  setStatus('ALL')
                  setPaymentStatus('ALL')
                  setStartDate('')
                  setEndDate('')
                  setPage(1)
                  setIsLoading(true)
                }}
              >
                Clear filters
              </button>
            )}
          </div>
          <span className="admin-pagination-info">{total} orders</span>
        </div>

        {isLoading ? (
          <div className="admin-state-box">Loading marketplace orders…</div>
        ) : error ? (
          <div className="admin-state-box" role="alert">
            <div className="admin-error-title">Failed to load orders</div>
            <div className="admin-state-msg">{error}</div>
            <button type="button" className="admin-btn-retry" onClick={() => {
              setIsLoading(true)
              setRefreshVersion((version) => version + 1)
            }}>
              Retry
            </button>
          </div>
        ) : orders.length === 0 ? (
          <div className="admin-state-box">
            <div className="admin-state-msg">No orders match the selected filters.</div>
          </div>
        ) : (
          <div className="admin-table-container">
            <table className="admin-table">
              <thead>
                <tr><th>Order</th><th>Buyer</th><th>Sellers</th><th>Order status</th><th>Payment</th><th>Total</th><th>Date</th><th>Details</th></tr>
              </thead>
              <tbody>
                {orders.map((order) => (
                  <tr key={order.id}>
                    <td>{order.order_number || `#${order.id}`}</td>
                    <td><div>{order.customer_name}</div><small>{order.customer_email}</small></td>
                    <td>{order.seller_groups.length}</td>
                    <td><span className={`admin-status-pill admin-status-${order.status}`}>{order.status}</span></td>
                    <td><span className={`admin-status-pill admin-status-${order.payment_status}`}>{order.payment_status}</span></td>
                    <td>{formatMoney(order.total_amount)}</td>
                    <td>{formatDate(order.created_at)}</td>
                    <td><button type="button" className="admin-seller-action-btn" onClick={() => setSelectedOrder(order)}>View</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {!isLoading && !error && total > PAGE_SIZE && (
          <div className="admin-pagination">
            <div className="admin-pagination-info">Page {page} of {totalPages}</div>
            <div className="admin-pagination-controls">
              <button type="button" className="admin-pagination-btn" disabled={page <= 1} onClick={() => { setPage(page - 1); setIsLoading(true) }}>Previous</button>
              <button type="button" className="admin-pagination-btn" disabled={page >= totalPages} onClick={() => { setPage(page + 1); setIsLoading(true) }}>Next</button>
            </div>
          </div>
        )}
      </section>

      {selectedOrder && (
        <div className="admin-seller-modal-backdrop" role="presentation" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setSelectedOrder(null)
        }}>
          <section className="admin-seller-modal" role="dialog" aria-modal="true" aria-labelledby="admin-order-detail-title">
            <header className="admin-seller-modal-header">
              <div>
                <p className="admin-seller-modal-eyebrow">Read-only order detail</p>
                <h2 id="admin-order-detail-title">{selectedOrder.order_number || `Order #${selectedOrder.id}`}</h2>
                <p>{formatDate(selectedOrder.created_at)} · {selectedOrder.customer_name} · {selectedOrder.customer_email}</p>
              </div>
              <button type="button" className="admin-seller-modal-close" onClick={() => setSelectedOrder(null)} aria-label="Close order detail">×</button>
            </header>
            <div className="admin-seller-details-grid">
              <div className="admin-seller-detail"><span>Order status</span><strong>{selectedOrder.status}</strong></div>
              <div className="admin-seller-detail"><span>Payment</span><strong>{selectedOrder.payment_status} · {selectedOrder.payment_method}</strong></div>
              <div className="admin-seller-detail admin-seller-detail-wide"><span>Shipping address</span><strong>{selectedOrder.shipping_address}{selectedOrder.shipping_city ? `, ${selectedOrder.shipping_city}` : ''}{selectedOrder.shipping_state ? `, ${selectedOrder.shipping_state}` : ''}{selectedOrder.shipping_pincode ? ` ${selectedOrder.shipping_pincode}` : ''}{selectedOrder.shipping_phone ? ` · ${selectedOrder.shipping_phone}` : ''}</strong></div>
              <div className="admin-seller-detail"><span>Items subtotal</span><strong>{formatMoney(selectedOrder.subtotal)}</strong></div>
              <div className="admin-seller-detail"><span>Shipping / discount</span><strong>{formatMoney(selectedOrder.shipping_fee)} / {formatMoney(selectedOrder.discount_amount)}</strong></div>
              <div className="admin-seller-detail"><span>Order total</span><strong>{formatMoney(selectedOrder.total_amount)}</strong></div>
            </div>
            {selectedOrder.seller_groups.map((group) => (
              <section className="admin-seller-orders" key={group.seller_id}>
                <div className="admin-seller-orders-heading">
                  <h3>{group.store_name} · Seller #{group.seller_id}</h3>
                  <span>{group.fulfillment_status} · {formatMoney(group.group_subtotal)}</span>
                </div>
                <div className="admin-table-container">
                  <table className="admin-table">
                    <thead><tr><th>Product</th><th>Qty</th><th>Unit price</th><th>Subtotal</th><th>Fulfillment / tracking</th></tr></thead>
                    <tbody>{group.items.map((item) => (
                      <tr key={item.id}>
                        <td>{item.product_name}{item.variant_title ? ` · ${item.variant_title}` : ''}</td>
                        <td>{item.quantity}</td>
                        <td>{formatMoney(item.price_at_purchase)}</td>
                        <td>{formatMoney(item.subtotal)}</td>
                        <td>{item.fulfillment_status}{item.tracking_number ? ` · ${item.tracking_number}` : ''}{item.return_status ? ` · Return: ${item.return_status}` : ''}</td>
                      </tr>
                    ))}</tbody>
                  </table>
                </div>
              </section>
            ))}
            <footer className="admin-seller-modal-footer">
              <button type="button" className="admin-pagination-btn" onClick={() => setSelectedOrder(null)}>Close</button>
            </footer>
          </section>
        </div>
      )}
    </>
  )
}
