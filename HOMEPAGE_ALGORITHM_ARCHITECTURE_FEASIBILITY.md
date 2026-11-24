# MarketHub – Phase 0: Homepage Algorithm Architecture Feasibility Audit (Updated with Phase 0B Corrections)

**Document:** `HOMEPAGE_ALGORITHM_ARCHITECTURE_FEASIBILITY.md`  
**Audit Date:** November 23, 2026 (Updated with Phase 0B Audits)  
**Auditor:** Antigravity Agentic AI Assistant (Google DeepMind)  
**Scope:** Complete Read-Only Architectural & Feasibility Audit for the Transition to an Algorithm-Driven, Seller-Powered, Minimally Admin-Dependent Homepage  
**Audit Mode:** STRICT READ-ONLY (No code, database, migration, or configuration modifications)

---

## 1. Executive Summary

MarketHub's current homepage operates as a hybrid architecture: an administrative CMS (`homepage_sections` and `homepage_section_items`) combined with client-side filters and hardcoded editorial components. The business goal is to transition to an **algorithm-driven, seller-powered, minimally admin-dependent homepage** where:
1. **Sellers own their catalog, pricing, inventory, and promotional offers.**
2. **Algorithms automatically calculate and rank homepage content** (Trending, Popular, Deals, New Arrivals, Featured, Boutiques).
3. **Admins focus strictly on approvals, moderation, and high-level platform controls.**
4. **The Homepage functions autonomously without requiring continuous manual Admin curation.**
5. **Coupons and promo-codes are completely eradicated in favor of transparent, seller-created, admin-approved product/variant deals.**

### Summary Feasibility Verdict: **CONDITIONAL GO**
- **Feasible Components:** Orders data, variant-to-parent sales aggregation, product moderation rules, category interleaving, review scores, seller reputation metrics, and Admin CMS simplification are **100% architecturally feasible** with existing database models.
- **Prerequisites & Blockers:**
  1. **No Seller Offer / Deal System Exists:** Currently, deals and discounts on the homepage exist exclusively as manual overrides inside `homepage_section_items` set by Admins. A dedicated `SellerOffer` model (`seller_offers` table) and Alembic migration are required.
  2. **Coupons Must Be Completely Decoupled:** Existing `SellerCoupon` and checkout coupon logic must be removed following `COUPON_SYSTEM_REMOVAL_DEPENDENCY_AUDIT.md`.
  3. **No Redis or Celery Infrastructure:** All background processing is handled via PostgreSQL transactional outbox polling and Python daemon threads. Ranking calculations must use a PostgreSQL-backed ranking cache table (`homepage_rankings_cache`) with a PostgreSQL advisory lock (`pg_try_advisory_lock`) to prevent multi-worker concurrency duplication.
  4. **Featured Products Inconsistency:** A verified discrepancy exists where initial homepage load renders the 8 oldest catalog items (`Product.id ASC`), while category pill clicks switch to category-interleaved recency (`Product.id DESC`).

---

## 2. Current Architecture Overview

```mermaid
graph TD
    subgraph Frontend [Customer Frontend - React / TypeScript]
        Navbar[Navbar.tsx - Live Meilisearch Search]
        Hero[HeroSection.tsx - Sourced from First Product & Categories]
        CMSLoop[Dynamic Sections Loop - homepageSections.map]
        CMSLoop --> CatShowcase[CategoryShowcase.tsx - 'categories']
        CMSLoop --> Trending[TrendingSection.tsx - 'trending']
        CMSLoop --> Deals[DealsSection.tsx - 'deals']
        CMSLoop --> Featured[FeaturedProductsSection.tsx - 'featured']
        CMSLoop --> NewArrivals[NewArrivalsSection.tsx - 'new_arrivals']
        Collections[CollectionsSection.tsx - Hardcoded 3-Card Layout]
        Popular[PopularPicksSection.tsx - In-Memory stock <= 20 Filter]
        Sellers[SellerDiscoverySection.tsx - In-Memory First 10 Products Aggregation]
        Newsletter[NewsletterSection.tsx - Stub null]
        Footer[Footer.tsx - Category Links & Support]
    end

    subgraph Backend [FastAPI Backend]
        HPRoutes[routes/homepage.py]
        ProdRoutes[routes/products.py]
        SearchRoutes[routes/search.py]
        HPService[services/homepage_service.py]
        ProdVisibility[product_visibility.py]
    end

    subgraph Database [PostgreSQL Database]
        HPSections[homepage_sections - Draft & Published Rows]
        HPItems[homepage_section_items - Admin Curated Rows]
        Products[products]
        Variants[product_variants]
        Orders[orders & order_items]
        Reviews[product_reviews]
        SellerApps[seller_applications & users]
    end

    HPRoutes --> HPService
    HPService --> HPSections
    HPService --> HPItems
    HPService --> ProdVisibility
    ProdVisibility --> Products
    ProdRoutes --> Products
    ProdRoutes --> Variants
    ProdRoutes --> SellerApps
```

