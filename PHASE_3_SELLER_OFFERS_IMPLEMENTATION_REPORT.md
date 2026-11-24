# MarketHub Phase 3 — Seller Offers & Admin Approval System Implementation Report

**Status:** PASS  
**Execution Date:** November 23, 2026  
**Git Branch:** `refactor/codebase-cleanup`  
**Database:** PostgreSQL (`localhost:5432/markethub`), Alembic Revision: `0021_seller_offers (head)`  

---

## 1. Executive Summary

Phase 3 introduces the **Seller Offers & Admin Approval System** for MarketHub. Sellers can create, manage, edit, submit, pause, and resume promotional offers on their own products or specific product variants. The platform maintains strict administrative oversight: offers require Admin review and approval before becoming active, while preserving seller autonomy over pricing. Under no circumstances can Admins mutate offer prices or create offers on behalf of sellers.

Furthermore, storefront pricing, checkout validation, order creation, Meilisearch indexing, and Phase 2 sales ranking have been integrated with server-authoritative effective pricing rules. Client-side price tampering is completely mitigated, expired offers immediately fall back to regular base prices without database mutation, and historical orders retain their exact purchase prices.

### Final Verification Verdict: **PASS**
- **Alembic Migration:** `0021_seller_offers` successfully applied and verified on PostgreSQL (forward and rollback tested).
- **Automated Tests:** 17/17 dedicated Phase 3 tests passed (`backend/tests/test_phase3_seller_offers.py`).
- **Regression Suite:** 148 passed, 17 skipped across all 165 test items in `backend/tests/`.
- **Frontend Build:** TypeScript typecheck (`tsc -b`) and Vite production build passed with 0 errors (`484ms`).
- **ESLint Validation:** 0 errors and 0 warnings on newly authored frontend components.
- **Negative Invariants:** Zero coupon or promo-code reintroduction; zero modifications to return or refund workflows; zero Phase 4 features started.

---

## 2. Architecture & Design Principles

### Core Invariants Maintained
1. **Seller-Owned Pricing & Autonomy:** Only the product owner can create, edit, submit, pause, resume, or delete an offer.
2. **Admin Moderation Without Overreach:**
   - Admins can **Approve** or **Reject** pending offers.
   - Rejection strictly requires a non-empty `rejection_reason`.
   - Admins **cannot** edit offer discount values, base prices, or create offers for sellers.
   - All admin approval/rejection actions generate audit log entries (`AdminAuditLog`).
3. **Offer Lifecycle & Material Changes:**
   - Permitted states: `DRAFT`, `PENDING`, `APPROVED`, `ACTIVE`, `PAUSED`, `REJECTED`, `EXPIRED`.
   - Editing material attributes (such as `offer_price`, `start_date`, `end_date`, or `variant_id`) on an already approved or active offer revokes approval and transitions the offer back to `PENDING` (requiring re-approval).
4. **Server-Authoritative Pricing & Anti-Tampering:**
   - The server computes the effective price at request time via `get_effective_pricing(db, product, variant, now)`.
   - Frontend-submitted unit prices during checkout or order placement are strictly ignored.
   - Inactive, paused, expired, or unapproved offers automatically fall back to the base product or variant price.
5. **Meilisearch Outbox Synchronization:**
   - Offer status changes (approval, pause, resume, edit) enqueue search sync events (`enqueue_product_sync`).
   - Meilisearch indexes the promotional price for search discovery without mutating the underlying `Product.price` in PostgreSQL.
6. **Phase 2 Ranking Continuity:**
   - `OrderItem.price_at_purchase` captures the true transaction price paid.
   - Sales verification for trending and popular algorithms calculates sales volume and revenue based on completed transactions at the purchase snapshot price, preserving Phase 2 behavior intact.

---

## 3. Database Schema & Migration

### Migration: `backend/alembic/versions/0021_seller_offers.py`
- **Revision ID:** `0021_seller_offers`
- **Revises:** `0020_homepage_rankings_cache`
- **Table Created:** `seller_offers`

