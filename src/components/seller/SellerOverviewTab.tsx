import type { SellerOverviewStats, SellerActiveTab } from '../../types/seller'
import { formatPrice } from '../../utils/currency'

interface SellerOverviewTabProps {
  stats: SellerOverviewStats | null
  isLoading: boolean
  error: string | null
  onNavigateTab: (tab: SellerActiveTab) => void
  onOpenAddProductModal: () => void
}

export function SellerOverviewTab({
  stats,
  isLoading,
  error,
  onNavigateTab,
  onOpenAddProductModal,
}: SellerOverviewTabProps) {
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
            {stats.shop_name ? stats.shop_name.charAt(0).toUpperCase() : 'M'}
          </div>
          <div className="seller-workspace-info">
            <h2 className="seller-workspace-title">{stats.shop_name}</h2>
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
            onClick={() => onNavigateTab('inventory')}
          >
            Manage Stock
          </button>
        </div>
      </div>

      {/* KPI Cards Grid */}
      <div className="seller-kpi-grid">
        {/* Products KPI */}
        <div className="seller-kpi-card" onClick={() => onNavigateTab('products')} style={{ cursor: 'pointer' }}>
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
            {stats.active_products} active &bull; {stats.inactive_products} inactive &bull; {stats.total_inventory ?? 0} units
          </div>
        </div>

        {/* Low Stock Alerts */}
        <div className="seller-kpi-card" onClick={() => onNavigateTab('inventory')} style={{ cursor: 'pointer' }}>
          <div className="seller-kpi-header">
            <span className="seller-kpi-label">Low Stock Alerts</span>
            <div className="seller-kpi-icon" style={{ backgroundColor: stats.low_stock_products > 0 ? 'var(--status-warning-bg, rgba(245, 158, 11, 0.15))' : undefined, color: stats.low_stock_products > 0 ? 'var(--status-warning-text, #FBBF24)' : undefined }}>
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
            {stats.out_of_stock_products} completely out of stock
          </div>
        </div>

        {/* Orders Awaiting Shipment */}
        <div className="seller-kpi-card" onClick={() => onNavigateTab('orders')} style={{ cursor: 'pointer' }}>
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
          <div className="seller-kpi-value">{stats.awaiting_shipment ?? (stats.processing_orders + stats.new_orders)}</div>
          <div className="seller-kpi-subtext">
            {stats.new_orders} new &bull; {stats.shipped_orders ?? 0} shipped &bull; {stats.completed_orders} delivered
          </div>
        </div>

        {/* Total Sales */}
        <div className="seller-kpi-card" onClick={() => onNavigateTab('analytics')} style={{ cursor: 'pointer' }}>
          <div className="seller-kpi-header">
            <span className="seller-kpi-label">Gross Sales</span>
            <div className="seller-kpi-icon">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <line x1="12" x2="12" y1="2" y2="22" />
                <path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />
              </svg>
            </div>
          </div>
          <div className="seller-kpi-value" style={{ color: 'var(--status-success-text, #10B981)' }}>
            {formatPrice(stats.gross_sales ?? stats.total_sales ?? 0)}
          </div>
          <div className="seller-kpi-subtext">
            Paid: {formatPrice(stats.paid_revenue ?? 0)} &bull; {stats.completed_orders} delivered
          </div>
        </div>

        {/* Returns & Refunds */}
        <div className="seller-kpi-card" onClick={() => onNavigateTab('returns')} style={{ cursor: 'pointer' }}>
          <div className="seller-kpi-header">
            <span className="seller-kpi-label">Returns &amp; Refunds</span>
            <div className="seller-kpi-icon">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
                <path d="M3 3v5h5" />
              </svg>
            </div>
          </div>
          <div className="seller-kpi-value">{stats.pending_returns + stats.pending_refunds}</div>
          <div className="seller-kpi-subtext">
            {stats.pending_returns} returns &bull; {stats.pending_refunds} refunds pending
          </div>
        </div>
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
              onClick={() => onNavigateTab('orders')}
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
                    <tr key={item.id}>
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
                        <span className={`status-pill ${item.fulfillment_status === 'DELIVERED' ? 'success' : item.fulfillment_status === 'SHIPPED' ? 'info' : item.fulfillment_status === 'CANCELLED' ? 'danger' : 'warning'}`}>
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
              onClick={() => onNavigateTab('inventory')}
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
                    <tr key={prod.id}>
                      <td style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{prod.name}</td>
                      <td style={{ color: 'var(--text-muted)' }}>{prod.category_name || 'N/A'}</td>
                      <td style={{ fontWeight: 800, color: prod.stock_quantity === 0 ? '#EF4444' : '#F59E0B' }}>
                        {prod.stock_quantity}
                      </td>
                      <td>
                        <span className={`status-pill ${prod.stock_quantity === 0 ? 'danger' : 'warning'}`}>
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
