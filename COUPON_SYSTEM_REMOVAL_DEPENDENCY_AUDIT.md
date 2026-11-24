# MarketHub – Complete Coupon System Dependency & Removal Audit

**Document:** `COUPON_SYSTEM_REMOVAL_DEPENDENCY_AUDIT.md`  
**Audit Date:** November 23, 2026  
**Auditor:** Antigravity Agentic AI Assistant (Google DeepMind)  
**Scope:** Complete Read-Only Dependency Inventory and Safe Removal Plan for MarketHub's Coupon & Promo-Code System  
**Target Architecture:** Seller-created product/variant Deals & Offers with Admin approval; **ABSOLUTELY NO coupon or promo-code system**  
**Audit Mode:** STRICT READ-ONLY (No code, database, migration, or configuration modifications)

---

## 1. Executive Summary

MarketHub's approved commercial architecture requires transitioning away from coupon/promo codes toward **seller-powered product and variant offers** (flash deals, percentage discounts, clearance deals) subject to Admin approval. Coupon codes introduce checkout friction, margin erosion through coupon scraping, and administrative complexity.

This audit provides an exhaustive, repository-wide inventory of all coupon-related models, endpoints, schemas, UI components, client services, types, database migrations, and test fixtures. It categorizes each item, proves the foreign-key isolation of historical orders, outlines a zero-downtime 4-stage removal sequence, and guarantees financial reconciliation safety.

### Summary Verdict
- **Coupling Level:** **LOW TO MODERATE (Shallow Integration)**.
- **Historical Order Integrity:** **SECURE**. The `orders` and `order_items` tables have **no foreign keys** pointing to `seller_coupons`. Dropping the coupon table will NOT break historical orders.
- **Seller Dashboard Status:** **ORPHANED DEAD CODE**. The frontend seller services contain API calls for coupons, but `src/components/seller/` contains **zero coupon UI components**. Sellers currently cannot create coupons through the UI.
- **Storefront Checkout Status:** **MINIMAL UI FOOTPRINT**. Limited strictly to coupon input fields and apply/remove buttons in `CheckoutModal.tsx`.

---

## 2. Complete Coupon System Dependency Inventory

```mermaid
graph TD
    subgraph Frontend [Frontend - TypeScript / React]
        CM[src/components/checkout/CheckoutModal.tsx]
        OS[src/services/orderService.ts - applyCheckoutCoupon]
        SS[src/services/sellerService.ts - get/create/update/delete/toggleSellerCoupon]
        AuthConst[src/constants/auth.ts - COUPONS, APPLY_COUPON]
        Types[src/types/seller.ts & order.ts - SellerCouponItem]
    end

    subgraph Backend [Backend - FastAPI / Python]
        CR[api/routes/checkout.py - /apply-coupon & calculate_checkout_totals]
        SR[api/routes/seller.py - /coupons endpoints]
        Pydantic[schemas/seller.py & schemas/base.py - Coupon schemas]
        Model[models/seller.py - SellerCoupon]
    end

    subgraph Database [PostgreSQL Database]
        Table[(seller_coupons)]
        Orders[(orders - discount_amount numeric)]
        OrderItems[(order_items - price_at_purchase)]
        Migration[alembic/versions/0018_phase4_seller_dashboard.py]
    end

    subgraph Tests [Pytest Test Suites]
        T1[tests/test_phase4_seller_qa.py]
        T2[tests/test_seller_activity_log_improvements.py]
    end

    CM --> OS
    OS --> CR
    SS -.-> SR
    CR --> Model
    SR --> Model
    Model --> Table
    CR -.-> Orders
    T1 --> SR
    T1 --> CR
    T2 --> SR
```

