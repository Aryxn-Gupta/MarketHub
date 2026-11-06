/** Admin API service for dashboard statistics, user management, and seller reviews. */

import { ADMIN_ENDPOINTS } from '../constants/auth'
import { getToken, handleSessionExpired } from './authService'
import type {
  AdminDashboardStatsResponse,
  AdminUsersListResponse,
  AdminApplicationsListResponse,
  AdminSupportQueriesResponse,
  AdminSupportQueryItem,
  AdminSupportQueryReplyItem,
  AdminProductItem,
  AdminProductsListResponse,
  AdminProductModerationPayload,
  AdminAuditLogsResponse,
  AdminPlatformSettingItem,
} from '../types/admin'
import type { OrderListResponse, OrderResponse } from '../types/order'
import type { SellerCategory } from '../types/seller'

/**
 * Custom error class for Admin API failures.
 * Captures the HTTP response status (e.g. 403 Forbidden) and network status.
 */
export class AdminApiError extends Error {
  status?: number
  isNetworkError: boolean

  constructor(message: string, status?: number, isNetworkError = false) {
    super(message)
    this.name = 'AdminApiError'
    this.status = status
    this.isNetworkError = isNetworkError
  }
}

/**
 * Safely extracts user-friendly error messages from FastAPI JSON error payloads.
 */
function extractErrorMessage(data: unknown, fallback: string): string {
  if (data && typeof data === 'object' && 'detail' in data) {
    const detail = (data as { detail: unknown }).detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      return detail
        .map((item: { msg?: string }) => item.msg || 'Invalid field')
        .join(', ')
    }
  }
  return fallback
}

/**
 * In-flight request tracker for deduplicating concurrent GET requests.
 * Ensures simultaneous callers (e.g. React StrictMode effect replay, multiple components,
 * or concurrent data fetches) share a single active network request without stale caching.
 */
const inFlightRequests = new Map<string, Promise<unknown>>()

/**
 * Generic authenticated fetch wrapper.
 * Automatically injects the Bearer JWT token from sessionStorage,
 * sets Content-Type headers when sending a request body,
 * deduplicates concurrent identical in-flight GET requests,
 * and formats any error responses into friendly AdminApiError instances.
 */
async function authFetch<T>(
  url: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken()
  if (!token) {
    handleSessionExpired('Your session has expired. Please sign in again.')
    throw new AdminApiError('Authentication required. Administrator privileges required.', 401)
  }

  const method = (options.method || 'GET').toUpperCase()
  const isGet = method === 'GET'
  const requestKey = isGet ? `${token}:${url}` : null

  // Deduplicate concurrent in-flight GET requests for the exact same token and URL
  if (requestKey && inFlightRequests.has(requestKey)) {
    return inFlightRequests.get(requestKey) as Promise<T>
  }

  const fetchPromise = (async (): Promise<T> => {
    // Inject Authorization Bearer token header
    const headers: Record<string, string> = {
      Authorization: `Bearer ${token}`,
      ...((options.headers as Record<string, string>) || {}),
    }

    // Set default JSON content-type if sending request payload
    if (options.body && !headers['Content-Type']) {
      headers['Content-Type'] = 'application/json'
    }

    let response: Response
    try {
      response = await fetch(url, { ...options, headers })
    } catch {
      throw new AdminApiError(
        'Cannot connect to MarketHub backend server. Please verify the backend is running.',
        undefined,
        true
      )
    }

    const data = await response.json().catch(() => null)

    if (!response.ok) {
      let fallback = `Admin request failed (${response.status})`
      if (response.status === 401) {
        fallback = 'Your session has expired. Please sign in again.'
        handleSessionExpired(fallback)
      }
      if (response.status === 403) fallback = 'Access denied. Administrator privileges required.'
      if (response.status === 404) fallback = 'Requested admin resource not found.'
      if (response.status === 409) fallback = 'Conflict occurred during update.'

      const message = extractErrorMessage(data, fallback)
      throw new AdminApiError(message, response.status)
    }

    return data as T
  })()

  if (requestKey) {
    inFlightRequests.set(requestKey, fetchPromise)
  }

  try {
    return await fetchPromise
  } finally {
    if (requestKey) {
      inFlightRequests.delete(requestKey)
    }
  }
}

/**
 * Fetch marketplace metrics, 14-day registration trends, and recent records.
 * Used by the Admin Overview dashboard tab.
 */
export async function getAdminStats(
  startDate?: string,
  endDate?: string
): Promise<AdminDashboardStatsResponse> {
  return authFetch<AdminDashboardStatsResponse>(ADMIN_ENDPOINTS.STATS(startDate, endDate))
}