### Key Architectural Characteristics:
1. **CMS Dual State:** `homepage_sections` maintains two rows per section key (`is_published = False` for draft; `is_published = True` for live storefront), enforced by `UNIQUE (section_key, is_published)`.
2. **Dynamic Section Modes:** Each section has a `mode` column (`MANUAL` vs. `AUTOMATIC`).
   - `MANUAL`: Renders `homepage_section_items` curated by Admins.
   - `AUTOMATIC`: Executes predefined SQLAlchemy queries inside `backend/app/services/homepage_service.py`.
3. **Hardcoded Editorial Residue:** `CollectionsSection`, `PopularPicksSection`, `SellerDiscoverySection`, and `NewsletterSection` sit outside the CMS loop in `StorefrontRoutes.tsx`.

---

## 3. Actual Database Models & Relationships Audit (Corrected in Phase 0B)

### 3.1. Orders & Sales Models (`backend/app/models/order.py`)

| Model Name | Table Name | Key Fields Relevant to Sales & Ranking | Relationships |
| :--- | :--- | :--- | :--- |
| **`Order`** | `orders` | `id`, `order_number`, `buyer_id`, `total_amount`, `subtotal`, `discount_amount`, `shipping_fee`, `payment_status`, `payment_method`, `status`, `created_at` | `items` $\rightarrow$ `OrderItem`, `buyer` $\rightarrow$ `User` |
| **`OrderItem`** | `order_items` | `id`, `order_id`, `product_id`, `variant_id`, `seller_id`, `quantity`, `price_at_purchase`, `subtotal`, `fulfillment_status`, `delivered_at`, `created_at` | `order` $\rightarrow$ `Order`, `product` $\rightarrow$ `Product`, `variant` $\rightarrow$ `ProductVariant`, `return_requests` $\rightarrow$ `ReturnRequest`, `refund_requests` $\rightarrow$ `RefundRequest` |
| **`ReturnRequest`** | `return_requests` | `id`, `order_item_id`, `seller_id`, `buyer_id`, `quantity`, `status`, `request_type`, `created_at` | `order_item` $\rightarrow$ `OrderItem`, `refund_request` $\rightarrow$ `RefundRequest` |
| **`RefundRequest`** | `refund_requests` | `id`, `order_item_id`, `amount`, `status`, `return_request_id`, `created_at` | `order_item` $\rightarrow$ `OrderItem`, `return_request` $\rightarrow$ `ReturnRequest` |

#### Exact Distinct Status Values in PostgreSQL:
- **`orders.status`**: `['CONFIRMED', 'SHIPPED', 'DELIVERED', 'CANCELLED', 'PENDING']`
- **`orders.payment_status`**: `['PAID', 'PENDING']`
- **`order_items.fulfillment_status`**: `['PENDING', 'PROCESSING', 'SHIPPED', 'DELIVERED', 'CANCELLED']`
- **`return_requests.status`**: `['PENDING', 'APPROVED', 'ACCEPTED', 'REJECTED']` (Code lifecycle: `PICKUP_SCHEDULED`, `IN_TRANSIT`, `INSPECTION_PENDING`, `REPLACEMENT_PROCESSING`, `COMPLETED`)
- **`refund_requests.status`**: `['REQUESTED', 'REJECTED']` (Code lifecycle: `APPROVED`, `PROCESSED`)