### 2.1. Backend Models & Database Schema
1. **Model Definition:**
   - **File:** `backend/app/models/seller.py` (lines 38–64)
   - **Class:** `SellerCoupon(Base)`
   - **Table:** `seller_coupons`
   - **Columns:**
     - `id`: Integer, primary key
     - `seller_id`: Integer, ForeignKey(`users.id`, ondelete=`CASCADE`), nullable=False
     - `code`: String(50), nullable=False, unique=True, index=True
     - `discount_type`: String(20), nullable=False (`PERCENTAGE`, `FIXED`)
     - `discount_value`: Numeric(10, 2), nullable=False
     - `min_order_value`: Numeric(10, 2), nullable=False, default=0.00
     - `usage_limit`: Integer, nullable=True
     - `used_count`: Integer, nullable=False, default=0
     - `start_date`: DateTime(timezone=True), nullable=True
     - `end_date`: DateTime(timezone=True), nullable=True
     - `is_active`: Boolean, nullable=False, default=True
     - `created_at`: DateTime(timezone=True), server_default=func.now()
     - `updated_at`: DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
   - **Relationships:** `seller = relationship("User", backref="seller_coupons")`
2. **Database Migration:**
   - **File:** `backend/alembic/versions/0018_phase4_seller_dashboard.py` (lines 35–48)
   - Created `seller_coupons` table with indexes on `id`, `code`, and `seller_id`.
3. **Database Foreign Key Verification (Live Query Inspection):**
   - Querying `information_schema.table_constraints` and `referential_constraints` confirms:
     - `orders` has **NO** `coupon_id` foreign key and **NO** `coupon_code` column.
     - `order_items` has **NO** `coupon_id` foreign key.
     - `seller_coupons` has 3 existing test rows in the active database (`ABC10`, `TESTPCT316861`, `TESTPCT492471`).
     - Dropping `seller_coupons` will have **zero cascade effects** on `orders` or `order_items`.

### 2.2. Backend Schemas (`backend/app/schemas/`)
1. **`backend/app/schemas/seller.py`**:
   - `SellerCouponCreate` (lines 142–153): Validates `code`, `discount_type`, `discount_value`, `min_order_value`, `usage_limit`, `start_date`, `end_date`, `is_active`.
   - `SellerCouponUpdate` (lines 155–163): Optional fields for editing existing coupon.
   - `SellerCouponResponse` (lines 165–177): Serialization schema for coupon responses.
   - `ApplyCouponRequest` (lines 179–182): `code: str`, `seller_id: int`, `order_subtotal: Decimal`.
   - `ApplyCouponResponse` (lines 184–188): `valid: bool`, `discount_amount: Decimal`, `final_amount: Decimal`, `message: str`.
2. **`backend/app/schemas/base.py`**:
   - `CouponValidationRequest` / `CouponValidationResponse` (lines 98–110): Legacy stubs.

### 2.3. Backend API Routes
1. **`backend/app/api/routes/seller.py`**:
   - `GET /api/seller/coupons` (lines 401–418): List coupons for authenticated seller.
   - `POST /api/seller/coupons` (lines 421–448): Create coupon for authenticated seller.
   - `DELETE /api/seller/coupons/{coupon_id}` (lines 451–466): Delete seller coupon.
   - `PATCH /api/seller/coupons/{coupon_id}/toggle-active` (lines 469–488): Activate/deactivate coupon.
2. **`backend/app/api/routes/checkout.py`**:
   - `calculate_checkout_totals(items, db, coupon_code)` helper function (lines 186–273): Looks up `SellerCoupon`, validates active status, date range, min order value, computes discount (`PERCENTAGE` capped or `FIXED`), and deducts from order total.
   - `POST /api/checkout/apply-coupon` (lines 274–325): Endpoint invoked by checkout UI to preview coupon discount before placing order.
   - `POST /api/checkout/orders` (lines 328–420): Accepts `coupon_code` in payload, recalculates discount, records monetary deduction in `orders.discount_amount`, and increments `coupon.used_count`.

### 2.4. Frontend Services, Constants & Types
1. **API Constants (`src/constants/auth.ts`)**:
   - `API_ENDPOINTS.COUPONS`: `'/seller/coupons'`
   - `API_ENDPOINTS.COUPON_ITEM`: `(id: number | string) => '/seller/coupons/' + id`
   - `API_ENDPOINTS.COUPON_TOGGLE`: `(id: number | string) => '/seller/coupons/' + id + '/toggle-active'`
   - `API_ENDPOINTS.APPLY_COUPON`: `'/checkout/apply-coupon'`