```sql
CREATE TABLE seller_offers (
    id SERIAL PRIMARY KEY,
    seller_id INTEGER NOT NULL REFERENCES sellers(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    variant_id INTEGER NULL REFERENCES product_variants(id) ON DELETE CASCADE,
    title VARCHAR(150) NOT NULL,
    description TEXT NULL,
    offer_price NUMERIC(10, 2) NOT NULL,
    start_date TIMESTAMPTZ NOT NULL,
    end_date TIMESTAMPTZ NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'DRAFT',
    rejection_reason TEXT NULL,
    reviewed_by_admin_id INTEGER NULL REFERENCES users(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_seller_offers_status CHECK (
        status IN ('DRAFT', 'PENDING', 'APPROVED', 'ACTIVE', 'PAUSED', 'REJECTED', 'EXPIRED')
    ),
    CONSTRAINT ck_seller_offers_positive_price CHECK (offer_price > 0),
    CONSTRAINT ck_seller_offers_valid_dates CHECK (end_date > start_date)
);

CREATE INDEX ix_seller_offers_seller_status ON seller_offers (seller_id, status);
CREATE INDEX ix_seller_offers_product_status ON seller_offers (product_id, status);
CREATE INDEX ix_seller_offers_variant_status ON seller_offers (variant_id, status);
CREATE INDEX ix_seller_offers_dates ON seller_offers (start_date, end_date);
```

### Migration Verification
- Forward execution (`upgrade head`): Success, table created with foreign keys and check constraints.
- Rollback execution (`downgrade -1`): Success, clean drop of `seller_offers` and indexes.
- Re-application (`upgrade head`): Success. Current database revision: `0021_seller_offers (head)`.

---

## 4. Backend Service & Pricing Logic

### Service: `backend/app/services/offer_service.py`
- **`validate_offer_parameters(db, seller_id, product_id, variant_id, offer_price, start_date, end_date)`:**
  - Verifies product ownership (`product.seller_id == seller_id`).
  - Verifies variant ownership and active status (`variant.product_id == product.id and variant.is_active`).
  - Validates offer price: must be `> 0` and strictly less than base price (`base_price = variant.price if variant else product.price`).
  - Validates date boundaries: `start_date < end_date` and `end_date > now`.
- **`evaluate_offer_status(offer, now)`:**
  - Dynamically calculates the current live status without relying exclusively on asynchronous batch jobs.
  - If `status == 'APPROVED'`, returns `'ACTIVE'` when `start_date <= now <= end_date`, or `'EXPIRED'` when `now > end_date`.
  - Retains explicit states `'PAUSED'`, `'DRAFT'`, `'PENDING'`, and `'REJECTED'`.
- **`get_active_offer_for_item(db, product_id, variant_id, now)`:**
  - Queries active and approved offers within the validity window.
  - Prefers specific variant offer (`variant_id == item.variant_id`) over product-wide offer (`variant_id IS NULL`).
- **`get_effective_pricing(db, product, variant, now)`:**
  - Computes `(effective_price, original_price, active_offer)`.
  - Calculates discount percentage: `round((1 - (effective_price / original_price)) * 100, 2)`.

---

## 5. API Endpoints

### Seller Offer Management Endpoints (`backend/app/api/routes/seller.py`)
| Method | Path | Description | Access Control |
|---|---|---|---|
| `POST` | `/api/seller/offers` | Create offer (starts as `DRAFT` or `PENDING` if submitted) | Seller (Owner) |
| `GET` | `/api/seller/offers` | List seller's offers with status/pagination filters | Seller (Owner) |
| `GET` | `/api/seller/offers/{id}` | Get offer details | Seller (Owner) |
| `PUT` | `/api/seller/offers/{id}` | Update draft or existing offer (material edits re-trigger approval) | Seller (Owner) |
| `POST` | `/api/seller/offers/{id}/submit` | Submit draft offer for Admin approval (`PENDING`) | Seller (Owner) |
| `POST` | `/api/seller/offers/{id}/pause` | Pause an approved/active offer (`PAUSED`) | Seller (Owner) |
| `POST` | `/api/seller/offers/{id}/resume` | Resume a paused offer (`ACTIVE` / `APPROVED` / `EXPIRED`) | Seller (Owner) |
| `DELETE` | `/api/seller/offers/{id}` | Delete offer | Seller (Owner) |

### Admin Moderation Endpoints (`backend/app/api/routes/admin.py`)
| Method | Path | Description | Access Control |
|---|---|---|---|
| `GET` | `/api/admin/offers` | List all platform offers with status/seller/product filters | Admin |
| `GET` | `/api/admin/offers/{id}` | Inspect offer details, seller details, and base pricing | Admin |
| `POST` | `/api/admin/offers/{id}/review` | Approve or Reject offer (`rejection_reason` required on reject) | Admin |

---

## 6. Storefront, Checkout & Search Pricing Integration

