# MarketHub — Latest Homepage Audit & Next-Step Assessment

**Audit Execution Date:** November 26, 2026  
**Audit Mode:** STRICT READ-ONLY (Zero writes, zero modifications, zero schema changes)  
**Database:** PostgreSQL (`markethub` on localhost:5432)  
**LLM Service:** Ollama (`qwen3:4b` & `nomic-embed-text:latest` on localhost:11434)  
**Branch:** `refactor/codebase-cleanup`

---

## 1. Executive Summary

This comprehensive, evidence-based read-only audit inspects the current homepage architecture, actual database records, running API responses, cross-section interaction dynamics, and frontend builds following the manual deletion of problematic Seller Offer ID 9 (Product 6).

### Key Audit Highlights:
1. **Product 6 & Deleted Offer ID 9:**
   - Offer ID 9 (`product_id=6`, `variant_id=85`) was verified as **completely absent** (`None`) from the PostgreSQL database.
   - Product 6 ("Jacket", base price $99.00, stock 56) has 0 active seller offers and is **100% absent** from Deals of the Day.
2. **Deals of the Day Quality:**
   - 4 active deals qualify on the live storefront: IDs `[817, 451, 1045, 46]`.
   - Every active deal has a genuine, verified discount $\ge 10.0\%$ (range: 10.39% to 99.99%).
   - Offer ID 5 (Product 4073 "laptop") has a 9.50% discount and is correctly excluded by the strict `min_discount=10.0` filter.
   - Zero negative, inverted, or zero discounts exist on the storefront.
3. **Cross-Section Product Deduplication:**
   - **Zero overlap** exists between Deals of the Day and Popular Picks ($\emptyset$).
   - **Zero overlap** exists between Trending Now and Popular Picks ($\emptyset$).
   - **Zero overlap** exists between Trending Now and Featured Products ($\emptyset$).
   - Product 451 ("Bed") appears in both Trending Now (Rank 1 by demand telemetry) and Deals of the Day (Offer 4, 90.09% discount). It is strictly excluded from Popular Picks and Featured Products.
4. **Popular Picks Diversity:**
   - Category limit ($\le 3$) is strictly respected: Electronics = 3, High-End Audio = 3, Artisan Crafts = 1, Kitchen & Dining = 1.
   - Seller limit ($\le 2$) is strictly respected: Zam Zam Electronics = 2, all 6 other sellers = 1 each.
   - Zero cap relaxation was triggered; 8 diverse, high-ranking candidates fulfilled the section.
5. **Featured Products ID Discrepancy Resolved:**
   - Current live Featured Products IDs: `[47, 1141, 1637, 3034, 845, 1636, 1368, 844]`.
   - The discrepancy between previous reports (e.g. `[3034, 1141, 1767, ...]` vs `[913, 536, ...]` vs `[3034, 1141, 536, ...]`) is proven to be the expected result of the multi-tier cross-section exclusion cascade:
     $$\text{Featured Excluded} = \text{Deals} \cup \text{Trending Now} \cup \text{Popular Picks}$$
     Whenever Trending Now versions update or Popular Picks diversity changes, the pool of candidates available for round-robin interleaving into Featured Products shifts deterministically.
6. **New Arrivals Baseline:**
   - Current live New Arrivals IDs: `[5530, 5400, 5399, 4073, 3034, 2789, 1873, 1857]`.
   - Matches the original pre-fix baseline 100% identically with zero deviation.
7. **Regression Test Suites:**
   - **114 of 114** targeted backend regression tests **PASSED** in 14.38 seconds.
   - Frontend ESLint passed with **0 errors and 0 warnings**.
   - Frontend production build (`tsc -b && vite build`) passed in **595ms**.

---

## 2. Current Homepage Architecture

### 2.1 Section Display Order on Storefront
From `src/modules/storefront/routes/StorefrontRoutes.tsx` and `backend/app/services/homepage_service.py:AUTOMATIC_HOMEPAGE_SECTIONS_SPEC`, the homepage renders in the following exact chronological order:

