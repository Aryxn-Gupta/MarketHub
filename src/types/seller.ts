

export type SellerStatus = 'DRAFT' | 'PENDING' | 'APPROVED' | 'REJECTED'

export type SellerActiveTab =
  | 'overview'
  | 'analytics'
  | 'products'
  | 'inventory'
  | 'orders'
  | 'returns'
  | 'refunds'
  | 'reviews'
  | 'inquiries'
  | 'profile'

export interface CustomerReviewItem {
  id: number
  product_id?: number
  product_name?: string
  buyer_id?: number
  customer_name: string
  rating: number
  review_title?: string
  review_text: string
  seller_response?: string | null
  seller_response_at?: string | null
  created_at: string
  verified_purchase?: boolean
  helpful_count?: number
}

export interface PaginatedSellerReviews {
  total: number
  reviews: CustomerReviewItem[]
}

export interface SalesTrendPoint {
  date: string
  sales: number
  orders: number
  paid_sales?: number
  units?: number
}

export interface OrderTrendPoint {
  date: string
  orders: number
  delivered?: number
  delivered_orders?: number
  in_progress?: number
  in_progress_orders?: number
  cancelled?: number
}

export interface TopSellingProduct {
  product_id: number
  name: string
  units_sold: number
  revenue: number
  image_url?: string | null
  sku?: string | null
  current_stock?: number
  is_active?: boolean
}

export interface SellerAnalyticsData {
  period: string
  period_start?: string
  period_end?: string
  gross_sales: number
  total_sales: number
  paid_revenue: number
  refunds_amount: number
  seller_earnings: number
  total_orders: number
  average_order_value: number
  total_products: number
  active_products: number
  inactive_products?: number
  total_inventory?: number
  low_stock_products: number
  out_of_stock_products: number
  pending_orders: number
  processing_orders: number
  ready_to_ship_orders: number
  shipped_orders: number
  delivered_orders: number
  cancelled_orders: number
  total_returns: number
  pending_returns: number
  total_refunds?: number
  pending_refunds?: number
  sales_trend: SalesTrendPoint[]
  orders_trend?: OrderTrendPoint[]
  top_products: TopSellingProduct[]
}

export interface SellerInquiryReplyItem {
  id: number
  message: string
  sender_role: string
  sender_name?: string | null
  created_at: string
}

export interface SellerInquiryItem {
  id: number
  subject: string
  message?: string
  question?: string
  status: string
  priority?: string
  created_at: string
  updated_at?: string
  product_id?: number | null
  product_title?: string | null
  product_name?: string | null
  user_name?: string | null
  customer_name?: string | null
  customer_email?: string | null
  is_public?: boolean
  replies: SellerInquiryReplyItem[]
}

export interface SellerInquiriesListResponse {
  inquiries: SellerInquiryItem[]
  total: number
}

export interface SellerReviewsSummary {
  average_rating: number
  total_reviews: number
  rating_distribution: {
    stars: number
    count: number
    percentage: number
  }[]
}

// --- Application & Onboarding ---

export interface SellerApplicationCreatePayload {
  shop_name: string
  phone?: string
  business_type?: string
  gstin?: string
  pan_number?: string
  business_email?: string
  business_phone?: string
  business_address?: string
  city?: string
  state?: string
  pincode?: string
  country?: string
  pickup_address?: string
  categories?: string[] | string
  business_description?: string
}

export interface SellerRegisterRequest {
  name: string
  email: string
  password?: string
  shop_name: string
  phone?: string
  business_type?: string
  gstin?: string
  pan_number?: string
  business_email?: string
  business_phone?: string
  business_address?: string
  city?: string
  state?: string
  pincode?: string
  country?: string
  pickup_address?: string
  categories?: string[] | string
  business_description?: string
  agree_terms?: boolean
}

export interface SellerRegisterResponse {
  access_token: string
  token_type: string
  message: string
  user: {
    id: number
    name: string
    email: string
    role: string
    seller_approval_pending_ack?: boolean
  }
  application: {
    id: number
    shop_name: string
    status: SellerStatus
    created_at?: string | null
    notification_status?: string | null
  }
}

export interface SellerApplicationStatusResponse {
  has_applied: boolean
  application_id?: number
  shop_name?: string
  status: SellerStatus | null
  current_step?: number
  created_at?: string | null
  reviewed_at?: string | null
  approval_acknowledged_at?: string | null
  is_approval_acknowledged?: boolean
  needs_approval_ack?: boolean
  rejection_reason?: string | null
  can_reapply?: boolean
  reapply_available_at?: string | null
  days_remaining?: number
  cooldown_days?: number
  message: string
}

export interface SellerDraftPayload {
  name?: string
  email?: string
  password?: string
  phone?: string
  shop_name?: string
  business_type?: string
  gstin?: string
  pan_number?: string
  business_email?: string
  business_phone?: string
  business_address?: string
  city?: string
  state?: string
  pincode?: string
  country?: string
  pickup_address?: string
  categories?: string[]
  business_description?: string
  current_step: number
}

