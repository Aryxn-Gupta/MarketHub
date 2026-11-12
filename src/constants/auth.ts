export const AUTH_TOKEN_KEY = 'markethub_auth_token'

const configuredApiBase = import.meta.env.VITE_API_BASE_URL?.trim()
export const API_BASE_URL = (
  configuredApiBase || (import.meta.env.DEV ? 'http://127.0.0.1:8000' : '')
).replace(/\/+$/, '')

export const AUTH_ENDPOINTS = {
  SIGNUP: `${API_BASE_URL}/api/auth/signup`,
  LOGIN: `${API_BASE_URL}/api/auth/login`,
  ME: `${API_BASE_URL}/api/auth/me`,
  LOGOUT: `${API_BASE_URL}/api/auth/logout`,
} as const

export const SUPPORT_ENDPOINTS = {
  SUBMIT: `${API_BASE_URL}/api/support/queries`,
} as const

export const PUBLIC_ENDPOINTS = {
  CATEGORIES: `${API_BASE_URL}/api/categories`,
  PRODUCTS: (categoryId?: number, search?: string, limit = 20, offset = 0, page?: number) => {
    const params = new URLSearchParams()
    if (categoryId) params.append('category_id', String(categoryId))
    if (search && search.trim()) params.append('search', search.trim())
    if (page !== undefined && page > 0) params.append('page', String(page))
    params.append('limit', String(limit))
    params.append('offset', String(offset))
    return `${API_BASE_URL}/api/products?${params.toString()}`
  },
  PRODUCT_DETAIL: (productId: number | string) => `${API_BASE_URL}/api/products/${productId}`,
  SEARCH_PRODUCTS: (params?: {
    q?: string
    categoryId?: number
    minPrice?: number
    maxPrice?: number
    inStock?: boolean
    sellerId?: number
    sort?: string
    page?: number
    limit?: number
  }) => {
    const searchParams = new URLSearchParams()
    if (params?.q && params.q.trim()) searchParams.append('q', params.q.trim())
    if (params?.categoryId !== undefined && params.categoryId !== null) {
      searchParams.append('category_id', String(params.categoryId))
    }
    if (params?.minPrice !== undefined && params.minPrice !== null && !isNaN(params.minPrice)) {
      searchParams.append('min_price', String(params.minPrice))
    }
    if (params?.maxPrice !== undefined && params.maxPrice !== null && !isNaN(params.maxPrice)) {
      searchParams.append('max_price', String(params.maxPrice))
    }
    if (params?.inStock !== undefined && params.inStock !== null) {
      searchParams.append('in_stock', String(params.inStock))
    }
    if (params?.sellerId !== undefined && params.sellerId !== null) {
      searchParams.append('seller_id', String(params.sellerId))
    }
    if (params?.sort && params.sort.trim()) {
      searchParams.append('sort', params.sort.trim())
    }
    if (params?.page !== undefined && params.page !== null) {
      searchParams.append('page', String(params.page))
    }
    if (params?.limit !== undefined && params.limit !== null) {
      searchParams.append('limit', String(params.limit))
    }
    const qs = searchParams.toString()
    return `${API_BASE_URL}/api/search/products${qs ? `?${qs}` : ''}`
  },
} as const