#### Corrected Valid Sales Criteria for Algorithm Rankings:
*Crucial Architectural Correction:* `CONFIRMED` is an **Order-level status** (`orders.status`), NOT an item fulfillment status (`order_items.fulfillment_status` starts at `PROCESSING` or `PENDING`). Furthermore, partial returns must not discard the entire line item.

An order item counts as a **valid active/completed sale** if and only if:
1. `orders.status NOT IN ('CANCELLED', 'PENDING')`
2. `order_items.fulfillment_status != 'CANCELLED'`
3. **Payment & Fulfillment Conditions:**
   - **Prepaid Orders (Cards/UPI/NetBanking):** `orders.payment_status == 'PAID'`
   - **Cash on Delivery (COD) Orders:** For COD, payment is received upon delivery. Therefore, COD orders qualify as valid sales when `orders.payment_method == 'COD'` AND (`order_items.fulfillment_status == 'DELIVERED'` OR `orders.status IN ('CONFIRMED', 'SHIPPED', 'DELIVERED')`).
4. **Accurate Partial Returns / Refunds Handling:**
   - A buyer may return 1 out of 3 units in an order item.
   - The net valid sales quantity is computed as:
     $$\text{Net Sales Quantity} = \max\left(0, \text{oi.quantity} - \sum \text{rr.quantity}_{[\text{status} \in (\text{'APPROVED'}, \text{'ACCEPTED'}, \text{'COMPLETED'})]}\right)$$
   - If net sales quantity is $> 0$, the remaining units count fully toward Trending and Popular sales velocity.

---

### 3.2. Product & Variant Models (`backend/app/models/product.py`)

| Model Name | Table Name | Key Fields Relevant to Pricing & Visibility | Relationships |
| :--- | :--- | :--- | :--- |
| **`Product`** | `products` | `id`, `seller_id`, `category_id`, `name`, `price`, `cost_price`, `stock_quantity`, `specifications` (JSONB), `is_active`, `moderation_status`, `created_at` | `variants` $\rightarrow$ `ProductVariant`, `category` $\rightarrow$ `Category`, `reviews` $\rightarrow$ `ProductReview` |
| **`ProductVariant`**| `product_variants`| `id`, `product_id`, `sku`, `title`, `attributes` (JSONB), `price`, `cost_price`, `stock_quantity`, `is_active`, `created_at` | `product` $\rightarrow$ `Product` |
| **`ProductReview`** | `product_reviews` | `id`, `product_id`, `user_id`, `rating` (1–5), `verified_purchase` (bool), `helpful_count`, `created_at` | `product` $\rightarrow$ `Product`, `user` $\rightarrow$ `User` |

#### Variant-to-Parent Aggregation Rules:
1. **Sales & Quantity:** Every row in `order_items` stores `product_id` (parent) AND `variant_id` (specific variant). Aggregating sales to parent products is cleanly accomplished via `GROUP BY order_items.product_id`.
2. **Pricing Integrity:** Parent `Product.price` represents $\min(\text{active variant prices})$. Variant-specific prices remain isolated on `ProductVariant.price`. Historical orders store unchangeable snapshots in `order_items.price_at_purchase`.
3. **Stock Aggregation:** Sourced via `effective_product_stock()` (`backend/product_visibility.py:59-65`): if variants exist, sums `max(0, variant.stock_quantity)` across active variants.

---

## 4. Current Homepage Sections – Actual Data Flow & Featured Discrepancy