2. **Frontend Services**:
   - **`src/services/orderService.ts`**:
     - `applyCheckoutCoupon(code, items, sellerId)` (lines 102–122): Calls `POST /api/checkout/apply-coupon`.
   - **`src/services/sellerService.ts`**:
     - `getSellerCoupons()` (lines 212–225)
     - `createSellerCoupon(payload)` (lines 227–241)
     - `updateSellerCoupon(id, payload)` (lines 243–257)
     - `deleteSellerCoupon(id)` (lines 259–272)
     - `toggleSellerCoupon(id)` (lines 274–287)
3. **Frontend Types**:
   - **`src/types/seller.ts`** (lines 115–148): `SellerCouponItem`, `SellerCouponCreatePayload`, `SellerCouponUpdatePayload`.
   - **`src/types/order.ts`**: `coupon_code?: string` in checkout request interfaces.

### 2.5. Frontend UI Components
1. **`src/components/checkout/CheckoutModal.tsx`**:
   - State variables: `couponCode`, `appliedCoupon`, `couponError`, `isApplyingCoupon` (lines 60–64).
   - Handlers: `handleApplyCoupon`, `handleRemoveCoupon` (lines 137–164).
   - Total calculation: `const discount = appliedCoupon ? appliedCoupon.discount_amount : 0` (lines 166–175).
   - Rendered Markup: Coupon input field, "Apply" button, green badge showing applied discount, "Remove" button, and error text (lines 549–610).
2. **Seller Dashboard UI Inspection (`src/components/seller/`)**:
   - Verified across `SellerDashboard.tsx`, `SellerProductsTab.tsx`, `SellerOrdersTab.tsx`, `SellerAnalyticsTab.tsx`, `SellerOverviewTab.tsx`.
   - **Result:** ZERO coupon UI components exist. The functions in `sellerService.ts` are completely uncalled and orphaned.

### 2.6. Tests & Fixtures
1. **`backend/tests/test_phase4_seller_qa.py`**:
   - Tests: `test_create_coupon`, `test_apply_coupon_percentage`, `test_apply_coupon_min_order_value`, `test_coupon_usage_limit` (lines 556–665).
2. **`backend/tests/test_seller_activity_log_improvements.py`**:
   - Tests seller audit log capturing coupon creation and deletion (lines 130–132, 374–434).

---

## 3. Dependency Classification & Action Plan

Each inventory item is categorized into one of four strict operational statuses:

| Item | Location | Current Classification | Required Action |
| :--- | :--- | :--- | :--- |
| **Coupon Input & UI** | `src/components/checkout/CheckoutModal.tsx` | `SAFE TO REMOVE` | Remove input box, apply/remove handlers, and coupon error states from checkout modal. |
| **Coupon Service Call** | `src/services/orderService.ts:applyCheckoutCoupon` | `SAFE TO REMOVE` | Remove function. |
| **Seller Coupon Service Calls** | `src/services/sellerService.ts:212-287` | `SAFE TO REMOVE` | Remove orphaned coupon methods. |
| **API Constants** | `src/constants/auth.ts:COUPONS...` | `SAFE TO REMOVE` | Remove coupon endpoint constants. |
| **Frontend Types** | `src/types/seller.ts` & `src/types/order.ts` | `SAFE TO REMOVE` | Remove `SellerCouponItem` and coupon payloads. |
| **Checkout Route `/apply-coupon`** | `backend/app/api/routes/checkout.py:274-325` | `SAFE TO REMOVE` | Deprecate and remove endpoint. |
| **Seller Coupon Routes** | `backend/app/api/routes/seller.py:401-488` | `SAFE TO REMOVE` | Remove `/api/seller/coupons` endpoints. |
| **Pydantic Coupon Schemas** | `backend/app/schemas/seller.py:142-188` | `SAFE TO REMOVE` | Remove coupon schema classes. |
| **Order Total Calculation** | `backend/app/api/routes/checkout.py:186-273` | `REMOVE AFTER DEPENDENCY MIGRATION` | Cleanse `calculate_checkout_totals` of `coupon_code` lookups; wire to active `SellerOffer` logic. |
| **Order Creation Logic** | `backend/app/api/routes/checkout.py:328-420` | `REMOVE AFTER DEPENDENCY MIGRATION` | Remove `coupon_code` parameter; keep `discount_amount` logic for active offers. |
| **`orders.discount_amount`** | `backend/app/models/order.py` (PostgreSQL) | `PRESERVE` | **DO NOT REMOVE OR RENAME**. Must be preserved for historical order calculation and future offer discounts. |
| **`order_items.price_at_purchase`** | `backend/app/models/order.py` (PostgreSQL) | `PRESERVE` | **DO NOT REMOVE**. Immutable line item price snapshot. |
| **`SellerCoupon` SQLAlchemy Model**| `backend/app/models/seller.py:38-64` | `REMOVE AFTER DEPENDENCY MIGRATION` | Remove model once endpoints and tests are decoupled. |
| **`seller_coupons` DB Table** | PostgreSQL Table | `REMOVE AFTER DEPENDENCY MIGRATION` | Drop via Alembic migration in final stage. |
| **Pytest Suites** | `backend/tests/test_phase4_seller_qa.py` | `REMOVE AFTER DEPENDENCY MIGRATION` | Replace coupon test assertions with seller offer test assertions. |