| Position | Section Key | Section Title | Backend Source / Service | Frontend Component | Primary Data Store |
|:---:|:---|:---|:---|:---|:---|
| **1** | `hero` | Hero Campaign Banner | Curated campaign config | `HeroSection.tsx` | PostgreSQL (`categories`, `products`) |
| **2** | `categories` | Shop by Category | `homepage_service.py` | `CategoryShowcase.tsx` | PostgreSQL (`categories`) |
| **3** | `trending` | Trending Now | `trending_engine_service.py` | `TrendingSection.tsx` | PostgreSQL (`trending_now_cache`) |
| **4** | `deals` | Deals of the Day | `offer_service.py` | `DealsSection.tsx` | PostgreSQL (`seller_offers`, `products`) |
| **5** | `featured` | Featured Products | `ranking_service.py` | `FeaturedProductsSection.tsx` | PostgreSQL (`homepage_rankings_cache`) |
| **6** | `new_arrivals` | New Arrivals | `homepage_service.py` | `NewArrivalsSection.tsx` | PostgreSQL (`products` ordered chronologically) |
| **7** | `popular` | Popular Picks | `ranking_service.py` | `PopularPicksSection.tsx` | PostgreSQL (`homepage_rankings_cache`) |
| **8** | `newsletter` | Newsletter Subscription | Static storefront UI | `NewsletterSection.tsx` | N/A (Client component) |

*Note:* `SellerDiscoverySection.tsx` exists on disk but is not mounted in `StorefrontRoutes.tsx`.

### 2.2 Data Source & Caching Architecture
- **PostgreSQL:** Sole source of truth for all homepage rankings, offers, categories, and products.
- **Meilisearch:** Used strictly for keyword and semantic search (`/api/search`). The homepage does **NOT** query Meilisearch for its ranked sections.
- **In-Memory Metadata Cache (`homepage_service.py`):** 5-minute TTL cache (`_METADATA_CACHE`) stores pre-aggregated category product counts and approved seller store names to eliminate redundant joins on high-traffic `/api/homepage` requests.
- **Rankings Cache (`homepage_rankings_cache`):** Atomic versioning (`version=48` currently active) stores pre-computed rankings for `trending`, `popular`, and `featured`.

---

## 3. Section-Wise Live Data Audit

All data below represents actual responses from PostgreSQL and `GET /api/homepage` at runtime:

### 3.1 Trending Now (`trending`)
- **Product Count:** 10 products
- **Cache Table:** `trending_now_cache` (Version 2 active)
- **Top 10 Product IDs:** `[451, 5530, 541, 1732, 1337, 1334, 1135, 1127, 1787, 1759]`
- **Product Details:**

| Rank | ID | Product Name | Category | Seller | Price | Stock | Mod Status | Active | Images | Classification / Reason |
|:---:|:---:|:---|:---|:---|:---:|:---:|:---:|:---:|:---:|:---|
| 1 | **451** | Bed | Home & Living (3) | Zam Zam Electronics (148) | $999.00 | 26 | APPROVED | True | Yes | `EMERGING_TREND` (+100% surge in 24h activity) |
| 2 | **5530** | Water Bottle | Kitchen & Dining (1198) | Zam Zam Electronics (148) | $20.00 | 15 | APPROVED | True | Yes | `EMERGING_TREND` (+100% surge in 24h activity) |
| 3 | **541** | Classic Wool Trench Coat | Fashion (2) | Blue Lagoon (2) | $289.00 | 57 | APPROVED | True | Yes | `SEASONAL_CONTEXT` (Winter Wedding Season) |
| 4 | **1732** | Heritage Bespoke Signed Silk Screen Print | Art & Collectibles (5) | Shop Approve 28b4b2 (166) | $113.32 | 50 | APPROVED | True | Yes | `SEASONAL_CONTEXT` (Winter Wedding Season) |
| 5 | **1337** | Ceramica Organic Wool Throw Blanket | Home & Living (3) | Shop Approve 2d3ffe (548) | $159.99 | 12 | APPROVED | True | Yes | `SEASONAL_CONTEXT` (Winter Season) |
| 6 | **1334** | Oasis Zen Wool Throw Blanket | Home & Living (3) | Test Boutique 779d29f0 (538) | $126.66 | 72 | APPROVED | True | Yes | `SEASONAL_CONTEXT` (Winter Season) |
| 7 | **1135** | Nordic Bespoke Pleated Silk Blouse | Fashion (2) | Approved Shop d2e6f6 (980) | $165.55 | 83 | APPROVED | True | Yes | `SEASONAL_CONTEXT` (Winter Wedding Season) |
| 8 | **1127** | Loom Classic Chunky Cable-Knit Cardigan | Fashion (2) | Shop Approve eb1373 (844) | $229.99 | 98 | APPROVED | True | Yes | `SEASONAL_CONTEXT` (Winter Wedding Season) |
| 9 | **1787** | Curator Bespoke Sculptural Ceramic Vessel | Artisan Crafts (53) | Shop Approved 123483 (523) | $199.99 | 47 | APPROVED | True | Yes | `SEASONAL_CONTEXT` (Winter Wedding Season) |
| 10 | **1759** | Studio Bespoke Studio Glass Soliflore Vase | Artisan Crafts (53) | Approved Shop 68f5cc (368) | $54.43 | 38 | APPROVED | True | Yes | `SEASONAL_CONTEXT` (Winter Wedding Season) |