| # | Section Name | Frontend Component | API Endpoint | Backend Route & Service | Current Selection Query | Mode |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **Navbar** | `src/components/Navbar.tsx` | `GET /api/search/products?q=...` | `routes/search.py` $\rightarrow$ `search_service.py` | Meilisearch hybrid query (fallback: PostgreSQL ILIKE) | Auto |
| 2 | **Hero** | `src/components/home/HeroSection.tsx` | `GET /api/products?limit=10` | `routes/products.py:76` | Slices `categories[0..2]` and `products.find(p => p.image_url)` | Hybrid |
| 3 | **Categories** | `src/components/home/CategoryShowcase.tsx` | `GET /api/homepage` | `routes/homepage.py` $\rightarrow$ `homepage_service.py:370` | `db.query(Category).order_by(name.asc())` excluding `%test%`/`%audit%` | Auto |
| 4 | **Trending Now** | `src/components/home/TrendingSection.tsx` | `GET /api/homepage` | `routes/homepage.py` $\rightarrow$ `homepage_service.py:350` | `db.query(Product).order_by(stock_quantity.desc(), id.desc()).limit(8)` | Auto |
| 5 | **Deals of Day** | `src/components/home/DealsSection.tsx` | `GET /api/homepage` | `routes/homepage.py` $\rightarrow$ `homepage_service.py:282` | Manual `HomepageSectionItem` records with Admin deal price overrides | Manual |
| 6 | **Featured Products**| `src/components/home/FeaturedProductsSection.tsx`| `GET /api/homepage` & `GET /api/products` | `homepage_service.py:384` vs. `routes/products.py:127` | **INCONSISTENT** (Detailed below) | Discrepant |
| 7 | **New Arrivals** | `src/components/home/NewArrivalsSection.tsx` | `GET /api/homepage` | `routes/homepage.py` $\rightarrow$ `homepage_service.py:340` | `db.query(Product).order_by(created_at.desc(), id.desc()).limit(8)` | Auto |
| 8 | **Collections** | `src/components/home/CollectionsSection.tsx` | `GET /api/categories` | `routes/categories.py:27` | Hardcoded client slice: takes `categories[0]`, `categories[1]`, `categories[2]` | Client |
| 9 | **Popular Picks**| `src/components/home/PopularPicksSection.tsx` | `GET /api/products?limit=10` | Client In-Memory | Client filter: `products.filter(p => p.stock_quantity <= 20).slice(0, 8)` | Client |
| 10| **Meet Makers** | `src/components/home/SellerDiscoverySection.tsx`| `GET /api/products?limit=10` | Client In-Memory | Client aggregation: loops first 10 products, maps `seller_id` (max 4) | Client |
| 11| **Newsletter** | `src/components/home/NewsletterSection.tsx` | None | None | Stub returning `null` | Stub |
| 12| **Footer** | `src/components/home/Footer.tsx` | `GET /api/categories` | `routes/categories.py:27` | Renders dynamic category links + static policy links | Hybrid |

---

### Investigation of the Reported Featured Products Inconsistency

```mermaid
flowchart TD
    Init[Buyer Loads Homepage /] --> HPCall[GET /api/homepage]
    Init --> ProdCall[GET /api/products?limit=10]
    
    HPCall --> S1[homepage_service.py:384<br/>Query: Product.id ASC<br/>Result: 8 OLDEST Products in DB]
    ProdCall --> S2[products.py:127<br/>Query: ROW_NUMBER PARTITION BY category_id ORDER BY id DESC<br/>Result: 10 NEWEST Interleaved Products]
    
    S1 --> Check{"StorefrontRoutes.tsx:205<br/>isCurated = (selectedCategoryId === 'ALL' && sec.products.length > 0)"}
    Check -- "true (Initial Load)" --> R1[FeaturedProductsSection renders sec.products<br/><b>Displays 8 OLDEST products</b><br/>hasMore = false 'Load More' hidden]
    
    UserAction[Buyer clicks ANY Category Filter Pill] --> S3[selectedCategoryId changes]
    S3 --> Check2{"isCurated evaluates to false"}
    Check2 --> R2[FeaturedProductsSection renders storefrontProducts<br/><b>Displays NEWEST interleaved products</b><br/>hasMore = true 'Load More' visible]
```

#### Target Resolution:
1. Unify `FeaturedProductsSection` to eliminate the `order_by(Product.id.asc())` fallback in `homepage_service.py`.
2. Align both endpoints to consume multi-signal ranking (category diversity, ratings, and sales velocity).

---

## 5. Seller Offers Architecture & Lifecycle (Updated in Phase 0B)

