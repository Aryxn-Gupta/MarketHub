# MarketHub — Phase 4: Recommendation Quality & Optimization
## Step 1: Read-Only Architecture Audit Report

**Audit Date:** November 25, 2026  
**Status:** Complete Read-Only Audit  
**Code Modifications:** None (Zero changes applied)  

---

## Executive Summary

This read-only architecture audit evaluates the recommendation and ranking systems across MarketHub:
1. **Phase 1 Sales Ranking Engine** (`backend/app/services/ranking_service.py`)
2. **Phase 2 Semantic Similarity & Ollama AI Trend Intelligence** (`backend/app/services/similarity_service.py`, `trend_ai_service.py`, `trend_intelligence_service.py`)
3. **Phase 2.1 Candidate Stratification** (`backend/app/services/similarity_service.py`)
4. **Phase 3 Trending Now Engine** (`trending_engine_service.py`, `trending_scorer.py`, `demand_aggregation_service.py`, `external_trend_service.py`)
5. **Storefront Delivery & Presentation** (`homepage_service.py`, `TrendingSection.tsx`, `ProductCard.tsx`)
6. **Background Worker & Cache Synchronization** (`ranking_worker.py`, `HomepageRankingsCache`, `TrendingNowCache`)

The system possesses strong, verified foundational components: robust privacy-preserving telemetry, deterministic fallbacks for external trends and AI, verified sales ledger accounting, and PostgreSQL advisory locking.

However, the audit identified **7 critical architectural gaps** in recommendation quality, diversity, cache synchronization, and real-time stock attrition handling that degrade recommendation quality and cause subtle inconsistencies.

---

## 1. Existing Implementation Inventory

| System Component | File Path | Status | Key Responsibility |
| :--- | :--- | :--- | :--- |
| **Sales Ranking Engine** | `backend/app/services/ranking_service.py` | Operational | Computes Popular Picks (30-90d net sales, ratings, returns), Featured Products (diversity interleaving), and legacy Trending velocity ($0.50 \cdot S_7 + 0.30 \cdot S_{14} + 0.20 \cdot S_{30}$). |
| **Semantic Similarity** | `backend/app/services/similarity_service.py` | Operational | Cosine similarity against 1,050 768-d embeddings (`nomic-embed-text:latest`). Stratified candidate pools (50 same-category, 50 cross-category). Fallback to category products. |
| **Candidate Stratification** | `backend/app/services/similarity_service.py` | Operational | Pool A (same category, $\le 50$) + Pool B (cross-category, $\le 50$) merged for cosine similarity scoring. |
| **Context Calendar & Themes**| `backend/app/services/trend_intelligence_service.py` | Operational | Phase 1 seasonal windows, festival dates (Diwali, Holi, Rakhi 2024-2030), and cross-context deduplication. |
| **Ollama AI Trend Intelligence**| `backend/app/services/trend_ai_service.py` | Operational | Generative trend topic classification via `qwen3:4b` with deterministic offline fallback. |
| **Demand Telemetry** | `backend/app/services/demand_telemetry_service.py` | Operational | Ingestion of 7 event types (`PRODUCT_VIEW`, `IMPRESSION`, `CLICK`, `CART_ADD/REMOVE`, `WISHLIST_ADD/REMOVE`) + search demand. 14-day retention pruning. |
| **Demand Aggregation** | `backend/app/services/demand_aggregation_service.py` | Operational | Rolling 24h, 7d, 30d window aggregations, growth acceleration, CTR, net cart/wishlist signals. |
| **Trending Scorer** | `backend/app/services/trending_scorer.py` | Operational | Explainable multi-signal scorer with Wilson-Laplace sample confidence dampening ($C = \frac{N}{N+15}$) and strict classifications (`TRENDING_NOW`, `EMERGING_TREND`, `SEASONAL_CONTEXT`). |
| **Trending Orchestrator** | `backend/app/services/trending_engine_service.py` | Operational | Orchestrates 14-day pruning, internal demand, external Google Trends RSS, context calendar, Ollama classification, and atomic cache persistence. |
| **Storefront Homepage Service**| `backend/app/services/homepage_service.py` | Operational | Automatic homepage section composer (`trending`, `deals`, `new_arrivals`, `popular`, `featured`, `categories`). |
| **Background Ranking Worker** | `backend/ranking_worker.py` | Operational | Runs hourly under PostgreSQL advisory lock `987654321`. |
| **Storefront Trending UI** | `src/components/home/TrendingSection.tsx` | Operational | Horizontal responsive carousel, authentic badge rendering, trend reason caption, `source="HOMEPAGE"` attribution. |
| **Storefront Product Card** | `src/components/ProductCard.tsx` | Operational | IntersectionObserver 20% viewport impression telemetry, click navigation capture, and quick add. |

