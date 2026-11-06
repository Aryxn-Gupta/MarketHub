import type { AuthUser } from '../../types/auth'
import type { AdminActiveTab } from '../../types/admin'

/**
 * Props for the AdminSidebar component.
 * Allows switching tabs, opening/closing the mobile drawer, and logging out.
 */
interface AdminSidebarProps {
  activeTab: AdminActiveTab
  setActiveTab: (tab: AdminActiveTab) => void
  isMobileOpen: boolean
  setIsMobileOpen: (open: boolean) => void
  currentUser: AuthUser | null
  onLogout: () => void
}

/**
 * Navigation sidebar for the MarketHub Admin Portal.
 * Includes brand identity, core administrative navigation links,
 * admin user profile card, and a one-click Sign Out action.
 */
export function AdminSidebar({
  activeTab,
  setActiveTab,
  isMobileOpen,
  setIsMobileOpen,
  currentUser,
  onLogout,
}: AdminSidebarProps) {
  // Helper to change tab and close mobile drawer
  const handleNavClick = (tab: AdminActiveTab) => {
    setActiveTab(tab)
    setIsMobileOpen(false)
  }

  return (
    <>
      {/* Mobile Backdrop: Closes sidebar when tapped outside on small screens */}
      {isMobileOpen && (
        <div
          className="admin-sidebar-backdrop"
          onClick={() => setIsMobileOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside className={`admin-sidebar ${isMobileOpen ? 'is-open' : ''}`}>
        {/* Brand Header */}
        <div className="admin-sidebar-header">
          <a
            href="#admin"
            className="admin-brand"
            onClick={(e) => {
              e.preventDefault()
              handleNavClick('overview')
            }}
          >
            <span className="admin-brand-logo">MarketHub</span>
          </a>
          <button
            type="button"
            className="admin-sidebar-close-btn"
            onClick={() => setIsMobileOpen(false)}
            aria-label="Close navigation"
            title="Close sidebar"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>

        {/* Navigation Items */}
        <nav className="admin-sidebar-nav" aria-label="Admin Navigation">
          <div className="admin-nav-group-title">Core Management</div>

          {/* 1. Dashboard Overview */}
          <button
            type="button"
            className={`admin-nav-item ${activeTab === 'overview' ? 'is-active' : ''}`}
            onClick={() => handleNavClick('overview')}
          >
            <svg
              className="admin-nav-item-icon"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <rect width="7" height="9" x="3" y="3" rx="1" />
              <rect width="7" height="5" x="14" y="3" rx="1" />
              <rect width="7" height="9" x="14" y="12" rx="1" />
              <rect width="7" height="5" x="3" y="16" rx="1" />
            </svg>
            <span>Dashboard Overview</span>
          </button>

          {/* 2. Users Management */}
          <button
            type="button"
            className={`admin-nav-item ${activeTab === 'users' ? 'is-active' : ''}`}
            onClick={() => handleNavClick('users')}
          >
            <svg
              className="admin-nav-item-icon"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
              <circle cx="9" cy="7" r="4" />
              <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
              <path d="M16 3.13a4 4 0 0 1 0 7.75" />
            </svg>
            <span>Users Management</span>
          </button>

          {/* 3. Seller Applications */}
          <button
            type="button"
            className={`admin-nav-item ${activeTab === 'applications' ? 'is-active' : ''}`}
            onClick={() => handleNavClick('applications')}
          >
            <svg
              className="admin-nav-item-icon"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d="m2 7 4.41-4.41A2 2 0 0 1 7.83 2h8.34a2 2 0 0 1 1.42.59L22 7" />
              <path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8" />
              <path d="M15 22v-4a2 2 0 0 0-2-2h-2a2 2 0 0 0-2 2v4" />
              <path d="M2 7h20" />
            </svg>
            <span>Seller Applications</span>
          </button>

          <button
            type="button"
            className={`admin-nav-item ${activeTab === 'orders' ? 'is-active' : ''}`}
            onClick={() => handleNavClick('orders')}
          >
            <svg className="admin-nav-item-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M3 3h2l2.4 12.4a2 2 0 0 0 2 1.6h8.8a2 2 0 0 0 2-1.6L22 8H6" />
              <circle cx="10" cy="21" r="1" />
              <circle cx="18" cy="21" r="1" />
            </svg>
            <span>Orders</span>
          </button>

          <button
            type="button"
            className={`admin-nav-item ${activeTab === 'returns' ? 'is-active' : ''}`}
            onClick={() => handleNavClick('returns')}
          >
            <svg className="admin-nav-item-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M3 7v6h6" />
              <path d="M21 17a9 9 0 0 0-15-6.7L3 13" />
              <path d="M21 17v-6h-6" />
              <path d="M3 7a9 9 0 0 0 15 6.7l3-2.7" />
            </svg>
            <span>Returns &amp; Refunds</span>
          </button>

          {/* 4. Support Queries */}
          <button
            type="button"
            className={`admin-nav-item ${activeTab === 'queries' ? 'is-active' : ''}`}
            onClick={() => handleNavClick('queries')}
          >
            <svg
              className="admin-nav-item-icon"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
            </svg>
            <span>Queries</span>
          </button>

          <div className="admin-nav-group-title">Platform Management</div>

          {/* 4. Seller Products */}
          <button
            type="button"
            className={`admin-nav-item ${activeTab === 'products' ? 'is-active' : ''}`}
            onClick={() => handleNavClick('products')}
          >
            <svg
              className="admin-nav-item-icon"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z" />
              <path d="m3.3 7 8.7 5 8.7-5" />
              <path d="M12 22V12" />
            </svg>
            <span>Seller Products</span>
          </button>

          {/* 5. Categories */}
          <button
            type="button"
            className={`admin-nav-item ${activeTab === 'categories' ? 'is-active' : ''}`}
            onClick={() => handleNavClick('categories')}
          >
            <svg
              className="admin-nav-item-icon"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d="M4 9h16M4 15h16M10 3L8 21M16 3l-2 18" />
            </svg>
            <span>Categories</span>
          </button>

          {/* 6. Homepage Storefront Management */}
          <button
            type="button"
            className={`admin-nav-item ${activeTab === 'homepage' ? 'is-active' : ''}`}
            onClick={() => handleNavClick('homepage')}
          >
            <svg
              className="admin-nav-item-icon"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
              <polyline points="9 22 9 12 15 12 15 22" />
            </svg>
            <span>Homepage Storefront</span>
          </button>

          <div className="admin-nav-group-title">Analytics &amp; System</div>

          {/* Audit Logs */}
          <button
            type="button"
            className={`admin-nav-item ${activeTab === 'audit-logs' ? 'is-active' : ''}`}
            onClick={() => handleNavClick('audit-logs')}
          >
            <svg
              className="admin-nav-item-icon"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
              <path d="m9 12 2 2 4-4" />
            </svg>
            <span>Audit Logs</span>
          </button>

          {/* 7. Reports & Analytics */}
          <button
            type="button"
            className={`admin-nav-item ${activeTab === 'analytics' ? 'is-active' : ''}`}
            onClick={() => handleNavClick('analytics')}
          >
            <svg
              className="admin-nav-item-icon"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d="M3 3v18h18" />
              <path d="m19 9-5 5-4-4-3 3" />
            </svg>
            <span>Reports &amp; Analytics</span>
            <span className="admin-nav-badge-pill">Soon</span>
          </button>

          {/* 8. Settings */}
          <button
            type="button"
            className={`admin-nav-item ${activeTab === 'settings' ? 'is-active' : ''}`}
            onClick={() => handleNavClick('settings')}
          >
            <svg
              className="admin-nav-item-icon"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <circle cx="12" cy="12" r="3" />
              <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z" />
            </svg>
            <span>Settings</span>
          </button>
        </nav>

        {/* Sidebar Footer: Admin User Identity Card & Sign Out */}
        <div className="admin-sidebar-footer">
          <div className="admin-user-card">
            <div className="admin-user-avatar">
              {currentUser?.name ? currentUser.name.charAt(0).toUpperCase() : 'A'}
            </div>
            <div className="admin-user-info">
              <div className="admin-user-name">{currentUser?.name || 'Administrator'}</div>
              <div className="admin-user-role">Administrator</div>
            </div>
          </div>

          <div className="admin-sidebar-actions">
            <button
              type="button"
              className="admin-btn-logout"
              onClick={onLogout}
              title="Sign out of administrator session"
            >
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
                <polyline points="16 17 21 12 16 7" />
                <line x1="21" y1="12" x2="9" y2="12" />
              </svg>
              <span>Logout</span>
            </button>
          </div>
        </div>
      </aside>
    </>
  )
}
