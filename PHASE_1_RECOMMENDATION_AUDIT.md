# Phase 1: Comprehensive Audit of MarketHub Recommendation & Ranking System

> **Audit Type:** Senior Backend Engineering Read-Only Architecture & Codebase Audit  
> **Date:** November 2026  
> **Audited Stack:** React 19 + TypeScript, FastAPI, PostgreSQL, SQLAlchemy 2.0, Meilisearch  
> **Target Document:** `PHASE_1_RECOMMENDATION_AUDIT.md`  
> **Scope:** Storefront Recommendation Flow, Automated Ranking Engine, Seller Deals, Data Pipelines, Algorithmic Scoring, Database Dependencies, Performance Bottlenecks, and Test Coverage.

---

## Executive Summary

MarketHub's recommendation system is an **autonomous, database-driven ranking pipeline** that replaced legacy manual CMS curation. Recommendations are divided into five distinct storefront sections:
1. **Trending Now** (7-, 14-, 30-day weighted net sales velocity)
2. **Featured Products** (6-signal Bayesian & quality composite formula with category diversity interleaving)
3. **Popular Picks** (90-day volume, distinct & repeat buyers, review ratings, return penalties)
4. **New Arrivals** (Reverse chronological catalog drops)
5. **Deals of the Day** (Active seller promotional discounts with seller diversity)

### Key Findings
- **Backend Architecture is Robust:** The backend ranking engine (`backend/app/services/ranking_service.py`) demonstrates enterprise-grade rigor: strict verified sales eligibility (COD vs. Prepaid rules, line-item cancellation exclusion, return and standalone refund deduplication, 5-unit order caps), PostgreSQL session-level advisory locks for concurrency safety, atomic versioned cache swaps (`homepage_rankings_cache`), and request-time filter validation against suspended merchants and zero stock.
- **Critical Frontend Disconnection (Verified Bug):** The backend precomputes and serves the `popular` ranking section via `GET /api/homepage`. However, on the frontend (`src/modules/storefront/routes/StorefrontRoutes.tsx`), the `popular` section key is unhandled in the section switch-case (`default: return null`). Instead, a disconnected `<PopularPicksSection />` is hardcoded at the bottom of the page that receives generic catalog products and computes a pseudo-popular slice locally based merely on `stock_quantity <= 20`.
- **N+1 Query Bottleneck on Homepage:** `GET /api/homepage` triggers 10–15 distinct database queries on every hit, including individual queries per deal inside `serialize_deal_to_public_product()` and full category counting queries, with zero HTTP or in-memory caching.
- **Meilisearch Disconnect:** Meilisearch and dense vector embeddings exist in MarketHub for search and semantic text queries (`search_service.py`), but are completely decoupled from the recommendation engine. No vector similarity or collaborative filtering is used for recommendations.

---

## 1. Existing Architecture & End-to-End Data Flow

```
                                +---------------------------------------------+
                                |        Background Worker Process            |
                                |     (HomepageRankingWorker Daemon)          |
                                +---------------------------------------------+
                                                       |
                                      Acquires pg_try_advisory_lock
                                                       |
                                                       v
                   +-----------------------------------------------------------------------+
                   |                 ranking_service.py Calculation                        |
                   |  1. get_verified_sales_query() [COD / Prepaid / Returns / 5-unit cap] |
                   |  2. calculate_trending_scores() [S7, S14, S30]                       |
                   |  3. calculate_popular_scores() [Sales + Buyers + Ratings - Returns]  |
                   |  4. calculate_featured_scores() [6-signal Bayesian + Diversity]       |
                   +-----------------------------------------------------------------------+
                                                       |
                                         Atomic Versioned Bulk Insert
                                                       |
                                                       v
                                      +---------------------------------+
                                      |     PostgreSQL Database Table   |
                                      |    `homepage_rankings_cache`    |
                                      +---------------------------------+
                                                       ^
                                                       |
+--------------------------+       GET /api/homepage   |  get_cached_ranking_products()
|   Buyer Web Browser      | ------------------------> +---------------------------------+
|   (React 19 SPA)         | <------------------------ |       FastAPI Backend           |
+--------------------------+    HomepageConfigResponse |   (`homepage_service.py`)       |
       |                                               +---------------------------------+
       | 1. getPublicHomepage()
       | 2. App.tsx -> StorefrontRoutes.tsx
       v
+-----------------------------------------------------------------------------------------+
| Section Render Pipeline:                                                                |
| - Categories Showcase  <-- `sec.categories` (DB Category table)                         |
| - Trending Now         <-- `sec.products` (Cached Trending Ranking)                     |
| - Deals of the Day     <-- `sec.products` (offer_service.py Seller Deals)               |
| - Featured Products    <-- `sec.products` (Cached Featured Ranking)                     |
| - New Arrivals         <-- `sec.products` (Product.created_at.desc())                   |
| - [DROPPED IN SWITCH]  <-- `sec.section_key === 'popular'` (IGNORED)                    |
| - Popular Picks        <-- Hardcoded fallback using storefrontProducts (stock <= 20)    |
+-----------------------------------------------------------------------------------------+
```

