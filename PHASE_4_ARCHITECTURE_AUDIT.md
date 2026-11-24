# MarketHub — Phase 4 Architecture & Feasibility Audit Report
## Featured Product Ranking & Dynamic Collections Engine

**Date of Audit:** November 23, 2026  
**Audit Mode:** READ-ONLY ARCHITECTURAL & FEASIBILITY AUDIT  
**Current Branch:** `refactor/codebase-cleanup`  
**Current Alembic Revision:** `0022_admin_deal_management`  
**Database:** PostgreSQL 16 on `localhost:5432/markethub`  
**Final Phase 4 Feasibility Verdict:** **READY TO IMPLEMENT**  

---

## 1. Current Implementation Inventory

### 1.1 Backend Models & Schema
- **`Product` (`backend/app/models/product.py`):**
  - Columns: `id`, `seller_id`, `category_id`, `name`, `description`, `price`, `cost_price`, `sku`, `image_url`, `images`, `stock_quantity`, `specifications` (JSONB), `is_cod_eligible`, `is_returnable`, `return_window_days`, `is_active`, `moderation_status`, `created_at`, `updated_at`.
- **`Category` (`backend/app/models/product.py`):**
  - Columns: `id`, `name`, `slug`, `description`, `image_url`, `created_at`.
- **`ProductVariant` (`backend/app/models/product.py`):**
  - Columns: `id`, `product_id`, `title`, `sku`, `price`, `stock_quantity`, `is_active`.
- **`ProductReview` (`backend/app/models/product.py`):**
  - Columns: `id`, `product_id`, `user_id`, `user_name`, `rating` (1–5), `title`, `comment`, `verified_purchase`, `helpful_count`, `seller_response`, `created_at`.
- **`HomepageRankingsCache` (`backend/app/models/homepage.py`):**
  - Columns: `id`, `section_key` (`trending`, `popular`, `featured`), `product_id`, `rank`, `score`, `version`, `calculation_timestamp`, `metadata_json`.
  - Indexes: `ix_homepage_rankings_lookup(section_key, rank)`, `ix_homepage_rankings_version(section_key, version)`.
  - Unique Constraints: `(section_key, version, product_id)`, `(section_key, version, rank)`.
- **`HomepageSection` & `HomepageSectionItem` (`backend/app/models/homepage.py`):**
  - Models for Admin-curated layout (`section_key`, `title`, `subtitle`, `mode`, `is_enabled`, `display_order`, `max_items`, `is_published`).
- **`SellerOffer` (`backend/app/models/seller_offer.py`):**
  - Promotional seller deals (`status in ('ACTIVE', 'SCHEDULED', 'PAUSED', 'ENDED', 'EXPIRED', 'DRAFT')`).

### 1.2 Existing Services & Worker Functions
- **`ranking_service.py` (`backend/app/services/ranking_service.py`):**
  - `get_verified_sales_query()`: Authoritative net sales query (excluding cancelled orders/items, COD delivered, prepaid verified, completed returns deducted).
  - `calculate_trending_scores()`: Authoritative Trending formula ($T = 0.50 S_7 + 0.30 S_{14} + 0.20 S_{30}$).
  - `calculate_popular_scores()`: 30–90 day volume, buyer frequency, Bayesian rating, return ratio penalty, with Trending deduplication (`excluded_product_ids=trending_pids`).
  - `calculate_featured_scores()`: Simple round-robin category interleaving using unweighted rating with default 4.5.
  - `refresh_homepage_rankings_cache()`: Atomic versioned cache refresh for `trending`, `popular`, and `featured`.
  - `get_cached_ranking_products()`: Request-time validation against `public_product_filters()` with cold-start backfill.
  - `acquire_ranking_advisory_lock()` / `release_ranking_advisory_lock()`: PostgreSQL advisory lock `74839201`.
- **`homepage_service.py` (`backend/app/services/homepage_service.py`):**
  - Section resolution for `categories`, `trending`, `deals`, `featured`, `new_arrivals`.
  - Default sections seed: `DEFAULT_HOMEPAGE_SECTIONS_SPEC`.
- **`ranking_worker.py` (`backend/ranking_worker.py`):**
  - Background daemon thread executing `refresh_homepage_rankings_cache()` every hour with non-blocking advisory locks.
- **`public_product_filters()` (`backend/product_visibility.py`):**
  - Canonical public visibility rules: approved seller, active user account, non-deleted user, active product, approved moderation, positive price, non-empty name, and positive stock (standalone or active variant).

