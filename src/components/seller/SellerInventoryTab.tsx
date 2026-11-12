import { useState, useId, useMemo } from 'react'
import type {
  InventoryItem,
  InventoryAdjustmentItem,
  InventoryAdjustmentPayload,
} from '../../types/seller'
import { SellerNotification } from './SellerNotification'
import { useAutoDismissNotification } from './useAutoDismissNotification'
import { formatPrice } from '../../utils/currency'

interface SellerInventoryTabProps {
  inventory: InventoryItem[]
  adjustments: InventoryAdjustmentItem[]
  isLoading: boolean
  error: string | null
  onAdjustStock: (productId: number, payload: InventoryAdjustmentPayload) => Promise<void>
}

export function SellerInventoryTab({
  inventory,
  adjustments,
  isLoading,
  error,
  onAdjustStock,
}: SellerInventoryTabProps) {
  const [searchTerm, setSearchTerm] = useState('')
  const [filterMode, setFilterMode] = useState<'ALL' | 'LOW_STOCK' | 'OUT_OF_STOCK'>('ALL')
  const [currentPage, setCurrentPage] = useState(1)
  const pageSize = 10
  const [adjustingItem, setAdjustingItem] = useState<InventoryItem | null>(null)
  const [isViewingHistory, setIsViewingHistory] = useState(false)
  const [historyPage, setHistoryPage] = useState(1)
  const historyPageSize = 8
  const { notification, showSuccess, showError, clearNotification } = useAutoDismissNotification(3000)

  // Adjustment modal form states
  const [adjustType, setAdjustType] = useState<'ADD' | 'REMOVE'>('ADD')
  const [adjustQty, setAdjustQty] = useState('5')
  const [adjustReason, setAdjustReason] = useState('RESTOCK')
  const [adjustNotes, setAdjustNotes] = useState('')
  const [modalError, setModalError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  // Accessible unique IDs for form elements
  const qtyInputId = useId()
  const reasonSelectId = useId()
  const notesTextareaId = useId()

  const handleOpenAdjust = (item: InventoryItem) => {
    setAdjustingItem(item)
    setAdjustType('ADD')
    setAdjustQty('5')
    setAdjustReason('RESTOCK')
    setAdjustNotes('')
    setModalError(null)
  }

  const handleAdjustSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!adjustingItem) return
    setModalError(null)

    const parsedQty = parseInt(adjustQty, 10)
    if (isNaN(parsedQty) || parsedQty <= 0) {
      setModalError('Please enter a valid quantity greater than 0.')
      return
    }

    if (adjustingItem.has_variants) {
      setModalError('This product uses variant inventory. Please adjust stock on individual variants via the Products tab.')
      return
    }

    const delta = adjustType === 'ADD' ? parsedQty : -parsedQty
    const calculatedNewStock = adjustingItem.stock_quantity + delta

    if (calculatedNewStock < 0) {
      setModalError(
        `Cannot deduct ${parsedQty} items. Current stock is ${adjustingItem.stock_quantity}. Negative stock is prohibited.`
      )
      return
    }

    setIsSubmitting(true)
    try {
      await onAdjustStock(adjustingItem.id, {
        change_quantity: delta,
        reason: adjustReason,
        notes: adjustNotes.trim() || undefined,
      })
      showSuccess(`Stock adjusted by ${delta > 0 ? `+${delta}` : delta} units for "${adjustingItem.name}".`)
      setAdjustingItem(null)
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Stock adjustment failed.'
      setModalError(msg)
      showError(msg)
    } finally {
      setIsSubmitting(false)
    }
  }

  // Summary counts
  const totalItems = inventory.length
  const lowStockItems = inventory.filter((i) => i.is_low_stock).length
  const outOfStockItems = inventory.filter((i) => i.is_out_of_stock).length
  
  // Filtered list
  const filteredList = useMemo(() => {
    return inventory.filter((item) => {
      if (filterMode === 'LOW_STOCK' && !item.is_low_stock) return false
      if (filterMode === 'OUT_OF_STOCK' && !item.is_out_of_stock) return false
      if (searchTerm.trim()) {
        const q = searchTerm.toLowerCase()
        const matchName = item.name.toLowerCase().includes(q)
        const matchSku = item.sku.toLowerCase().includes(q)
        if (!matchName && !matchSku) return false
      }
      return true
    })
  }, [inventory, filterMode, searchTerm])

  const totalPages = Math.ceil(filteredList.length / pageSize) || 1
  const pagedInventory = useMemo(() => {
    const startIndex = (currentPage - 1) * pageSize
    return filteredList.slice(startIndex, startIndex + pageSize)
  }, [filteredList, currentPage, pageSize])

  const historyTotalPages = Math.ceil(adjustments.length / historyPageSize) || 1
  const pagedAdjustments = useMemo(() => {
    const startIndex = (historyPage - 1) * historyPageSize
    return adjustments.slice(startIndex, startIndex + historyPageSize)
  }, [adjustments, historyPage, historyPageSize])

  return (
    <div className="seller-inventory">
      <SellerNotification
        message={notification?.message}
        type={notification?.type}
        onClose={clearNotification}
      />
      {/* Action / Filter Bar */}
      <div className="seller-card">
        <div className="seller-filter-bar">
          <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
            <div className="seller-search-box">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#8D9088" strokeWidth="2">
                <circle cx="11" cy="11" r="8" />
                <path d="m21 21-4.3-4.3" />
              </svg>
              <input
                type="text"
                placeholder="Search inventory by title or SKU..."
                value={searchTerm}
                onChange={(e) => {
                  setSearchTerm(e.target.value)
                  setCurrentPage(1)
                }}
              />
            </div>

            <div className="seller-filter-tabs">
              <button
                type="button"
                className={`seller-filter-tab ${filterMode === 'ALL' ? 'is-active' : ''}`}
                onClick={() => {
                  setFilterMode('ALL')
                  setCurrentPage(1)
                }}
              >
                All Items ({totalItems})
              </button>
              <button
                type="button"
                className={`seller-filter-tab ${filterMode === 'LOW_STOCK' ? 'is-active' : ''}`}
                onClick={() => {
                  setFilterMode('LOW_STOCK')
                  setCurrentPage(1)
                }}
              >
                Low Stock ({lowStockItems})
              </button>
              <button
                type="button"
                className={`seller-filter-tab ${filterMode === 'OUT_OF_STOCK' ? 'is-active' : ''}`}
                onClick={() => {
                  setFilterMode('OUT_OF_STOCK')
                  setCurrentPage(1)
                }}
              >
                Out of Stock ({outOfStockItems})
              </button>
            </div>
          </div>

          <button
            type="button"
            className="seller-btn-secondary"
            onClick={() => {
              setIsViewingHistory(true)
              setHistoryPage(1)
            }}
          >
            Stock Change History ({adjustments.length})
          </button>
        </div>

        {/* Inventory Table */}
        {isLoading ? (
          <div className="seller-loading-state">
            <div className="seller-spinner" />
            <p>Loading inventory levels...</p>
          </div>
        ) : error ? (
          <div className="seller-empty-state">
            <p style={{ color: 'var(--status-danger-text, #EF4444)' }}>{error}</p>
          </div>
        ) : filteredList.length === 0 ? (
          <div className="seller-empty-state">
            <p>No inventory records match your criteria.</p>
          </div>
        ) : (
          <>
            <div className="seller-table-container">
            <table className="seller-table">
              <thead>
                <tr>
                  <th>Product</th>
                  <th>SKU</th>
                  <th>Category</th>
                  <th>Unit Price</th>
                  <th>Current Stock</th>
                  <th>Alert Status</th>
                  <th style={{ textAlign: 'right' }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {pagedInventory.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{item.name}</div>
                      {Boolean(item.has_variants) && (
                        <span className="status-pill neutral" style={{ fontSize: '0.68rem', padding: '0.1rem 0.4rem', marginTop: '0.2rem', display: 'inline-block' }}>
                          {item.variants_count ? `${item.variants_count} variants` : 'Has variants'}
                        </span>
                      )}
                    </td>
                    <td style={{ color: 'var(--text-muted)', fontSize: '0.78rem' }}>{item.sku}</td>
                    <td style={{ color: 'var(--text-secondary)' }}>{item.category_name || 'N/A'}</td>
                    <td style={{ color: 'var(--color-primary-dark)', fontWeight: 600 }}>{formatPrice(item.price)}</td>
                    <td style={{ fontWeight: 800, fontSize: '0.92rem' }}>{item.stock_quantity}</td>
                    <td>
                      {item.is_out_of_stock ? (
                        <span className="status-pill danger">Out of Stock</span>
                      ) : item.is_low_stock ? (
                        <span className="status-pill warning">Low Stock</span>
                      ) : (
                        <span className="status-pill success">Healthy</span>
                      )}
                    </td>
                    <td style={{ textAlign: 'right' }}>
                      <button
                        type="button"
                        className="seller-btn-primary seller-btn-sm"
                        onClick={() => handleOpenAdjust(item)}
                      >
                        Adjust Stock
                      </button>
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
                {Math.min(currentPage * pageSize, filteredList.length)} of {filteredList.length} items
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

      {/* Adjust Stock Modal */}
      {adjustingItem && (
        <div className="seller-modal-overlay">
          <div className="seller-modal-dialog">
            <div className="seller-modal-header">
              <h3 className="seller-modal-title">Adjust Stock: {adjustingItem.name}</h3>
              <button
                type="button"
                className="seller-modal-close"
                onClick={() => setAdjustingItem(null)}
              >
                &times;
              </button>
            </div>

            <form onSubmit={handleAdjustSubmit}>
              <div className="seller-modal-body">
                {modalError && (
                  <div style={{ padding: '0.6rem 0.8rem', backgroundColor: 'var(--status-danger-bg, rgba(239, 68, 68, 0.15))', color: 'var(--status-danger-text, #F87171)', borderRadius: '6px', fontSize: '0.8rem' }}>
                    {modalError}
                  </div>
                )}

                {adjustingItem.has_variants && (
                  <div style={{ padding: '0.75rem', backgroundColor: 'var(--bg-surface-hover, #F8F9FA)', border: '1px solid var(--border-subtle, rgba(0,0,0,0.1))', borderRadius: '6px', color: 'var(--text-secondary)', fontSize: '0.8rem' }}>
                    This product uses SKU variant inventory. Total stock ({adjustingItem.stock_quantity}) is synced automatically from its active variants. To modify variant stocks, please use the Variants action in the Products tab.
                  </div>
                )}

                {/* Current Stock Preview Card */}
                <div style={{ padding: '0.85rem', backgroundColor: 'var(--bg-muted)', borderRadius: '8px', border: '1px solid var(--border-subtle)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>Current Stock</div>
                    <div style={{ fontSize: '1.4rem', fontWeight: 800, color: 'var(--text-primary)' }}>{adjustingItem.stock_quantity} units</div>
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>New Projected Stock</div>
                    <div
                      style={{
                        fontSize: '1.4rem',
                        fontWeight: 800,
                        color:
                          adjustingItem.stock_quantity + (adjustType === 'ADD' ? parseInt(adjustQty || '0', 10) : -parseInt(adjustQty || '0', 10)) < 0
                            ? '#EF4444'
                            : 'var(--color-primary-dark)',
                      }}
                    >
                      {adjustingItem.stock_quantity + (adjustType === 'ADD' ? parseInt(adjustQty || '0', 10) : -parseInt(adjustQty || '0', 10))} units
                    </div>
                  </div>
                </div>

                {/* Operation Toggle */}
                <div className="seller-form-group">
                  <span className="seller-form-label">Adjustment Type</span>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
                    <button
                      type="button"
                      className={`seller-filter-tab ${adjustType === 'ADD' ? 'is-active' : ''}`}
                      onClick={() => {
                        setAdjustType('ADD')
                        setAdjustReason('RESTOCK')
                      }}
                      style={{ padding: '0.6rem', textAlign: 'center' }}
                    >
                      + Add Stock (Restock)
                    </button>
                    <button
                      type="button"
                      className={`seller-filter-tab ${adjustType === 'REMOVE' ? 'is-active' : ''}`}
                      onClick={() => {
                        setAdjustType('REMOVE')
                        setAdjustReason('DAMAGE')
                      }}
                      style={{ padding: '0.6rem', textAlign: 'center' }}
                    >
                      - Deduct Stock (Damage/Shrinkage)
                    </button>
                  </div>
                </div>

                {/* Quantity Input */}
                <div className="seller-form-group">
                  <label htmlFor={qtyInputId} className="seller-form-label">Quantity to {adjustType === 'ADD' ? 'Add' : 'Deduct'} *</label>
                  <input
                    id={qtyInputId}
                    type="number"
                    min="1"
                    className="seller-form-input"
                    value={adjustQty}
                    onChange={(e) => setAdjustQty(e.target.value)}
                    required
                  />
                </div>

                {/* Reason Selection */}
                <div className="seller-form-group">
                  <label htmlFor={reasonSelectId} className="seller-form-label">Reason Code *</label>
                  <select
                    id={reasonSelectId}
                    className="seller-form-select"
                    value={adjustReason}
                    onChange={(e) => setAdjustReason(e.target.value)}
                  >
                    {adjustType === 'ADD' ? (
                      <>
                        <option value="RESTOCK">Supplier Restock / New Delivery</option>
                        <option value="AUDIT_CORRECTION">Inventory Audit Surplus</option>
                        <option value="RETURN_RESTOCK">Customer Return Restocked</option>
                      </>
                    ) : (
                      <>
                        <option value="DAMAGE">Damaged / Defective Stock</option>
                        <option value="EXPIRED">Expired / Obsolete Item</option>
                        <option value="AUDIT_CORRECTION">Inventory Audit Shortage</option>
                        <option value="SHRINKAGE">Lost / Unaccounted Shrinkage</option>
                      </>
                    )}
                  </select>
                </div>

                {/* Audit Notes */}
                <div className="seller-form-group">
                  <label htmlFor={notesTextareaId} className="seller-form-label">Audit Notes (Optional)</label>
                  <textarea
                    id={notesTextareaId}
                    className="seller-form-textarea"
                    placeholder="e.g. Batch #4092 received from artisan workshop..."
                    value={adjustNotes}
                    onChange={(e) => setAdjustNotes(e.target.value)}
                  />
                </div>
              </div>

              <div className="seller-modal-footer">
                <button
                  type="button"
                  className="seller-btn-secondary"
                  onClick={() => setAdjustingItem(null)}
                  disabled={isSubmitting}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="seller-btn-primary"
                  disabled={isSubmitting || Boolean(adjustingItem.has_variants)}
                >
                  {adjustingItem.has_variants ? 'Manage Variants in Products' : isSubmitting ? 'Recording...' : 'Confirm Stock Adjustment'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Stock Change History Modal */}
      {isViewingHistory && (
        <div className="seller-modal-overlay">
          <div className="seller-modal-dialog" style={{ maxWidth: '680px' }}>
            <div className="seller-modal-header">
              <h3 className="seller-modal-title">Inventory Audit Trail</h3>
              <button
                type="button"
                className="seller-modal-close"
                onClick={() => setIsViewingHistory(false)}
              >
                &times;
              </button>
            </div>

            <div className="seller-modal-body" style={{ maxHeight: '60vh', overflowY: 'auto' }}>
              {adjustments.length === 0 ? (
                <div className="seller-empty-state">
                  <p>No inventory adjustments recorded yet.</p>
                </div>
              ) : (
                <>
                  <div className="seller-table-container">
                  <table className="seller-table">
                    <thead>
                      <tr>
                        <th>Product</th>
                        <th>Delta</th>
                        <th>Stock Transition</th>
                        <th>Reason</th>
                        <th>Date</th>
                      </tr>
                    </thead>
                    <tbody>
                      {pagedAdjustments.map((log) => (
                        <tr key={log.id}>
                          <td style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{log.product_name || `Product #${log.product_id}`}</td>
                          <td style={{ fontWeight: 800, color: log.change_quantity > 0 ? 'var(--status-success-text, #10B981)' : 'var(--status-danger-text, #F87171)' }}>
                            {log.change_quantity > 0 ? `+${log.change_quantity}` : log.change_quantity}
                          </td>
                          <td style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                            {log.previous_stock} &rarr; <span style={{ color: 'var(--text-primary)', fontWeight: 600 }}>{log.new_stock}</span>
                          </td>
                          <td>
                            <span className="status-pill neutral">{log.reason}</span>
                          </td>
                          <td style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                            {log.created_at ? new Date(log.created_at).toLocaleDateString() : '—'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {historyTotalPages > 1 && (
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      flexWrap: 'wrap',
                      gap: '0.75rem',
                      marginTop: '1rem',
                      paddingTop: '0.75rem',
                      borderTop: '1px solid var(--border-subtle, rgba(0,0,0,0.08))',
                    }}
                  >
                    <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                      Showing {(historyPage - 1) * historyPageSize + 1} to{' '}
                      {Math.min(historyPage * historyPageSize, adjustments.length)} of {adjustments.length} logs
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                      <button
                        type="button"
                        className="seller-btn-secondary"
                        disabled={historyPage <= 1}
                        onClick={() => setHistoryPage((p) => Math.max(1, p - 1))}
                        style={{ padding: '0.25rem 0.6rem', fontSize: '0.75rem' }}
                      >
                        Previous
                      </button>
                      <span style={{ fontSize: '0.78rem', fontWeight: 600 }}>
                        {historyPage} / {historyTotalPages}
                      </span>
                      <button
                        type="button"
                        className="seller-btn-secondary"
                        disabled={historyPage >= historyTotalPages}
                        onClick={() => setHistoryPage((p) => Math.min(historyTotalPages, p + 1))}
                        style={{ padding: '0.25rem 0.6rem', fontSize: '0.75rem' }}
                      >
                        Next
                      </button>
                    </div>
                  </div>
                )}
                </>
              )}
            </div>

            <div className="seller-modal-footer">
              <button
                type="button"
                className="seller-btn-secondary"
                onClick={() => setIsViewingHistory(false)}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