### Flow Breakdown
1. **Background Computation:**
   - Worker: `backend/ranking_worker.py` (`HomepageRankingWorker`).
   - Trigger: Runs on application startup (when `ENABLE_EMBEDDED_RANKING_WORKER=true`), repeating every 3600 seconds (configurable via `RANKING_WORKER_INTERVAL_SECONDS`).
   - Lock: `acquire_ranking_advisory_lock(db)` executes `SELECT pg_try_advisory_lock(987654321)`.
   - Refresh: `refresh_homepage_rankings_cache(db)` computes Trending, Popular, and Featured scores, assigns a monotonic incremented `version`, saves rows to `homepage_rankings_cache`, deletes older versions, and releases the lock.
2. **Public API Retrieval:**
   - Endpoint: `GET /api/homepage` in `backend/app/api/routes/homepage.py`.
   - Handler: `get_automatic_homepage_sections(db)` in `backend/app/services/homepage_service.py`.
   - Reads precomputed product IDs from `homepage_rankings_cache`, re-verifies them at runtime via `public_product_filters()` (dropping suspended sellers or out-of-stock items dynamically), and returns the full `HomepageConfigResponse`.
3. **Frontend Consumption:**
   - Client service: `src/services/homepageService.ts` (`getPublicHomepage()`).
   - Root loader: `src/App.tsx` calls `getPublicHomepage()` inside `useEffect` on route `/`.
   - Section dispatcher: `src/modules/storefront/routes/StorefrontRoutes.tsx` maps over `homepageSections` and passes items to presentation components.

---

## 2. Feature-Wise Implementation Details

### 2.1 Trending Now
- **Backend Service:** `calculate_trending_scores()` in `backend/app/services/ranking_service.py` (Lines 246–336).
- **Cache Section Key:** `"trending"` in `HomepageRankingsCache`.
- **Retrieval:** `get_cached_ranking_products(db, "trending", limit=8)`.
- **Frontend Component:** `src/components/home/TrendingSection.tsx` (re-exported by `src/modules/storefront/components/home/TrendingSection.tsx`).
- **Behavior:** Horizontal touch-scroll carousel displaying up to 8 high-velocity items. Shows "Trending" badge.

### 2.2 Featured Products
- **Backend Service:** `calculate_featured_scores()` in `backend/app/services/ranking_service.py` (Lines 482–820).
- **Cache Section Key:** `"featured"` in `HomepageRankingsCache`.
- **Retrieval:** `get_cached_ranking_products(db, "featured", limit=8)`.
- **Frontend Component:** `src/components/home/FeaturedProductsSection.tsx`.
- **Behavior:** Grid of curated items with category filter tabs. Applies cross-section deduplication (excludes Deals, Trending, and Popular), seller diversity (max 1 per seller in top 8), category diversity (max 2 per category in top 8), and round-robin category interleaving.
- **Stock Guard:** Requires `effective_product_stock(p) >= 3` (falls back to stock $> 0$ if pool is small).

### 2.3 Popular Picks
- **Backend Service:** `calculate_popular_scores()` in `backend/app/services/ranking_service.py` (Lines 338–480).
- **Cache Section Key:** `"popular"` in `HomepageRankingsCache`.
- **Retrieval:** `get_cached_ranking_products(db, "popular", limit=8)`.
- **Frontend Component:** `src/components/home/PopularPicksSection.tsx`.
- **Status:** **DISCONNECTED ON FRONTEND**. The backend precalculates and returns this section, but the frontend routing switch drops it and instead renders an unranked slice based on `stock_quantity <= 20`.