export interface SellerDraftResponse {
  has_draft: boolean
  current_step: number
  application_id?: number | null
  status?: SellerStatus | null
  access_token?: string
  token_type?: string
  user?: {
    id: number
    name: string
    email: string
    role: string
  }
  data?: {
    name?: string
    email?: string
    phone?: string
    shop_name?: string
    business_type?: string
    gstin?: string
    pan_number?: string
    business_email?: string
    business_phone?: string
    business_address?: string
    city?: string
    state?: string
    pincode?: string
    country?: string
    pickup_address?: string
    categories?: string[]
    business_description?: string
  }
  message?: string
}

export interface SellerApplicationSubmitResponse {
  message: string
  application: {
    id: number
    shop_name: string
    status: SellerStatus
    created_at?: string | null
  }
}

export interface SellerDashboardResponse {
  message: string
  seller_id: number
  seller_name: string
  shop_name?: string
}

// --- Categories & Products ---

export interface SellerCategory {
  id: number
  name: string
  slug: string
  description?: string | null
  image_url?: string | null
  product_count?: number
}

export interface SellerProductVariant {
  id: number
  product_id: number
  sku: string
  title: string
  attributes?: Record<string, string | number>
  price: number
  stock_quantity: number
  is_active: boolean
  is_in_stock?: boolean
}

export interface ProductVariantCreatePayload {
  sku: string
  title: string
  attributes?: Record<string, string | number>
  price: number
  stock_quantity: number
  is_active?: boolean
}

export interface ProductVariantUpdatePayload {
  sku?: string
  title?: string
  attributes?: Record<string, string | number>
  price?: number
  stock_quantity?: number
  is_active?: boolean
}

export interface SellerProduct {
  id: number
  seller_id: number
  category_id: number
  category_name?: string | null
  name: string
  description?: string | null
  price: number
  sku?: string | null
  image_url?: string | null
  stock_quantity: number
  is_active: boolean
  variants_count?: number
  variants?: SellerProductVariant[]
  moderation_status?: 'APPROVED' | 'SUSPENDED'
  moderation_reason?: string | null
  created_at?: string | null
  updated_at?: string | null
}

export interface ImageUploadResponse {
  image_url: string
  filename: string
  message: string
}

// In typescript, boolean is boolean
export interface ProductCreatePayload {
  name: string
  description?: string
  price: number
  category_id: number
  sku?: string
  image_url?: string
  stock_quantity: number
  is_active?: boolean
}

export interface ProductUpdatePayload {
  name?: string
  description?: string
  price?: number
  category_id?: number
  sku?: string
  image_url?: string
  stock_quantity?: number
  is_active?: boolean
}

export interface SellerProductsListResponse {
  total: number
  products: SellerProduct[]
}

// --- Inventory ---

export interface InventoryItem {
  id: number
  name: string
  sku: string
  category_name?: string | null
  price: number
  stock_quantity: number
  is_active: boolean
  has_variants?: boolean
  variants_count?: number
  is_low_stock: boolean
  is_out_of_stock: boolean
  updated_at?: string | null
}

export interface SellerInventoryResponse {
  total: number
  inventory: InventoryItem[]
}

export interface InventoryAdjustmentPayload {
  change_quantity: number
  reason: string
  notes?: string
}

export interface InventoryAdjustmentItem {
  id: number
  product_id: number
  product_name?: string | null
  seller_id: number
  change_quantity: number
  previous_stock: number
  new_stock: number
  reason: string
  notes?: string | null
  created_at?: string | null
}

// --- Orders & Fulfillment ---

export type FulfillmentStatus = 'PENDING' | 'PROCESSING' | 'READY_TO_SHIP' | 'SHIPPED' | 'DELIVERED' | 'CANCELLED'

export interface SellerOrderItem {
  id: number
  order_id: number
  product_id: number
  product_name: string
  product_image?: string | null
  quantity: number
  price_at_purchase: number
  total_item_price: number
  fulfillment_status: FulfillmentStatus
  tracking_number?: string | null
  carrier_name?: string | null
  order_date?: string | null
  customer_name: string
  customer_email: string
  shipping_address: string
  payment_status: string
  updated_at?: string | null
}

export interface SellerOrdersListResponse {
  total: number
  orders: SellerOrderItem[]
}

export interface FulfillmentUpdatePayload {
  fulfillment_status: FulfillmentStatus
  tracking_number?: string
  carrier_name?: string
}

// --- Returns & Refunds ---

export type ReturnStatus =
  | 'PENDING'
  | 'ACCEPTED'
  | 'REJECTED'
  | 'PICKUP_IN_PROGRESS'
  | 'RECEIVED'
  | 'INSPECTION'
  | 'APPROVED'
  | 'COMPLETED'
  | 'CANCELLED'