export async function getAdminCategories(): Promise<SellerCategory[]> {
  return authFetch<SellerCategory[]>(ADMIN_ENDPOINTS.CATEGORIES)
}

/**
 * Fetch user accounts with optional role filter, search term, and pagination.
 * Used by the Users Management tab.
 *
 * @param role - Filter by 'BUYER', 'SELLER', 'ADMIN', or undefined for all
 * @param search - Substring match on name, email, or merchant shop name
 * @param limit - Number of records per page (default: 100)
 * @param offset - Starting index for pagination (default: 0)
 */
export async function getAdminUsers(
  role?: string,
  search?: string,
  limit = 100,
  offset = 0,
  applicationStatus?: string,
  sortBy = 'registered_desc'
): Promise<AdminUsersListResponse> {
  return authFetch<AdminUsersListResponse>(
    ADMIN_ENDPOINTS.USERS(role, search, limit, offset, applicationStatus, sortBy)
  )
}

/**
 * Fetch seller applications with optional status filter.
 * Used by the Seller Applications review tab.
 *
 * @param status - Filter by 'ALL', 'PENDING', 'APPROVED', or 'REJECTED'
 */
export async function getAdminApplications(
  status = 'ALL',
  limit = 20,
  offset = 0
): Promise<AdminApplicationsListResponse> {
  return authFetch<AdminApplicationsListResponse>(
    ADMIN_ENDPOINTS.APPLICATIONS(status, limit, offset)
  )
}

/**
 * Review a seller application (Approve or Reject).
 * Updates the application status in PostgreSQL and promotes the user to SELLER if approved.
 *
 * @param applicationId - The database ID of the seller application
 * @param status - The decision: 'APPROVED' or 'REJECTED'
 */
export async function reviewApplication(
  applicationId: number,
  status: 'APPROVED' | 'REJECTED',
  rejectionReason?: string
): Promise<{ message: string; application: { id: number; shop_name: string; status: string } }> {
  return authFetch(ADMIN_ENDPOINTS.REVIEW(applicationId), {
    method: 'PATCH',
    body: JSON.stringify({ status, rejection_reason: rejectionReason }),
  })
}

/**
 * Trigger or retry applicant notification for an approved or rejected seller application.
 *
 * @param applicationId - The database ID of the seller application
 */
export async function retryApplicationNotification(
  applicationId: number
): Promise<{
  success: boolean
  message: string
  notification_status?: string
  notification_sent_at?: string | null
  notification_error?: string | null
}> {
  return authFetch(ADMIN_ENDPOINTS.NOTIFY(applicationId), {
    method: 'POST',
  })
}

/**
 * Fetch platform support queries for Admin Queries tab with optional status filter,
 * search term, and pagination.
 */
export async function getAdminSupportQueries(
  status?: string,
  search?: string,
  sort = 'newest',
  limit = 50,
  offset = 0
): Promise<AdminSupportQueriesResponse> {
  return authFetch<AdminSupportQueriesResponse>(
    ADMIN_ENDPOINTS.SUPPORT_QUERIES(status, search, sort, limit, offset)
  )
}

/**
 * Fetch a single support query by ID with complete message and details.
 */
export async function getAdminSupportQuery(
  id: number
): Promise<AdminSupportQueryItem> {
  return authFetch<AdminSupportQueryItem>(ADMIN_ENDPOINTS.SUPPORT_QUERY_ITEM(id))
}

/**
 * Update support query status (OPEN, IN_PROGRESS, RESOLVED, CLOSED) and optional admin notes.
 */
export async function updateAdminSupportQueryStatus(
  id: number,
  status: string,
  adminNotes?: string
): Promise<AdminSupportQueryItem> {
  return authFetch<AdminSupportQueryItem>(ADMIN_ENDPOINTS.SUPPORT_QUERY_ITEM(id), {
    method: 'PATCH',
    body: JSON.stringify({
      status,
      admin_notes: adminNotes !== undefined ? adminNotes : null,
    }),
  })
}

/**
 * Send an administrator customer reply for a support ticket.
 * Optionally updates the ticket status (e.g. to IN_PROGRESS or RESOLVED).
 */
export async function sendAdminSupportQueryReply(
  queryId: number,
  message: string,
  status?: string
): Promise<AdminSupportQueryReplyItem> {
  return authFetch<AdminSupportQueryReplyItem>(ADMIN_ENDPOINTS.SUPPORT_QUERY_REPLIES(queryId), {
    method: 'POST',
    body: JSON.stringify({
      message,
      status: status || undefined,
    }),
  })
}

