# MarketHub Phase 2: Sales Aggregation & Homepage Ranking Engine — Final Report

**Date:** November 23, 2026  
**Status:** COMPLETE (100% PASS)  
**Branch:** `refactor/codebase-cleanup`  
**Database:** PostgreSQL 17.8 (`markethub`) & SQLite (Test Suite)  
**Alembic Revision:** `0020_homepage_rankings_cache (head)`  

---

## 1. Executive Summary & Objective

In MarketHub Phase 2, the arbitrary and static ordering of homepage merchandising sections has been replaced with an **automated, algorithm-driven ranking engine**.

Prior to this phase:
- **Trending Now** was sorted purely by static inventory count (`order_by(Product.stock_quantity.desc(), Product.id.desc())`).
- **Featured Products** was sorted arbitrarily by ascending database ID (`order_by(Product.id.asc())`), allowing early-created products and single categories to permanently monopolize the storefront.
- **Popular Picks** had no algorithmic calculation, deduplication, or return ratio penalties.
- Storefront merchandising required constant manual admin intervention to stay relevant.

With Phase 2 complete:
1. **Trending Now** dynamically ranks products using an authoritative 3-window velocity formula ($T = 0.50 \cdot S_7 + 0.30 \cdot S_{14} + 0.20 \cdot S_{30}$) with strict 5-unit order caps.
2. **Popular Picks** scores 30–90 day completed sales with buyer diversity weights, repeat customer loyalty, verified review ratings, return ratio penalties, and deterministic deduplication against Trending Now.
3. **Featured Products** enforces category diversity interleaving combined with product quality and recency, preventing single-category or single-seller domination.
4. **Zero Heavy Infrastructure**: Runs via a lightweight background worker thread protected by PostgreSQL session-level advisory locks (`pg_try_advisory_lock(987654321)`), requiring **zero** external dependencies like Redis, Celery, or APScheduler.
5. **Atomic Versioned Cache**: Background recalculation writes to a new version in `homepage_rankings_cache` and deletes older versions in a single atomic transaction. Request-time queries never observe partial, corrupted, or locking state.
6. **Request-Time Validation**: Even with precomputed caching, suspended sellers, deactivated products, and out-of-stock items are dropped in real-time at the storefront gateway.

---

## 2. Verified Sales Eligibility & Business Rules

All ranking signals strictly enforce the locked platform rules:

| Transaction Type | Locked Sales Eligibility Rule | Implementation Details |
| :--- | :--- | :--- |
| **Cash on Delivery (COD)** | Counted **ONLY** after actual delivery | `Order.payment_method == 'COD' AND OrderItem.fulfillment_status == 'DELIVERED'` |
| **Prepaid (Razorpay / Stripe)** | Counted upon successful payment & valid fulfillment | `Order.payment_status == 'PAID' AND OrderItem.fulfillment_status IN ('PROCESSING', 'SHIPPED', 'DELIVERED')` |
| **Cancelled Orders** | Strictly excluded from sales metrics | `Order.status != 'CANCELLED' AND OrderItem.fulfillment_status != 'CANCELLED'` |
| **Pending / Unpaid** | Strictly excluded | Excluded by `Order.payment_status == 'PAID'` / `DELIVERED` gates |
| **Returns & Refunds** | Approved returns deducted from line item quantity | `net_units = max(0, oi.quantity - COALESCE(sum(approved_returns), 0))` where `ReturnRequest.status == 'APPROVED'` |
| **Pending / Rejected Returns** | Never deducted | Non-approved returns (`REQUESTED`, `REJECTED`) do not reduce net sales |
| **Per-Order Cap** | Anti-gaming protection: maximum 5 units per line item | `min(5, net_units)` |

---

## 3. Ranking Algorithms & Mathematical Formulas

### 3.1 Trending Now Formula
Calculates sales velocity over 7, 14, and 30 days, heavily weighting recent customer demand:
$$T = 0.50 \cdot S_7 + 0.30 \cdot S_{14} + 0.20 \cdot S_{30}$$

- $S_7$: Verified net capped units sold in the last 7 days.
- $S_{14}$: Verified net capped units sold in the last 14 days.
- $S_{30}$: Verified net capped units sold in the last 30 days.

### 3.2 Popular Picks Formula
Calculates cumulative demand over a 30–90 day window, prioritizing broad customer appeal, customer loyalty, and satisfaction while penalizing return rates:
$$\text{Base Score} = \left(\text{NetUnits} \cdot 1.0 + \text{DistinctBuyers} \cdot 2.0 + \text{RepeatBuyers} \cdot 3.0\right) \cdot \left(1.0 - \text{ReturnRatio}\right)$$
$$\text{Review Bonus} = \text{AvgRating} \cdot \ln(1 + \text{ReviewCount})$$
$$\text{Popular Score} = \text{Base Score} + \text{Review Bonus}$$