---

## 2. What Is Already Working Well

1. **Deterministic Sales Ledger Accounting**:
   - `get_verified_sales_query()` correctly enforces locked rules: COD only counts when `DELIVERED`, prepaid requires `PAID` + `SHIPPED/DELIVERED`, cancellations and unapproved returns are strictly deducted with a 5-unit order cap.
2. **Privacy-Preserving Telemetry**:
   - Telemetry tables (`product_demand_events`, `search_demand_events`) store zero buyer IDs, zero raw IPs, and zero User-Agent strings. PII is sanitized with regex scrubbers.
3. **Wilson-Laplace Confidence Dampening**:
   - $C = \frac{N}{N + 15}$ dampens low-sample CTR anomalies and prevents 1-view/1-click products from ranking at the top.
4. **Classification Separation**:
   - `TRENDING_NOW` strictly requires verified demand ($\text{score} \ge 0.25$, $C \ge 0.30$, and orders $\ge 1$ or cart adds $\ge 2$). Products with only seasonal relevance are classified as `SEASONAL_CONTEXT`.
5. **External & AI Graceful Degradation**:
   - Both Google Trends RSS (5s timeout) and Ollama (`qwen3:4b`) have verified deterministic fallbacks (`OFFLINE_MARKET_TREND_BASELINE` and catalog category mapping).
6. **Concurrency Safety**:
   - PostgreSQL advisory lock (`acquire_ranking_advisory_lock`) guarantees only one background worker computes rankings across Uvicorn processes.
7. **Storefront Isolation**:
   - Homepage APIs read purely from indexed database tables (< 20ms response time) with zero synchronous AI or network inference.

---

## 3. What Is Missing

1. **Cross-Section Deduplication Between Phase 3 Trending Now and Popular/Featured**:
   - `refresh_homepage_rankings_cache()` deduplicates Popular Picks against Phase 1 sales velocity (`calculate_trending_scores`), **not** against Phase 3 `TrendingNowCache`.
   - Result: A product in Phase 3 Trending Now can duplicate into Popular Picks or Featured Products on the storefront homepage.
2. **Category Diversity Capping in Trending Now**:
   - Trending Now currently ranks items strictly by classification tier and final score. There is no category diversity limit (e.g., max 2 or 3 per category) or seller diversity limit (e.g., max 1 or 2 per seller).
   - If a specific department (e.g. "Consumer Electronics") has high activity, all 10 carousel items can be electronics from the same merchant.
3. **Real-Time Cache Attrition Backfill in Trending Now**:
   - When cached products go out of stock or are deactivated between hourly runs, `homepage_service.py` filters them out at request time, but only queries the top 10 rows from `TrendingNowCache`.
   - If 3 items sell out, only 7 items are displayed. There is no backfill from lower-ranked cached candidates (ranks 11–20) or baseline products.