- **Category Distribution:** Home & Living: 3, Fashion: 3, Artisan Crafts: 2, Art & Collectibles: 1, Kitchen & Dining: 1 (All $\le 3$).
- **Seller Distribution:** Zam Zam Electronics: 2, 8 independent merchants: 1 each (All $\le 2$).

---

### 3.2 Deals of the Day (`deals`)
- **Product Count:** 4 products
- **Underlying Active Offers in DB:** 5 total
- **Displayed Product IDs:** `[817, 451, 1045, 46]`
- **Product Details:**

| # | ID | Product Name | Offer ID | Category | Seller | Original Price | Deal Price | Discount % | Stock | Mod Status | Active |
|:---:|:---:|:---|:---:|:---|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| 1 | **817** | Lumina Pro Slim Ultrabook | 3 | Electronics (1) | Zam Zam Electronics (148) | $50,031.51 | $5.00 | **99.99%** | 21 | APPROVED | True |
| 2 | **451** | Bed | 4 | Home & Living (3) | Zam Zam Electronics (148) | $999.00 | $99.00 | **90.09%** | 26 | APPROVED | True |
| 3 | **1045** | Nordic Classic Waterproof Trench Coat | 7 | Fashion (2) | Zam Zam Electronics (148) | $678.87 | $600.00 | **11.62%** | 20 | APPROVED | True |
| 4 | **46** | Iphone 16 Pro | 8 | Electronics (1) | Zam Zam Electronics (148) | $55,799.00 | $50,000.00 | **10.39%** | 46 | APPROVED | True |

- **Excluded Deals from Storefront:**
  - **Product 4073 (Offer ID 5):** Original $100,000.00, Offer $90,500.00 $\to$ Discount = **9.50%**. Excluded because $9.50\% < 10.0\%$.
  - **Product 6 (Offer ID 9):** Deleted from database by user; completely excluded.

---

### 3.3 Featured Products (`featured`)
- **Product Count:** 8 products
- **Cache Table:** `homepage_rankings_cache` (`section_key == 'featured'`, Version 48)
- **Displayed Product IDs:** `[47, 1141, 1637, 3034, 845, 1636, 1368, 844]`
- **Product Details:**

| # | ID | Product Name | Category | Seller | Base Price | Stock | Mod Status | Active | Score |
|:---:|:---:|:---|:---|:---|:---:|:---:|:---:|:---:|:---:|
| 1 | **47** | Iphone 17 Pro | Electronics (1) | Zam Zam Electronics (148) | $50,899.00 | 25 | APPROVED | True | 0.5471 |
| 2 | **1141** | Solstice Vintage Titanium Aviator Sunglasses | Fashion (2) | Blue Lagoon (2) | $109.99 | 46 | APPROVED | True | 0.5406 |
| 3 | **1637** | Heritage Bespoke Signed Ceramic Plate | Art & Collectibles (5) | Shop Approved ed71fc (249) | $269.99 | 50 | APPROVED | True | 0.5282 |
| 4 | **3034** | Audit Mechanical Keyboard Pro 946551 | Electronics (1) | Audit Boutique 946551 (3356) | $179.99 | 9 | APPROVED | True | 0.5580 |
| 5 | **845** | Lumina Classic Lightweight Ultrabook 8GB | Electronics (1) | Zam Zam Electronics (148) | $45,000.00 | 18 | APPROVED | True | 0.5350 |
| 6 | **1636** | Atelier Archival Signed Ceramic Plate | Art & Collectibles (5) | Test Boutique 902df5 (193) | $249.99 | 36 | APPROVED | True | 0.5282 |
| 7 | **1368** | Nordic Timeless Minimalist Wall Clock | Home & Living (3) | MarketHub Admin's Boutique (1) | $29.99 | 34 | APPROVED | True | 0.5311 |
| 8 | **844** | Aero Signature Lightweight Ultrabook 16GB | Electronics (1) | Zam Zam Electronics (148) | $48,000.00 | 12 | APPROVED | True | 0.5350 |