### 2.4 New Arrivals
- **Backend Service:** Directly queried in `get_automatic_homepage_sections()` in `backend/app/services/homepage_service.py` (Lines 244–254).
- **Cache:** None (on-the-fly SQL execution).
- **SQL Query:**
  ```python
  db.query(Product)\
    .options(joinedload(Product.category), selectinload(Product.variants))\
    .filter(*public_product_filters())\
    .order_by(Product.created_at.desc(), Product.id.desc())\
    .limit(8)\
    .all()
  ```
- **Frontend Component:** `src/components/home/NewArrivalsSection.tsx`.
- **Behavior:** 4-column responsive grid displaying freshly created catalog items.

### 2.5 Deals of the Day
- **Backend Service:** `get_eligible_deals()` in `backend/app/services/offer_service.py` (Lines 360–536), called by `homepage_service.py` (Lines 231–238).
- **Cache:** None (on-the-fly SQL evaluation against `SellerOffer` table).
- **Eligibility:**
  - `SellerOffer.status in ("ACTIVE", "APPROVED", "SCHEDULED")`
  - `SellerOffer.start_date <= now <= SellerOffer.end_date`
  - `Product.is_active == True` and seller approved
  - Variant is active (if offer is variant-specific)
  - `available_stock > 0`
- **Diversity:** `enforce_diversity=True` enforces max 2 offers per seller and max 1 offer per product ID.
- **Frontend Component:** `src/components/home/DealsSection.tsx`.
- **Behavior:** Banner carousel highlighting discount badges (`X% OFF`), strikethrough MRP, and flash deal labels.

---

## 3. Actual Formulas & Mathematical Specifications

### 3.1 Trending Now Formula
- **File Reference:** `backend/app/services/ranking_service.py` (Lines 251–326).
- **Time Windows:**
  - $t_7 = \text{now} - 7\text{ days}$
  - $t_{14} = \text{now} - 14\text{ days}$
  - $t_{30} = \text{now} - 30\text{ days}$
- **Sales Units Aggregation:**
  For each order item completed within 30 days:
  $$\text{net\_units} = \max(0, \text{quantity} - \text{completed\_returns} - \text{standalone\_refunds})$$
  $$\text{capped\_units} = \min(5, \text{net\_units})$$
  - $S_7 = \sum \text{capped\_units} \quad \forall \text{ sale\_time} \ge t_7$
  - $S_{14} = \sum \text{capped\_units} \quad \forall \text{ sale\_time} \ge t_{14}$
  - $S_{30} = \sum \text{capped\_units} \quad \forall \text{ sale\_time} \ge t_{30}$
- **Formula:**
  $$T = \text{round}(0.50 \times S_7 + 0.30 \times S_{14} + 0.20 \times S_{30}, 4)$$
- **Tie-Breaking:** `(Score DESC, S7 DESC, Product.id DESC)`.

### 3.2 Popular Picks Formula
- **File Reference:** `backend/app/services/ranking_service.py` (Lines 344–470).
- **Time Window:** 90 days ($t_{90} = \text{now} - 90\text{ days}$).
- **Signals:**
  - $U_{90}$: Total capped net sales units in 90 days.
  - $B_{\text{distinct}}$: Number of unique `buyer_id`s purchasing the product in 90 days.
  - $B_{\text{repeat}}$: Number of unique buyers who placed $> 1$ order for the product in 90 days.
  - $R_{\text{units}}$: Total units returned in 90 days (completed returns/refunds).
  - $\bar{R}$: All-time average review rating ($\in [1.0, 5.0]$).
  - $N_R$: Total all-time review count.
- **Penalty & Review Formulas:**
  $$\text{return\_ratio} = \frac{R_{\text{units}}}{U_{90} + R_{\text{units}}} \quad (\text{if } U_{90} + R_{\text{units}} > 0, \text{ else } 0.0)$$
  $$\text{return\_penalty} = \max(0.0, 1.0 - \text{return\_ratio})$$
  $$\text{base\_sales\_score} = (U_{90} \times 1.0 + B_{\text{distinct}} \times 2.0 + B_{\text{repeat}} \times 3.0) \times \text{return\_penalty}$$
  $$\text{review\_score} = \begin{cases} \bar{R} \times \ln(1 + N_R) & \text{if } N_R > 0 \\ 0.0 & \text{if } N_R = 0 \end{cases}$$
- **Composite Score:**
  $$\text{Popular Score} = \text{round}(\text{base\_sales\_score} + \text{review\_score}, 4)$$
