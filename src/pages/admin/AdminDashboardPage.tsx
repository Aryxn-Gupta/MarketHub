import { useState, useEffect, useCallback } from 'react'
import type { AuthUser } from '../../types/auth'
import type {
  AdminActiveTab,
  AdminDashboardStatsResponse,
  AdminUsersListResponse,
  AdminApplicationsListResponse,
} from '../../types/admin'
import * as adminService from '../../services/adminService'
import { AdminSidebar } from '../../components/admin/AdminSidebar'
import { AdminOverviewTab } from '../../components/admin/AdminOverviewTab'
import { AdminUsersTab } from '../../components/admin/AdminUsersTab'
import { AdminApplicationsTab } from '../../components/admin/AdminApplicationsTab'
import { AdminOrdersTab } from '../../components/admin/AdminOrdersTab'
import { AdminReturnsTab } from '../../components/admin/AdminReturnsTab'
import { AdminQueriesTab } from '../../components/admin/AdminQueriesTab'
import { AdminSellerProductsTab } from '../../components/admin/AdminSellerProductsTab'
import { AdminCategoriesTab } from '../../components/admin/AdminCategoriesTab'
import { AdminHomepageTab } from '../../components/admin/AdminHomepageTab'
import { AdminAuditLogsTab } from '../../components/admin/AdminAuditLogsTab'
import { AdminSettingsTab } from '../../components/admin/AdminSettingsTab'
import { AdminPlaceholderTab } from '../../components/admin/AdminPlaceholderTab'
import { AdminNotification } from '../../components/admin/AdminNotification'
import { ThemeToggle } from '../../components/common/ThemeToggle'
import '../../styles/components/AdminDashboard.css'

interface AdminDashboardProps {
  currentUser: AuthUser | null
  onLogout: () => void
}

/**
 * Main Admin Dashboard Orchestrator Component.
 *
 * Responsibilities:
 * 1. Manages active view tab state ('overview', 'users', 'applications', etc.).
 * 2. Fetches database statistics, users directory, and merchant applications.
 * 3. Handles seller application review workflows (approve/reject).
 * 4. Renders responsive layout (sidebar + topbar + active tab component).
 */