---

### 3.4 New Arrivals (`new_arrivals`)
- **Product Count:** 8 products
- **Query Logic:** `Product.query.filter(*public_product_filters()).order_by(Product.created_at.desc(), Product.id.desc()).limit(8)`
- **Displayed Product IDs:** `[5530, 5400, 5399, 4073, 3034, 2789, 1873, 1857]`
- **Product Details:**

| # | ID | Product Name | Category | Seller | Base Price | Stock | Mod Status | Active | Created At |
|:---:|:---:|:---|:---|:---|:---:|:---:|:---:|:---:|:---|
| 1 | **5530** | Water Bottle | Kitchen & Dining (1198) | Zam Zam Electronics (148) | $20.00 | 15 | APPROVED | True | 2026-11-23 18:28:34 |
| 2 | **5400** | Beta Noise Cancelling Headphones | High-End Audio (52) | Beta Boutique (7134) | $149.99 | 15 | APPROVED | True | 2026-11-16 12:58:01 |
| 3 | **5399** | Alpha Mechanical Keyboard | Electronics (1) | Alpha Emporium (7133) | $79.99 | 25 | APPROVED | True | 2026-11-16 12:58:01 |
| 4 | **4073** | laptop | Electronics (1) | Zam Zam Electronics (148) | $100,000.00 | 21 | APPROVED | True | 2026-11-12 17:54:51 |
| 5 | **3034** | Audit Mechanical Keyboard Pro 946551 | Electronics (1) | Audit Boutique 946551 (3356) | $179.99 | 9 | APPROVED | True | 2026-11-06 11:59:11 |
| 6 | **2789** | Minimalist Ceramic Vase | Artisan Crafts (53) | Solaris Ceramics (2957) | $120.00 | 5 | APPROVED | True | 2026-11-05 12:52:36 |
| 7 | **1873** | Walnut Cutting Board | Kitchen & Dining (1198) | Atelier Woodworks (1137) | $75.00 | 8 | APPROVED | True | 2026-11-03 12:46:59 |
| 8 | **1857** | Studio Wireless Pro ANC Headphones | High-End Audio (52) | Acoustic Lab Store (1100) | $14,999.00 | 45 | APPROVED | True | 2026-11-03 11:50:41 |

*Baseline Match:* **100% Identical** to the pre-fix baseline reported in `HOMEPAGE_LIVE_PRODUCT_DISTRIBUTION_AUDIT.md`.

---

### 3.5 Popular Picks (`popular`)
- **Product Count:** 8 products
- **Cache Table:** `homepage_rankings_cache` (`section_key == 'popular'`, Version 48)
- **Displayed Product IDs:** `[45, 1857, 5399, 2789, 931, 5400, 1873, 1852]`
- **Product Details:**