- **Deduplication:** Filters out top 8 items selected for Trending Now.
- **Tie-Breaking:** `(Score DESC, distinct_buyers DESC, Product.id DESC)`.

### 3.3 Featured Products Multi-Signal Formula
- **File Reference:** `backend/app/services/ranking_service.py` (Lines 488–690).
- **Composite Equation:**
  $$\text{Featured Score} = 0.35 \cdot B_R + 0.20 \cdot V_S + 0.15 \cdot S_Q + 0.15 \cdot R_S + 0.10 \cdot V_P + 0.05 \cdot E_N$$
  All signals are strictly normalized to $[0.0, 1.0]$.

| Signal | Name | Formula | Implementation Details |
|---|---|---|---|
| **$B_R$** | Bayesian Rating | $\frac{N_R \cdot \bar{R} + m \cdot C}{(N_R + m) \cdot 5.0}$ | Prior: $m = 3.0$ reviews, $C = 4.20$ default rating. Clamped to $[0, 1]$. |
| **$V_S$** | 60-day Sales Velocity | $\frac{\ln(1.0 + S_{60})}{\ln(1.0 + \max(S_{60}))}$ | Logarithmic scale over 60-day capped net sales units. $0.0$ if $\max(S_{60}) = 0$. |
| **$S_Q$** | Seller Trust & Quality | $0.5 \cdot \min\left(1.0, \frac{\text{Tenure}}{180}\right) + 0.5 \cdot \left(\frac{\bar{R}_{\text{seller}}}{5.0}\right)$ | Tenure capped at 180 days; seller rating defaults to $C=4.20$ if unrated. |
| **$R_S$** | Return Safety | $\max\left(0.0, 1.0 - \frac{\text{Returned}_{60d}}{S_{60} + \text{Returned}_{60d}}\right)$ | Defaults to $1.0$ (safe) if 0 orders and 0 returns exist. |
| **$V_P$** | Verified Purchase Ratio | $\frac{\text{Verified Reviews Count}}{N_R}$ | Proportion of reviews from confirmed buyers. $0.0$ if $N_R = 0$. |
| **$E_N$** | Recency Exploration | $\max\left(0.0, 1.0 - \frac{\text{Age in Days}}{30.0}\right)$ | Linear decay over 30 days since `Product.created_at`. $0.0$ if age $> 30$ days. |

- **Deduplication Cascade:**
  $$\text{Excluded PIDs} = \text{Top 8 Deals} \cup \text{Top 8 Trending} \cup \text{Top 8 Popular}$$
- **Category Interleaving & Capping:**
  - Products grouped into category buckets, sorted by `(Score DESC, review_count DESC, id DESC)`.
  - Round-robin interleaved:
    - Pass 1: Max 1 product per `seller_id`, max 2 per `category_id` in top 8.
    - Pass 2: If unique sellers $< 8$, relaxes seller cap while strictly holding category cap $\le 2$.
    - Pass 3: Beyond top 8, fills up to requested limit.

---

## 4. Database Dependencies & Verified Sales Calculation

### 4.1 Underlying Tables
- `orders`: `id`, `buyer_id`, `payment_method`, `payment_status`, `status`, `created_at`
- `order_items`: `id`, `order_id`, `product_id`, `variant_id`, `quantity`, `price_at_purchase`, `fulfillment_status`, `delivered_at`, `updated_at`
- `return_requests`: `id`, `order_item_id`, `quantity`, `status`, `created_at`
- `refund_requests`: `id`, `return_request_id`, `order_item_id`, `amount`, `status`
- `products`: `id`, `seller_id`, `category_id`, `name`, `price`, `stock_quantity`, `is_active`, `moderation_status`, `created_at`
- `product_variants`: `id`, `product_id`, `stock_quantity`, `is_active`
- `product_reviews`: `id`, `product_id`, `rating`, `verified_purchase`
- `seller_applications`: `id`, `user_id`, `shop_name`, `status`
- `seller_offers`: `id`, `seller_id`, `product_id`, `variant_id`, `offer_price`, `original_price`, `start_date`, `end_date`, `status`
- `homepage_rankings_cache`: `id`, `section_key`, `product_id`, `rank`, `score`, `version`, `calculation_timestamp`, `metadata_json`