export const SELLER_ENDPOINTS = {
  REGISTER: `${API_BASE_URL}/api/seller/register`,
  DRAFT: `${API_BASE_URL}/api/seller/draft`,
  APPLY: `${API_BASE_URL}/api/seller/apply`,
  STATUS: `${API_BASE_URL}/api/seller/application-status`,
  DASHBOARD: `${API_BASE_URL}/api/seller/dashboard`,
  OVERVIEW_STATS: `${API_BASE_URL}/api/seller/overview-stats`,
  CATEGORIES: `${API_BASE_URL}/api/seller/categories`,
  PROFILE: `${API_BASE_URL}/api/seller/profile`,
  STORE: `${API_BASE_URL}/api/seller/store`,
  UPLOAD_IMAGE: `${API_BASE_URL}/api/seller/upload-image`,

  // Products CRUD
  PRODUCTS: (categoryId?: number, isActive?: boolean, search?: string, limit = 50, offset = 0) => {
    const params = new URLSearchParams()
    if (categoryId) params.append('category_id', String(categoryId))
    if (isActive !== undefined) params.append('is_active', String(isActive))
    if (search && search.trim()) params.append('search', search.trim())
    params.append('limit', String(limit))
    params.append('offset', String(offset))
    return `${API_BASE_URL}/api/seller/products?${params.toString()}`
  },
  PRODUCT_ITEM: (id: number) => `${API_BASE_URL}/api/seller/products/${id}`,
  PRODUCT_VARIANTS: (productId: number) => `${API_BASE_URL}/api/seller/products/${productId}/variants`,
  VARIANT_ITEM: (variantId: number) => `${API_BASE_URL}/api/seller/variants/${variantId}`,

  // Analytics
  ANALYTICS: (period = '30d', startDate?: string, endDate?: string) => {
    const params = new URLSearchParams()
    if (period) params.append('period', period)
    if (startDate) params.append('start_date', startDate)
    if (endDate) params.append('end_date', endDate)
    return `${API_BASE_URL}/api/seller/analytics?${params.toString()}`
  },

  // Inventory & Stock
  INVENTORY: `${API_BASE_URL}/api/seller/inventory`,
  INVENTORY_ADJUST: (id: number) => `${API_BASE_URL}/api/seller/inventory/${id}/adjust`,
  INVENTORY_LOGS: (limit = 50, offset = 0) => `${API_BASE_URL}/api/seller/inventory/adjustments?limit=${limit}&offset=${offset}`,

  // Orders & Fulfillment
  ORDERS: (status?: string, search?: string, limit = 50, offset = 0) => {
    const params = new URLSearchParams()
    if (status && status !== 'ALL') params.append('status', status)
    if (search && search.trim()) params.append('search', search.trim())
    params.append('limit', String(limit))
    params.append('offset', String(offset))
    return `${API_BASE_URL}/api/seller/orders?${params.toString()}`
  },
  ORDER_FULFILLMENT: (id: number) => `${API_BASE_URL}/api/seller/orders/${id}/fulfillment`,

  // Returns & Refunds
  RETURNS: (status?: string, requestType?: string, limit = 25, offset = 0) => {
    const params = new URLSearchParams()
    if (status && status !== 'ALL') params.append('status', status)
    if (requestType && requestType !== 'ALL') params.append('request_type', requestType)
    params.append('limit', String(limit))
    params.append('offset', String(offset))
    return `${API_BASE_URL}/api/seller/returns?${params.toString()}`
  },
  RETURN_REVIEW: (id: number) => `${API_BASE_URL}/api/seller/returns/${id}`,
  RETURN_PICKUP_SCHEDULE: (id: number) => `${API_BASE_URL}/api/seller/returns/${id}/pickup/schedule`,
  RETURN_PICKUP_STATUS: (id: number) => `${API_BASE_URL}/api/seller/returns/${id}/pickup`,
  RETURN_INSPECTION: (id: number) => `${API_BASE_URL}/api/seller/returns/${id}/inspection`,
  REPLACEMENT_DISPATCH: (id: number) => `${API_BASE_URL}/api/seller/returns/${id}/replacement-dispatch`,
  REFUNDS: (status?: string, limit = 25, offset = 0) => {
    const params = new URLSearchParams()
    if (status && status !== 'ALL') params.append('status', status)
    params.append('limit', String(limit))
    params.append('offset', String(offset))
    return `${API_BASE_URL}/api/seller/refunds?${params.toString()}`
  },
  REFUND_REVIEW: (id: number) => `${API_BASE_URL}/api/seller/refunds/${id}`,

  // Reviews & Inquiries
  REVIEWS: (rating?: number, search?: string, limit = 25, offset = 0) => {
    const params = new URLSearchParams()
    if (rating !== undefined && rating !== null) params.append('rating', String(rating))
    if (search && search.trim()) params.append('search', search.trim())
    params.append('limit', String(limit))
    params.append('offset', String(offset))
    return `${API_BASE_URL}/api/seller/reviews?${params.toString()}`
  },
  REVIEW_REPLY: (reviewId: number) => `${API_BASE_URL}/api/seller/reviews/${reviewId}/reply`,
  INQUIRIES: (status?: string, limit = 25, offset = 0) => {
    const params = new URLSearchParams()
    if (status && status !== 'ALL') params.append('status', status)
    params.append('limit', String(limit))
    params.append('offset', String(offset))
    return `${API_BASE_URL}/api/seller/inquiries?${params.toString()}`
  },
  INQUIRY_REPLY: (id: number) => `${API_BASE_URL}/api/seller/inquiries/${id}/replies`,
} as const


/**
 * Admin Endpoints:
 * Restricted routes accessible only to users with role === 'ADMIN'.
 * Includes dynamic URL builder functions that handle query parameters safely.
 */