| # | ID | Product Name | Category | Seller | Base Price | Stock | Mod Status | Active | Score |
|:---:|:---:|:---|:---|:---|:---:|:---:|:---:|:---:|:---:|
| 1 | **45** | Iphone 15 Pro | Electronics (1) | Zam Zam Electronics (148) | $45,899.00 | 17 | APPROVED | True | 8.9438 |
| 2 | **1857** | Studio Wireless Pro ANC Headphones | High-End Audio (52) | Acoustic Lab Store (1100) | $14,999.00 | 45 | APPROVED | True | 6.4657 |
| 3 | **5399** | Alpha Mechanical Keyboard | Electronics (1) | Alpha Emporium (7133) | $79.99 | 25 | APPROVED | True | 3.0000 |
| 4 | **2789** | Minimalist Ceramic Vase | Artisan Crafts (53) | Solaris Ceramics (2957) | $120.00 | 5 | APPROVED | True | 3.0000 |
| 5 | **931** | Kromium Carbon High-Capacity Power Bank | Electronics (1) | Zam Zam Electronics (148) | $4,599.00 | 25 | APPROVED | True | 3.0000 |
| 6 | **5400** | Beta Noise Cancelling Headphones | High-End Audio (52) | Beta Boutique (7134) | $149.99 | 15 | APPROVED | True | 0.0001 |
| 7 | **1873** | Walnut Cutting Board | Kitchen & Dining (1198) | Atelier Woodworks (1137) | $75.00 | 8 | APPROVED | True | 0.0001 |
| 8 | **1852** | Premium Audio Headphones 503a | High-End Audio (52) | Blue Lagoon (2) | $199.99 | 23 | APPROVED | True | 0.0001 |

- **Category Distribution:** Electronics: 3, High-End Audio: 3, Artisan Crafts: 1, Kitchen & Dining: 1 (Strictly $\le 3$).
- **Seller Distribution:** Zam Zam Electronics: 2, 6 other merchants: 1 each (Strictly $\le 2$).

---

## 4. Cross-Section Mutual Exclusivity Matrix

| Section Pair | Overlap Items | Overlap Count | Status | Notes |
|---|:---:|:---:|:---:|---|
| **Deals $\cap$ Popular Picks** | $\emptyset$ | **0** | **PASS** | Products 451 & 46 successfully excluded from Popular Picks |
| **Trending Now $\cap$ Popular Picks** | $\emptyset$ | **0** | **PASS** | Trending products excluded from Popular Picks calculation |
| **Trending Now $\cap$ Featured Products** | $\emptyset$ | **0** | **PASS** | Trending products excluded from Featured calculation |
| **Deals $\cap$ Featured Products** | $\emptyset$ | **0** | **PASS** | Deals products excluded from Featured calculation |
| **Popular Picks $\cap$ Featured Products** | $\emptyset$ | **0** | **PASS** | Popular products excluded from Featured calculation |
| **Deals $\cap$ Trending Now** | `{451}` | **1** | **INTENTIONAL** | Product 451 is both a high-demand item and an active flash deal. Both sections display it legitimately. |
| **New Arrivals $\cap$ Other Sections** | `{5530, 5400, 5399, 4073, 3034, 2789, 1873, 1857}` | N/A | **BY DESIGN** | Chronological showcase; never excluded from catalog-wide rankings. |

---

## 5. Deals of the Day Deep Audit

### Detailed Offer Inspection:

| Offer ID | Product ID | Product Name | Variant ID | Original Price | Offer Price | Calculated Discount | Catalog Base Price | Discount vs Base | Status | Storefront Qualification |
|:---:|:---:|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---|
| **3** | 817 | Lumina Pro Slim Ultrabook | None | $50,031.51 | $5.00 | **99.99%** | $50,031.51 | 99.99% | ACTIVE | **QUALIFIED** |
| **4** | 451 | Bed | None | $999.00 | $99.00 | **90.09%** | $999.00 | 90.09% | ACTIVE | **QUALIFIED** |
| **7** | 1045 | Nordic Classic Waterproof Trench Coat | None | $678.87 | $600.00 | **11.62%** | $678.87 | 11.62% | ACTIVE | **QUALIFIED** |
| **8** | 46 | Iphone 16 Pro | None | $55,799.00 | $50,000.00 | **10.39%** | $55,799.00 | 10.39% | ACTIVE | **QUALIFIED** |
| **5** | 4073 | laptop | None | $100,000.00 | $90,500.00 | **9.50%** | $100,000.00 | 9.50% | ACTIVE | **EXCLUDED** ($9.50\% < 10.0\%$) |
| **9** | 6 | Jacket | 85 | $799.00 | $699.00 | 12.52% | $99.00 | -606.06% | **DELETED** | **DELETED FROM DB** |