### 4.2 Verified Sales Calculation (`get_verified_sales_query`)
Defined in `backend/app/services/ranking_service.py` (Lines 95–243):
1. **Fulfillment & Payment Eligibility Gate:**
   - **Cash on Delivery (COD):** Counted **only** when `OrderItem.fulfillment_status == 'DELIVERED'`. Sale timestamp is `coalesce(OrderItem.delivered_at, OrderItem.updated_at, Order.created_at)`.
   - **Prepaid Orders (Card / UPI / NetBanking):** Counted **only** when `Order.payment_status == 'PAID'` AND `OrderItem.fulfillment_status in ('PROCESSING', 'SHIPPED', 'DELIVERED')`. Sale timestamp is `Order.created_at`.
   - **Cancellations:** Orders with `status == 'CANCELLED'` and line items with `fulfillment_status == 'CANCELLED'` are strictly excluded.
2. **Completed Return Deductions (Subquery 1):**
   - Returns are deducted **only** upon completion:
     - `ReturnRequest.status in ('COMPLETED', 'PROCESSED')` OR
     - `ReturnRequest.status == 'APPROVED' AND RefundRequest.status == 'PROCESSED'`
   - Groups by `order_item_id` and sums `ReturnRequest.quantity`.
3. **Standalone Refund Deductions (Subquery 2):**
   - For refunds processed without a return request: `RefundRequest.return_request_id IS NULL AND RefundRequest.status == 'PROCESSED'`.
   - Explicitly excludes items with an existing `ReturnRequest` (`~RefundRequest.order_item_id.in_(...)`) to eliminate double-deduction.
   - Computes units: $\lfloor \frac{\text{RefundRequest.amount}}{\text{OrderItem.price\_at\_purchase}} \rfloor$.
4. **Net Capped Quantity:**
   $$\text{raw\_net} = \text{OrderItem.quantity} - (\text{completed\_returns} + \text{standalone\_refunds})$$
   $$\text{net\_units} = \max(0, \text{raw\_net})$$
   $$\text{capped\_units} = \min(5, \text{net\_units})$$
   *(The 5-unit cap prevents bulk order skew).*

---

## 5. Identified Bugs, Inconsistencies & Duplicate Logic

### 5.1 Verified Bugs (Must Be Fixed in Phase 2)

#### 1. Popular Picks Section Disconnected on Frontend
- **Location:** `src/modules/storefront/routes/StorefrontRoutes.tsx` (Lines 172–257 and 260–264).
- **Evidence:**
  ```tsx
  {homepageSections.map((sec) => {
    switch (sec.section_key) {
      case 'categories': return <CategoryShowcase ... />
      case 'trending':   return <TrendingSection ... />
      case 'deals':      return <DealsSection ... />
      case 'featured':   return <FeaturedProductsSection ... />
      case 'new_arrivals': return <NewArrivalsSection ... />
      default:
        return null // <-- section_key 'popular' hits default and returns null!
    }
  })}
  {/* Popular Picks */}
  <PopularPicksSection
    products={storefrontProducts} // <-- Passed generic unranked catalog!
    onSelectProduct={onSelectProduct}
    onAddToCart={onAddToCart}
  />
  ```
- **Impact:** The backend's multi-signal Popular Picks algorithm (combining 90-day sales, distinct buyers, repeat buyers, verified reviews, and return ratios) is completely discarded by the browser. In its place, `PopularPicksSection.tsx` runs an in-memory heuristic filtering `p.stock_quantity <= 20`.

#### 2. Frontend Initial Fallback Omits Popular Picks
- **Location:** `src/App.tsx` (Lines 365–371).
- **Evidence:** The hardcoded initial fallback list before `getPublicHomepage()` resolves contains `categories`, `trending`, `deals`, `featured`, and `new_arrivals`, but omits `popular`.

#### 3. Category Filter in Featured Products Completely Bypasses Ranking
- **Location:** `src/modules/storefront/routes/StorefrontRoutes.tsx` (Lines 215–217).
- **Evidence:**
  ```tsx
  const isCurated = selectedCategoryId === 'ALL' && sec.products && sec.products.length > 0
  const prodsToUse = isCurated ? sec.products : storefrontProducts
  ```
- **Impact:** Clicking any category tab on the homepage immediately replaces the Featured algorithm products with the unranked generic catalog list (`storefrontProducts`).

### 5.2 Duplicate Logic & Architecture Redundancy

#### 1. Duplicate Component & Service Structure
- **Location:**
  - `src/components/home/*` vs. `src/modules/storefront/components/home/*`
  - `src/services/homepageService.ts` vs. `src/modules/storefront/services/homepageService.ts`