4. **Candidate Stratification Recency Bias in Semantic Similarity**:
   - `similarity_service.py` retrieves candidates using `.order_by(Product.created_at.desc()).limit(50)`.
   - Older, highly relevant, best-selling catalog products are permanently excluded from similarity candidate pools if more than 50 newer products exist in the category.
5. **Near-Duplicate Suppression (Brand / Title Variant Clustering)**:
   - Neither `similarity_service.py` nor `trending_engine_service.py` checks for near-duplicate titles or brand clustering.
   - If a merchant lists color variations ("Linen Shirt Navy", "Linen Shirt White", "Linen Shirt Olive") as separate product rows, all 3 can appear consecutively in recommendations.
6. **Homepage Dual Ranking Cache Overwrite Inconsistency**:
   - `ranking_worker.py` runs `trending_engine_service.execute_trending_pipeline()` (which writes to `HomepageRankingsCache(section_key="trending")`), and immediately runs `refresh_homepage_rankings_cache()` (which writes Phase 1 sales ranking to `HomepageRankingsCache(section_key="trending")` and purges older versions).
   - `GET /api/homepage` reads `TrendingNowCache` (Phase 3), while `GET /api/homepage/rankings/trending` reads `HomepageRankingsCache` (Phase 1).
7. **24-Hour Velocity Signal in Composite Trending Score**:
   - While 24h acceleration is tracked and checked as a boolean flag for `EMERGING_TREND`, 24h volume is omitted from the effective demand score, which is calculated strictly on 7-day volume.

---

## 4. Confirmed Issues With File References

### Issue 4.1: Homepage Dual Cache Overwrite & Inconsistency
- **Files**: `backend/ranking_worker.py#L85-L95`, `backend/app/services/ranking_service.py#L896-L940`, `backend/app/api/routes/homepage.py#L38-L67`
- **Mechanism**:
  - `ranking_worker.py` runs `execute_trending_pipeline()`, creating `TrendingNowCache` and `HomepageRankingsCache(section_key="trending")` at version $V$.
  - Next, `refresh_homepage_rankings_cache()` runs, calculates Phase 1 sales ranking (`calculate_trending_scores`), allocates version $V+1$, writes its own `section_key="trending"`, and deletes all rows where `version < V+1`.
  - `GET /api/homepage` bypasses this by reading `TrendingNowCache` directly, but `GET /api/homepage/rankings/trending` calls `get_cached_ranking_products(db, "trending")`, returning Phase 1 sales velocity data instead of Phase 3 Trending data.
- **Impact**: Divergence between storefront homepage display and ranking inspection APIs.

### Issue 4.2: Broken Cross-Section Deduplication Cascade
- **File**: `backend/app/services/ranking_service.py#L867-L886`
- **Mechanism**:
  ```python
  trending_ranked = calculate_trending_scores(db, now=now, limit=30)
  trending_pids = set(item[0] for item in trending_ranked[:8])
  popular_ranked = calculate_popular_scores(..., excluded_product_ids=trending_pids)
  ```
  `trending_pids` are derived from Phase 1 sales formula, **not** from the actual active Phase 3 `TrendingNowCache`.
- **Impact**: Products displayed in the Trending Now carousel can duplicate into Popular Picks or Featured Products sections on the same homepage.

### Issue 4.3: Request-Time Stock Depletion Causes Deficit Without Backfill
- **File**: `backend/app/services/homepage_service.py#L233-L276`
- **Mechanism**:
  - `homepage_service.py` queries `TrendingNowCache.limit(10)`.
  - It filters these 10 product IDs with `*public_product_filters(require_available_stock=True)`.
  - If 3 products sold out after the hourly worker ran, `products_resp` has only 7 items.
  - It does **not** check ranks 11..20 in `TrendingNowCache` to backfill the deficit.
- **Impact**: The Trending Now carousel visibly shrinks below 10 items throughout the hour as items sell out.

