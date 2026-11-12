import { useEffect, useState } from 'react'
import { API_BASE_URL } from '../../constants/auth'
import { getToken } from '../../services/authService'
import { formatPrice } from '../../utils/currency'

interface AdminReturnRecord {
  id: number
  order_id: number
  order_number: string | null
  order_item_id: number
  product_name: string
  quantity: number
  request_type: string
  reason: string
  status: string
  seller_notes?: string | null
  buyer_name?: string | null
  buyer_email?: string | null
  seller_id?: number | null
  seller_name?: string | null
  refund_amount?: number | null
  refund_status?: string | null
  pickup_status: string
  tracking_events: { status: string; description: string; location?: string | null; created_at?: string | null }[]
  created_at?: string | null
}

interface AdminRefundRecord {
  id: number
  order_id: number
  order_number: string | null
  order_item_id: number
  product_name: string
  buyer_name?: string | null
  buyer_email?: string | null
  seller_id?: number | null
  seller_name?: string | null
  amount: number
  reason: string
  status: string
  notes?: string | null
  created_at?: string | null
}

const PAGE_SIZE = 20
const RETURN_STATUSES = ['ALL', 'PENDING', 'ACCEPTED', 'REJECTED', 'PICKUP_IN_PROGRESS', 'RECEIVED', 'INSPECTION', 'APPROVED', 'COMPLETED', 'CANCELLED']
const REFUND_STATUSES = ['ALL', 'REQUESTED', 'APPROVED', 'PROCESSED', 'REJECTED']

function formatDate(value?: string | null): string {
  if (!value) return '—'
  const parsed = new Date(value)
  return Number.isNaN(parsed.getTime()) ? '—' : parsed.toLocaleString()
}

async function fetchAdminList<T>(path: string): Promise<{ total: number; records: T[] }> {
  const token = getToken()
  if (!token) throw new Error('Administrator session is required.')
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  const data = await response.json().catch(() => null) as {
    detail?: string
    total?: number
    returns?: T[]
    refunds?: T[]
  } | null
  if (!response.ok) throw new Error(data?.detail || `Request failed (${response.status})`)
  return {
    total: data?.total ?? 0,
    records: (data?.returns || data?.refunds || []) as T[],
  }
}