- **Finding:** Every file in `src/modules/storefront/components/home/` is an exact 1-line re-export pointing back to `src/components/home/`. This creates developer confusion and makes navigation brittle.

#### 2. Redundant Client-Side Slicing and Filtering
- **Location:** `TrendingSection.tsx` (Line 26–27) and `DealsSection.tsx` (Line 38).
- **Finding:** The backend `get_automatic_homepage_sections()` already enforces `max_items: 8` and filters via `public_product_filters()`. On the client, `TrendingSection` re-filters with `.filter((p) => p.is_in_stock && p.stock_quantity > 0).slice(0, 10)`. If one item has variant-level stock discrepancies, the client renders fewer than 8 cards.

### 5.3 Inconsistencies in Query Windows
- **Location:** `ranking_service.py` Lines 421 and 608.
- **Finding:** In `calculate_popular_scores()` and `calculate_featured_scores()`, the returns query filters by `ReturnRequest.created_at >= t90` (return creation time), whereas sales are filtered by `sale_time_expr >= t90`. If an item purchased 120 days ago was returned 10 days ago, its return counts against the 90-day return ratio while its purchase is omitted.

---

## 6. Performance & Scalability Concerns

### 6.1 N+1 Queries on `GET /api/homepage`
1. **Seller Deals Serialization N+1:**
   In `backend/app/services/homepage_service.py` (Lines 234–237):
   ```python
   for d in eligible_deals_data["items"]:
       serialized_p = serialize_deal_to_public_product(db, d, store_names=store_names)
   ```
   `serialize_deal_to_public_product()` issues an individual `db.query(Product)` for every deal in the list.
2. **Category Counting Query:**
   `db.query(Product.category_id, func.count(Product.id)).filter(*public_product_filters()).group_by(Product.category_id)` runs on every homepage load, scanning all active products.
3. **No HTTP Caching / Response Caching:**
   `GET /api/homepage` performs 8–12 database roundtrips per user pageview without `ETag`, `Cache-Control`, or in-memory (e.g., Redis or dictionary) caching.

### 6.2 Full Catalog In-Memory Load in Ranking Worker
In `calculate_featured_scores()` (Line 513):
```python
candidate_products = (
    db.query(Product)
    .options(joinedload(Product.category), selectinload(Product.variants))
    .filter(*public_product_filters())
    .all()
)
```
As the catalog scales to 100,000+ products, loading all ORM objects with joined relations into memory inside the worker thread will cause significant RAM spikes and GC pauses.

### 6.3 Quadratic Scan for Repeat Buyers
In `calculate_popular_scores()` (Line 438):
```python
repeat_buyers = sum(1 for (p, b), cnt in buyer_orders_map.items() if p == pid and cnt > 1)
```
For every candidate product `pid`, it iterates through the entire `buyer_orders_map`. This is $O(P \times (\text{distinct pairs}))$. A grouped SQL query or pre-aggregated product-to-repeat-buyer map would reduce this to $O(1)$ lookup per product.

---

## 7. Existing Test Coverage & Missing Test Cases

### 7.1 Existing Tests (All 33 Passing)
Located in `backend/tests/`:
1. `test_homepage_ranking_engine.py` (22 tests):
   - Strict sales eligibility (COD delivered vs. Prepaid paid/fulfillment).
   - Cancellation exclusions (orders and line items).
   - Return deductions and 5-unit per-order caps.
   - Comprehensive return lifecycle (10 stages: requested, approved, pickup, transit, inspection, rejected, completed full, completed partial, duplicate transitions, return/refund overlap).
   - Trending formula calculations ($0.50 \cdot S_7 + 0.30 \cdot S_{14} + 0.20 \cdot S_{30}$).
   - Popular scoring and Trending deduplication.
   - Featured category diversity interleaving.
   - Request-time exclusion of banned sellers and zero-stock items.
   - Cold-start deterministic backfill.
   - Atomic versioned cache update.
   - Session-level advisory lock lifecycle.
2. `test_phase4_featured_and_collections.py` (6 tests):
   - Featured multi-signal components (Bayesian rating, velocity, seller trust, return safety, verified purchase ratio, recency bonus).
   - Cross-section deduplication cascade.
   - Seller capping (max 1) and category capping (max 2) in top 8.
   - Stock threshold ($\ge 3$ units).
   - Legacy collection endpoint removal.
   - Atomic cache refresh.