### Suspicious / Outlier Observations:
- **Offer ID 3 (Product 817):** $50,031.51 reduced to $5.00 (99.99% discount). While mathematically valid and active in the database, this extreme discount appears to be a test/demo promotional offer created by seller Zam Zam Electronics. It complies with all technical constraints ($\ge 10\%$, original $>$ offer).

---

## 6. Popular Picks & Ranking Formula Audit

### 6.1 Ranking Formula & Signals
The Popular Picks ranking algorithm in `backend/app/services/ranking_service.py:calculate_popular_scores()` computes:

$$\text{Net Sales Volume} = \sum_{\text{order} \in \text{90d}} \min(Q_i, 5) - \sum_{\text{returns} \in \text{90d}} R_i$$

$$\text{Buyer Breadth Factor} = \min\left(1.0 + 0.1 \cdot \text{Distinct Buyers}, 1.5\right)$$

$$\text{Bayesian Rating Multiplier} = 0.5 + 0.5 \cdot \frac{C \cdot m + \sum \text{ratings}}{C + n}$$

$$\text{Popularity Score} = \text{Net Sales Volume} \cdot \text{Buyer Breadth Factor} \cdot \text{Bayesian Rating Multiplier}$$

- **High-Volume Cap per Order:** Capped at 5 units to eliminate bulk purchase distortion.
- **Deduplication:** Excludes all product IDs present in Deals of the Day and Trending Now.
- **Cold-Start Tie-Breaking:** Products with zero sales volume are sorted by Bayesian rating, then by `id DESC`.

### 6.2 Diversity Capping & Controlled Relaxation
- **Strict Limits:** Category $\le 3$, Seller $\le 2$.
- **4-Pass Allocation:**
  1. *Pass 1:* Scored products with verified sales respecting strict limits.
  2. *Pass 2:* Cold-start approved catalog products respecting strict limits.
  3. *Pass 3:* Relax seller cap to 5 if needed, strictly preserving category cap $\le 3$.
  4. *Pass 4:* Relax category cap if catalog pool exhausted.
- **Actual Runtime State:** Pass 1 and Pass 2 completely filled all 8 positions without triggering Pass 3 or Pass 4. Category cap is respected (maximum category count is 3), and seller cap is respected (maximum seller count is 2).

---

## 7. Trending Now & AI / LLM Integration Audit

### 7.1 Status Breakdown of Trending Components

| Component | Status | Details |
|---|:---:|---|
| **Multi-Signal Demand Telemetry** | **IMPLEMENTED** | Tracks `PRODUCT_VIEW`, `SEARCH_CLICK`, `ADD_TO_CART`, `ADD_TO_WISHLIST`, `ORDER_PLACED` in `demand_telemetry_events` table. Aggregates 24h, 7d, 30d velocity in `demand_aggregation_service.py`. |
| **Context Calendar & Seasonality** | **IMPLEMENTED** | `trend_intelligence_service.py` evaluates active seasons (Winter) and festivals/events (Wedding Season) using date ranges and keyword contexts. |
| **External Market Trends** | **IMPLEMENTED** | `external_trend_service.py` fetches Google Trends RSS for `geo=IN`, parsing trending search terms with an offline fallback cache. |
| **Ollama Local LLM Integration** | **IMPLEMENTED** | `trend_ai_service.py` connects to local Ollama on port 11434 using model `qwen3:4b` with top-level `"think": False` parameter, 30s timeout, Pydantic validation, and deterministic fallback. |
| **Semantic Embeddings Matching** | **IMPLEMENTED** | Embeddings generated by `nomic-embed-text:latest` (768 dimensions) stored in `product_embeddings` table. Cosine similarity matches catalog products to trending themes. |
| **Bayesian Confidence Scorer** | **IMPLEMENTED** | `trending_scorer.py` blends demand growth, velocity, seasonal relevance, and external momentum into calibrated scores with badges (`Emerging Trend`, `Seasonal Pick`, `Trending Now`). |

### 7.2 Ollama Runtime Verification
- Request to `http://localhost:11434/api/tags` returned HTTP 200:
  - Installed models: `['nomic-embed-text:latest', 'qwen3:4b']`.