### 1.3 Existing Frontend Components
- **`FeaturedProductsSection.tsx` (`src/components/home/FeaturedProductsSection.tsx`):**
  - Curated Catalog section with category filter pills (`All Products` + each category).
  - When `selectedCategoryId === 'ALL'`, renders precomputed featured products from homepage layout.
  - When a category pill is selected, filters live catalog products by `categoryId`.
- **`CollectionsSection.tsx` (`src/components/home/CollectionsSection.tsx`):**
  - Static mockup hardcoded to display the first 3 categories (`categories[0]`, `categories[1]`, `categories[2]`) in an asymmetric editorial grid ("EDITORIAL EDIT 01", "02", "03").
  - Clicking a card merely navigates to `/category/:slug`.

---

## 2. Existing vs. Missing Functionality

| Dimension | Existing Implementation | Missing in Existing Code |
|---|---|---|
| **Featured Products Scoring** | Simple category grouping sorted by raw rating (default 4.5) with synthetic linear score `100 - rank * 0.5`. | Multi-signal quality scoring (Bayesian rating, verified purchase ratio, seller trust, return safety, sales velocity, recency boost). |
| **Featured Deduplication** | None. Featured does not exclude Trending, Popular, or Deals. | Cross-section deduplication cascade (Featured items must not duplicate items in Deals, Trending, or Popular). |
| **Featured Diversity** | Only category round-robin interleaving. | Strict seller capping (max 1 product per merchant in top 8) and category capping (max 2 per category). |
| **Featured Cold-Start** | Unreviewed products get default rating `4.5` and fall back to `Product.id DESC`. | True Bayesian shrinkage towards marketplace mean ($C=4.2, m=3$) and recency exploration bonus for newly active merchandise. |
| **Dynamic Collections Backend** | **Zero.** No database table, no model, no service, no API. | `Collection` model with rule engine (`rule_config`), automated product matching, and suppression of collections below minimum product threshold. |
| **Dynamic Collections Frontend** | Static component `CollectionsSection.tsx` taking 3 categories; links to `/category/:slug`. | Dynamic homepage collections carousel/grid; dedicated `/collections/:slug` buyer catalog page with sorting, filtering, and server-side pagination. |
| **Admin Collection Management** | None. Admin only has manual product curation on homepage sections. | Admin CRUD for dynamic collections: define themes, rule parameters (price ceiling, categories, tags, minimum rating), toggle homepage visibility, without manual product-by-product picking. |

---

## 3. Featured Products Proposed Algorithm & Formula

### 3.1 Objective & Philosophical Distinction
Unlike **Trending Now** (short-term sales velocity) and **Popular Picks** (long-term sales volume and repeat buyers), **Featured Products** represents the **curated, high-trust showcase** of MarketHub. It must surface exceptional, reliable, highly regarded merchandise across diverse independent makers, providing discovery opportunities for outstanding catalog items.

### 3.2 Candidate Eligibility Criteria
A product is eligible for Featured ranking if and only if:
1. It strictly satisfies `*public_product_filters()` (approved seller, active account, non-deleted, active product, approved moderation status, positive price).
2. It has effective available stock $\ge 3$ (ensuring featured products do not sell out instantly upon placement).
3. It is **NOT** present in the current top 8 of `deals_pids`, `trending_pids`, or `popular_pids` (cross-section deduplication cascade).

### 3.3 Signals & Normalization Matrix (Using Reliable Data Only)

| Signal | Source Field | Definition & Normalization | Weight |
|---|---|---|---|
| **Bayesian Rating ($B_R$)** | `ProductReview.rating` | $B_R = \frac{v \cdot \bar{R} + m \cdot C}{(v + m) \cdot 5.0} \in [0, 1]$, where $m=3$, $C=4.20$. | **0.35** |
| **Sales Velocity ($V_S$)** | `get_verified_sales_query()` | $V_S = \frac{\ln(1 + S_{60})}{\ln(1 + \max(S_{60}))} \in [0, 1]$ over 60-day verified sales. | **0.20** |
| **Seller Trust & Score ($S_Q$)** | `SellerApplication`, `User` | $S_Q = 0.5 \cdot \min\left(1.0, \frac{\text{tenure\_days}}{180}\right) + 0.5 \cdot \text{seller\_avg\_rating\_norm} \in [0, 1]$. | **0.15** |
| **Return Safety ($R_S$)** | `ReturnRequest`, `RefundRequest` | $R_S = 1.0 - \min\left(1.0, \frac{\text{completed\_returns}}{\max(\text{completed\_sales}, 1)}\right) \in [0, 1]$. | **0.15** |
| **Verified Purchase Ratio ($V_P$)** | `ProductReview.verified_purchase` | $V_P = \frac{\text{count}(\text{verified\_purchase=True})}{\max(v, 1)} \in [0, 1]$. | **0.10** |
| **Recency Exploration ($E_N$)** | `Product.created_at` | $E_N = \max\left(0.0, 1.0 - \frac{\text{age\_in\_days}}{30}\right) \in [0, 1]$ for products $\le 30$ days old. | **0.05** |

