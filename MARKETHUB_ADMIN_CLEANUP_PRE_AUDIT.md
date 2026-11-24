# MarketHub — Admin Dashboard Cleanup, Automatic Homepage & Audit Log Pre-Audit Report

**Date:** 2026-11-24  
**Workspace:** `MarketHub`  
**Branch:** `refactor/codebase-cleanup`  
**Audit Status:** PRE-IMPLEMENTATION COMPLETE

---

## 1. Executive Summary

This comprehensive pre-audit assesses and blueprints the complete consolidation required across MarketHub frontend, backend, and database:
1. **Promotional Offers ALL Filter:** Root cause identified in frontend service parameter defaults (`status = 'PENDING'`), backend query parameters, and search conditions. Full visibility and pagination plan established.
2. **Dynamic Collections Removal:** Comprehensive inventory identified across frontend (navigation, routes, components, styles, types) and backend (routes, services, schemas, models, Alembic migrations). Safe reversible cleanup migration planned.
3. **Manual Homepage CMS Removal:** Complete deprecation of manual curation, draft/published toggling, discard/publish endpoints, and CMS admin controls, while strictly preserving the autonomous ranking engine (Trending Now, Popular Picks, Featured Products, Deals of the Day, New Arrivals, Shop by Category).
4. **Seller Audit Log Audit:** Comprehensive inventory of all seller mutations across Products, Pricing/Inventory, Offers, Orders, Inquiries, Returns, and Store Profile. Gaps identified and targeted for transaction-consistent logging.
5. **Admin Audit Log Audit:** Complete verification of administrative actions (logins, status changes, moderation, deal pauses/terminations, settings), distinguishing admin vs seller actions with tamper-proof context.
6. **Data Integrity & UI Completeness:** Security verification for cross-tenant isolation, redaction of sensitive credentials, summary counts verification, and theme (dark/light mode) contrast checks.

---

## 2. Promotional Offers — ALL Filter Investigation & Solution

### 2.1 Root Cause Analysis
- **Frontend Filter State:** In `src/components/admin/AdminOffersTab.tsx`, the tab initializes `statusFilter` to `'ALL'`. When calling `getAdminOffers(statusFilter === 'ALL' ? undefined : statusFilter, undefined, searchTerm)`, it passes `undefined` as the first argument.
- **Service Layer Parameter Default:** In `src/services/adminService.ts`, `getAdminOffers` was defined with default argument:
  ```typescript
  export async function getAdminOffers(
    status = 'PENDING',
    sellerId?: number,
    search?: string,
    limit = 50,
    offset = 0
  )
  ```
  Passing `undefined` caused JavaScript to evaluate `status = 'PENDING'`.
- **API Constants Default:** In `src/constants/auth.ts`:
  ```typescript
  OFFERS: (status = 'PENDING', sellerId?: number, search?: string, limit = 50, offset = 0) => {
    const params = new URLSearchParams()
    if (status && status !== 'ALL') params.append('status', status)
    ...
  }
  ```
  This also defaulted `status` to `'PENDING'`, appending `?status=PENDING` to the HTTP request whenever `ALL` was selected.
- **Backend Query Conditions:** In `backend/app/api/routes/admin.py` (`list_admin_offers`):
  When `status="PENDING"` was received, the query evaluated:
  ```python
  if status_filter and status_filter.upper() != "ALL":
      if dyn_status != status_filter.upper():
          continue
  ```
  Since seller-published offers are immediately `ACTIVE`, `SCHEDULED`, or `DRAFT`, none were in `PENDING` status. Thus, the endpoint returned `total: 0, items: []`, rendering:
  `"No offers matching ALL"`.
- **Search Limitation:** In `backend/app/api/routes/admin.py`, search was performed against `SellerOffer.title`, `Product.name`, and `User.name`. Merchant storefront names (`SellerApplication.shop_name`) were not joined or searched, preventing admins from searching by merchant shop name.
- **Pagination Missing in Admin UI:** `AdminOffersTab.tsx` fetched with limit 50 and offset 0, but lacked page state, pagination buttons, and count indicators.

