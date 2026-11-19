import React, { useState, useEffect } from 'react'
import {
  downloadOrdersReportCsv,
  downloadInventoryReportCsv,
  downloadSalesReportCsv,
} from '../../../services/sellerService'

interface SellerReportsExportModalProps {
  isOpen: boolean
  onClose: () => void
  initialStartDate?: string
  initialEndDate?: string
}

export const SellerReportsExportModal: React.FC<SellerReportsExportModalProps> = ({
  isOpen,
  onClose,
  initialStartDate = '',
  initialEndDate = '',
}) => {
  const [reportType, setReportType] = useState<'orders' | 'inventory' | 'sales'>('orders')
  const [startDate, setStartDate] = useState<string>(initialStartDate)
  const [endDate, setEndDate] = useState<string>(initialEndDate)
  const [statusFilter, setStatusFilter] = useState<string>('ALL')
  const [isExporting, setIsExporting] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  // Sync initial dates whenever modal opens or props change
  useEffect(() => {
    if (isOpen) {
      Promise.resolve().then(() => {
        setStartDate(initialStartDate || '')
        setEndDate(initialEndDate || '')
      })
    }
  }, [isOpen, initialStartDate, initialEndDate])

  // Escape key listener
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !isExporting) {
        onClose()
      }
    }
    if (isOpen) {
      window.addEventListener('keydown', handleKeyDown)
    }
    return () => {
      window.removeEventListener('keydown', handleKeyDown)
    }
  }, [isOpen, isExporting, onClose])

  if (!isOpen) return null

  const handleExport = async (e: React.FormEvent) => {
    e.preventDefault()
    setIsExporting(true)
    setError(null)
    setSuccessMsg(null)

    try {
      if (reportType === 'orders') {
        await downloadOrdersReportCsv(
          startDate ? startDate.trim() : undefined,
          endDate ? endDate.trim() : undefined,
          statusFilter !== 'ALL' ? statusFilter : undefined
        )
        setSuccessMsg('Orders CSV downloaded successfully.')
      } else if (reportType === 'inventory') {
        await downloadInventoryReportCsv()
        setSuccessMsg('Inventory CSV downloaded successfully.')
      } else if (reportType === 'sales') {
        await downloadSalesReportCsv(
          startDate ? startDate.trim() : undefined,
          endDate ? endDate.trim() : undefined
        )
        setSuccessMsg('Daily sales summary CSV downloaded successfully.')
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate report export.')
    } finally {
      setIsExporting(false)
    }
  }

  return (
    <div className="seller-modal-overlay" onClick={() => !isExporting && onClose()}>
      <div
        className="seller-modal-dialog"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-labelledby="reports-export-title"
        style={{ maxWidth: '500px' }}
      >
        <div className="seller-modal-header">
          <h3 id="reports-export-title" className="seller-modal-title">
            Export Store Reports (CSV)
          </h3>
          <button
            type="button"
            className="seller-modal-close"
            onClick={() => !isExporting && onClose()}
            aria-label="Close dialog"
          >
            &times;
          </button>
        </div>

        <form onSubmit={handleExport}>
          <div className="seller-modal-body">
            {error && (
              <div style={{ padding: '0.65rem 0.9rem', backgroundColor: 'var(--status-danger-bg, rgba(239, 68, 68, 0.12))', color: 'var(--status-danger-text, #DC2626)', borderRadius: '6px', fontSize: '0.82rem' }}>
                {error}
              </div>
            )}

            {successMsg && (
              <div style={{ padding: '0.65rem 0.9rem', backgroundColor: 'var(--status-success-bg, rgba(16, 185, 129, 0.12))', color: 'var(--status-success-text, #059669)', borderRadius: '6px', fontSize: '0.82rem' }}>
                {successMsg}
              </div>
            )}

            {/* Report Type Radio Cards */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.6rem',
                  padding: '0.75rem 1rem',
                  borderRadius: '8px',
                  border: reportType === 'orders' ? '2px solid var(--seller-sidebar-active-bg, #0F172A)' : '1px solid var(--seller-border-subtle, #E2E8F0)',
                  backgroundColor: reportType === 'orders' ? 'var(--seller-surface-hover, #F1F5F9)' : 'var(--seller-surface-bg, #FFFFFF)',
                  cursor: 'pointer',
                  transition: 'all 0.15s ease',
                }}
              >
                <input
                  type="radio"
                  name="reportType"
                  id="report-type-orders"
                  checked={reportType === 'orders'}
                  onChange={() => setReportType('orders')}
                />
                <div>
                  <div style={{ fontWeight: 600, fontSize: '0.88rem', color: 'var(--seller-text-primary, #0F172A)' }}>
                    Customer Orders &amp; Fulfillment Report
                  </div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--seller-text-muted, #64748B)' }}>
                    Itemized order numbers, customer names, addresses, SKUs, and fulfillment statuses.
                  </div>
                </div>
              </label>

              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.6rem',
                  padding: '0.75rem 1rem',
                  borderRadius: '8px',
                  border: reportType === 'inventory' ? '2px solid var(--seller-sidebar-active-bg, #0F172A)' : '1px solid var(--seller-border-subtle, #E2E8F0)',
                  backgroundColor: reportType === 'inventory' ? 'var(--seller-surface-hover, #F1F5F9)' : 'var(--seller-surface-bg, #FFFFFF)',
                  cursor: 'pointer',
                  transition: 'all 0.15s ease',
                }}
              >
                <input
                  type="radio"
                  name="reportType"
                  id="report-type-inventory"
                  checked={reportType === 'inventory'}
                  onChange={() => setReportType('inventory')}
                />
                <div>
                  <div style={{ fontWeight: 600, fontSize: '0.88rem', color: 'var(--seller-text-primary, #0F172A)' }}>
                    Inventory Catalog &amp; Profit Margins
                  </div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--seller-text-muted, #64748B)' }}>
                    Real-time stock counts, selling prices, cost prices, and gross margins per SKU.
                  </div>
                </div>
              </label>

              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.6rem',
                  padding: '0.75rem 1rem',
                  borderRadius: '8px',
                  border: reportType === 'sales' ? '2px solid var(--seller-sidebar-active-bg, #0F172A)' : '1px solid var(--seller-border-subtle, #E2E8F0)',
                  backgroundColor: reportType === 'sales' ? 'var(--seller-surface-hover, #F1F5F9)' : 'var(--seller-surface-bg, #FFFFFF)',
                  cursor: 'pointer',
                  transition: 'all 0.15s ease',
                }}
              >
                <input
                  type="radio"
                  name="reportType"
                  id="report-type-sales"
                  checked={reportType === 'sales'}
                  onChange={() => setReportType('sales')}
                />
                <div>
                  <div style={{ fontWeight: 600, fontSize: '0.88rem', color: 'var(--seller-text-primary, #0F172A)' }}>
                    Daily Sales &amp; Revenue Aggregation
                  </div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--seller-text-muted, #64748B)' }}>
                    Daily breakdown of total orders, units sold, and gross earnings in INR.
                  </div>
                </div>
              </label>
            </div>

            {/* Date & Status Filters */}
            {reportType !== 'inventory' && (
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginTop: '0.5rem' }}>
                <div className="seller-form-group">
                  <label htmlFor="export-from-date" className="seller-form-label">
                    From Date
                  </label>
                  <input
                    id="export-from-date"
                    type="date"
                    value={startDate}
                    onChange={(e) => setStartDate(e.target.value)}
                    className="seller-form-input"
                  />
                </div>

                <div className="seller-form-group">
                  <label htmlFor="export-to-date" className="seller-form-label">
                    To Date
                  </label>
                  <input
                    id="export-to-date"
                    type="date"
                    value={endDate}
                    onChange={(e) => setEndDate(e.target.value)}
                    className="seller-form-input"
                  />
                </div>

                {reportType === 'orders' && (
                  <div className="seller-form-group" style={{ gridColumn: 'span 2' }}>
                    <label htmlFor="export-fulfillment-status" className="seller-form-label">
                      Fulfillment Status
                    </label>
                    <select
                      id="export-fulfillment-status"
                      value={statusFilter}
                      onChange={(e) => setStatusFilter(e.target.value)}
                      className="seller-form-select"
                    >
                      <option value="ALL">All Statuses</option>
                      <option value="PROCESSING">Processing</option>
                      <option value="READY_TO_SHIP">Ready to Ship</option>
                      <option value="SHIPPED">Shipped</option>
                      <option value="DELIVERED">Delivered</option>
                      <option value="CANCELLED">Cancelled</option>
                    </select>
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="seller-modal-footer">
            <button
              type="button"
              className="seller-btn-secondary"
              onClick={onClose}
              disabled={isExporting}
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isExporting}
              className="seller-btn-primary"
            >
              {isExporting ? 'Generating CSV...' : 'Download CSV'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