*Note: No unavailable metrics (such as page view CTR, bounce rate, or add-to-cart clicks) are utilized.*

### 3.4 Composite Featured Ranking Formula
$$\text{Score}_{\text{featured}} = 0.35 B_R + 0.20 V_S + 0.15 S_Q + 0.15 R_S + 0.10 V_P + 0.05 E_N$$

### 3.5 Diversity Rules & Section Capping
1. **Category Capping:** At most 2 products from any single `category_id` in the top 8.
2. **Seller Capping:** At most 1 product from any single `seller_id` in the top 8.
3. **Interleaving:** Products are grouped by category into priority queues sorted by $\text{Score}_{\text{featured}}$ and interleaved round-robin.
4. **Deterministic Tie-Breaking:** (1) $\text{Score}_{\text{featured}}$ DESC $\to$ (2) Review count DESC $\to$ (3) `Product.id` DESC.

### 3.6 Cold-Start Fallback
If fewer than 8 products satisfy the multi-signal threshold:
- Fallback queries approved products with available stock, ordered by Bayesian rating DESC and creation date DESC.
- Deduplication against higher homepage sections remains strictly enforced.

---

## 4. Dynamic Collections Proposed Architecture

### 4.1 Hybrid Rule-Based & Algorithmic Design
Dynamic Collections are not static lists of manually picked product IDs. Instead, they are **declarative thematic collections** whose product membership is **algorithmically evaluated** at query/cache time based on predefined business rules.

### 4.2 Proposed Model Schema: `Collection` (`backend/app/models/collection.py`)
```python
class Collection(Base):
    __tablename__ = "collections"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(100), unique=True, nullable=False, index=True)
    title = Column(String(120), nullable=False)
    subtitle = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    hero_image_url = Column(String(500), nullable=True)
    theme_color = Column(String(30), nullable=True)         # E.g. 'purple', 'teal', 'amber'
    display_order = Column(Integer, nullable=False, default=0)
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    is_featured_on_home = Column(Boolean, nullable=False, default=False, index=True)
    min_product_threshold = Column(Integer, nullable=False, default=4)
    rule_type = Column(String(30), nullable=False, default="HYBRID")  # 'QUERY_RULE', 'TAG_RULE', 'HYBRID'
    rule_config = Column(JSONB().with_variant(JSON, "sqlite"), nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
```

### 4.3 Structure of `rule_config` (JSONB)
```json
{
  "category_ids": [1, 3],
  "min_price": 500.0,
  "max_price": 5000.0,
  "min_rating": 4.0,
  "min_discount_pct": null,
  "specification_tags": ["BIS Certified", "Handmade", "Eco-Friendly"],
  "sort_by": "highest_rated", 
  "max_products": 40
}
```

### 4.4 Initial Seed Dynamic Collections
1. **"Boutique Best Sellers" (`boutique-bestsellers`):**
   - Rules: `min_rating: 4.2`, `sort_by: "popularity"`, cross-category.
2. **"Under ₹999 Daily Essentials" (`under-999-essentials`):**
   - Rules: `max_price: 999.0`, `min_rating: 3.8`, `sort_by: "price_asc"`.
3. **"Modern Workspace & Living" (`workspace-living`):**
   - Rules: `category_ids: [Electronics, HomeDecor, Accessories]`, `sort_by: "curated"`.
4. **"Certified Quality & Eco Picks" (`certified-eco-picks`):**
   - Rules: `specification_tags: ["BIS Certified", "Eco-Friendly", "Recyclable"]`, `sort_by: "newest"`.

### 4.5 Lifecycle & Safety Guarantees
- **Empty & Sparse Collection Suppression:** If the algorithmic evaluation of a collection yields fewer than `min_product_threshold` (default 4) eligible public products, the collection is **automatically excluded** from public discovery (`GET /api/collections`) and hidden from the homepage until sufficient products qualify.
- **Product-Level Deduplication within Collection:** A product is matched at most once per collection.
- **No Manual Item Maintenance:** When products go out of stock, are disabled, or change price, they automatically enter or leave the collection on the next query. Admin does not curate individual product IDs.

---

## 5. Homepage Integration & Section Cascade