export const ADMIN_ENDPOINTS = {
  // Aggregate statistics, registration trends, and distribution charts
  STATS: (startDate?: string, endDate?: string) => {
    const params = new URLSearchParams()
    if (startDate) params.append('start_date', startDate)
    if (endDate) params.append('end_date', endDate)
    const query = params.toString()
    return `${API_BASE_URL}/api/admin/stats${query ? `?${query}` : ''}`
  },

  // User management directory with query parameters for filtering, search, and pagination
  USERS: (
    role?: string,
    search?: string,
    limit = 100,
    offset = 0,
    applicationStatus?: string,
    sortBy = 'registered_desc'
  ) => {
    const params = new URLSearchParams()
    if (role && role !== 'ALL') params.append('role', role)
    if (search && search.trim()) params.append('search', search.trim())
    if (applicationStatus && applicationStatus !== 'ALL') {
      params.append('application_status', applicationStatus)
    }
    if (sortBy) params.append('sort_by', sortBy)
    params.append('limit', String(limit))
    params.append('offset', String(offset))
    return `${API_BASE_URL}/api/admin/users?${params.toString()}`
  },

  // Seller applications list with status filter
  APPLICATIONS: (status = 'ALL', limit = 20, offset = 0) => {
    const params = new URLSearchParams()
    params.append('status', status)
    params.append('limit', String(limit))
    params.append('offset', String(offset))
    return `${API_BASE_URL}/api/admin/seller-applications?${params.toString()}`
  },

  // Review a specific seller application (PATCH status: APPROVED | REJECTED)
  REVIEW: (id: number) => `${API_BASE_URL}/api/admin/seller-applications/${id}`,

  // Retry or trigger notification for an approved or rejected seller application
  NOTIFY: (id: number) => `${API_BASE_URL}/api/admin/seller-applications/${id}/notify`,
  CATEGORIES: `${API_BASE_URL}/api/admin/categories`,
  CATEGORY_ITEM: (id: number) => `${API_BASE_URL}/api/admin/categories/${id}`,
  ACCOUNT_STATUS: (userId: number) => `${API_BASE_URL}/api/admin/users/${userId}/account-status`,
  AUDIT_LOGS: (action?: string, entityType?: string, search?: string, limit = 50, offset = 0, status?: string) => {
    const params = new URLSearchParams()
    if (action && action.trim()) params.append('action', action.trim())
    if (entityType && entityType.trim()) params.append('entity_type', entityType.trim())
    if (search && search.trim()) params.append('search', search.trim())
    if (status && status.trim() && status.trim().toUpperCase() !== 'ALL') params.append('status', status.trim())
    params.append('limit', String(limit))
    params.append('offset', String(offset))
    return `${API_BASE_URL}/api/admin/audit-logs?${params.toString()}`
  },
  SETTINGS: `${API_BASE_URL}/api/admin/settings`,
  SETTING_ITEM: (key: string) => `${API_BASE_URL}/api/admin/settings/${key}`,

  // Platform support queries management (Contact Support tickets)
  SUPPORT_QUERIES: (status?: string, search?: string, sort = 'newest', limit = 50, offset = 0) => {
    const params = new URLSearchParams()
    if (status && status !== 'ALL') params.append('status', status)
    if (search && search.trim()) params.append('search', search.trim())
    if (sort) params.append('sort', sort)
    params.append('limit', String(limit))
    params.append('offset', String(offset))
    return `${API_BASE_URL}/api/admin/support/queries?${params.toString()}`
  },
  SUPPORT_QUERY_ITEM: (id: number) => `${API_BASE_URL}/api/admin/support/queries/${id}`,
  SUPPORT_QUERY_REPLIES: (id: number) => `${API_BASE_URL}/api/admin/support/queries/${id}/replies`,

  // Platform-wide merchant products and administrative moderation
  PRODUCTS: (categoryId?: number, status?: string, moderationStatus?: string, search?: string, limit = 20, offset = 0, page?: number, sellerId?: number) => {
    const params = new URLSearchParams()
    if (categoryId) params.append('category_id', String(categoryId))
    if (status && status !== 'ALL') params.append('status', status)
    if (moderationStatus && moderationStatus !== 'ALL') params.append('moderation_status', moderationStatus)
    if (search && search.trim()) params.append('search', search.trim())
    if (sellerId !== undefined) params.append('seller_id', String(sellerId))
    if (page !== undefined && page > 0) params.append('page', String(page))
    params.append('limit', String(limit))
    params.append('offset', String(offset))
    return `${API_BASE_URL}/api/admin/products?${params.toString()}`
  },
  PRODUCT_MODERATE: (id: number) => `${API_BASE_URL}/api/admin/products/${id}/moderate`,

  // Platform-wide customer orders
  ORDERS: (
    status?: string,
    search?: string,
    limit = 50,
    offset = 0,
    sellerId?: number,
    paymentStatus?: string,
    startDate?: string,
    endDate?: string
  ) => {
    const params = new URLSearchParams()
    if (status && status !== 'ALL') params.append('status', status)
    if (search && search.trim()) params.append('search', search.trim())
    if (sellerId !== undefined) params.append('seller_id', String(sellerId))
    if (paymentStatus && paymentStatus !== 'ALL') params.append('payment_status', paymentStatus)
    if (startDate) params.append('start_date', startDate)
    if (endDate) params.append('end_date', endDate)
    params.append('limit', String(limit))
    params.append('offset', String(offset))
    return `${API_BASE_URL}/api/admin/orders?${params.toString()}`
  },
  ORDER_ITEM: (id: number) => `${API_BASE_URL}/api/admin/orders/${id}`,
} as const