---

## 4. Safe Coupon Removal Sequence (Step-by-Step)

To guarantee zero regression and zero downtime, coupon removal must follow a 4-stage decoupling sequence:

```mermaid
sequenceDiagram
    autonumber
    participant UI as Customer & Seller UI
    participant Route as FastAPI Checkout & Seller Routes
    participant DB as PostgreSQL Schema
    participant Test as Test Suites

    Note over UI,Test: Stage 1: Storefront Decoupling
    UI->>UI: Remove Coupon Input & Apply Button from CheckoutModal.tsx
    UI->>UI: Remove applyCheckoutCoupon from orderService.ts
    UI->>UI: Remove orphaned coupon calls from sellerService.ts

    Note over UI,Test: Stage 2: Backend Route & Schema Neutralization
    Route->>Route: Make coupon_code optional/ignored in /api/checkout/orders
    Route->>Route: Remove POST /api/checkout/apply-coupon
    Route->>Route: Remove GET/POST/DELETE /api/seller/coupons
    Route->>Route: Remove Coupon Schemas from schemas/seller.py

    Note over UI,Test: Stage 3: Test Decoupling
    Test->>Test: Update test_phase4_seller_qa.py and test_seller_activity_log
    Test->>Test: Verify complete test suite passes without coupon endpoints

    Note over UI,Test: Stage 4: Database Clean-up (Alembic)
    DB->>DB: Remove SellerCoupon model from models/seller.py
    DB->>DB: Execute Alembic migration: op.drop_table('seller_coupons')
```

### Stage 1: Storefront & Client Decoupling
1. **Edit `CheckoutModal.tsx`**:
   - Delete lines 60–64 (`couponCode`, `appliedCoupon`, `couponError`, `isApplyingCoupon`).
   - Delete `handleApplyCoupon` and `handleRemoveCoupon` (lines 137–164).
   - In total summary calculation, remove `appliedCoupon` discount lookup.
   - Delete JSX coupon container (lines 549–610).
2. **Clean Frontend Services**:
   - Remove `applyCheckoutCoupon` from `src/services/orderService.ts`.
   - Remove `getSellerCoupons`, `createSellerCoupon`, `updateSellerCoupon`, `deleteSellerCoupon`, `toggleSellerCoupon` from `src/services/sellerService.ts`.
   - Remove coupon entries from `src/constants/auth.ts`.
   - Remove `SellerCouponItem` interfaces from `src/types/seller.ts` and `src/types/order.ts`.

### Stage 2: Backend Route Neutralization
1. **Modify `backend/app/api/routes/checkout.py`**:
   - In `POST /api/checkout/orders`, accept `coupon_code: Optional[str] = None` for backward compatibility, but ignore it.
   - In `calculate_checkout_totals()`, remove `db.query(SellerCoupon)` lookup.
   - Remove the route `POST /api/checkout/apply-coupon`.
2. **Modify `backend/app/api/routes/seller.py`**:
   - Remove `GET /api/seller/coupons`, `POST /api/seller/coupons`, `DELETE /api/seller/coupons/{id}`, `PATCH /api/seller/coupons/{id}/toggle-active`.