### 5.1 Storefront Homepage Section Hierarchy
```
1. Hero Campaign Banner (Featured Announcement)
2. Shop by Category (`categories` — Visual category tiles)
3. Deals of the Day (`deals` — Up to 8 promotional seller deals)
4. Trending Now (`trending` — Up to 8 7–30 day sales velocity items)
5. Curated Dynamic Collections (`collections` — Asymmetric editorial grid of active collections)
6. Featured Products (`featured` — Up to 8 multi-signal quality items)
7. Popular Picks (`popular` — Up to 8 long-term customer favorites)
8. New Arrivals (`new_arrivals` — Fresh catalog drops)
```

### 5.2 Cross-Section Deduplication Cascade
To avoid repetitive product cards on the homepage, products are allocated down the cascade:
$$\text{Pool}_{\text{Trending}} = \text{All Eligible}$$
$$\text{Pool}_{\text{Popular}} = \text{All Eligible} \setminus \text{Trending Top 8}$$
$$\text{Pool}_{\text{Featured}} = \text{All Eligible} \setminus (\text{Deals Top 8} \cup \text{Trending Top 8} \cup \text{Popular Top 8})$$

*Guaranteed Result:* Every homepage section showcases a fresh, distinct selection of merchandise.

---

## 6. Performance, Caching & Reliability Strategy

### 6.1 PostgreSQL Query Execution
- **Ranking Engine:** Executed asynchronously by `HomepageRankingWorker` in a background daemon thread every 60 minutes.
- **Atomic Cache Versioning:** Calculations write to `homepage_rankings_cache` under a newly incremented `version` number. Readers always read the max published version. Only after successful commit are older versions purged. Readers experience **zero downtime and zero locking latency**.
- **Advisory Lock Safety:** `pg_try_advisory_lock(74839201)` guarantees that even across multiple Uvicorn worker processes, exactly one worker recomputes rankings at any given instant.
- **Dynamic Collections Querying:** Pre-filtered by indexed fields (`is_active`, `category_id`, `price`). Results cached in memory or fast query execution (<10ms).

### 6.2 Infrastructure Independence
- **No Redis / Celery Dependency:** Uses PostgreSQL 16 + FastAPI background tasks / threading. Perfectly lean and fully capable of handling 50k+ catalog items without extra infrastructure costs.

### 6.3 Meilisearch Index Synchronization
- Active collections and featured status are synchronized into Meilisearch product documents (`is_featured: bool`, `collection_slugs: string[]`).

---

## 7. Security, Moderation & Eligibility Rules

1. **Moderation Integrity:** Only products with `moderation_status == "APPROVED"` and `is_active == True` can appear in Featured rankings or Dynamic Collections.
2. **Merchant Suspension Safeguard:** If a seller account is suspended (`account_status != 'ACTIVE'` or `deleted_at IS NOT NULL`), their products are immediately dropped at request time via `public_product_filters()`.
3. **Price & Stock Integrity:** Zero-stock items and zero-price items are strictly ineligible.
4. **Administrative Authorization:** All collection authoring endpoints (`POST /api/admin/collections`, `PUT /api/admin/collections/{id}`, `DELETE /api/admin/collections/{id}`) require authenticated admin credentials (`Depends(get_current_admin)`).

---

## 8. Regression & Backward Compatibility Verification

The proposed Phase 4 architecture explicitly protects all previously completed phases:
- **Phase 1 (Coupon Removal):** No coupon models or promo code endpoints will be reintroduced.
- **Phase 2 (Homepage Ranking Engine):** Trending ($T$) and Popular Picks algorithms and cache schemas remain intact and authoritative.
- **Phase 3 (Seller Deals & Admin Deal Management):** Automatic deal publishing, Deals of the Day, `/deals` route, and Admin Pause/Resume/End controls remain untouched.
- **Checkout & Financials:** `get_effective_pricing()` remains server-authoritative. Historical `OrderItem.price_at_purchase` snapshots remain immutable.

---

## 9. Testing Strategy for Phase 4

### 9.1 Unit & Integration Test Suites
1. **`test_featured_ranking_engine.py`:**
   - Multi-signal formula mathematical verification (Bayesian rating, sales velocity, seller trust, return penalty).
   - Cross-section deduplication against Trending, Popular, and Deals.
   - Category and seller diversity capping (max 2 per category, max 1 per seller).
   - Real-time stock drops and moderation status changes.
   - Cold-start fallback behavior.