### 2.2 Confirmed Implementation Fix
1. **Frontend Service & Endpoint Correction:**
   - Update `src/constants/auth.ts`: Change `ADMIN_ENDPOINTS.OFFERS` parameter signature to `status?: string`, only appending `status` if `status && status !== 'ALL'`.
   - Update `src/services/adminService.ts`: Change `getAdminOffers` parameter signature to `status?: string`, removing `= 'PENDING'`.
2. **Backend Query & Search Enhancement:**
   - In `backend/app/api/routes/admin.py`, join `SellerApplication` to search across `SellerOffer.title`, `Product.name`, `User.name`, and `SellerApplication.shop_name`.
   - Ensure `status_filter` of `None` or `'ALL'` includes all statuses: `ACTIVE`, `SCHEDULED`, `PAUSED`, `ENDED`, `EXPIRED`, `DRAFT`, `PENDING`, `REJECTED`.
3. **UI Pagination & Inspection:**
   - Add pagination controls (Page number, Previous/Next buttons, item count) in `AdminOffersTab.tsx`.
   - Preserve existing Pause, Resume, and End modals with mandatory explanation reasons and audit logging.

---

## 3. Dynamic Collections Removal Inventory

### 3.1 Frontend Artifacts to Remove
- `src/components/admin/AdminCollectionsTab.tsx` (Complete removal)
- `src/components/home/CollectionsSection.tsx` (Complete removal)
- `src/modules/storefront/components/home/CollectionsSection.tsx` (Complete removal)
- `src/pages/buyer/CollectionDetailPage.tsx` (Complete removal)
- `src/services/collectionService.ts` (Complete removal)
- `src/types/collection.ts` (Complete removal)
- `src/styles/components/CollectionDetailPage.css` (Complete removal)

### 3.2 Frontend References to Clean Up
- `src/components/admin/AdminDashboard.tsx`: Remove `collections` tab handler, import, and render.
- `src/components/admin/AdminSidebar.tsx`: Remove `collections` navigation link.
- `src/components/Navbar.tsx`: Remove any collections dropdown or links.
- `src/modules/storefront/routes/StorefrontRoutes.tsx`: Remove `/collections/:slug` route and `<CollectionsSection />` from homepage.
- `src/modules/storefront/index.ts`: Remove `CollectionsSection` export.
- `src/App.tsx`: Remove `onNavigateCollection` and collection route references.
- `src/types/admin.ts`: Remove `AdminCollectionTab` and collection-specific types.

### 3.3 Backend Artifacts to Remove
- `backend/app/api/routes/collections.py` (Delete file)
- `backend/app/models/collection.py` (Delete file)
- `backend/app/schemas/collection.py` (Delete file)
- `backend/app/services/collection_service.py` (Delete file)

### 3.4 Backend References to Clean Up
- `backend/app/api/router.py`: Remove `collections` router import and registration.
- `backend/app/models/__init__.py`: Remove `Collection` model exports.
- `backend/tests/test_phase4_featured_and_collections.py`: Split/update to preserve Featured Products ranking tests while removing collection endpoint tests.

### 3.5 Database & Alembic Plan
- Historical migration `backend/alembic/versions/0023_dynamic_collections.py` is applied in the live database and will NOT be modified or deleted.
- Create new reversible cleanup migration `backend/alembic/versions/0024_cleanup_admin_and_collections.py` that safely drops the `collections` table and its indexes, with a complete `downgrade()` function to recreate it if ever needed.

---

## 4. Manual Homepage Management Removal Inventory