export function AdminReturnsTab() {
  const [view, setView] = useState<'returns' | 'refunds'>('returns')
  const [status, setStatus] = useState('ALL')
  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [page, setPage] = useState(1)
  const [returns, setReturns] = useState<AdminReturnRecord[]>([])
  const [refunds, setRefunds] = useState<AdminRefundRecord[]>([])
  const [total, setTotal] = useState(0)
  const [selectedReturn, setSelectedReturn] = useState<AdminReturnRecord | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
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
    const params = new URLSearchParams({
      status,
      search: debouncedSearch,
      limit: String(PAGE_SIZE),
      offset: String((page - 1) * PAGE_SIZE),
    })
    if (startDate) params.set('start_date', startDate)
    if (endDate) params.set('end_date', endDate)
    const resource = view === 'returns' ? 'returns' : 'refunds'
    fetchAdminList<AdminReturnRecord | AdminRefundRecord>(`/api/admin/${resource}?${params.toString()}`)
      .then((result) => {
        if (!active) return
        setTotal(result.total)
        if (view === 'returns') setReturns(result.records as AdminReturnRecord[])
        else setRefunds(result.records as AdminRefundRecord[])
        setError(null)
        setIsLoading(false)
      })
      .catch((cause: unknown) => {
        if (!active) return
        setError(cause instanceof Error ? cause.message : `Could not load ${resource}.`)
        setIsLoading(false)
      })
    return () => {
      active = false
    }
  }, [view, status, debouncedSearch, startDate, endDate, page, refreshVersion])

  const changeFilter = (update: () => void) => {
    setPage(1)
    setIsLoading(true)
    update()
  }

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  return (
    <>
      <section className="admin-card">
        <div className="admin-filter-tabs" role="tablist" aria-label="Return and refund records">
          <button type="button" className={`admin-tab-btn ${view === 'returns' ? 'is-active' : ''}`} onClick={() => changeFilter(() => { setView('returns'); setStatus('ALL') })}>Returns &amp; Exchanges</button>
          <button type="button" className={`admin-tab-btn ${view === 'refunds' ? 'is-active' : ''}`} onClick={() => changeFilter(() => { setView('refunds'); setStatus('ALL') })}>Refund Requests</button>
        </div>
        <p className="admin-card-subtitle">
          Read-only oversight. Refund request statuses do not prove money was transferred; no payment gateway is connected.
        </p>
        <div className="admin-seller-list-filters">
          <label>
            <span className="admin-seller-visually-hidden">Search records</span>
            <input className="admin-search-input" value={search} onChange={(event) => changeFilter(() => setSearch(event.target.value))} placeholder="Search ID, order, product, buyer" aria-label="Search return and refund records" />
          </label>
          <label>
            <span className="admin-seller-visually-hidden">Filter by status</span>
            <select className="admin-search-input" value={status} onChange={(event) => changeFilter(() => setStatus(event.target.value))} aria-label="Filter by status">
              {(view === 'returns' ? RETURN_STATUSES : REFUND_STATUSES).map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}
            </select>
          </label>
          <label>
            <span className="admin-seller-visually-hidden">From date</span>
            <input className="admin-search-input" type="date" value={startDate} max={endDate || undefined} onChange={(event) => changeFilter(() => setStartDate(event.target.value))} aria-label="From date" />
          </label>
          <label>
            <span className="admin-seller-visually-hidden">Through date</span>
            <input className="admin-search-input" type="date" value={endDate} min={startDate || undefined} onChange={(event) => changeFilter(() => setEndDate(event.target.value))} aria-label="Through date" />
          </label>
          <span className="admin-pagination-info">{total} records</span>
        </div>
        {isLoading ? (
          <div className="admin-state-box">Loading {view} records…</div>
        ) : error ? (
          <div className="admin-state-box" role="alert">
            <div className="admin-error-title">Could not load {view}</div>
            <div className="admin-state-msg">{error}</div>
            <button type="button" className="admin-btn-retry" onClick={() => { setIsLoading(true); setRefreshVersion((v) => v + 1) }}>Retry</button>
          </div>
        ) : view === 'returns' ? returns.length === 0 ? (
          <div className="admin-state-box">No return or exchange requests match these filters.</div>
        ) : (
          <div className="admin-table-container">
            <table className="admin-table">
              <thead><tr><th>Request</th><th>Order / product</th><th>Buyer</th><th>Seller</th><th>Reason</th><th>Status</th><th>Refund</th><th>Date</th><th>Details</th></tr></thead>
              <tbody>{returns.map((item) => (
                <tr key={item.id}>
                  <td>#{item.id} · {item.request_type}</td>
                  <td>{item.order_number || `#${item.order_id}`}<br />{item.product_name} × {item.quantity}</td>
                  <td>{item.buyer_name}<br /><small>{item.buyer_email}</small></td>
                  <td>{item.seller_name || `Seller #${item.seller_id}`}</td>
                  <td>{item.reason}</td>
                  <td><span className={`admin-status-pill admin-status-${item.status}`}>{item.status}</span></td>
                  <td>{item.refund_status ? `${item.refund_status}${item.refund_amount == null ? '' : ` · ${formatPrice(item.refund_amount)}`}` : '—'}</td>
                  <td>{formatDate(item.created_at)}</td>
                  <td><button type="button" className="admin-seller-action-btn" onClick={() => setSelectedReturn(item)}>View</button></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        ) : refunds.length === 0 ? (
          <div className="admin-state-box">No refund requests match these filters.</div>
        ) : (
          <div className="admin-table-container">
            <table className="admin-table">
              <thead><tr><th>Refund</th><th>Order / product</th><th>Buyer</th><th>Seller</th><th>Reason</th><th>Amount</th><th>Status</th><th>Date</th></tr></thead>
              <tbody>{refunds.map((item) => (
                <tr key={item.id}>
                  <td>#{item.id}</td>
                  <td>{item.order_number || `#${item.order_id}`}<br />{item.product_name}</td>
                  <td>{item.buyer_name}<br /><small>{item.buyer_email}</small></td>
                  <td>{item.seller_name || `Seller #${item.seller_id}`}</td>
                  <td>{item.reason}</td>
                  <td>{formatPrice(item.amount)}</td>
                  <td><span className={`admin-status-pill admin-status-${item.status}`}>{item.status}</span></td>
                  <td>{formatDate(item.created_at)}</td>
                </tr>
              ))}</tbody>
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
      {selectedReturn && (
        <div className="admin-seller-modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setSelectedReturn(null) }}>
          <section className="admin-seller-modal" role="dialog" aria-modal="true" aria-labelledby="admin-return-title">
            <header className="admin-seller-modal-header">
              <div><p className="admin-seller-modal-eyebrow">Read-only case</p><h2 id="admin-return-title">Return #{selectedReturn.id} · {selectedReturn.request_type}</h2><p>{selectedReturn.order_number || `Order #${selectedReturn.order_id}`} · {formatDate(selectedReturn.created_at)}</p></div>
              <button type="button" className="admin-seller-modal-close" onClick={() => setSelectedReturn(null)} aria-label="Close return details">×</button>
            </header>
            <div className="admin-seller-details-grid">
              <div className="admin-seller-detail"><span>Product / quantity</span><strong>{selectedReturn.product_name} × {selectedReturn.quantity}</strong></div>
              <div className="admin-seller-detail"><span>Status / pickup</span><strong>{selectedReturn.status} / {selectedReturn.pickup_status}</strong></div>
              <div className="admin-seller-detail"><span>Buyer</span><strong>{selectedReturn.buyer_name} · {selectedReturn.buyer_email}</strong></div>
              <div className="admin-seller-detail"><span>Seller</span><strong>{selectedReturn.seller_name || `Seller #${selectedReturn.seller_id}`}</strong></div>
              <div className="admin-seller-detail admin-seller-detail-wide"><span>Reason</span><strong>{selectedReturn.reason}</strong></div>
              {selectedReturn.seller_notes && <div className="admin-seller-detail admin-seller-detail-wide"><span>Seller notes</span><strong>{selectedReturn.seller_notes}</strong></div>}
            </div>
            <h3>Tracking history</h3>
            {selectedReturn.tracking_events.length ? selectedReturn.tracking_events.map((event, index) => (
              <div className="admin-dashboard-distribution-row" key={`${event.created_at}-${index}`}>
                <span>{event.status} · {event.description}{event.location ? ` · ${event.location}` : ''}</span><small>{formatDate(event.created_at)}</small>
              </div>
            )) : <p className="admin-state-msg">No tracking events recorded.</p>}
            <footer className="admin-seller-modal-footer"><button type="button" className="admin-pagination-btn" onClick={() => setSelectedReturn(null)}>Close</button></footer>
          </section>
        </div>
      )}
    </>
  )
}