export interface SellerReturnItem {
  id: number
  order_item_id: number
  order_id: number
  product_id: number
  product_name: string
  quantity: number
  reason: string
  status: ReturnStatus
  request_type?: 'RETURN' | 'EXCHANGE' | 'REPLACEMENT' | string
  requested_variant_id?: number | null
  price_difference_amount?: number | null
  price_difference_status?: string | null
  evidence_urls?: string[]
  pickup_status?: string
  pickup?: {
    pickup_mode: 'MANUAL' | 'SHIPROCKET' | string
    pickup_name?: string | null
    pickup_phone?: string | null
    pickup_address?: string | null
    pickup_city?: string | null
    pickup_state?: string | null
    pickup_pincode?: string | null
    scheduled_at?: string | null
    courier_name?: string | null
    tracking_number?: string | null
    tracking_url?: string | null
  } | null
  inspection_passed?: boolean | null
  inspection_notes?: string | null
  replacement_tracking_number?: string | null
  replacement_dispatched_at?: string | null
  seller_notes?: string | null
  customer_name: string
  created_at?: string | null
  updated_at?: string | null
}

export interface SellerReturnsListResponse {
  total: number
  returns: SellerReturnItem[]
}

export interface ReturnReviewPayload {
  status: 'ACCEPTED' | 'REJECTED'
  seller_notes?: string
  restock_inventory?: boolean
}

export interface PickupSchedulePayload {
  scheduled_at: string
  pickup_name: string
  pickup_phone: string
  pickup_address: string
  pickup_city: string
  pickup_state: string
  pickup_pincode: string
  courier_name?: string
  tracking_number?: string
  tracking_url?: string
}

export interface PickupStatusPayload {
  status: 'ASSIGNED' | 'PICKED_UP' | 'IN_TRANSIT' | 'DELIVERED_TO_SELLER' | 'FAILED' | 'CANCELLED'
  description?: string
  location?: string
  courier_name?: string
  tracking_number?: string
  tracking_url?: string
  failure_reason?: string
}

export interface ReturnInspectionPayload {
  passed: boolean
  notes: string
}

export interface ReplacementDispatchPayload {
  carrier_name: string
  tracking_number: string
  tracking_url?: string
}

export type RefundStatus = 'REQUESTED' | 'APPROVED' | 'PROCESSED' | 'REJECTED'

export interface SellerRefundItem {
  id: number
  order_item_id: number
  order_id: number
  product_name: string
  amount: number
  reason: string
  status: RefundStatus
  notes?: string | null
  customer_name: string
  created_at?: string | null
  updated_at?: string | null
}

export interface SellerRefundsListResponse {
  total: number
  refunds: SellerRefundItem[]
}

export interface RefundReviewPayload {
  status: 'APPROVED' | 'PROCESSED' | 'REJECTED'
  notes?: string
}

// --- Overview Stats & Profile ---

export interface SellerOverviewStats {
  shop_name: string
  total_products: number
  active_products: number
  inactive_products: number
  low_stock_products: number
  out_of_stock_products: number
  total_inventory?: number
  new_orders: number
  processing_orders: number
  ready_to_ship_orders?: number
  awaiting_shipment: number
  shipped_orders?: number
  completed_orders: number
  cancelled_orders?: number
  total_orders?: number
  pending_returns: number
  pending_refunds: number
  total_sales: number
  gross_sales?: number
  paid_revenue?: number
  refunds_amount?: number
  net_earnings?: number
  recent_orders: SellerOrderItem[]
  low_stock_items: SellerProduct[]
}

export interface SellerShopProfile {
  seller_id: number
  seller_name: string
  seller_email: string
  shop_name: string
  logo_url?: string | null
  banner_url?: string | null
  business_description?: string | null
  business_type?: string | null
  city?: string | null
  state?: string | null
  application_status: string
  member_since?: string | null
  approved_at?: string | null
  total_products: number
  total_orders: number
}

// Aliases for compatibility
export type SellerProfile = SellerShopProfile
export type CreateProductPayload = ProductCreatePayload
export type UpdateProductPayload = ProductUpdatePayload
export type StockAdjustmentPayload = InventoryAdjustmentPayload
export type UpdateFulfillmentPayload = FulfillmentUpdatePayload
export type UpdateReturnPayload = ReturnReviewPayload
export type UpdateRefundPayload = RefundReviewPayload
export type SellerReturnRequest = SellerReturnItem
export type SellerRefundRequest = SellerRefundItem
export type SellerOrder = SellerOrderItem
export type SellerTab = SellerActiveTab

export interface UpdateSellerProfilePayload {
  shop_name?: string
  logo_url?: string | null
  banner_url?: string | null
  business_description?: string | null
  business_type?: string | null
  city?: string | null
  state?: string | null
}