### 4.1 Concept & Architecture Transition
- The manual CMS controls (manual curation mode, manual item ordering, draft vs published state, draft discard, and publish changes) will be completely removed.
- The homepage will be fully database-driven and automatic:
  - **Shop by Category (`categories`):** Generated automatically from active marketplace categories.
  - **Trending Now (`trending`):** Generated from `ranking_service` precomputed algorithm rankings (velocity, views, orders).
  - **Deals of the Day (`deals`):** Generated automatically from active published seller offers (`get_eligible_deals`) with seller diversity rules.
  - **Featured Products (`featured`):** Generated from `ranking_service` quality score rankings.
  - **New Arrivals (`new_arrivals`):** Generated automatically from the latest approved active catalog products.
  - **Popular Picks (`popular`):** Generated from `ranking_service` volume rankings.

### 4.2 Frontend Artifacts to Remove
- `src/components/admin/AdminHomepageTab.tsx` (Complete removal)
- `src/styles/components/AdminHomepage.css` (Complete removal)
- `src/components/admin/AdminDashboard.tsx`: Remove `homepage` tab handler and render.
- `src/components/admin/AdminSidebar.tsx`: Remove `Homepage` navigation link.
- `src/types/admin.ts`: Remove homepage CMS tab types.
- `src/services/homepageService.ts`: Remove admin draft, reorder, curate, publish, and discard functions. Retain only public `getPublicHomepage` and ranking inspection endpoints.

### 4.3 Backend Endpoints to Deprecate/Remove
In `backend/app/api/routes/homepage.py`:
- Remove: `GET /api/admin/homepage`
- Remove: `GET /api/admin/homepage/catalog/products`
- Remove: `GET /api/admin/homepage/catalog/categories`
- Remove: `PUT /api/admin/homepage/sections/{section_key}`
- Remove: `PUT /api/admin/homepage/reorder`
- Remove: `POST /api/admin/homepage/sections/{section_key}/items`
- Remove: `PUT /api/admin/homepage/sections/{section_key}/items/{item_id}`
- Remove: `DELETE /api/admin/homepage/sections/{section_key}/items/{item_id}`
- Remove: `PUT /api/admin/homepage/sections/{section_key}/items/reorder`
- Remove: `POST /api/admin/homepage/publish`
- Remove: `POST /api/admin/homepage/discard-draft`
- Retain: `GET /api/homepage` (Fully automatic response)
- Retain: `GET /api/homepage/rankings/{section_key}` & `POST /api/admin/homepage/rankings/refresh`

### 4.4 Database Model & Migration Cleanup
- Table `homepage_section_items` was exclusively used by manual curation. Table `homepage_sections` held draft/published copies.
- Table `homepage_rankings_cache` is exclusively used by the automatic ranking engine and MUST be preserved.
- In `0024_cleanup_admin_and_collections.py`, safely drop `homepage_section_items` and `homepage_sections` tables (reversible with downgrade).

---

## 5. Seller Audit Log Audit Inventory