export function AdminDashboard({ currentUser, onLogout }: AdminDashboardProps) {
  const [statsDateRange, setStatsDateRange] = useState(() => {
    const today = new Date()
    const start = new Date(today)
    start.setDate(start.getDate() - 29)
    const formatYMD = (d: Date) => {
      const y = d.getFullYear()
      const m = String(d.getMonth() + 1).padStart(2, '0')
      const day = String(d.getDate()).padStart(2, '0')
      return `${y}-${m}-${day}`
    }
    return { start: formatYMD(start), end: formatYMD(today) }
  })

  // Navigation & Drawer State
  const [activeTab, setActiveTab] = useState<AdminActiveTab>('overview')
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false)

  // 1. Overview Tab Data State
  const [stats, setStats] = useState<AdminDashboardStatsResponse | null>(null)
  const [isLoadingStats, setIsLoadingStats] = useState(true)
  const [statsError, setStatsError] = useState<string | null>(null)

  // 2. Users Tab Data & Filter State
  const [userPageSize, setUserPageSize] = useState(10)
  const [usersData, setUsersData] = useState<AdminUsersListResponse | null>(null)
  const [isLoadingUsers, setIsLoadingUsers] = useState(false)
  const [usersError, setUsersError] = useState<string | null>(null)
  const [userRoleFilter, setUserRoleFilter] = useState('ALL')
  const [userApprovalFilter, setUserApprovalFilter] = useState('ALL')
  const [userSortBy, setUserSortBy] = useState('registered_desc')
  const [userSearchTerm, setUserSearchTerm] = useState('')
  const [debouncedSearchTerm, setDebouncedSearchTerm] = useState('')
  const [userPage, setUserPage] = useState(1)
  const [selectedSellerId, setSelectedSellerId] = useState<number | null>(null)

  // 3. Seller Applications Tab Data State
  const [applicationsData, setApplicationsData] =
    useState<AdminApplicationsListResponse | null>(null)
  const [isLoadingApplications, setIsLoadingApplications] = useState(false)
  const [applicationsError, setApplicationsError] = useState<string | null>(null)
  const [appStatusFilter, setAppStatusFilter] = useState('ALL')
  const [appPage, setAppPage] = useState(1)
  const APPLICATION_PAGE_SIZE = 20
  const [actionInProgressId, setActionInProgressId] = useState<number | null>(null)
  const [actionNotice, setActionNotice] = useState<string | null>(null)

  // ---------------------------------------------------------------------------
  // Search Input Debouncing (delays search requests by 300ms to prevent lag)
  // ---------------------------------------------------------------------------
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearchTerm(userSearchTerm)
      setUserPage(1)
    }, 300)
    return () => clearTimeout(timer)
  }, [userSearchTerm])

  // ---------------------------------------------------------------------------
  // API Fetch Functions (communicates with backend via adminService)
  // ---------------------------------------------------------------------------

  // Fetch KPI metrics, registration trends, and activity
  const fetchStats = useCallback(async () => {
    try {
      const data = await adminService.getAdminStats(statsDateRange.start, statsDateRange.end)
      setStatsError(null)
      setStats(data)
    } catch (err) {
      const msg =
        err instanceof Error ? err.message : 'Could not fetch admin dashboard statistics.'
      setStatsError(msg)
    } finally {
      setIsLoadingStats(false)
    }
  }, [statsDateRange])

  // Fetch paginated user accounts with optional role filter and search
  const fetchUsers = useCallback(
    async (
      role = userRoleFilter,
      search = debouncedSearchTerm,
      page = userPage,
      applicationStatus = userApprovalFilter,
      sortBy = userSortBy
    ) => {
      setIsLoadingUsers(true)
      setUsersError(null)
      const offset = (page - 1) * userPageSize
      try {
        const data = await adminService.getAdminUsers(
          role,
          search,
          userPageSize,
          offset,
          role === 'SELLER' ? applicationStatus : 'ALL',
          sortBy
        )
        setUsersData(data)
      } catch (err) {
        const msg =
          err instanceof Error ? err.message : 'Could not fetch platform users from database.'
        setUsersError(msg)
      } finally {
        setIsLoadingUsers(false)
      }
    },
    [userRoleFilter, debouncedSearchTerm, userPage, userApprovalFilter, userSortBy, userPageSize]
  )

  // Fetch seller applications filtered by review status
  const fetchApplications = useCallback(async (status = appStatusFilter, page = appPage) => {
    setIsLoadingApplications(true)
    setApplicationsError(null)
    try {
      const data = await adminService.getAdminApplications(
        status,
        APPLICATION_PAGE_SIZE,
        (page - 1) * APPLICATION_PAGE_SIZE
      )
      setApplicationsData(data)
    } catch (err) {
      setApplicationsError(err instanceof Error ? err.message : 'Could not load seller applications.')
    } finally {
      setIsLoadingApplications(false)
    }
  }, [appStatusFilter, appPage])

  // ---------------------------------------------------------------------------
  // Lifecycle Effects: Fetch data when the user switches tabs or changes filters
  // ---------------------------------------------------------------------------

  // Load overview metrics on entry and whenever the selected date range changes.
  useEffect(() => {
    let isMounted = true
    adminService
      .getAdminStats(statsDateRange.start, statsDateRange.end)
      .then((data) => {
        if (isMounted) {
          setStats(data)
          setStatsError(null)
          setIsLoadingStats(false)
        }
      })
      .catch((err) => {
        if (isMounted) {
          setStatsError(
            err instanceof Error ? err.message : 'Could not fetch admin dashboard statistics.'
          )
          setIsLoadingStats(false)
        }
      })
    return () => {
      isMounted = false
    }
  }, [statsDateRange])

  // Fetch users when entering the Users tab or when filters/page change
  useEffect(() => {
    if (activeTab !== 'users') return
    let isMounted = true
    const offset = (userPage - 1) * userPageSize

    adminService
      .getAdminUsers(
        userRoleFilter,
        debouncedSearchTerm,
        userPageSize,
        offset,
        userRoleFilter === 'SELLER' ? userApprovalFilter : 'ALL',
        userSortBy
      )
      .then((data) => {
        if (isMounted) {
          setUsersData(data)
          setIsLoadingUsers(false)
          setUsersError(null)
        }
      })
      .catch((err) => {
        if (isMounted) {
          setIsLoadingUsers(false)
          setUsersError(
            err instanceof Error ? err.message : 'Could not fetch platform users from database.'
          )
        }
      })
    return () => {
      isMounted = false
    }
  }, [activeTab, userRoleFilter, userApprovalFilter, userSortBy, debouncedSearchTerm, userPage, userPageSize])

  // Fetch seller applications when entering the Applications tab or changing status filter
  useEffect(() => {
    if (activeTab !== 'applications') return
    let isMounted = true
    adminService
    .getAdminApplications(appStatusFilter, APPLICATION_PAGE_SIZE, (appPage - 1) * APPLICATION_PAGE_SIZE)
      .then((data) => {
        if (isMounted) {
          setApplicationsData(data)
        setApplicationsError(null)
        setIsLoadingApplications(false)
      }
    })
    .catch((err) => {
      if (isMounted) {
        setApplicationsError(err instanceof Error ? err.message : 'Could not load seller applications.')
        setIsLoadingApplications(false)
      }
    })
    return () => {
      isMounted = false
    }
  }, [activeTab, appStatusFilter, appPage])

  // Handle application review (approve or reject)
  const handleReviewApplication = async (
    applicationId: number,
    decision: 'APPROVED' | 'REJECTED',
    rejectionReason?: string
  ) => {
    if (actionInProgressId !== null) return
    setActionInProgressId(applicationId)
    setActionNotice(null)

    try {
      const res = await adminService.reviewApplication(applicationId, decision, rejectionReason)
      setActionNotice(
        res.message ||
          `Application for "${res.application.shop_name}" was ${decision.toLowerCase()} successfully.`
      )
      // Refresh applications and dashboard metrics concurrently
      await Promise.all([
        fetchApplications(appStatusFilter, 1),
        fetchStats(),
        ...(activeTab === 'users'
          ? [fetchUsers(userRoleFilter, debouncedSearchTerm, 1, userApprovalFilter, userSortBy)]
          : []),
      ])
      if (activeTab === 'users') setUserPage(1)
      if (activeTab === 'applications') setAppPage(1)
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to update application.'
      setActionNotice(`Error: ${msg}`)
      throw err
    } finally {
      setActionInProgressId(null)
    }
  }

  // Handle retrying/triggering applicant notification for an approved/rejected application
  const handleRetryNotification = async (applicationId: number) => {
    if (actionInProgressId !== null) return
    setActionInProgressId(applicationId)
    setActionNotice(null)

    try {
      const res = await adminService.retryApplicationNotification(applicationId)
      setActionNotice(res.message || 'Applicant notification dispatched successfully.')
      await fetchApplications(appStatusFilter)
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to dispatch applicant notification.'
      setActionNotice(`Notification error: ${msg}`)
    } finally {
      setActionInProgressId(null)
    }
  }

  // ---------------------------------------------------------------------------
  // Render Layout
  // ---------------------------------------------------------------------------
  return (
    <div className="admin-layout">
      {/* 1. Sidebar Navigation */}
      <AdminSidebar
        activeTab={activeTab}
        setActiveTab={(tab) => {
          setActiveTab(tab)
          if (tab === 'applications') setIsLoadingApplications(true)
        }}
        isMobileOpen={isMobileSidebarOpen}
        setIsMobileOpen={setIsMobileSidebarOpen}
        currentUser={currentUser}
        onLogout={onLogout}
      />

      {/* 2. Main Content & Header */}
      <main className="admin-main">
        {/* Top Bar */}
        <header className="admin-topbar">
          <div className="admin-topbar-left">
            <button
              type="button"
              className="admin-mobile-toggle"
              onClick={() => setIsMobileSidebarOpen(true)}
              aria-label="Open navigation sidebar"
            >
              <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <line x1="3" y1="12" x2="21" y2="12" />
                <line x1="3" y1="6" x2="21" y2="6" />
                <line x1="3" y1="18" x2="21" y2="18" />
              </svg>
            </button>

            <div className="admin-page-title-wrap">
              <div className="admin-breadcrumbs">
                <span>Admin Portal</span>
                <span>/</span>
                <span>
                  {activeTab === 'overview' && 'Dashboard Overview'}
                  {activeTab === 'users' && 'Users Management'}
                  {activeTab === 'applications' && 'Seller Applications'}
                  {activeTab === 'orders' && 'Orders'}
                  {activeTab === 'returns' && 'Returns & Refunds'}
                  {activeTab === 'queries' && 'Queries Management'}
                  {activeTab === 'products' && 'Seller Products'}
                  {activeTab === 'categories' && 'Category Management'}
                  {activeTab === 'homepage' && 'Homepage Storefront'}
                  {activeTab === 'audit-logs' && 'Audit Logs'}
                  {activeTab === 'analytics' && 'Reports'}
                  {activeTab === 'settings' && 'Settings'}
                </span>
              </div>
              <h1 className="admin-page-title">
                {activeTab === 'overview' && 'Platform Overview & Metrics'}
                {activeTab === 'users' && 'Registered Users Directory'}
                {activeTab === 'applications' && 'Seller Applications & Curation'}
                {activeTab === 'orders' && 'Marketplace Orders'}
                {activeTab === 'returns' && 'Returns & Refund Requests'}
                {activeTab === 'queries' && 'Customer Support Queries & Inquiries'}
                {activeTab === 'products' && 'Seller Products Directory'}
                {activeTab === 'categories' && 'Category Management & Storefront Taxonomy'}
                {activeTab === 'homepage' && 'Homepage Storefront & Layout Controller'}
                {activeTab === 'audit-logs' && 'Administrative Audit Logs & Governance'}
                {activeTab === 'analytics' && 'Analytics & Reports'}
                {activeTab === 'settings' && 'Platform Settings'}
              </h1>
            </div>
          </div>

          <div className="admin-topbar-right">
            <ThemeToggle className="theme-toggle-dashboard" />
          </div>
        </header>

        {/* Content Body */}
        <div className="admin-content">
          {/* Action Notice Toast with 3s auto-dismiss & manual close */}
          <AdminNotification
            message={actionNotice}
            onClose={() => setActionNotice(null)}
          />

          {/* TAB 1: OVERVIEW */}
          {activeTab === 'overview' && (
            <AdminOverviewTab
              stats={stats}
              isLoading={isLoadingStats}
              error={statsError}
              dateRangeStart={statsDateRange.start}
              dateRangeEnd={statsDateRange.end}
              onDateRangeChange={(start, end) => {
                setIsLoadingStats(true)
                setStatsDateRange({ start, end })
              }}
              onNavigateToUsers={() => {
                setActiveTab('users')
                setIsLoadingUsers(true)
              }}
              onNavigateToApplications={(filter) => {
                setAppStatusFilter(filter || 'ALL')
                setAppPage(1)
                setIsLoadingApplications(true)
                setActiveTab('applications')
              }}
              onNavigateToProducts={() => {
                setSelectedSellerId(null)
                setActiveTab('products')
              }}
              onNavigateToOrders={() => {
                setActiveTab('orders')
              }}
              onNavigateToReturns={() => {
                setActiveTab('returns')
              }}
              onNavigateToQueries={() => {
                setActiveTab('queries')
              }}
              onNavigateToCategories={() => {
                setActiveTab('categories')
              }}
              onReviewApplication={handleReviewApplication}
              actionInProgressId={actionInProgressId}
              onRetry={() => {
                setIsLoadingStats(true)
                void fetchStats()
              }}
              onLogout={onLogout}
            />
          )}

          {/* TAB 2: USERS MANAGEMENT */}
          {activeTab === 'users' && (
            <AdminUsersTab
              usersData={usersData}
              isLoading={isLoadingUsers}
              error={usersError}
              roleFilter={userRoleFilter}
              onRoleFilterChange={(role) => {
                setUserRoleFilter(role)
                setUserPage(1)
                setIsLoadingUsers(true)
              }}
              approvalFilter={userApprovalFilter}
              onApprovalFilterChange={(status) => {
                setUserApprovalFilter(status)
                setUserPage(1)
                setIsLoadingUsers(true)
              }}
              sortBy={userSortBy}
              onSortByChange={(sort) => {
                setUserSortBy(sort)
                setUserPage(1)
                setIsLoadingUsers(true)
              }}
              stats={stats?.overview ?? null}
              searchTerm={userSearchTerm}
              onSearchTermChange={(term) => {
                setUserSearchTerm(term)
                setUserPage(1)
                setIsLoadingUsers(true)
              }}
              currentPage={userPage}
              pageSize={userPageSize}
              onPageSizeChange={(pageSize) => {
                setUserPageSize(pageSize)
                setUserPage(1)
                setIsLoadingUsers(true)
              }}
              onPageChange={(page) => {
                setUserPage(page)
                setIsLoadingUsers(true)
              }}
              onReview={handleReviewApplication}
              actionInProgressId={actionInProgressId}
              onViewSellerProducts={(sellerId) => {
                setSelectedSellerId(sellerId)
                setActiveTab('products')
              }}
              onRetry={() =>
                fetchUsers(
                  userRoleFilter,
                  debouncedSearchTerm,
                  userPage,
                  userApprovalFilter,
                  userSortBy
                )
              }
              onSellerStatusChanged={() => {
                void fetchStats()
                void fetchUsers(userRoleFilter, debouncedSearchTerm, userPage, userApprovalFilter, userSortBy)
              }}
            />
          )}

          {/* TAB 3: SELLER APPLICATIONS */}
          {activeTab === 'applications' && (
            <AdminApplicationsTab
              applicationsData={applicationsData}
              isLoading={isLoadingApplications}
              error={applicationsError}
              statusFilter={appStatusFilter}
              onStatusFilterChange={(status) => {
                setAppStatusFilter(status)
                setAppPage(1)
                setIsLoadingApplications(true)
              }}
              currentPage={appPage}
              pageSize={APPLICATION_PAGE_SIZE}
              totalCount={applicationsData?.total ?? 0}
              onPageChange={(page) => {
                setAppPage(page)
                setIsLoadingApplications(true)
              }}
              onRetry={() => void fetchApplications(appStatusFilter, appPage)}
              onReview={handleReviewApplication}
              onRetryNotification={handleRetryNotification}
              actionInProgressId={actionInProgressId}
            />
          )}

          {/* TAB 4: ORDERS */}
          {activeTab === 'orders' && <AdminOrdersTab />}
          {activeTab === 'returns' && <AdminReturnsTab />}

          {/* TAB 5: SELLER PRODUCTS */}
          {activeTab === 'products' && (
            <AdminSellerProductsTab
              onRefreshStats={fetchStats}
              sellerId={selectedSellerId}
              onClearSellerFilter={() => setSelectedSellerId(null)}
            />
          )}

          {/* TAB: CUSTOMER SUPPORT QUERIES */}
          {activeTab === 'queries' && (
            <AdminQueriesTab onRefreshOverview={fetchStats} />
          )}

          {/* TAB 6: CATEGORIES */}
          {activeTab === 'categories' && <AdminCategoriesTab />}

          {/* TAB 7: HOMEPAGE STOREFRONT CONTROLLER */}
          {activeTab === 'homepage' && <AdminHomepageTab />}

          {/* TAB 8: AUDIT LOGS */}
          {activeTab === 'audit-logs' && <AdminAuditLogsTab />}

          {/* TAB 8: ANALYTICS PLACEHOLDER */}
          {activeTab === 'analytics' && (
            <AdminPlaceholderTab
              title="Financial &amp; Growth Analytics"
              description="In-depth gross merchandise volume (GMV), customer acquisition trends, merchant retention, and category sales analytics."
            />
          )}

          {/* TAB 9: PLATFORM SETTINGS */}
          {activeTab === 'settings' && <AdminSettingsTab />}
        </div>
      </main>
    </div>
  )
}

export { AdminDashboard as AdminDashboardPage }