### Issue 4.4: Semantic Similarity Recency-Only Candidate Bias
- **File**: `backend/app/services/similarity_service.py#L115-L138`
- **Mechanism**:
  ```python
  same_cat_rows = db.query(...).order_by(Product.created_at.desc()).limit(50).all()
  cross_cat_rows = db.query(...).order_by(Product.created_at.desc()).limit(cross_cat_limit).all()
  ```
  Candidate pre-filtering orders exclusively by `Product.created_at.desc()`.
- **Impact**: High-quality, mature catalog products (which often have the highest relevance and sales) are completely invisible to semantic matching if more than 50 newer products exist in the category.

### Issue 4.5: Lack of Category and Seller Diversity Capping in Trending Now
- **File**: `backend/app/services/trending_scorer.py#L210-L220`, `backend/app/services/trending_engine_service.py#L185-L203`
- **Mechanism**:
  Scored products are sorted strictly by `(classification_order, final_score, product_id)`. There are no category or seller caps applied before selecting the top 10/20.
- **Impact**: A single merchant or a single product category can capture 100% of the Trending Now carousel.

### Issue 4.6: Near-Duplicate Variant / Title Clustering in PDP Recommendations
- **File**: `backend/app/services/similarity_service.py#L145-L154`
- **Mechanism**:
  `scored.sort(key=lambda x: x[1], reverse=True); top_candidates = scored[:limit]`.
  No title token overlap or brand-level clustering suppression is performed.
- **Impact**: PDP "Similar Products" frequently shows 3–4 items that are virtually identical products (e.g. separate SKU listings for color/size differences) from the same merchant.

### Issue 4.7: Dynamic Full-Table Category Count and Store Name Queries on Every Request
- **File**: `backend/app/services/homepage_service.py#L197-L207`
- **Mechanism**:
  On every single `GET /api/homepage` call, the backend executes:
  1. `db.query(Product.category_id, func.count(Product.id)).filter(*public_product_filters()).group_by(Product.category_id)`
  2. `db.query(SellerApplication.user_id, SellerApplication.shop_name).filter(SellerApplication.status == "APPROVED")`
- **Impact**: Redundant full-table aggregation queries under concurrent traffic.

---

## 5. Prioritized Improvements (P0 / P1 / P2)

```
┌────────────────────────────────────────────────────────────────────────┐
│                        PRIORITIZATION MATRIX                           │
├───────────┬────────────────────────────────────────────────────────────┤
│ Priority  │ Focus Area                                                 │
├───────────┼────────────────────────────────────────────────────────────┤
│   P0      │ 1. Align cross-section deduplication with Phase 3 Cache    │
│ (Critical)│ 2. Unify HomepageRankingsCache with Phase 3 Trending Engine│
│           │ 3. Implement Trending Now cache attrition backfill (11-30) │
├───────────┼────────────────────────────────────────────────────────────┤
│   P1      │ 4. Add Category & Seller Diversity Capping to Trending Now │
│  (High)   │ 5. Hybrid Candidate Selection in Semantic Similarity       │
│           │ 6. Near-Duplicate Title & Brand Clustering Suppression     │
├───────────┼────────────────────────────────────────────────────────────┤
│   P2      │ 7. Factor 24h burst velocity directly into Demand Score    │
│ (Medium)  │ 8. Cache Category counts & store names in ranking cache    │
└───────────┴────────────────────────────────────────────────────────────┘
```

### P0 (Critical Quality & Integrity Fixes)
1. **Cross-Section Deduplication Synchronization**:
   - In `refresh_homepage_rankings_cache()`, load actual top product IDs from `TrendingNowCache` (if populated) instead of recalculating Phase 1 sales velocity for deduplication.
   - Guarantee zero duplicate products between `Trending Now`, `Popular Picks`, `Deals of the Day`, and `Featured Products`.