- **Trending Deduplication**: Products that rank in the top slots of Trending Now are excluded from Popular Picks when sufficient catalog depth exists, maximizing storefront diversity.

### 3.3 Featured Products (Automated Merchandising & Category Interleaving)
Replaces arbitrary curation or static database ID sorting (`Product.id.asc()`):
1. Public eligible products are grouped into category buckets.
2. Products within each category are ranked by average customer rating and review volume.
3. The catalog is interleaved across categories in round-robin fashion (Depth 0: Category A item 1, Category B item 1, Category C item 1; Depth 1: Category A item 2, Category B item 2, etc.).
4. Guarantees that no single category or seller monopolizes the top featured slots.

### 3.4 Cold-Start & Backfill Mechanism
When zero sales exist or when high-ranking products are temporarily out of stock:
- Falls back to deterministic category-interleaved catalog products filtered by real-time public eligibility (`Product.moderation_status == 'APPROVED'`, `Product.is_active == True`, `stock_quantity > 0`, seller `account_status == 'ACTIVE'`).
- The storefront never displays an empty section.

---

## 4. Concurrency, Advisory Locks & Atomic Cache Versioning

### 4.1 Multi-Process Concurrency Safety
In multi-worker Uvicorn setups, background threads in separate OS processes could attempt simultaneous cache recalculation. MarketHub uses PostgreSQL non-blocking session-level advisory locks:
- Lock Key: `987654321` (unique 64-bit application key).
- Check: `SELECT pg_try_advisory_lock(987654321)`.
- If lock is held by another process: The thread skips execution gracefully without blocking or throwing errors.
- Lock release: `SELECT pg_advisory_unlock(987654321)` is called in a `finally` block on the same database session.

### 4.2 Atomic Versioned Cache Swap
- Table: `homepage_rankings_cache`.
- Cache writes allocate a monotonically increasing `new_version = max(version) + 1`.
- All calculated ranking entries for `trending`, `popular`, and `featured` are bulk inserted with `version = new_version`.
- Older versions (`version < new_version`) are deleted within the same database transaction.
- Read queries query `version = (SELECT max(version) FROM homepage_rankings_cache WHERE section_key = :key)`.
- **Zero reader downtime / zero dirty reads.**

---

## 5. Database Schema & Migration

### Alembic Migration: `0020_homepage_rankings_cache.py`
Created and applied to the database:
- **Table:** `homepage_rankings_cache`
- **Columns:**
  - `id`: `Integer`, Primary Key
  - `section_key`: `String(50)`, Indexed (`trending`, `popular`, `featured`)
  - `product_id`: `Integer`, Foreign Key `products.id` (CASCADE)
  - `rank`: `Integer`, 1-based order index
  - `score`: `Numeric(12, 4)`, Calculated algorithmic score
  - `version`: `Integer`, Monotonically increasing cache batch version
  - `calculation_timestamp`: `DateTime(timezone=True)`
  - `metadata_json`: `Text`, Detailed scoring metadata for audits and debugging
- **Constraints & Indexes:**
  - Unique Constraint: `uq_homepage_rankings_section_version_product` on `(section_key, version, product_id)`
  - Unique Constraint: `uq_homepage_rankings_section_version_rank` on `(section_key, version, rank)`
  - Index: `ix_homepage_rankings_lookup` on `(section_key, rank)`
  - Index: `ix_homepage_rankings_version` on `(section_key, version)`

Migration was tested via `alembic downgrade -1` and `alembic upgrade head`, confirming 100% bidirectional integrity.

---

## 6. Implementation Architecture & Source Code Layout

| Module | Location | Role |
| :--- | :--- | :--- |
| **Model** | `backend/app/models/homepage.py` | Defines `HomepageRankingsCache` ORM model |
| **Migration** | `backend/alembic/versions/0020_homepage_rankings_cache.py` | Schema definition & indexes |
| **Ranking Service** | `backend/app/services/ranking_service.py` | Core calculation logic, advisory lock management, scoring formulas, cold-start fallback, request-time filter revalidation |
| **Homepage Service** | `backend/app/services/homepage_service.py` | Integrates `get_cached_ranking_products` into `serialize_homepage_section` for automatic and fallback modes |
| **Worker** | `backend/ranking_worker.py` | `HomepageRankingWorker` daemon thread handling periodic refresh with advisory locking |
| **App Lifecycle** | `backend/main.py` | Registers `startup_homepage_ranking_worker` and `shutdown_homepage_ranking_worker` |
| **API Routes** | `backend/app/api/routes/homepage.py` | Added `/api/homepage/rankings/{section_key}` and `/api/admin/homepage/rankings/refresh` |
| **Test Suite** | `backend/tests/test_homepage_ranking_engine.py` | 11 exhaustive unit tests covering all eligibility and scoring rules |

