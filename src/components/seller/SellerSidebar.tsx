import type { AuthUser } from '../../types/auth'
import type { SellerActiveTab } from '../../types/seller'

interface SellerSidebarProps {
  activeTab: SellerActiveTab
  onTabChange: (tab: SellerActiveTab) => void
  currentUser: AuthUser
  shopName?: string
  lowStockCount?: number
  pendingOrdersCount?: number
  onLogout: () => void
  isOpenMobile: boolean
  onCloseMobile: () => void
}

export function SellerSidebar({
  activeTab,
  onTabChange,
  currentUser,
  shopName,
  lowStockCount = 0,
  pendingOrdersCount = 0,
  onLogout,
  isOpenMobile,
  onCloseMobile,
}: SellerSidebarProps) {
  const handleSelectTab = (tab: SellerActiveTab) => {
    onTabChange(tab)
    onCloseMobile()
  }

  return (
    <aside className={`seller-sidebar ${isOpenMobile ? 'is-open' : ''}`}>
      {/* Brand Header */}
      <div className="seller-sidebar-header">
        <div className="seller-brand">
          <span className="seller-brand-logo">MarketHub</span>
        </div>
        <button
          type="button"
          className="seller-sidebar-close-btn"
          onClick={onCloseMobile}
          aria-label="Close navigation"
          title="Close sidebar"
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <line x1="18" y1="6" x2="6" y2="18" />
            <line x1="6" y1="6" x2="18" y2="18" />
          </svg>
        </button>
      </div>

      {/* Navigation Links */}
      <nav className="seller-sidebar-nav" aria-label="Seller Portal Navigation">
        <span className="seller-nav-group-title">Storefront</span>

        <button
          type="button"
          className={`seller-nav-item ${activeTab === 'overview' ? 'is-active' : ''}`}
          onClick={() => handleSelectTab('overview')}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <rect width="7" height="9" x="3" y="3" rx="1" />
            <rect width="7" height="5" x="14" y="3" rx="1" />
            <rect width="7" height="9" x="14" y="12" rx="1" />
            <rect width="7" height="5" x="3" y="16" rx="1" />
          </svg>
          <span>Overview</span>
        </button>

        <button
          type="button"
          className={`seller-nav-item ${activeTab === 'analytics' ? 'is-active' : ''}`}
          onClick={() => handleSelectTab('analytics')}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <line x1="18" y1="20" x2="18" y2="10" />
            <line x1="12" y1="20" x2="12" y2="4" />
            <line x1="6" y1="20" x2="6" y2="14" />
          </svg>
          <span>Analytics</span>
        </button>

        <button
          type="button"
          className={`seller-nav-item ${activeTab === 'products' ? 'is-active' : ''}`}
          onClick={() => handleSelectTab('products')}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="m7.5 4.27 9 5.15" />
            <path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z" />
            <path d="m3.3 7 8.7 5 8.7-5" />
            <path d="M12 22V12" />
          </svg>
          <span>Products</span>
        </button>

        <button
          type="button"
          className={`seller-nav-item ${activeTab === 'inventory' ? 'is-active' : ''}`}
          onClick={() => handleSelectTab('inventory')}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z" />
            <polyline points="3.29 7 12 12 20.71 7" />
            <line x1="12" y1="22" x2="12" y2="12" />
          </svg>
          <span>Inventory</span>
          {lowStockCount > 0 && (
            <span className="seller-nav-badge is-alert">{lowStockCount} low</span>
          )}
        </button>

        <span className="seller-nav-group-title">Fulfilment</span>

        <button
          type="button"
          className={`seller-nav-item ${activeTab === 'orders' ? 'is-active' : ''}`}
          onClick={() => handleSelectTab('orders')}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="8" cy="21" r="1" />
            <circle cx="19" cy="21" r="1" />
            <path d="M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12" />
          </svg>
          <span>Orders</span>
          {pendingOrdersCount > 0 && (
            <span className="seller-nav-badge">{pendingOrdersCount}</span>
          )}
        </button>

        <button
          type="button"
          className={`seller-nav-item ${activeTab === 'returns' ? 'is-active' : ''}`}
          onClick={() => handleSelectTab('returns')}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
            <path d="M3 3v5h5" />
          </svg>
          <span>Returns</span>
        </button>

        <button
          type="button"
          className={`seller-nav-item ${activeTab === 'refunds' ? 'is-active' : ''}`}
          onClick={() => handleSelectTab('refunds')}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <line x1="12" x2="12" y1="2" y2="22" />
            <path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />
          </svg>
          <span>Refunds</span>
        </button>

        <span className="seller-nav-group-title">Engagement</span>

        <button
          type="button"
          className={`seller-nav-item ${activeTab === 'reviews' ? 'is-active' : ''}`}
          onClick={() => handleSelectTab('reviews')}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" />
          </svg>
          <span>Customer Reviews</span>
        </button>

        <button
          type="button"
          className={`seller-nav-item ${activeTab === 'inquiries' ? 'is-active' : ''}`}
          onClick={() => handleSelectTab('inquiries')}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
          </svg>
          <span>Product Inquiries</span>
        </button>

        <button
          type="button"
          className={`seller-nav-item ${activeTab === 'profile' ? 'is-active' : ''}`}
          onClick={() => handleSelectTab('profile')}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="m2 7 4.41-4.41A2 2 0 0 1 7.83 2h8.34a2 2 0 0 1 1.42.59L22 7" />
            <path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8" />
            <path d="M15 22v-4a2 2 0 0 0-2-2h-2a2 2 0 0 0-2 2v4" />
            <path d="M2 7h20" />
          </svg>
          <span>Shop Profile</span>
        </button>
      </nav>

      {/* Footer Profile & Logout */}
      <div className="seller-sidebar-footer">
        <div className="seller-user-card">
          <div className="seller-user-avatar">
            {currentUser.name ? currentUser.name.charAt(0).toUpperCase() : 'S'}
          </div>
          <div className="seller-user-meta">
            <div className="seller-user-name">{currentUser.name}</div>
            <div className="seller-shop-name">{shopName || 'Merchant Storefront'}</div>
          </div>
        </div>

        <button
          type="button"
          className="seller-logout-btn"
          onClick={onLogout}
          title="Sign out of seller portal"
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
            <polyline points="16 17 21 12 16 7" />
            <line x1="21" x2="9" y1="12" y2="12" />
          </svg>
          <span>Log Out</span>
        </button>
      </div>
    </aside>
  )
}