/**
 * Fetch chronological conversation reply history for a support ticket.
 */
export async function getAdminSupportQueryReplies(
  queryId: number
): Promise<AdminSupportQueryReplyItem[]> {
  return authFetch<AdminSupportQueryReplyItem[]>(ADMIN_ENDPOINTS.SUPPORT_QUERY_REPLIES(queryId))
}

/**
 * Fetch platform-wide merchant products for admin inspection.
 */
export async function getAdminProducts(
  categoryId?: number,
  status?: string,
  moderationStatus?: string,
  search?: string,
  limit = 20,
  offset = 0,
  page?: number,
  sellerId?: number
): Promise<AdminProductsListResponse> {
  return authFetch<AdminProductsListResponse>(
    ADMIN_ENDPOINTS.PRODUCTS(categoryId, status, moderationStatus, search, limit, offset, page, sellerId)
  )
}

export async function getAdminOrders(
  limit = 10,
  offset = 0,
  sellerId?: number,
  status?: string,
  search?: string,
  paymentStatus?: string,
  startDate?: string,
  endDate?: string
): Promise<OrderListResponse> {
  return authFetch<OrderListResponse>(
    ADMIN_ENDPOINTS.ORDERS(status, search, limit, offset, sellerId, paymentStatus, startDate, endDate)
  )
}

export async function getAdminOrder(orderId: number): Promise<OrderResponse> {
  return authFetch<OrderResponse>(ADMIN_ENDPOINTS.ORDER_ITEM(orderId))
}

/**
 * Moderate a merchant product listing (APPROVED or SUSPENDED) with an optional reason.
 */
export async function moderateProduct(
  productId: number,
  payload: AdminProductModerationPayload
): Promise<AdminProductItem> {
  return authFetch<AdminProductItem>(ADMIN_ENDPOINTS.PRODUCT_MODERATE(productId), {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

/**
 * Update a seller's account status (ACTIVE or SUSPENDED) with a mandatory reason.
 * Only SELLER accounts can be suspended; only ADMIN can call this.
 */
export async function updateSellerAccountStatus(
  userId: number,
  accountStatus: 'ACTIVE' | 'SUSPENDED',
  reason: string
): Promise<{ user_id: number; account_status: string }> {
  return authFetch(ADMIN_ENDPOINTS.ACCOUNT_STATUS(userId), {
    method: 'PATCH',
    body: JSON.stringify({ account_status: accountStatus, reason }),
  })
}

/**
 * Create a new category.
 */
export async function createAdminCategory(payload: {
  name: string
  slug: string
  description?: string | null
  image_url?: string | null
}): Promise<SellerCategory> {
  return authFetch<SellerCategory>(ADMIN_ENDPOINTS.CATEGORIES, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

/**
 * Update an existing category by ID.
 */
export async function updateAdminCategory(
  id: number,
  payload: {
    name?: string | null
    slug?: string | null
    description?: string | null
    image_url?: string | null
  }
): Promise<SellerCategory> {
  return authFetch<SellerCategory>(ADMIN_ENDPOINTS.CATEGORY_ITEM(id), {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

/**
 * Delete an existing category by ID.
 */
export async function deleteAdminCategory(id: number): Promise<{ message: string; deleted_id: number }> {
  return authFetch<{ message: string; deleted_id: number }>(ADMIN_ENDPOINTS.CATEGORY_ITEM(id), {
    method: 'DELETE',
  })
}

/**
 * Fetch paginated admin audit logs with optional filtering.
 */
export async function getAdminAuditLogs(
  action?: string,
  entityType?: string,
  search?: string,
  limit = 50,
  offset = 0,
  status?: string
): Promise<AdminAuditLogsResponse> {
  return authFetch<AdminAuditLogsResponse>(
    ADMIN_ENDPOINTS.AUDIT_LOGS(action, entityType, search, limit, offset, status)
  )
}

/**
 * Fetch all platform settings.
 */
export async function getAdminPlatformSettings(): Promise<AdminPlatformSettingItem[]> {
  return authFetch<AdminPlatformSettingItem[]>(ADMIN_ENDPOINTS.SETTINGS)
}

/**
 * Update a single platform setting by key.
 */
export async function updateAdminPlatformSetting(
  key: string,
  value: string
): Promise<AdminPlatformSettingItem> {
  return authFetch<AdminPlatformSettingItem>(ADMIN_ENDPOINTS.SETTING_ITEM(key), {
    method: 'PATCH',
    body: JSON.stringify({ value }),
  })
}