---

## 7. Verification Results

### 7.1 Automated Ranking Engine Tests (`backend/tests/test_homepage_ranking_engine.py`)
```text
backend\tests\test_homepage_ranking_engine.py::test_sales_eligibility_cod_only_when_delivered PASSED
backend\tests\test_homepage_ranking_engine.py::test_sales_eligibility_prepaid_paid_and_fulfillment PASSED
backend\tests\test_homepage_ranking_engine.py::test_sales_eligibility_excludes_cancelled_orders_and_items PASSED
backend\tests\test_homepage_ranking_engine.py::test_sales_eligibility_return_deductions_and_unit_cap PASSED
backend\tests\test_homepage_ranking_engine.py::test_trending_formula_scoring PASSED
backend\tests\test_homepage_ranking_engine.py::test_popular_scoring_and_trending_deduplication PASSED
backend\tests\test_homepage_ranking_engine.py::test_featured_products_category_diversity_interleaving PASSED
backend\tests\test_homepage_ranking_engine.py::test_request_time_exclusion_drops_suspended_or_out_of_stock PASSED
backend\tests\test_homepage_ranking_engine.py::test_cold_start_fallback_when_cache_empty PASSED
backend\tests\test_homepage_ranking_engine.py::test_atomic_versioned_cache_refresh PASSED
backend\tests\test_homepage_ranking_engine.py::test_advisory_lock_lifecycle PASSED

============================= 11 passed in 2.35s ==============================
```

### 7.2 Full Backend Regression Suite (`pytest backend/tests/`)
```text
======================= 120 passed, 17 skipped in 6.77s =======================
```
*(17 skipped tests require optional local Meilisearch container; all 120 integration and unit tests passed with 0 regressions)*

### 7.3 Live PostgreSQL Execution Verification
Executed on live PostgreSQL 17.8 (`markethub`):
```text
Testing advisory lock...
Advisory lock acquired.
Advisory lock released.
Testing rankings cache refresh on live postgresql...
Refresh stats: {'version': 1, 'trending_count': 30, 'popular_count': 30, 'featured_count': 30}
Testing trending ranking fetch...
Trending products count: 8
 - Trending: 5502 Walnut Cutting Board 75.00
 - Trending: 451 Bed 999.00
 - Trending: 5401 Walnut Cutting Board 75.00
Testing featured ranking fetch...
Featured products count: 8
 - Featured: 5219 Premium Audio Headphones 7c1a 2999.00
 - Featured: 1197 Loom Tailored Waxed Field Jacket 349.99
 - Featured: 1397 Ceramica Natural Ceramic Table Planter 64.99
Testing popular ranking fetch...
Popular products count: 8
 - Popular: 5505 Studio Wireless Pro ANC Headphones 70fa 14999.00
 - Popular: 5259 Studio Wireless Pro ANC Headphones 9555 14999.00
 - Popular: 5121 Studio Wireless Pro ANC Headphones 0221 14999.00
ALL LIVE POSTGRESQL VERIFICATIONS PASSED!
```

### 7.4 Frontend Build Verification (`npm run build`)
```text
> tsc -b && vite build

vite v8.3.5 building client environment for production...
✓ 157 modules transformed.
dist/index.html                                    1.18 kB │ gzip:   0.60 kB
dist/assets/index-TgASqYqT.js                    471.65 kB │ gzip: 122.25 kB
✓ built in 461ms
```
Zero TypeScript compilation errors; zero Vite build errors.

---

## 8. Compliance & Constraint Checklist

- [x] **No Coupons Reintroduced:** Complete Phase 1 coupon removal remained completely untouched.
- [x] **No Seller Offers Pre-Implementation:** No Phase 3 Seller Offers or deals infrastructure created prematurely.
- [x] **No UI Redesign:** Existing React storefront layout and components remained completely intact.
- [x] **No Core Workflow Modifications:** No order creation, payment gateway, return inspection, or refund calculation logic modified.
- [x] **No Redis / Celery / APScheduler:** Ranking concurrency solved purely via PostgreSQL advisory locks and standard Python daemon threads.
- [x] **Historical Financial Integrity:** All order snapshots and refund totals preserved.