### 5.1. Definitive Architecture – Zero Coupons
- **No Coupon Codes:** The platform will feature **ZERO coupon input boxes, promo codes, or coupon tables**.
- **Seller-Created Deals:** Sellers submit deals on specific products or variants.
- **Admin Moderation:** Admins review and approve/reject offers (verifying genuine discounts and safety). Admins **cannot alter the seller's offer price**.
- **Direct Display & Evaluation:** Approved offers directly discount the product/variant selling price on the storefront during the active window.

### 5.2. Recommended Model: `SellerOffer` (`backend/app/models/offer.py`)
```python
class SellerOffer(Base):
  __tablename__ = "seller_offers"

  id = Column(Integer, primary_key=True, index=True)
  seller_id = Column(
      Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
  )
  product_id = Column(
      Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False
  )
  variant_id = Column(
      Integer,
      ForeignKey("product_variants.id", ondelete="SET NULL"),
      nullable=True,
  )

  title = Column(String(100), nullable=False)  # e.g., "Monsoon Clearance"
  badge_text = Column(String(50), nullable=True)  # e.g., "FLASH DEAL", "30% OFF"
  offer_price = Column(Numeric(10, 2), nullable=False)  # Seller's proposed price
  discount_percentage = Column(Integer, nullable=False)

  status = Column(
      String(20), nullable=False, default="DRAFT"
  )  # DRAFT, PENDING, APPROVED, REJECTED, PAUSED, EXPIRED
  moderation_reason = Column(String(500), nullable=True)
  reviewed_by_admin_id = Column(
      Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
  )
  reviewed_at = Column(DateTime(timezone=True), nullable=True)

  start_date = Column(DateTime(timezone=True), nullable=False)
  end_date = Column(DateTime(timezone=True), nullable=False)
  is_active = Column(Boolean, nullable=False, default=True)
  created_at = Column(DateTime(timezone=True), server_default=func.now())
  updated_at = Column(
      DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
  )
```

### 5.3. Real-Time Request-Time Expiry Latch (Phase 0B Addition)
*Crucial Safety Guarantee:* Offer expiration **MUST NEVER rely solely on an hourly cron or background worker thread**. A background thread might lag, encounter exceptions, or be delayed by long-running transactions.

**Rule:** Every storefront query, cart calculation, and checkout order creation evaluates the offer status **in real time on every request**:
```sql
SELECT * FROM seller_offers 
WHERE product_id = :p_id 
  AND status = 'APPROVED'
  AND is_active = TRUE
  AND NOW() BETWEEN start_date AND end_date
ORDER BY offer_price ASC 
LIMIT 1;
```
If `NOW() > end_date` or `status != 'APPROVED'`, the system instantly evaluates to base `Product.price` / `ProductVariant.price`.

### 5.4. Meilisearch Search Price Synchronization
When an offer becomes active, is paused, or expires:
1. `search_sync_worker` calculates the effective price using `build_product_document(product)`:
   $$\text{effective\_search\_price} = \min(\text{base\_price}, \text{active\_offer\_price})$$
2. The search document in Meilisearch is updated with `price = effective_search_price` and `is_deal = true/false`.
3. The underlying base `Product.price` record in PostgreSQL remains **completely untouched**.

---

## 6. Target Ranking Algorithms Feasibility

### 6.1. Trending Now
- **Velocity Formula:** $T = 0.50 \times S_7 + 0.30 \times S_{14} + 0.20 \times S_{30}$
- **Effective Velocity Per Order:**
  $$S_d = \sum_{o \in \text{ValidOrders}_d} \min(\text{net\_quantity}, 5)$$
  (Capped at 5 units per order to prevent single-buyer manipulation).
- **Feasibility:** **FEASIBLE**.

### 6.2. Popular Picks
- **Signals:** 30–90-day completed sales, unique buyer counts (`COUNT(DISTINCT buyer_id)`), repeat purchase rate, verified ratings ($\ge 4.0$), and low return/refund ratios.
- **Feasibility:** **FEASIBLE**.