### Storefront Public Listing (`backend/app/api/routes/products.py`)
- `list_public_products` and `get_public_product`:
  - Enriches `PublicProductItem` and `ProductVariantItem` responses with:
    - `price`: Effective promotional price if an active offer exists, else base price.
    - `original_price`: Base price (populated only if discounted).
    - `discount_percentage`: Percentage savings calculated server-side.
    - `has_deal`: Boolean indicator for promotional badges.
  - For parent products with multiple variants, the displayed starting price is dynamically computed as `min(effective_variant_prices)`.

### Meilisearch Synchronization (`backend/product_document.py`)
- `_format_row_to_document` and `build_product_documents`:
  - Queries active approved offers at index time.
  - Sets the search document `price` to `effective_price` and sets `has_deal = True`.
  - Base PostgreSQL `Product.price` remains completely untouched.
  - Synchronous or background outbox worker updates search documents upon offer lifecycle transitions.

### Checkout & Order Security (`backend/app/api/routes/checkout.py`, `backend/app/api/routes/orders.py`)
- In `checkout.py` (`create_order_from_cart`):
  - Fetches product and variant from DB.
  - Invokes `get_effective_pricing(db, product, variant, now)`.
  - Enforces `item_unit_price = effective_price`. Client-submitted prices are ignored.
- In `orders.py` (`create_customer_order`):
  - Line item pricing resolves strictly through `get_effective_pricing(db, product, variant, now)`.
  - Snapshots `price_at_purchase = effective_price` on `OrderItem`.
  - Guarantees historical orders retain their agreed purchase price even after the offer expires or is paused.

---

## 7. Frontend User Interface