2. **Unified Trending Cache Synchronization**:
   - When `refresh_homepage_rankings_cache()` runs, do not overwrite `HomepageRankingsCache(section_key="trending")` with Phase 1 sales velocity. Preserve the Phase 3 Trending Now records or synchronize them atomically in one step.
   - Align `GET /api/homepage/rankings/trending` with `GET /api/homepage`.
3. **Trending Now Request-Time Backfill**:
   - In `homepage_service.py`, query `TrendingNowCache` up to rank 30 (not just limit 10).
   - If items in ranks 1..10 are out-of-stock or inactive, seamlessly backfill from ranks 11..30 in exact rank order, ensuring the storefront carousel always presents 10 valid items.

### P1 (High Value Relevance & Diversity Improvements)
4. **Category & Seller Diversity Capping in Trending Now**:
   - Apply diversity constraints to Trending Now ranks 1..10:
     - Maximum 3 products per category in the top 10.
     - Maximum 2 products per seller in the top 10.
   - If constraints cannot be met due to limited candidate volume, gracefully relax to preserve 10 in-stock items.
5. **Hybrid Candidate Selection in Semantic Similarity (`similarity_service.py`)**:
   - Update candidate pre-filtering to select a balanced mix:
     - 25 most recent products (`created_at.desc()`).
     - 25 highest-demand / popular products (by verified sales or view volume).
   - Guarantees both fresh arrivals and established top-sellers are eligible for semantic similarity matching.
6. **Near-Duplicate Suppression in PDP Similar Products**:
   - Implement title similarity / Jaccard token overlap suppression ($\ge 0.80$ token overlap from same seller suppressed in favor of next highest candidate).
   - Enforce seller diversity: max 2 products per seller in PDP "Similar Products".

### P2 (Performance & Signal Tuning)
7. **24-Hour Velocity Weighting in Composite Trending Score**:
   - Incorporate a 15% weight for 24h demand velocity into $S_{\text{vol}}$ or $S_{\text{growth}}$ so sudden breaking trends rank higher faster.
8. **Homepage Metadata In-Memory / Short-TTL Caching**:
   - Cache `category_counts` and `approved_store_names` for 5 minutes instead of re-aggregating on every HTTP request.

---

## 6. Proposed Implementation Sequence for Phase 4

```
  ┌─────────────────────────────────────────────────────────────┐
  │ Step 1: Read-Only Architecture Audit (CURRENT STEP)         │
  └──────────────────────────────┬──────────────────────────────┘
                                 │
                                 ▼
  ┌─────────────────────────────────────────────────────────────┐
  │ Step 2: Cache Synchronization & Cross-Section Deduplication │
  │ • Sync TrendingNowCache with HomepageRankingsCache          │
  │ • Deduplicate Popular and Featured against Phase 3 Trending │
  │ • Add ranks 11-30 backfill in homepage_service.py           │
  └──────────────────────────────┬──────────────────────────────┘
                                 │
                                 ▼
  ┌─────────────────────────────────────────────────────────────┐
  │ Step 3: Recommendation Quality & Diversity Enhancements    │
  │ • Category diversity cap (max 3) in Trending Now top 10     │
  │ • Seller diversity cap (max 2) in Trending Now top 10       │
  │ • Hybrid candidate selection (recent + popular) in PDP sim  │
  │ • Near-duplicate & seller suppression in PDP similarity     │
  └──────────────────────────────┬──────────────────────────────┘
                                 │
                                 ▼
  ┌─────────────────────────────────────────────────────────────┐
  │ Step 4: Verification, Automated Testing & Documentation     │
  │ • Unit & integration test suite covering P0/P1 fixes        │
  │ • Verify zero regressions (309+ backend tests passing)      │
  │ • Frontend lint and build verification                      │
  │ • Final Phase 4 Delivery Report                             │
  └─────────────────────────────────────────────────────────────┘
```

---

## 7. Regression Risks and Required Tests