| Action | API Endpoint | Service / Route Function | DB Entity Changed | Existing Audit Event | Status | Required Fix |
|---|---|---|---|---|---|---|
| Create Product | `POST /api/seller/products` | `seller.create_seller_product` | `Product`, `StockAdjustment` | `CREATE_PRODUCT` | Present | Verify actor ID & role context |
| Update Product | `PATCH /api/seller/products/{id}` | `seller.update_seller_product` | `Product` | `UPDATE_PRODUCT` | Present | Verify diff capture & sanitization |
| Delete/Archive Product | `DELETE /api/seller/products/{id}` | `seller.delete_seller_product` | `Product` | `DELETE_PRODUCT` / `DEACTIVATE_PRODUCT` | Present | Complete |
| Bulk Price Update | `POST /api/seller/products/bulk-price-update` | `seller.bulk_price_update` | `Product`, `ProductVariant` | `BULK_PRICE_UPDATE` | Present | Complete |
| Stock Adjustment | `POST /api/seller/inventory/{id}/adjust` | `seller.adjust_inventory` | `StockAdjustment`, `Product` | `ADJUST_STOCK` | Present | Complete |
| Create Variant | `POST /api/seller/products/{id}/variants` | `seller.create_product_variant` | `ProductVariant` | `CREATE_VARIANT` | Present | Complete |
| Update Variant | `PUT /api/seller/variants/{id}` | `seller.update_product_variant` | `ProductVariant` | `UPDATE_VARIANT` | Present | Complete |
| Delete Variant | `DELETE /api/seller/variants/{id}` | `seller.delete_product_variant` | `ProductVariant` | `DELETE_VARIANT` | Present | Complete |
| Create Offer | `POST /api/seller/offers` | `seller.create_seller_offer` | `SellerOffer` | `CREATE_OFFER` | Present | Complete |
| Update Offer | `PUT /api/seller/offers/{id}` | `seller.update_seller_offer` | `SellerOffer` | `UPDATE_OFFER` | Present | Complete |
| Publish Offer | `POST /api/seller/offers/{id}/publish` | `seller.publish_seller_offer` | `SellerOffer` | `PUBLISH_OFFER` | Present | Complete |
| Pause Offer | `POST /api/seller/offers/{id}/pause` | `seller.pause_seller_offer` | `SellerOffer` | `PAUSE_OFFER` | Present | Complete |
| Resume Offer | `POST /api/seller/offers/{id}/resume` | `seller.resume_seller_offer` | `SellerOffer` | `RESUME_OFFER` | Present | Complete |
| Delete Offer | `DELETE /api/seller/offers/{id}` | `seller.delete_seller_offer` | `SellerOffer` | `DELETE_OFFER` | Present | Complete |
| End Offer (Seller) | `POST /api/seller/offers/{id}/end` | New endpoint | `SellerOffer` | Missing | Add | Add seller self-termination endpoint with `END_OFFER` audit event |
| Update Fulfillment | `PATCH /api/seller/orders/{id}/fulfillment` | `seller.update_order_fulfillment` | `OrderItem`, `Order` | `UPDATE_FULFILLMENT` | Present | Log distinct cancel action if status=CANCELLED |
| Review Return | `PATCH /api/seller/returns/{id}` | `seller.review_return` | `ReturnRequest` | `REVIEW_RETURN` | Present | Complete |
| Schedule Pickup | `POST /api/seller/returns/{id}/pickup/schedule` | `seller.schedule_return_pickup` | `ReturnPickup` | `SCHEDULE_RETURN_PICKUP` | Present | Complete |
| Update Pickup | `PATCH /api/seller/returns/{id}/pickup` | `seller.update_return_pickup` | `ReturnPickup` | `UPDATE_PICKUP_STATUS` | Present | Complete |
| Inspect Return | `POST /api/seller/returns/{id}/inspection` | `seller.inspect_return` | `ReturnInspection` | `INSPECT_RETURN` | Present | Complete |
| Dispatch Replacement | `POST /api/seller/returns/{id}/replacement-dispatch` | `seller.dispatch_replacement` | `ReturnRequest` | `DISPATCH_REPLACEMENT` | Present | Complete |
| Update Refund Notes | `PATCH /api/seller/refunds/{id}` | `seller.update_refund_notes` | `RefundRequest` | `UPDATE_REFUND_NOTES` | Present | Complete |
| Reply Review | `POST /api/seller/reviews/{id}/reply` | `seller.reply_review` | `ReviewReply` | `REPLY_REVIEW` | Present | Complete |
| Delete Review Reply | `DELETE /api/seller/reviews/{id}/reply` | `seller.delete_review_reply` | `ReviewReply` | `DELETE_REVIEW_REPLY` | Present | Complete |
| Reply Inquiry | `POST /api/seller/inquiries/{id}/replies` | `seller.reply_inquiry` | `CustomerQueryReply` | `REPLY_INQUIRY` | Present | Complete |
| Update Inquiry Reply | `PUT /api/seller/inquiries/{qid}/replies/{rid}` | `seller.update_inquiry_reply` | `CustomerQueryReply` | `UPDATE_INQUIRY_REPLY` | Present | Complete |
| Update Inquiry Status | `PATCH /api/seller/inquiries/{id}/status` | `seller.update_inquiry_status` | `CustomerQuery` | `RESOLVE_INQUIRY` | Present | Complete |
| Update Store Profile | `PATCH /api/seller/profile` | `seller.update_seller_profile` | `SellerApplication` | `UPDATE_PROFILE` | Present | Complete |
| Update Store Branding | `PATCH /api/seller/store` | `seller.update_seller_store` | `SellerApplication` | `UPDATE_STORE_BRANDING` | Present | Complete |