export const ADDRESS_ENDPOINTS = {
  LIST: `${API_BASE_URL}/api/addresses`,
  CREATE: `${API_BASE_URL}/api/addresses`,
  ITEM: (id: number) => `${API_BASE_URL}/api/addresses/${id}`,
  DEFAULT: (id: number) => `${API_BASE_URL}/api/addresses/${id}/default`,
} as const

export const CART_ENDPOINTS = {
  GET: `${API_BASE_URL}/api/cart`,
  ADD: `${API_BASE_URL}/api/cart`,
  UPDATE_ITEM: (id: number) => `${API_BASE_URL}/api/cart/items/${id}`,
  REMOVE_ITEM: (id: number) => `${API_BASE_URL}/api/cart/items/${id}`,
  CLEAR: `${API_BASE_URL}/api/cart`,
  SYNC: `${API_BASE_URL}/api/cart/sync`,
} as const

export const WISHLIST_ENDPOINTS = {
  GET: `${API_BASE_URL}/api/wishlist`,
  ADD: `${API_BASE_URL}/api/wishlist`,
  REMOVE_ITEM: (productId: number) => `${API_BASE_URL}/api/wishlist/items/${productId}`,
  MOVE_TO_CART: `${API_BASE_URL}/api/wishlist/move-to-cart`,
} as const

export const ORDER_ENDPOINTS = {
  CHECKOUT_SUMMARY: `${API_BASE_URL}/api/checkout/summary`,
  CREATE: `${API_BASE_URL}/api/orders`,
  LIST: `${API_BASE_URL}/api/orders`,
  ITEM: (id: number) => `${API_BASE_URL}/api/orders/${id}`,
  CANCEL: (id: number) => `${API_BASE_URL}/api/orders/${id}/cancel`,
  RETURN_ITEM: (itemId: number) => `${API_BASE_URL}/api/orders/items/${itemId}/return`,
  RETURN_OPTIONS: (itemId: number) => `${API_BASE_URL}/api/orders/items/${itemId}/return-options`,
  RETURN_EVIDENCE: `${API_BASE_URL}/api/orders/returns/evidence`,
  RETURNS: `${API_BASE_URL}/api/orders/returns`,
  RETURN_DETAIL: (id: number) => `${API_BASE_URL}/api/orders/returns/${id}`,
} as const

export const STORE_ENDPOINTS = {
  PUBLIC_PROFILE: (sellerId: number | string) => `${API_BASE_URL}/api/stores/${sellerId}`,
  UPDATE_STORE: `${API_BASE_URL}/api/seller/store`,
  ANALYTICS: `${API_BASE_URL}/api/seller/analytics`,
} as const

export const HOMEPAGE_ENDPOINTS = {
  PUBLIC: `${API_BASE_URL}/api/homepage`,
  ADMIN_DRAFT: `${API_BASE_URL}/api/admin/homepage`,
  ADMIN_SECTION: (sectionKey: string) => `${API_BASE_URL}/api/admin/homepage/sections/${sectionKey}`,
  ADMIN_SECTION_ITEMS: (sectionKey: string) => `${API_BASE_URL}/api/admin/homepage/sections/${sectionKey}/items`,
  ADMIN_SECTION_ITEM: (sectionKey: string, itemId: number) =>
    `${API_BASE_URL}/api/admin/homepage/sections/${sectionKey}/items/${itemId}`,
  ADMIN_SECTION_ITEMS_REORDER: (sectionKey: string) =>
    `${API_BASE_URL}/api/admin/homepage/sections/${sectionKey}/items/reorder`,
  ADMIN_REORDER: `${API_BASE_URL}/api/admin/homepage/reorder`,
  ADMIN_PUBLISH: `${API_BASE_URL}/api/admin/homepage/publish`,
  ADMIN_DISCARD: `${API_BASE_URL}/api/admin/homepage/discard-draft`,
  ADMIN_CATALOG_PRODUCTS: (search?: string, categoryId?: number, limit = 20, offset = 0) => {
    const params = new URLSearchParams()
    if (search && search.trim()) params.append('search', search.trim())
    if (categoryId) params.append('category_id', String(categoryId))
    params.append('limit', String(limit))
    params.append('offset', String(offset))
    return `${API_BASE_URL}/api/admin/homepage/catalog/products?${params.toString()}`
  },
  ADMIN_CATALOG_CATEGORIES: `${API_BASE_URL}/api/admin/homepage/catalog/categories`,
} as const
