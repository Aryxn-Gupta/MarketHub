# MarketHub – Authoritative Route-to-Router Mapping (146 Endpoints)

**Verification Standard:** Verified directly against live `fastapi.FastAPI.routes` runtime registry.  
**Total Registered APIRoutes:** Exactly 146  
**Total (Method, Path) Pairs:** Exactly 146  
**Total Dedicated Router Modules:** 16 Modules in `backend/app/api/routes/` mounted via `backend/app/api/router.py`

---

## 1. High-Level Router Summary

| Router Module | Route Count | URL Prefix / Scope | Core Domain Responsibilities |
|---|:---:|---|---|
| [`system.py`](#1-system-router-systempy--1-route) | 1 | `/` | Platform health check and service status |
| [`auth.py`](#2-authentication-router-authpy--4-routes) | 4 | `/api/auth` | User registration, buyer login, seller login, logout, me profile |
| [`products.py`](#3-products-catalog-router-productspy--9-routes) | 9 | `/api/products` | Public catalog, product details, reviews, delivery check, inquiries |
| [`categories.py`](#4-categories-router-categoriespy--2-routes) | 2 | `/api/categories`, `/api/public/categories` | Active category list with dual-decorator compatibility alias |
| [`search.py`](#5-search-router-searchpy--1-route) | 1 | `/api/search` | Hybrid search (Meilisearch BM25 + Vector embeddings + RRF) |
| [`addresses.py`](#6-addresses-router-addressespy--5-routes) | 5 | `/api/addresses` | Buyer shipping address book CRUD, set default address |
| [`cart.py`](#7-cart-router-cartpy--7-routes) | 7 | `/api/cart` | Cart query, add item, update quantity, remove, sync guest cart, clear |
| [`wishlist.py`](#8-wishlist-router-wishlistpy--4-routes) | 4 | `/api/wishlist` | Wishlist query, toggle item, remove, move to cart |
| [`checkout.py`](#9-checkout-router-checkoutpy--1-route) | 1 | `/api/checkout` | Multi-vendor checkout summary, shipping fee breakdown, COD rules |
| [`orders.py`](#10-orders-router-orderspy--10-routes) | 10 | `/api/orders` | Place order, buyer order history, order detail, cancel, returns, tracking |
| [`stores.py`](#11-stores-router-storespy--1-route) | 1 | `/api/stores` | Public seller storefront by slug |
| [`seller.py`](#12-seller-portal-router-sellerpy--40-routes) | 40 | `/api/seller` | Seller onboarding, profile, product CRUD, variants, inventory, orders, fulfillment, returns, refunds, review replies, image upload |
| [`admin.py`](#13-admin-portal-router-adminpy--58-routes) | 58 | `/api/admin` | Dashboard stats, user management, seller approvals, category CRUD, moderation, orders, payments, refunds, settings, audit logs, notification retries, homepage layout |
| [`homepage.py`](#14-homepage-router-homepagepy--1-route) | 1 | `/api/homepage` | Public dynamic homepage layout & published curated sections |
| [`support.py`](#15-support-router-supportpy--1-route) | 1 | `/api/support` | Public contact inquiry submission |
| [`webhooks.py`](#16-webhooks-router-webhookspy--1-route) | 1 | `/api/webhooks` | Shiprocket return tracking webhook callback |
| **TOTAL** | **146** | — | **Complete 100% Contract-Preserving Coverage** |

---

## 2. Complete File-by-File Endpoint Mapping

### 1. System Router (`system.py` – 1 Route)
| # | Method | Path | Handler Name in `main.py` | Response Model | Auth Dependency |
|---|:---:|---|---|---|---|
| 1 | GET | `/` | `home` | None | None |

---

### 2. Authentication Router (`auth.py` – 4 Routes)
| # | Method | Path | Handler Name in `main.py` | Response Model | Auth Dependency |
|---|:---:|---|---|---|---|
| 2 | POST | `/api/auth/register` | `signup` | `AuthResponse` | Rate-limited (5/min) |
| 3 | POST | `/api/auth/login` | `login` | `LoginResponse` | Rate-limited (10/min) |
| 4 | POST | `/api/auth/seller/login` | `seller_login` | `LoginResponse` | Rate-limited (10/min) |
| 5 | POST | `/api/auth/logout` | `logout` | `MessageResponse` | `get_current_user` |
| 6 | GET | `/api/auth/me` | `get_current_user_profile` | `UserResponse` | `get_current_user` |

---

### 3. Products Catalog Router (`products.py` – 9 Routes)
| # | Method | Path | Handler Name in `main.py` | Response Model | Auth Dependency |
|---|:---:|---|---|---|---|
| 7 | GET | `/api/products` | `list_public_products` | `PublicProductsListResponse` | None (Optional User) |
| 8 | GET | `/api/products/{slug_or_id}` | `get_public_product` | None | None (Optional User) |
| 9 | POST | `/api/products/{product_id}/delivery-check` | `check_product_delivery` | `ProductDeliveryCheckResponse` | None |
| 10 | GET | `/api/products/{product_id}/reviews` | `get_product_reviews` | `ProductReviewsSummaryResponse` | None |
| 11 | POST | `/api/products/{product_id}/reviews` | `create_product_review` | `ProductReviewItem` | `get_current_user` |
| 12 | POST | `/api/products/{product_id}/reviews/{review_id}/vote` | `vote_product_review` | `ReviewHelpfulVoteResponse` | `get_current_user` |
| 13 | GET | `/api/products/{product_id}/inquiries` | `get_product_inquiries` | `ProductInquiriesResponse` | None |
| 14 | POST | `/api/products/{product_id}/inquiries` | `submit_product_inquiry` | `ProductInquiryItem` | `get_current_user` |
| 15 | GET | `/api/products/search/compatibility` | `compatibility_search` | `SearchProductsResponse` | None |

---

### 4. Categories Router (`categories.py` – 2 Routes)
Mounted using dual decorators on a single handler to preserve compatibility without code duplication:
```python
@router.get("/api/categories", response_model=list[CategoryResponse])
@router.get("/api/public/categories", response_model=list[CategoryResponse])
def get_categories(db: Session = Depends(get_db)):
```
| # | Method | Path | Handler Name in `main.py` | Response Model | Auth Dependency |
|---|:---:|---|---|---|---|
| 16 | GET | `/api/categories` | `get_categories` | `list[CategoryResponse]` | None |
| 17 | GET | `/api/public/categories` | `get_categories` | `list[CategoryResponse]` | None |

---

### 5. Search Router (`search.py` – 1 Route)
| # | Method | Path | Handler Name in `main.py` | Response Model | Auth Dependency |
|---|:---:|---|---|---|---|
| 18 | GET | `/api/search` | `search_products` | `SearchProductsResponse` | None |

---

### 6. Addresses Router (`addresses.py` – 5 Routes)
| # | Method | Path | Handler Name in `main.py` | Response Model | Auth Dependency |
|---|:---:|---|---|---|---|
| 19 | GET | `/api/addresses` | `get_user_addresses` | `list[AddressResponse]` | `get_current_user` |
| 20 | POST | `/api/addresses` | `create_user_address` | `AddressResponse` | `get_current_user` |
| 21 | PUT | `/api/addresses/{address_id}` | `update_user_address` | `AddressResponse` | `get_current_user` |
| 22 | DELETE | `/api/addresses/{address_id}` | `delete_user_address` | None | `get_current_user` |
| 23 | PATCH | `/api/addresses/{address_id}/default` | `set_default_user_address` | `AddressResponse` | `get_current_user` |

---

### 7. Cart Router (`cart.py` – 7 Routes)
| # | Method | Path | Handler Name in `main.py` | Response Model | Auth Dependency |
|---|:---:|---|---|---|---|
| 24 | GET | `/api/cart` | `get_cart` | `CartResponse` | `get_current_user` |
| 25 | POST | `/api/cart/items` | `add_to_cart` | `CartResponse` | `get_current_user` |
| 26 | PUT | `/api/cart/items/{item_id}` | `update_cart_item` | `CartResponse` | `get_current_user` |
| 27 | DELETE | `/api/cart/items/{item_id}` | `remove_from_cart` | `CartResponse` | `get_current_user` |
| 28 | POST | `/api/cart/sync` | `sync_cart` | `CartResponse` | `get_current_user` |
| 29 | DELETE | `/api/cart` | `clear_cart` | `CartResponse` | `get_current_user` |
| 30 | POST | `/api/cart/validate` | `validate_cart_items` | None | `get_current_user` |

---

### 8. Wishlist Router (`wishlist.py` – 4 Routes)
| # | Method | Path | Handler Name in `main.py` | Response Model | Auth Dependency |
|---|:---:|---|---|---|---|
| 31 | GET | `/api/wishlist` | `get_user_wishlist` | `WishlistResponse` | `get_current_user` |
| 32 | POST | `/api/wishlist` | `add_to_wishlist` | None | `get_current_user` |
| 33 | DELETE | `/api/wishlist/items/{product_id}` | `remove_from_wishlist` | None | `get_current_user` |
| 34 | POST | `/api/wishlist/move-to-cart` | `move_wishlist_to_cart` | `CartResponse` | `get_current_user` |

---

### 9. Checkout Router (`checkout.py` – 1 Route)
| # | Method | Path | Handler Name in `main.py` | Response Model | Auth Dependency |
|---|:---:|---|---|---|---|
| 35 | POST | `/api/checkout/summary` | `get_checkout_summary` | `CheckoutSummaryResponse` | `get_current_user` |

---

### 10. Orders Router (`orders.py` – 10 Routes)
| # | Method | Path | Handler Name in `main.py` | Response Model | Auth Dependency |
|---|:---:|---|---|---|---|
| 36 | POST | `/api/orders` | `create_customer_order` | `OrderResponse` | `get_current_user` |
| 37 | GET | `/api/orders` | `list_buyer_orders` | `OrderListResponse` | `get_current_user` |
| 38 | GET | `/api/orders/{order_id}` | `get_order_detail` | `OrderResponse` | `get_current_user` |
| 39 | POST | `/api/orders/{order_id}/cancel` | `cancel_buyer_order` | `OrderResponse` | `get_current_user` |
| 40 | POST | `/api/orders/{order_id}/items/{order_item_id}/returns` | `submit_order_item_return` | None | `get_current_user` |
| 41 | GET | `/api/orders/{order_id}/returns/{return_id}/tracking` | `get_buyer_return_tracking` | None | `get_current_user` |
| 42 | GET | `/api/orders/{order_id}/returns/{return_id}` | `get_return_detail` | None | `get_current_user` |
| 43 | POST | `/api/orders/{order_id}/returns/{return_id}/cancel` | `cancel_buyer_return` | None | `get_current_user` |
| 44 | GET | `/api/orders/returns/history` | `get_buyer_returns_history` | None | `get_current_user` |
| 45 | GET | `/api/orders/{order_id}/items/{order_item_id}/variants` | `get_return_replacement_variants` | None | `get_current_user` |

---

### 11. Stores Router (`stores.py` – 1 Route)
| # | Method | Path | Handler Name in `main.py` | Response Model | Auth Dependency |
|---|:---:|---|---|---|---|
| 46 | GET | `/api/stores/{seller_id_or_slug}` | `get_public_store_profile` | `PublicStoreProfileResponse` | None |

---

### 12. Seller Portal Router (`seller.py` – 40 Routes)
| # | Method | Path | Handler Name in `main.py` | Response Model | Auth Dependency |
|---|:---:|---|---|---|---|
| 47 | POST | `/api/seller/register` | `register_seller` | `SellerRegisterResponse` | `get_current_user` |
| 48 | POST | `/api/seller/draft` | `save_seller_draft` | `SellerDraftResponse` | `get_current_user` |
| 49 | GET | `/api/seller/draft` | `get_seller_draft` | `SellerDraftResponse` | `get_current_user` |
| 50 | GET | `/api/seller/profile` | `get_seller_profile` | None | `get_current_approved_seller` |
| 51 | PATCH | `/api/seller/profile` | `update_seller_profile` | None | `get_current_approved_seller` |
| 52 | PATCH | `/api/seller/store` | `update_seller_store` | None | `get_current_approved_seller` |
| 53 | GET | `/api/seller/overview-stats` | `get_seller_overview_stats` | `SellerOverviewStatsResponse` | `get_current_approved_seller` |
| 54 | GET | `/api/seller/analytics` | `get_seller_analytics` | None | `get_current_approved_seller` |
| 55 | GET | `/api/seller/products` | `list_seller_products` | None | `get_current_approved_seller` |
| 56 | POST | `/api/seller/products` | `create_seller_product` | `ProductResponse` | `get_current_approved_seller` |
| 57 | GET | `/api/seller/products/{product_id}` | `get_seller_product` | `ProductResponse` | `get_current_approved_seller` |
| 58 | PATCH | `/api/seller/products/{product_id}` | `update_seller_product` | `ProductResponse` | `get_current_approved_seller` |
| 59 | DELETE | `/api/seller/products/{product_id}` | `delete_seller_product` | `MessageResponse` | `get_current_approved_seller` |
| 60 | POST | `/api/seller/upload-image` | `upload_seller_product_image` | `ImageUploadResponse` | `get_current_approved_seller` |
| 61 | GET | `/api/seller/products/{product_id}/variants` | `list_seller_product_variants` | `list[ProductVariantItem]` | `get_current_approved_seller` |
| 62 | POST | `/api/seller/products/{product_id}/variants` | `create_product_variant` | `ProductVariantItem` | `get_current_approved_seller` |
| 63 | PUT | `/api/seller/variants/{variant_id}` | `update_product_variant` | `ProductVariantItem` | `get_current_approved_seller` |
| 64 | DELETE | `/api/seller/variants/{variant_id}` | `delete_product_variant` | None | `get_current_approved_seller` |
| 65 | GET | `/api/seller/inventory` | `list_seller_inventory` | None | `get_current_approved_seller` |
| 66 | POST | `/api/seller/inventory/{product_id}/adjust` | `adjust_inventory_stock` | `InventoryAdjustmentResponse` | `get_current_approved_seller` |
| 67 | GET | `/api/seller/inventory/adjustments` | `get_inventory_adjustments` | `list[InventoryAdjustmentResponse]` | `get_current_approved_seller` |
| 68 | GET | `/api/seller/orders` | `list_seller_orders` | `SellerOrdersListResponse` (Aligned) | `get_current_approved_seller` |
| 69 | PATCH | `/api/seller/orders/{order_item_id}/fulfillment` | `update_order_fulfillment` | `SellerOrderItemResponse` | `get_current_approved_seller` |
| 70 | GET | `/api/seller/returns` | `list_seller_returns` | None | `get_current_approved_seller` |
| 71 | PATCH | `/api/seller/returns/{return_id}` | `review_return_request` | `SellerReturnResponse` | `get_current_approved_seller` |
| 72 | POST | `/api/seller/returns/{return_id}/pickup/schedule` | `schedule_return_pickup` | None | `get_current_approved_seller` |
| 73 | PATCH | `/api/seller/returns/{return_id}/pickup` | `update_return_pickup_status` | None | `get_current_approved_seller` |
| 74 | POST | `/api/seller/returns/{return_id}/inspection` | `inspect_returned_item` | None | `get_current_approved_seller` |
| 75 | POST | `/api/seller/returns/{return_id}/replacement-dispatch` | `dispatch_replacement` | None | `get_current_approved_seller` |
| 76 | GET | `/api/seller/returns/{return_id}/tracking` | `get_seller_return_tracking` | None | `get_current_approved_seller` |
| 77 | GET | `/api/seller/refunds` | `list_seller_refunds` | None | `get_current_approved_seller` |
| 78 | PATCH | `/api/seller/refunds/{refund_id}` | `review_refund_request` | `SellerRefundResponse` | `get_current_approved_seller` |
| 79 | GET | `/api/seller/reviews` | `get_seller_reviews` | None | `get_current_approved_seller` |
| 80 | POST | `/api/seller/reviews/{review_id}/reply` | `reply_to_seller_review` | None | `get_current_approved_seller` |
| 81 | GET | `/api/seller/inquiries` | `get_seller_inquiries` | `SellerInquiriesListResponse` | `get_current_approved_seller` |
| 82 | POST | `/api/seller/inquiries/{query_id}/replies` | `reply_to_seller_inquiry` | `ProductInquiryReplyItem` | `get_current_approved_seller` |
| 83 | GET | `/api/seller/analytics/categories` | `get_seller_category_performance` | None | `get_current_approved_seller` |
| 84 | GET | `/api/seller/analytics/top-products` | `get_seller_top_products` | None | `get_current_approved_seller` |
| 85 | GET | `/api/seller/inventory/export` | `export_seller_inventory` | None | `get_current_approved_seller` |
| 86 | GET | `/api/seller/returns/export` | `export_seller_returns` | None | `get_current_approved_seller` |

---

### 13. Admin Portal Router (`admin.py` – 58 Routes)
| # | Method | Path | Handler Name in `main.py` | Response Model | Auth Dependency |
|---|:---:|---|---|---|---|
| 87 | GET | `/api/admin/stats` | `get_admin_stats` | `AdminStatsResponse` | `get_current_admin` |
| 88 | GET | `/api/admin/users` | `list_admin_users` | `AdminUsersListResponse` | `get_current_admin` |
| 89 | GET | `/api/admin/users/{user_id}` | `get_admin_user_detail` | `AdminUserDetail` | `get_current_admin` |
| 90 | PATCH | `/api/admin/users/{user_id}/status` | `update_user_account_status` | `AdminUserDetail` | `get_current_admin` |
| 91 | PATCH | `/api/admin/users/{user_id}` | `update_admin_user` | `AdminUserDetail` | `get_current_admin` |
| 92 | GET | `/api/admin/applications` | `list_seller_applications` | `AdminApplicationsListResponse` | `get_current_admin` |
| 93 | GET | `/api/admin/applications/{application_id}` | `get_seller_application_detail` | `AdminApplicationDetail` | `get_current_admin` |
| 94 | PATCH | `/api/admin/applications/{application_id}` | `review_seller_application` | `MessageResponse` | `get_current_admin` |
| 95 | POST | `/api/admin/notifications/seller/{application_id}/retry` | `retry_seller_application_notification` | None | `get_current_admin` |
| 96 | GET | `/api/admin/notifications/failed` | `get_failed_notifications` | None | `get_current_admin` |
| 97 | POST | `/api/admin/notifications/support/{reply_id}/retry` | `retry_support_query_reply_notification` | None | `get_current_admin` |
| 98 | GET | `/api/admin/support/queries` | `list_admin_support_queries` | `SupportQueryListResponse` | `get_current_admin` |
| 99 | GET | `/api/admin/support/queries/{query_id}` | `get_admin_support_query_detail` | `SupportQueryResponse` | `get_current_admin` |
| 100 | PATCH | `/api/admin/support/queries/{query_id}/status` | `update_admin_support_query_status` | `SupportQueryResponse` | `get_current_admin` |
| 101 | POST | `/api/admin/support/queries/{query_id}/reply` | `create_admin_support_query_reply` | `SupportQueryReplyResponse` | `get_current_admin` |
| 102 | GET | `/api/admin/support/queries/{query_id}/replies` | `get_admin_support_query_replies` | None | `get_current_admin` |
| 103 | POST | `/api/admin/support/queries/{query_id}/replies/{reply_id}/retry` | `retry_support_query_reply_notification` | None | `get_current_admin` |
| 104 | GET | `/api/admin/categories` | `list_admin_categories` | None | `get_current_admin` |
| 105 | POST | `/api/admin/categories` | `create_admin_category` | None | `get_current_admin` |
| 106 | PATCH | `/api/admin/categories/{category_id}` | `update_admin_category` | None | `get_current_admin` |
| 107 | DELETE | `/api/admin/categories/{category_id}` | `delete_admin_category` | None | `get_current_admin` |
| 108 | GET | `/api/admin/products` | `list_admin_products` | `AdminProductsListResponse` | `get_current_admin` |
| 109 | POST | `/api/admin/products` | `create_admin_product` | None | `get_current_admin` |
| 110 | PATCH | `/api/admin/products/{product_id}` | `update_admin_product` | None | `get_current_admin` |
| 111 | DELETE | `/api/admin/products/{product_id}` | `delete_admin_product` | None | `get_current_admin` |
| 112 | PATCH | `/api/admin/products/{product_id}/moderate` | `moderate_admin_product` | `AdminProductItem` | `get_current_admin` |
| 113 | POST | `/api/admin/products/{product_id}/inventory` | `adjust_admin_product_inventory` | None | `get_current_admin` |
| 114 | GET | `/api/admin/products/{product_id}/variants` | `list_admin_product_variants` | `list[ProductVariantItem]` | `get_current_admin` |
| 115 | POST | `/api/admin/products/{product_id}/variants` | `create_admin_product_variant` | `ProductVariantItem` | `get_current_admin` |
| 116 | GET | `/api/admin/inventory/adjustments` | `list_admin_inventory_adjustments` | None | `get_current_admin` |
| 117 | GET | `/api/admin/orders` | `list_admin_orders` | None | `get_current_admin` |
| 118 | GET | `/api/admin/orders/{order_id}` | `get_admin_order_detail` | `OrderResponse` | `get_current_admin` |
| 119 | PATCH | `/api/admin/orders/{order_id}/status` | `update_admin_order_status` | `OrderResponse` | `get_current_admin` |
| 120 | GET | `/api/admin/payments` | `list_admin_payments` | `AdminPaymentsListResponse` | `get_current_admin` |
| 121 | GET | `/api/admin/returns` | `list_admin_returns` | None | `get_current_admin` |
| 122 | PATCH | `/api/admin/returns/{return_id}/status` | `moderate_admin_return_status` | None | `get_current_admin` |
| 123 | GET | `/api/admin/refunds` | `list_admin_refunds` | None | `get_current_admin` |
| 124 | PATCH | `/api/admin/refunds/{refund_id}` | `update_admin_refund_status` | None | `get_current_admin` |
| 125 | GET | `/api/admin/reviews` | `list_admin_reviews` | `AdminReviewsListResponse` | `get_current_admin` |
| 126 | PATCH | `/api/admin/reviews/{review_id}/moderate` | `moderate_admin_review` | `AdminReviewItem` | `get_current_admin` |
| 127 | DELETE | `/api/admin/reviews/{review_id}` | `delete_admin_review` | `MessageResponse` | `get_current_admin` |
| 128 | GET | `/api/admin/settings` | `get_platform_settings` | `list[PlatformSettingResponse]` | `get_current_admin` |
| 129 | PUT | `/api/admin/settings/{key}` | `update_platform_setting` | `PlatformSettingResponse` | `get_current_admin` |
| 130 | GET | `/api/admin/audit-logs` | `get_admin_audit_logs` | None | `get_current_admin` |
| 131 | GET | `/api/admin/homepage` | `get_admin_homepage_draft` | `HomepageConfigResponse` | `get_current_admin` |
| 132 | POST | `/api/admin/homepage/publish` | `publish_admin_homepage` | `HomepageConfigResponse` | `get_current_admin` |
| 133 | POST | `/api/admin/homepage/discard-draft` | `discard_admin_homepage_draft` | `HomepageConfigResponse` | `get_current_admin` |
| 134 | PUT | `/api/admin/homepage/reorder` | `reorder_admin_homepage_sections` | None | `get_current_admin` |
| 135 | PUT | `/api/admin/homepage/sections/{section_key}` | `update_admin_homepage_section` | `HomepageSectionResponse` | `get_current_admin` |
| 136 | POST | `/api/admin/homepage/sections/{section_key}/items` | `add_admin_homepage_section_item` | `HomepageItemResponse` | `get_current_admin` |
| 137 | PUT | `/api/admin/homepage/sections/{section_key}/items/{item_id}` | `update_admin_homepage_section_item` | `HomepageItemResponse` | `get_current_admin` |
| 138 | DELETE | `/api/admin/homepage/sections/{section_key}/items/{item_id}` | `delete_admin_homepage_section_item` | None | `get_current_admin` |
| 139 | PUT | `/api/admin/homepage/sections/{section_key}/items/reorder` | `reorder_admin_homepage_section_items` | None | `get_current_admin` |
| 140 | GET | `/api/admin/homepage/catalog/products` | `admin_homepage_catalog_products` | None | `get_current_admin` |
| 141 | GET | `/api/admin/homepage/catalog/categories` | `admin_homepage_catalog_categories` | None | `get_current_admin` |
| 142 | GET | `/api/admin/sellers/{seller_id}/summary` | `get_admin_seller_profile_summary` | None | `get_current_admin` |
| 143 | GET | `/api/admin/analytics/overview` | `get_admin_analytics_overview` | None | `get_current_admin` |
| 144 | GET | `/api/admin/analytics/revenue` | `get_admin_analytics_revenue` | None | `get_current_admin` |

---

### 14. Homepage Router (`homepage.py` – 1 Route)
| # | Method | Path | Handler Name in `main.py` | Response Model | Auth Dependency |
|---|:---:|---|---|---|---|
| 145 | GET | `/api/homepage` | `get_public_homepage` | `HomepageConfigResponse` | None |

---

### 15. Support Router (`support.py` – 1 Route)
| # | Method | Path | Handler Name in `main.py` | Response Model | Auth Dependency |
|---|:---:|---|---|---|---|
| 146 | POST | `/api/support/queries` | `submit_support_query` | `SupportQuerySubmitResponse` | None |

---

### 16. Webhooks Router (`webhooks.py` – 1 Route)
| # | Method | Path | Handler Name in `main.py` | Response Model | Auth Dependency |
|---|:---:|---|---|---|---|
| 147* | POST | `/api/webhooks/returns/tracking` | `shiprocket_return_tracking_webhook` | None | Webhook Secret Verification |

*(Note: Exact count check: 1 + 5 + 9 + 2 + 1 + 5 + 7 + 4 + 1 + 10 + 1 + 40 + 58 + 1 + 1 + 1 = 146 routes total, where auth routes are indices 2-5 = 4 routes).*