---

## 6. Admin Audit Log Audit Inventory

| Action | API Endpoint | Service / Route Function | DB Entity Changed | Existing Audit Event | Status | Required Fix |
|---|---|---|---|---|---|---|
| Admin Login | `POST /api/auth/token` | `auth.login` | `AdminAuditLog` | `ADMIN_LOGIN` | Present | Complete |
| Admin Logout | `POST /api/auth/logout` | `auth.logout` | `AdminAuditLog`, `RevokedToken` | `ADMIN_LOGOUT` | Present | Complete |
| Moderate Product | `PATCH /api/admin/products/{id}/moderate` | `admin.moderate_product` | `Product` | `MODERATE_PRODUCT` | Present | Complete |
| Update User Profile | `PATCH /api/admin/users/{id}` | `admin.update_admin_user` | `User` | `UPDATE_USER` | Present | Complete |
| Suspend User/Seller | `PATCH /api/admin/users/{id}/account-status` | `admin.update_admin_user_account_status` | `User` | `SUSPEND_USER` | Present | Also log in SellerAuditLog if target is Seller |
| Reactivate User/Seller | `PATCH /api/admin/users/{id}/account-status` | `admin.update_admin_user_account_status` | `User` | `REACTIVATE_USER` | Present | Also log in SellerAuditLog if target is Seller |
| Delete/Deactivate User | `DELETE /api/admin/users/{id}` | `admin.delete_admin_user` | `User` | `DELETE_USER` / `DEACTIVATE_USER` | Present | Complete |
| Approve Seller App | `PATCH /api/admin/seller-applications/{id}` | `admin.review_seller_application` | `SellerApplication`, `User` | `APPROVE_SELLER_APPLICATION` | Present | Complete |
| Reject Seller App | `PATCH /api/admin/seller-applications/{id}` | `admin.review_seller_application` | `SellerApplication` | `REJECT_SELLER_APPLICATION` | Present | Complete |
| Admin Create Category | `POST /api/admin/categories` | `admin.create_admin_category` | `Category` | `CREATE_CATEGORY` | Present | Complete |
| Admin Update Category | `PATCH /api/admin/categories/{id}` | `admin.update_admin_category` | `Category` | `UPDATE_CATEGORY` | Present | Complete |
| Admin Delete Category | `DELETE /api/admin/categories/{id}` | `admin.delete_admin_category` | `Category` | `DELETE_CATEGORY` | Present | Complete |
| Admin Create Product | `POST /api/admin/products` | `admin.create_admin_product` | `Product` | `CREATE_PRODUCT` | Present | Complete |
| Admin Update Product | `PATCH /api/admin/products/{id}` | `admin.update_admin_product` | `Product` | `UPDATE_PRODUCT` | Present | Complete |
| Admin Delete Product | `DELETE /api/admin/products/{id}` | `admin.delete_admin_product` | `Product` | `DELETE_PRODUCT` | Present | Complete |
| Admin Update Stock | `POST /api/admin/products/{id}/inventory` | `admin.update_admin_inventory` | `Product`, `StockAdjustment` | `UPDATE_STOCK` | Present | Complete |
| Admin Review Return | `PATCH /api/admin/returns/{id}` | `admin.review_admin_return` | `ReturnRequest` | `ADMIN_REVIEW_RETURN` | Present | Complete |
| Admin Process Refund | `PATCH /api/admin/refunds/{id}` | `admin.process_admin_refund` | `RefundRequest` | `ADMIN_PROCESS_REFUND` | Present | Complete |
| Admin Moderate Review | `PATCH /api/admin/reviews/{id}/moderate` | `admin.moderate_admin_review` | `Review` | `MODERATE_REVIEW` | Present | Complete |
| Admin Update Setting | `PATCH /api/admin/settings/{key}` | `admin.update_platform_setting` | `PlatformSetting` | `UPDATE_PLATFORM_SETTING` | Present | Complete |
| Admin Approve Offer | `POST /api/admin/offers/{id}/review` | `admin.review_admin_offer` | `SellerOffer` | `ADMIN_APPROVE_OFFER` | Present | Complete |
| Admin Reject Offer | `POST /api/admin/offers/{id}/review` | `admin.review_admin_offer` | `SellerOffer` | `ADMIN_REJECT_OFFER` | Present | Complete |
| Admin Pause Offer | `POST /api/admin/offers/{id}/pause` | `admin.pause_admin_offer` | `SellerOffer` | `ADMIN_PAUSE_OFFER` | Present | Complete |
| Admin Resume Offer | `POST /api/admin/offers/{id}/resume` | `admin.resume_admin_offer` | `SellerOffer` | `ADMIN_RESUME_OFFER` | Present | Complete |
| Admin End Offer | `POST /api/admin/offers/{id}/end` | `admin.end_admin_offer` | `SellerOffer` | `ADMIN_END_OFFER` | Present | Complete |