### Regression Risks
1. **Phase 1 Ranking Integrity**: Popular Picks sales formula ($30\text{--}90\text{d}$) and legacy Trending formula must remain untouched.
2. **PostgreSQL Advisory Lock Concurrency**: Lock acquisition and release lifecycle must remain unbroken during worker recalculations.
3. **Database Performance**: Diversity filtering and candidate selection must run on bounded candidate lists (e.g. top 30–50 items) in memory, never generating unbounded Cartesian joins or $N+1$ queries.
4. **Embedding Immutability**: All 1,050 existing embeddings must remain strictly read-only.
5. **No Synchronous Inference on Storefront APIs**: Homepage and PDP endpoints must never trigger synchronous Ollama or external RSS network calls.

### Required Tests for Phase 4
- **Test 1: Cross-Section Deduplication Verification**:
  - Seed products matching Phase 3 Trending Now and Popular Picks. Verify no product appears in both Trending Now and Popular Picks in `HomepageRankingsCache`.
- **Test 2: Request-Time Stock Attrition Backfill**:
  - Populate `TrendingNowCache` with 20 items. Set stock to 0 for items ranked 1, 3, and 5. Verify `get_automatic_homepage_sections()` returns exactly 10 in-stock items by seamlessly pulling ranks 11, 12, and 13.
- **Test 3: Category Diversity Enforcement**:
  - Score 15 items where 10 belong to Category A and 5 belong to Category B. Verify Trending Now top 10 contains no more than 3 items from Category A when Category B items exist.
- **Test 4: Seller Diversity Enforcement**:
  - Score 10 items from Seller 1 and 10 items from Seller 2. Verify top 10 contains no more than 2 items from Seller 1.
- **Test 5: Near-Duplicate Suppression in PDP Similarity**:
  - Seed 3 near-duplicate titles ("Wireless ANC Headphones - Black", "Wireless ANC Headphones - White", "Wireless ANC Headphones - Silver") from the same seller. Verify PDP similarity recommendations present only the top variant and diverse alternative products.
- **Test 6: Hybrid Candidate Stratification**:
  - Seed an older top-selling product (> 50 newer products in category). Verify hybrid candidate retrieval includes the established top-seller in the similarity candidate pool.

---

## 8. Final Recommendation: Exactly What Phase 4 Should Implement

Phase 4 should execute a targeted optimization of **recommendation quality, diversity, and cache integrity** while keeping all core ranking formulas and database schemas stable.

### Mandatory Phase 4 Scope:
1. **Unify Cross-Section Deduplication**:
   - In `backend/app/services/ranking_service.py`, update `refresh_homepage_rankings_cache` to read top product IDs from `TrendingNowCache` so Popular Picks and Featured Products never duplicate active Trending Now products.
2. **Sync Trending Cache Storage**:
   - Update `ranking_worker.py` and `ranking_service.py` so Phase 3 Trending Now rankings are retained in `HomepageRankingsCache(section_key="trending")`, eliminating the discrepancy with `GET /api/homepage/rankings/trending`.
3. **Implement Real-Time Trending Backfill**:
   - In `backend/app/services/homepage_service.py`, expand the query to fetch up to rank 30 from `TrendingNowCache`, backfilling depleted slots up to the 10-item carousel target.
4. **Apply Category & Seller Diversity Capping to Trending Now**:
   - In `backend/app/services/trending_scorer.py`, implement diversity interleaving for ranks 1..10 (max 3 per category, max 2 per seller).
5. **Upgrade PDP Similarity Candidate Selection & Near-Duplicate Suppression**:
   - In `backend/app/services/similarity_service.py`:
     - Select candidates via hybrid recency + popularity (25 recent + 25 top-demand per pool).
     - Suppress near-duplicate titles ($\ge 0.80$ token overlap from same seller).
     - Cap same seller at max 2 in similar products.
6. **Automated Test Coverage**:
   - Add `backend/tests/test_phase4_recommendation_quality.py` covering all new diversity, backfill, deduplication, and suppression behaviors.