3. **Clean Schemas**:
   - Remove coupon schemas from `backend/app/schemas/seller.py` and `backend/app/schemas/base.py`.

### Stage 3: Test Modernization
1. Update `backend/tests/test_phase4_seller_qa.py` to remove `test_create_coupon` and `test_apply_coupon_*`.
2. Update `backend/tests/test_seller_activity_log_improvements.py` to replace coupon actions with offer/product actions.
3. Verify that running `pytest` passes with 100% green status.

### Stage 4: Database Migration (Physical Table Removal)
1. Delete `SellerCoupon` class in `backend/app/models/seller.py`.
2. Generate and run an Alembic migration:
   ```python
   def upgrade():
     op.drop_index("ix_seller_coupons_code", table_name="seller_coupons")
     op.drop_index("ix_seller_coupons_id", table_name="seller_coupons")
     op.drop_index("ix_seller_coupons_seller_id", table_name="seller_coupons")
     op.drop_table("seller_coupons")
```
3. Verification: PostgreSQL catalog confirms table `seller_coupons` is purged.

---

## 5. Historical Order & Checkout Safety Analysis

A critical architectural requirement is that removing coupons **must not alter or corrupt historical orders**.

### 5.1. Database Proof of Isolation
Let us examine the exact table definition of `orders` in PostgreSQL:
```sql
SELECT column_name, data_type, is_nullable 
FROM information_schema.columns 
WHERE table_name = 'orders' 
  AND column_name IN ('total_amount', 'subtotal', 'discount_amount', 'shipping_fee');
```
Result:
- `subtotal`: `NUMERIC(10, 2)`
- `shipping_fee`: `NUMERIC(10, 2)`
- `discount_amount`: `NUMERIC(10, 2)` (Default: `0.00`)
- `total_amount`: `NUMERIC(10, 2)`

In `orders`, the financial reconciliation formula is:
$$\text{total\_amount} = \text{subtotal} + \text{shipping\_fee} - \text{discount\_amount}$$

Because `orders` records the **evaluated monetary discount** directly in `discount_amount` and **never stores a foreign key** to `seller_coupons.id`:
1. Every historical order placed with a coupon retains its exact monetary deduction, subtotal, and total amount.
2. Order invoice PDFs, customer order history screens, and seller payout reports will remain **100% mathematically consistent**.
3. Deleting the `seller_coupons` table will **NOT** trigger foreign-key cascades, nullifications, or database constraint violations.

### 5.2. Preservation Directive for `discount_amount`
- **Rule:** The column `orders.discount_amount` **MUST BE PRESERVED**.
- **Reason:** In addition to maintaining historical integrity, `discount_amount` can also capture promotional campaign discounts or cart-level bundle adjustments originating from the new Seller Offers engine if needed.

---

## 6. Reusable Pricing Logic to Preserve

While the coupon delivery vehicle (promo codes) is eliminated, the underlying mathematical discount logic in `calculate_checkout_totals` (`backend/app/api/routes/checkout.py:202-237`) is well-tested and must be reused in the upcoming `SellerOffer` engine:

1. **Percentage Calculation with Rounding:**
   $$\text{discount} = \text{round}\left(\text{base\_price} \times \left(\frac{\text{discount\_percentage}}{100}\right), 2\right)$$
2. **Fixed Amount Safeguard:**
   $$\text{discount} = \min(\text{fixed\_discount}, \text{base\_price})$$
   (Prevents negative selling prices).
3. **Effective Price Calculation:**
   $$\text{effective\_price} = \max(\text{base\_price} - \text{discount}, 0.00)$$

This logic will be ported directly to `backend/app/services/offer_service.py` to evaluate active product and variant offers.

---

## 7. Conclusion & Next Steps

1. **Coupon System Status:** The coupon system is completely documented, proven to be shallowly integrated, and safe to remove without risk to historical financial records.
2. **No Code Modified:** In accordance with Phase 0B strict rules, no code or database alterations have taken place.
3. **Execution Readiness:** Stage 1 removal can commence immediately once Phase 1 implementation is approved by the user.