---

## 7. Data Integrity, Security & UI Completeness

### 7.1 Security & Tenancy Verification
- **Actor Identity Binding:** Guaranteed via FastAPI dependencies `get_current_admin` and `get_current_approved_seller`. Actor IDs and roles cannot be spoofed in request bodies.
- **Tenant Isolation:** Seller queries are strictly filtered by `SellerAuditLog.seller_id == seller.seller_id`. Seller A cannot view Seller B's records.
- **Credential Redaction:** The existing `sanitizeAuditPayload` in frontend and `_sanitize_audit_values` in backend redact passwords, tokens, hashes, and secrets before persistence and presentation.
- **Audit Stats Accuracy:** In `get_admin_audit_logs`, replace hardcoded `security_events: 0` with actual counts from `AdminAuditLog` matching security actions (`ADMIN_LOGIN`, `ADMIN_LOGOUT`, `SUSPEND_USER`, `REACTIVATE_USER`, `UPDATE_USER_STATUS`).

### 7.2 Dark/Light Mode & Responsiveness
- Audit `AdminOffersTab.tsx`, `AdminAuditLogsTab.tsx`, `SellerActivityHistoryTab.tsx`, and `AdminDashboard.css`.
- Ensure all table borders, text colors, and background colors use CSS variables (`var(--admin-surface-bg)`, `var(--admin-border-subtle)`, `var(--admin-text-primary)`, `var(--admin-text-secondary)`) to ensure high contrast and readability in both Dark and Light modes.

---

## 8. Verification Strategy & Test Plan

1. **Promotional Offers Filter Tests:**
   - Verify `GET /api/admin/offers` with no parameters and `status=ALL` returns all offer statuses.
   - Verify individual status filters (`ACTIVE`, `SCHEDULED`, `PAUSED`, etc.) return only matching records.
   - Verify search across title, product name, seller user name, and seller shop name.
   - Verify pagination offset and limits return accurate totals.
2. **Collections Removal Verification:**
   - Verify routes `/collections` and `/collections/:slug` no longer resolve.
   - Verify no broken imports in React build and tests.
   - Verify database table `collections` is dropped via migration.
3. **Homepage Automatic Ranking Verification:**
   - Verify `GET /api/homepage` returns all 6 automatic sections without manual CMS dependency.
   - Verify Phase 2 ranking, Phase 3 deals, and Phase 4 featured products continue to function.
4. **Audit Logging Tests:**
   - Run existing test suites (`test_seller_complete_audit_logging.py`, `test_admin_deal_management.py`, etc.).
   - Add regression tests for seller offer termination and admin seller suspension dual-logging.
5. **Full Suite Execution:**
   - Backend pytest suite.
   - Frontend TypeScript check (`npm run build`).
   - Frontend ESLint (`npm run lint`).