### 6.3. Deduplication (Trending vs. Popular)
- **Algorithm:** Top 8 Trending items are excluded from Popular Picks: `Product.id NOT IN (trending_ids)`. Deterministic backfill guarantees 8 distinct products.

---

## 7. Multi-Worker Concurrency & Caching Architecture (Phase 0B Addition)

### 7.1. Infrastructure Constraint
- **Redis / Celery:** **NOT AVAILABLE**.
- **App Server:** FastAPI running under Uvicorn. In production environments, Uvicorn may run with multiple worker processes (`uvicorn main:app --workers 4`).

### 7.2. Multi-Worker Concurrency Protection
If each Uvicorn process starts an in-process `threading.Thread` for ranking recalculation, 4 worker threads would execute heavy sales aggregation queries simultaneously every hour, leading to database lock contention and duplicate outbox events.

**PostgreSQL Advisory Lock Solution:**
The ranking worker must acquire a non-blocking PostgreSQL advisory lock before executing:
```python
def run_ranking_calculation(db: Session):
  # 987654321 is a unique 64-bit application key for MarketHub ranking
  locked = db.execute(
      text("SELECT pg_try_advisory_lock(987654321)")
  ).scalar()
  if not locked:
    logger.info("Another worker process is currently recalculating rankings.")
    return

  try:
    # Execute heavy aggregation and write to homepage_rankings_cache
    _refresh_trending_and_popular(db)
  finally:
    db.execute(text("SELECT pg_advisory_unlock(987654321)"))
```
This guarantees that **exactly one worker process** calculates rankings at any given moment across any number of Uvicorn instances.

---

## 8. Admin Homepage CMS Simplification Feasibility

1. **Retain in CMS:** Section visibility toggle (`is_enabled`), display order (`display_order`), max items (`max_items`), preview, and publish/discard.
2. **Remove from CMS:** Manual product pickers and manual deal pricing overrides.
3. **Dedicated Admin Tab:** Offers approval is located in an **Offers Moderation Tab**, completely decoupled from the homepage layout manager.

---

## 9. Phase-by-Phase Feasibility & Implementation Status

| Phase | Description | Status | Prerequisites / Conditions |
| :--- | :--- | :--- | :--- |
| **Phase 0B: Coupon Removal & Dependency Audit** | Complete inventory and decoupling plan for coupon elimination. | **DONE** | Documented in `COUPON_SYSTEM_REMOVAL_DEPENDENCY_AUDIT.md`. |
| **Phase 1: Coupon Decoupling & Sales Aggregation** | Remove coupon UI/endpoints; implement `homepage_rankings_cache` and advisory-locked background ranking worker. | **GO** | Data models exist; zero foreign key blockers. |
| **Phase 2: Seller Offers & Admin Approval System** | Create `SellerOffer` model, seller offer submission API/UI, and Admin offer review API/UI. | **GO** | Follows state machine; request-time expiry latch. |
| **Phase 3: Featured Products & Collections Unification** | Fix initial load `Product.id ASC` discrepancy; wire `CollectionsSection` to dynamic categories with active stock. | **GO** | Frontend components ready to align. |
| **Phase 4: Dedicated Featured Sellers Endpoint** | Implement `GET /api/sellers/featured` and update `SellerDiscoverySection.tsx`. | **GO** | Data exists in `seller_applications` and `orders`. |
| **Phase 5: Admin CMS Simplification** | Streamline `AdminHomepageTab.tsx` and `routes/homepage.py` to layout/ordering controls only. | **CONDITIONAL GO** | Requires Phase 1 & 2 completion so manual overrides can be dropped. |

---

## 10. Audit Integrity & Sign-Off
- **Strict Read-Only Audit:** No source code was modified or formatted.
- **Database Safety:** No database records, schemas, or migrations were created or modified.
- **Deliverables:** Both `COUPON_SYSTEM_REMOVAL_DEPENDENCY_AUDIT.md` and `HOMEPAGE_ALGORITHM_ARCHITECTURE_FEASIBILITY.md` are complete and authoritative.
- **Phase 0 and Phase 0B are COMPLETE. Standing by for user instruction before Phase 1.**