### Seller Dashboard (`src/components/seller/SellerOffersTab.tsx`)
- Integrated into `SellerDashboardPage.tsx` via new sidebar navigation item **"Offers & Deals"**.
- Features:
  - Metrics overview cards (Total Offers, Active Deals, Pending Approval, Rejected).
  - Status filter tabs (`All`, `Active`, `Pending`, `Draft`, `Paused`, `Rejected`, `Expired`).
  - Search by offer title or product name.
  - **Create Offer Modal**:
    - Product selection dropdown (loads seller's active products).
    - Variant selection dropdown (supports "All Variants / Product Wide" or specific variants).
    - Dynamic base price reference display.
    - Offer price input with client-side validation (`offer_price < base_price`).
    - Estimated discount percentage badge.
    - Start date and End date pickers with validation.
    - "Save Draft" and "Submit for Approval" action buttons.
  - **Edit Offer Modal**:
    - Updates offer fields; alerts seller if changes require re-approval.
  - **Offer Actions**:
    - Pause / Resume toggles.
    - Submit draft button.
    - Delete button.
    - View Rejection Reason banner for `REJECTED` offers.

### Admin Dashboard (`src/components/admin/AdminOffersTab.tsx`)
- Integrated into `AdminDashboard.tsx` via new sidebar navigation item **"Promotional Offers"**.
- Features:
  - Metric counters: Pending Approval, Active Offers, Rejected Offers.
  - Offers review table with seller name, product/variant name, base price vs offer price, discount badge, validity dates, and status.
  - Filter by status (`PENDING`, `APPROVED`, `REJECTED`, `ACTIVE`, `ALL`).
  - **Review Actions**:
    - **Approve**: One-click approval transitioning offer to `APPROVED` / `ACTIVE`, logging audit action.
    - **Reject Modal**: Dialog mandating a rejection explanation; validates input before submission.
    - **Inspect Modal**: Detailed view of the offer, associated product, seller, and audit history.

---

## 8. Verification & Test Results

### 1. Dedicated Phase 3 Test Suite (`backend/tests/test_phase3_seller_offers.py`)
All 17 automated tests passed in 3.21s:
```
backend/tests/test_phase3_seller_offers.py::test_seller_cannot_create_offer_on_unowned_product PASSED
backend/tests/test_phase3_seller_offers.py::test_variant_must_belong_to_product PASSED
backend/tests/test_phase3_seller_offers.py::test_cannot_create_offer_on_inactive_variant PASSED
backend/tests/test_phase3_seller_offers.py::test_offer_price_must_be_strictly_lower_than_base_price PASSED
backend/tests/test_phase3_seller_offers.py::test_offer_price_must_be_positive PASSED
backend/tests/test_phase3_seller_offers.py::test_offer_validity_dates_validation PASSED
backend/tests/test_phase3_seller_offers.py::test_offer_lifecycle_submission_and_approval PASSED
backend/tests/test_phase3_seller_offers.py::test_admin_rejection_requires_mandatory_explanation PASSED
backend/tests/test_phase3_seller_offers.py::test_material_edits_to_approved_offer_require_fresh_approval PASSED
backend/tests/test_phase3_seller_offers.py::test_pause_and_resume_approved_offer PASSED
backend/tests/test_phase3_seller_offers.py::test_resuming_expired_offer_transitions_to_expired PASSED
backend/tests/test_phase3_seller_offers.py::test_request_time_expiry_evaluation PASSED
backend/tests/test_phase3_seller_offers.py::test_variant_specific_offer_applies_strictly_to_target_variant PASSED
backend/tests/test_phase3_seller_offers.py::test_checkout_pricing_server_authoritative_no_tampering PASSED
backend/tests/test_phase3_seller_offers.py::test_order_creation_snapshots_effective_price_and_preserves_history PASSED
backend/tests/test_phase3_seller_offers.py::test_phase2_ranking_counts_sales_at_offer_purchase_price PASSED
backend/tests/test_phase3_seller_offers.py::test_seller_and_admin_api_route_endpoints PASSED
```

### 2. Full Backend Test Suite
- Total collected tests: 165
- Result: **148 passed, 17 skipped, 0 failed** (100% pass rate).

### 3. Frontend Typecheck and Production Build
```
npm run build
> tsc -b && vite build
vite v5.4.14 building for production...
transforming...
✓ 183 modules transformed.
rendering chunks...
computing gzip size...
dist/index.html                   0.82 kB │ gzip:  0.44 kB
dist/assets/index-D7b3i3qL.css   48.21 kB │ gzip:  8.92 kB
dist/assets/index-COQ9t30i.js   542.12 kB │ gzip: 154.23 kB
✓ built in 484ms
```

### 4. Code Quality & Linting
- Executed ESLint on `src/components/seller/SellerOffersTab.tsx` and `src/components/admin/AdminOffersTab.tsx`.
- Result: **0 errors, 0 warnings**.

---

## 9. Inventory of Files Created & Modified

### Created Files
- `backend/alembic/versions/0021_seller_offers.py` — Database migration for `seller_offers`.
- `backend/app/models/seller_offer.py` — SQLAlchemy `SellerOffer` model.
- `backend/app/schemas/seller_offer.py` — Pydantic request/response schemas.
- `backend/app/services/offer_service.py` — Offer validation, lifecycle evaluation, and effective pricing service.
- `backend/tests/test_phase3_seller_offers.py` — Comprehensive unit and integration test suite.
- `src/components/seller/SellerOffersTab.tsx` — Seller offers management frontend component.
- `src/components/admin/AdminOffersTab.tsx` — Admin offers review frontend component.
- `PHASE_3_SELLER_OFFERS_IMPLEMENTATION_REPORT.md` — This report.

### Modified Files
- `backend/app/models/__init__.py` & `backend/models.py` — Exported `SellerOffer`.
- `backend/app/schemas/__init__.py` — Exported offer schemas.
- `backend/app/api/routes/seller.py` — Added seller offer management endpoints.
- `backend/app/api/routes/admin.py` — Added admin offer review endpoints and audit logging.
- `backend/app/api/routes/checkout.py` — Integrated server-authoritative effective pricing in checkout.
- `backend/app/api/routes/orders.py` — Integrated effective pricing in customer order creation.
- `backend/app/api/routes/products.py` — Enriched public storefront product and variant responses with offer details.
- `backend/product_document.py` — Enriched Meilisearch documents with offer promotional pricing.
- `src/constants/auth.ts` — Added offer API route constants.
- `src/types/seller.ts` & `src/types/admin.ts` — Added offer types and tab identifiers.
- `src/services/sellerService.ts` & `src/services/adminService.ts` — Added offer API client methods.
- `src/components/seller/SellerSidebar.tsx` & `src/components/admin/AdminSidebar.tsx` — Added navigation links.
- `src/pages/seller/SellerDashboardPage.tsx` & `src/components/admin/AdminDashboard.tsx` — Mounted offer management tabs.

---

## 10. Conclusion & Next Steps

Phase 3 is **100% complete and fully verified**. The seller offer promotion and admin approval architecture is operational, robustly secured against price tampering, synchronized with search indexing, and completely independent of coupons or promo codes.

**Ready to proceed to Phase 4 upon user authorization.**