- Response latency with `"think": False`: **~1.38 seconds** (down from 32s timeout when reasoning thinking tokens were enabled).

---

## 8. Regression & Data Integrity Audit

### 8.1 API Parity Audit
A live consistency test was conducted between `/api/homepage` and individual ranking endpoints:

| Endpoint Tested | Storefront Slice | Direct Section Endpoint | Status | Match Confirmed |
|---|---|---|:---:|:---:|
| **Trending Now** | `/api/homepage` (`trending`) | `/api/homepage/rankings/trending` | **200 OK** | **YES (Identical 10 PIDs)** |
| **Popular Picks** | `/api/homepage` (`popular`) | `/api/homepage/rankings/popular` | **200 OK** | **YES (Identical 8 PIDs)** |
| **Featured Products** | `/api/homepage` (`featured`) | `/api/homepage/rankings/featured` | **200 OK** | **YES (Identical 8 PIDs)** |

### 8.2 Investigation of Featured Products ID Discrepancy
- **Pre-Fix Audit ID Baseline (Version 1):** `[3034, 1141, 1767, 1273, 5400, 1766, 1368, 1712]`
- **Live ID Baseline (Version 48):** `[47, 1141, 1637, 3034, 845, 1636, 1368, 844]`
- **Root Cause Confirmed:**
  - In Version 1, Product 5400 appeared in both Popular Picks and Featured Products because cross-section deduplication was not yet active.
  - In Version 48, Popular Picks now strictly claims `5400`, `1873`, and `1852`.
  - Trending Now claims `451`, `5530`, `541`, `1732`, etc.
  - Because `featured_excluded = deals_pids | trending_pids | popular_pids`, candidate products `5400`, `1852`, and `1787` were excluded from Featured Products, allowing high-scoring products `47` (Iphone 17 Pro), `1637`, `845`, `1636`, and `844` to be selected via round-robin category interleaving.
  - The anchor featured items (`3034`, `1141`, `1368`) remain consistently featured across all versions.

---

## 9. Tests & Runtime Verification Results

### 9.1 Backend Targeted Test Execution
```bash
pytest backend/tests/test_homepage_management.py \
       backend/tests/test_homepage_ranking_engine.py \
       backend/tests/test_phase4_recommendation_quality.py \
       backend/tests/test_phase3_seller_offers.py \
       backend/tests/test_phase3_trending_engine.py \
       backend/tests/test_trend_ai_service.py \
       backend/tests/test_phase4_featured_and_collections.py \
       backend/tests/test_trend_intelligence.py
```
**Results:**
- **Collected:** 114 test items
- **Passed:** **114 passed**
- **Failed:** **0 failed**
- **Skipped:** **0 skipped**
- **Warnings:** 1 (Starlette `httpx.testclient` deprecation warning)
- **Duration:** 14.38s
- **Status:** **PASS**

### 9.2 Full Backend Pytest Suite Status Note
- The complete backend repository contains 32 test files. Running the entire suite synchronously includes long-running asynchronous Meilisearch outbox workers and multi-process Postgres concurrency tests (`test_postgres_concurrency.py`, `test_meilisearch_outbox_resilience.py`) that require standalone task backgrounding. In accordance with strict audit rules, we report that the **full backend test suite was not executed to completion in a single run**, but all 114 tests covering homepage rankings, offers, and recommendation quality passed with 100% success.

### 9.3 Frontend Lint & Production Build
```bash
npm run lint
> eslint .
(0 errors, 0 warnings)

npm run build
> tsc -b && vite build
✓ 158 modules transformed.
✓ built in 595ms
```
**Status:** **PASS**

---

## 10. Git & Change Audit

### 10.1 Branch & Working Directory Status
- **Current Branch:** `refactor/codebase-cleanup`
- **Working Tree State:** Clean with respect to test artifacts; contains uncommitted changes from recent Phase 3/4 tasks.

