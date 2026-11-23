/**
 * Homepage API Service for MarketHub.
 * Interacts with FastAPI backend for both public storefront consumption
 * and administrator homepage layout/curation controls.
 */

import { HOMEPAGE_ENDPOINTS } from '../constants/auth'
import { getToken, handleSessionExpired } from './authService'
import type {
  HomepageConfig,
  HomepageSection,
  HomepageItem,
  HomepageSectionUpdatePayload,
  HomepageItemCreatePayload,
  HomepageItemUpdatePayload,
  CatalogProductsResponse,
} from '../types/homepage'
import type { StorefrontCategory } from '../types/product'

export class HomepageApiError extends Error {
  status?: number
  isNetworkError: boolean

  constructor(message: string, status?: number, isNetworkError = false) {
    super(message)
    this.name = 'HomepageApiError'
    this.status = status
    this.isNetworkError = isNetworkError
  }
}

function extractErrorMessage(data: unknown, fallback: string): string {
  if (data && typeof data === 'object' && 'detail' in data) {
    const detail = (data as { detail: unknown }).detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      return detail.map((i: { msg?: string }) => i.msg || 'Invalid field').join(', ')
    }
  }
  return fallback
}

async function authFetch<T>(url: string, options: RequestInit = {}): Promise<T> {
  const token = getToken()
  if (!token) {
    handleSessionExpired('Your session has expired. Please sign in again.')
    throw new HomepageApiError('Authentication required. Administrator privileges required.', 401)
  }

  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
    ...((options.headers as Record<string, string>) || {}),
  }

  if (options.body && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json'
  }

  let response: Response
  try {
    response = await fetch(url, { ...options, headers })
  } catch {
    throw new HomepageApiError(
      'Cannot connect to MarketHub backend server. Please verify the backend is running.',
      undefined,
      true
    )
  }

  const data = await response.json().catch(() => null)

  if (!response.ok) {
    let fallback = `Request failed (${response.status})`
    if (response.status === 401) {
      fallback = 'Your session has expired. Please sign in again.'
      handleSessionExpired(fallback)
    }
    if (response.status === 403) fallback = 'Access denied. Administrator privileges required.'
    if (response.status === 404) fallback = 'Requested homepage resource not found.'
    throw new HomepageApiError(extractErrorMessage(data, fallback), response.status)
  }

  return data as T
}

/**
 * Fetch the public live published homepage configuration and curated items.
 */
export async function getPublicHomepage(): Promise<HomepageConfig> {
  try {
    const res = await fetch(HOMEPAGE_ENDPOINTS.PUBLIC)
    if (!res.ok) {
      throw new Error(`Failed to load homepage (Status: ${res.status})`)
    }
    return (await res.json()) as HomepageConfig
  } catch (err) {
    if (err instanceof HomepageApiError) throw err
    throw new HomepageApiError(
      err instanceof Error ? err.message : 'Failed to fetch public homepage',
      undefined,
      true
    )
  }
}

/**
 * Admin: Retrieve the working draft homepage configuration.
 */
export async function getAdminHomepageDraft(): Promise<HomepageConfig> {
  return authFetch<HomepageConfig>(HOMEPAGE_ENDPOINTS.ADMIN_DRAFT)
}

/**
 * Admin: Update section settings (title, subtitle, is_enabled, mode, max_items).
 */
export async function updateAdminHomepageSection(
  sectionKey: string,
  payload: HomepageSectionUpdatePayload
): Promise<HomepageSection> {
  return authFetch<HomepageSection>(HOMEPAGE_ENDPOINTS.ADMIN_SECTION(sectionKey), {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

/**
 * Admin: Reorder sections at once.
 */
export async function reorderAdminHomepageSections(
  sectionOrders: Array<{ section_key: string; display_order: number }>
): Promise<{ message: string }> {
  return authFetch<{ message: string }>(HOMEPAGE_ENDPOINTS.ADMIN_REORDER, {
    method: 'PUT',
    body: JSON.stringify({ section_orders: sectionOrders }),
  })
}

/**
 * Admin: Add a product or category item to a draft section.
 */
export async function addAdminHomepageItem(
  sectionKey: string,
  payload: HomepageItemCreatePayload
): Promise<HomepageItem> {
  return authFetch<HomepageItem>(HOMEPAGE_ENDPOINTS.ADMIN_SECTION_ITEMS(sectionKey), {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

/**
 * Admin: Update a specific item in a draft section.
 */
export async function updateAdminHomepageItem(
  sectionKey: string,
  itemId: number,
  payload: HomepageItemUpdatePayload
): Promise<HomepageItem> {
  return authFetch<HomepageItem>(HOMEPAGE_ENDPOINTS.ADMIN_SECTION_ITEM(sectionKey, itemId), {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

/**
 * Admin: Delete an item from a draft section.
 */
export async function deleteAdminHomepageItem(
  sectionKey: string,
  itemId: number
): Promise<{ message: string }> {
  return authFetch<{ message: string }>(HOMEPAGE_ENDPOINTS.ADMIN_SECTION_ITEM(sectionKey, itemId), {
    method: 'DELETE',
  })
}

/**
 * Admin: Reorder items within a draft section.
 */
export async function reorderAdminHomepageItems(
  sectionKey: string,
  itemOrders: Array<{ id: number; display_order: number }>
): Promise<{ message: string }> {
  return authFetch<{ message: string }>(HOMEPAGE_ENDPOINTS.ADMIN_SECTION_ITEMS_REORDER(sectionKey), {
    method: 'PUT',
    body: JSON.stringify({ item_orders: itemOrders }),
  })
}

/**
 * Admin: Atomically publish draft changes to the live storefront.
 */
export async function publishAdminHomepage(): Promise<HomepageConfig> {
  const res = await authFetch<HomepageConfig>(HOMEPAGE_ENDPOINTS.ADMIN_PUBLISH, {
    method: 'POST',
  })
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('markethub:homepage-updated'))
  }
  return res
}

/**
 * Admin: Discard unpublished draft changes and revert to live published configuration.
 */
export async function discardAdminHomepageDraft(): Promise<HomepageConfig> {
  const res = await authFetch<HomepageConfig>(HOMEPAGE_ENDPOINTS.ADMIN_DISCARD, {
    method: 'POST',
  })
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('markethub:homepage-updated'))
  }
  return res
}

/**
 * Admin: Search genuine catalog products for curation.
 */
export async function getAdminCatalogProducts(
  search?: string,
  categoryId?: number,
  limit = 20,
  offset = 0
): Promise<CatalogProductsResponse> {
  return authFetch<CatalogProductsResponse>(
    HOMEPAGE_ENDPOINTS.ADMIN_CATALOG_PRODUCTS(search, categoryId, limit, offset)
  )
}

/**
 * Admin: Retrieve genuine catalog categories for curation.
 */
export async function getAdminCatalogCategories(): Promise<StorefrontCategory[]> {
  return authFetch<StorefrontCategory[]>(HOMEPAGE_ENDPOINTS.ADMIN_CATALOG_CATEGORIES)
}