3. `test_homepage_management.py` (5 tests):
   - `/api/homepage` returns dynamic sections.
   - Categories auto-populated.
   - New arrivals auto-populated.
   - Legacy CMS manual endpoints confirmed removed.
   - Admin ranking refresh endpoint `/api/admin/homepage/rankings/refresh`.

### 7.2 Missing Test Coverage (Audit Findings)
1. **Frontend Automated Tests:** **0% coverage.** There are no Jest/Vitest tests for React components (`StorefrontRoutes.tsx`, `TrendingSection.tsx`, `PopularPicksSection.tsx`, etc.). The disconnection of Popular Picks persisted because no UI test asserted that `popular` products from the API were rendered.
2. **Deals Serialization Integration Test:** No test asserts that `serialize_deal_to_public_product()` produces correct specifications (`mrp`, `deal_price`, `discount_percentage`) and attaches variant titles properly.
3. **Query Count / N+1 Assertion Tests:** No test uses SQLAlchemy query count tracking to enforce that `GET /api/homepage` executes $\le 4$ queries.
4. **Stress & Volume Benchmarks:** No performance tests measuring ranking worker execution time with $> 10,000$ simulated orders and $> 1,000$ products.

---

## 8. Prioritized Improvement Plan

```
+-----------------------------------------------------------------------------------+
| PRIORITY 1 (CRITICAL - Bug Fixes & Wiring)                                         |
| 1. Wire 'popular' section in StorefrontRoutes.tsx switch-case                     |
| 2. Remove hardcoded local pseudo-popular slice from PopularPicksSection.tsx        |
| 3. Add 'popular' to App.tsx initial fallback sections array                        |
| 4. Fix FeaturedProductsSection category pill click so it filters within ranked items|
+-----------------------------------------------------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| PRIORITY 2 (HIGH - Performance & Query Optimization)                              |
| 1. Batch load products in homepage_service.py for Deals (eliminate N+1 queries)   |
| 2. Add in-memory response cache (TTL: 60s) for GET /api/homepage                 |
| 3. Optimize repeat buyer aggregation in calculate_popular_scores() from O(N*M)    |
|    to O(1) dictionary lookup                                                      |
+-----------------------------------------------------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| PRIORITY 3 (MEDIUM - Code Hygiene & Architecture)                                 |
| 1. Consolidate duplicate home components (retire forwarding re-exports)           |
| 2. Harmonize return date filter logic between sales window and return window      |
| 3. Add Vitest suite for storefront homepage components                            |
+-----------------------------------------------------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| PRIORITY 4 (FUTURE - Advanced Recommendations)                                    |
| 1. Leverage existing Meilisearch & JSONB vector embeddings for "Similar Products"  |
| 2. Implement collaborative filtering ("Customers who bought this also bought")    |
| 3. Personalized buyer feed based on recent order history                          |
+-----------------------------------------------------------------------------------+
```

---

## 9. Working vs. Needs Improvement Summary

| Area | What Is Working | What Needs Improvement |
|---|---|---|
| **Sales Eligibility Engine** | Comprehensive COD vs. Prepaid rules; cancellation filters; completed return deductions; standalone refund deduplication; 5-unit cap. | Align return window timestamp with order timestamp. |
| **Ranking Algorithms** | Sophisticated formulas for Trending (7/14/30d), Popular (sales + buyers + ratings), and Featured (6-signal Bayesian composite). | Popular Picks algorithm is completely disconnected on the frontend. |
| **Diversity & Deduplication** | Featured round-robin category interleaving; max 1 seller / max 2 categories in top 8; cross-section deduplication cascade. | Featured category filter tabs switch to unranked generic catalog. |
| **Cache & Concurrency** | PostgreSQL advisory lock prevents concurrent worker overlap; atomic versioned swap in `homepage_rankings_cache`. | Worker runs in-process daemon; background recalculation scales quadratically on large order maps. |
| **API Endpoints** | Clean `/api/homepage` and `/api/homepage/rankings/{sec}` endpoints; manual admin refresh audit logging. | High query count (10–15 queries) per homepage request; no response caching. |
| **Frontend UI** | Smooth carousels, responsive grid layouts, quick-add buttons, discount pills. | Two duplicate component directories; no frontend automated tests. |
| **Search & AI Integration** | High-performance Meilisearch and semantic embeddings for search. | Recommendation system does not utilize embeddings or Meilisearch. |