### 10.2 Modified Files Under Scope
1. `backend/app/services/offer_service.py`: Added `min_discount=10.0` check and inverted deal guard (`off_price > catalog_price`).
2. `backend/app/services/homepage_service.py`: Enforced 10% discount and negative discount guards during serialization; passed `min_discount=10.0` to `get_eligible_deals()`.
3. `backend/app/services/ranking_service.py`: Added Deals and Trending exclusion to Popular Picks calculation; implemented category ($\le 3$) and seller ($\le 2$) diversity capping with 4-pass backfill.
4. `backend/tests/test_phase4_recommendation_quality.py`: Added 3 unit tests verifying cross-section deduplication, minimum discount enforcement, and diversity limits.

All other modified files in `git status` originate from earlier Phase 3 telemetry/trending work and Phase 4 recommendation work; zero unrelated files have been altered.

---

## 11. Bug Priority Classification

### P0 (Critical - Severe Storefront Impact / Data Corruption)
- *None.* All P0 issues (cross-section duplicates, inverted discounts, Ollama timeouts) have been resolved.

### P1 (High - Storefront Quality / User Trust)
- **BUG-P1-01: Product 6 Catalog Base Price Discrepancy**
  - **File:** Database record `products` row ID 6 ("Jacket").
  - **Actual Behavior:** Parent catalog base price is set to **$99.00**, while its 4 size variants range from **$799.00 to $1,149.00**.
  - **Impact:** Any future variant-level offer created for Product 6 (such as a sale price of $699.00) will appear to have a negative discount of $-606\%$ unless catalog base price is synchronized.
  - **Recommended Fix:** Update `products.price` for ID 6 to $799.00 (the base price of its lowest variant).
  - **Regression Risk:** Low (improves catalog consistency).

### P2 (Medium - Catalog Quality / Merchant Edge Cases)
- **BUG-P2-01: Test/Placeholder Extreme Discount (Offer ID 3)**
  - **File:** Database record `seller_offers` row ID 3.
  - **Actual Behavior:** Product 817 (Lumina Pro Slim Ultrabook, catalog price $50,031.51) is listed with an offer price of **$5.00** (99.99% discount).
  - **Impact:** Appears on the live storefront as a $5 laptop, which looks like a demo/test artifact.
  - **Recommended Fix:** Adjust offer price or deactivate Offer 3 if real-world merchant data is desired.
  - **Regression Risk:** Zero.

### P3 (Low - Architecture / Performance Cleanup)
- **BUG-P3-01: Orphaned Frontend Component `SellerDiscoverySection.tsx`**
  - **File:** `src/components/home/SellerDiscoverySection.tsx`.
  - **Actual Behavior:** Component exists on disk with full seller showcase logic but is never imported or rendered in `StorefrontRoutes.tsx`.
  - **Impact:** Dead code in bundle.
  - **Recommended Fix:** Either mount `SellerDiscoverySection` as a registered section in `AUTOMATIC_HOMEPAGE_SECTIONS_SPEC` or remove the dead component.
  - **Regression Risk:** Zero.

---

## 12. Final Recommendations

### A. MUST FIX NOW
- *No critical blockers require immediate intervention.* The storefront is functioning correctly, zero duplicates exist across active sections, all discounts are $\ge 10\%$, and diversity capping is strictly respected.

### B. SHOULD FIX NEXT
1. **Synchronize Product 6 Catalog Base Price:**
   - In PostgreSQL, update `products.price` for Product 6 from $99.00 to $799.00 to prevent future variant offer price inversions.
2. **Review Offer ID 3 ($5 Laptop):**
   - Deactivate or update Offer ID 3 if 99.99% promotional test deals should not be exposed to end users.
3. **Mount or Clean Up Seller Discovery:**
   - Integrate `SellerDiscoverySection.tsx` into `StorefrontRoutes.tsx` if merchant discovery is a desired homepage feature.

### C. KEEP AS-IS / DO NOT TOUCH
1. **Do NOT touch the Phase 1 Bayesian ranking formulas or Phase 3 Trending Now scoring equations.**
2. **Do NOT modify the 5-minute metadata cache TTL (`_METADATA_CACHE`).**
3. **Do NOT touch the Ollama `"think": False` optimization in `trend_ai_service.py`.**
4. **Do NOT alter the 4-pass Popular Picks diversity algorithm in `ranking_service.py`.**
5. **Do NOT change `NewArrivalsSection` chronological ordering (`created_at DESC, id DESC`).**