2. **`test_dynamic_collections.py`:**
   - Rule evaluation (price bounds, category sets, specification tags, ratings).
   - Automated product population and sorting.
   - Suppression of collections below `min_product_threshold` (<4 items).
   - Admin collection CRUD and validation.
   - Public endpoint contract (`GET /api/collections`, `GET /api/collections/{slug}`).
3. **Frontend Integration Tests:**
   - TypeScript compilation check (`tsc -b`).
   - ESLint validation (`npx eslint`).
   - Production Vite build verification.

---

## 10. Risks, Dependencies & Unresolved Decisions

### 10.1 Identified Risks & Mitigations
- **Risk 1: Over-constrained Collection Rules:** A collection rule that specifies too many restrictive tags might match only 1 or 2 products.
  - *Mitigation:* The engine enforces `min_product_threshold` (default 4). If fewer than 4 products qualify, the collection is automatically hidden from public navigation until more products match.
- **Risk 2: Heavy Cross-Category Joins:** Evaluating complex tag matching across large catalogs could increase latency.
  - *Mitigation:* Use GIN indexing on `specifications` (JSONB) or rule-based category/price pre-filtering.

### 10.2 Decisions Locked for Phase 4
- Dynamic Collections are populated **algorithmically based on rules**, not by manual product curation.
- Featured Products strictly deduplicates against Deals, Trending, and Popular.
- No new external services (Redis/Celery) will be added.

---

## 11. Recommended Implementation Stages

| Stage | Scope of Work | Deliverables |
|---|---|---|
| **Stage 1** | **Featured Products Multi-Signal Algorithm** | Update `ranking_service.py` (`calculate_featured_scores`), implement multi-signal formula, add cross-section deduplication, add unit tests. |
| **Stage 2** | **Dynamic Collections Database & Service** | Alembic migration `0023_dynamic_collections.py`, `Collection` model, `collection_service.py` with rule evaluator and empty suppression. |
| **Stage 3** | **Collections API Endpoints** | `GET /api/collections`, `GET /api/collections/{slug}`, admin CRUD in `admin.py`. |
| **Stage 4** | **Homepage & Storefront Frontend Integration** | Update `CollectionsSection.tsx` to consume dynamic API; create `CollectionDetailPage.tsx` (`/collections/:slug`); update `StorefrontRoutes.tsx`. |
| **Stage 5** | **Admin Collection Management UI** | Admin dashboard tab or modal to manage collection themes and rule parameters. |
| **Stage 6** | **End-to-End Verification & Audit** | Full test suite execution, TypeScript/build check, and final Phase 4 report. |

---

## 12. Exact Files Likely to be Modified or Created

### Backend Files
- `backend/app/models/collection.py` *(New)*
- `backend/app/schemas/collection.py` *(New)*
- `backend/app/services/collection_service.py` *(New)*
- `backend/app/api/routes/collections.py` *(New)*
- `backend/alembic/versions/0023_dynamic_collections.py` *(New)*
- `backend/app/services/ranking_service.py` *(Modified — Featured algorithm & deduplication)*
- `backend/app/services/homepage_service.py` *(Modified — Dynamic collections integration)*
- `backend/app/api/routes/admin.py` *(Modified — Admin collection management)*
- `backend/app/api/router.py` *(Modified — Mount collections router)*
- `backend/tests/test_phase4_featured_and_collections.py` *(New)*

### Frontend Files
- `src/services/collectionService.ts` *(New)*
- `src/types/collection.ts` *(New)*
- `src/pages/buyer/CollectionDetailPage.tsx` *(New)*
- `src/styles/components/CollectionDetailPage.css` *(New)*
- `src/components/home/CollectionsSection.tsx` *(Modified — Consume dynamic collections API)*
- `src/modules/storefront/routes/StorefrontRoutes.tsx` *(Modified — Route `/collections/:slug`)*
- `src/components/Navbar.tsx` *(Modified — Add Collections navigation link)*
- `src/components/admin/AdminCollectionsTab.tsx` *(New or integrated into Admin dashboard)*

---

## 13. Final Audit Verdict

### **VERDICT: READY TO IMPLEMENT**

**Reasons:**
1. Existing models (`Product`, `ProductReview`, `Category`, `HomepageRankingsCache`) provide all necessary reliable signals for the multi-signal Featured Products ranking formula.
2. The PostgreSQL caching and advisory lock architecture established in Phase 2 is completely capable of managing Featured Products recalculation without performance degradation or infrastructure overhead.
3. The proposed hybrid rule-based Dynamic Collections architecture eliminates manual product picking for administrators while delivering automated, high-quality, non-empty collections to buyers.
4. All regression boundaries (coupon absence, sales eligibility, seller deals, order history immutability) are fully respected and protected.
