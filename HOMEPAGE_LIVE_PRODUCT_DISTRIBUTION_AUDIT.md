# MarketHub – Live Homepage Product Distribution Audit

**Audit Date:** November 26, 2026  
**Audit Type:** Strictly Read-Only Live API & Database Product Distribution Audit  
**Target Environment:** Local PostgreSQL (`markethub` on port 5432) & FastAPI Live Server (`http://localhost:8000`)  
**Auditor:** Antigravity AI  

---

## Executive Summary

A comprehensive, strictly read-only audit of the MarketHub live storefront API, precomputed ranking caches, and PostgreSQL database was executed to determine the exact products displayed to shoppers across all homepage sections.

### Key Audit Findings:
1. **Live Synchronization Verified:** The active storefront response from `GET /api/homepage` matches the individual ranking endpoints (`GET /api/homepage/rankings/trending`, `GET /api/homepage/rankings/popular`, `GET /api/homepage/rankings/featured`) 100%. The Phase 3 Trending Now synchronization issue is completely resolved.
2. **Cross-Section Duplicate Anomaly Discovered:** While `Trending`, `Featured`, and `Popular` have **zero mutual overlap**, a cross-section duplicate exists between **Deals of the Day** and **Popular Picks**. Specifically, **Product ID 451** (*"Bed"*) and **Product ID 46** (*"Iphone 16 Pro"*) appear in **both** Deals and Popular Picks. In `backend/app/services/ranking_service.py:889`, `calculate_popular_scores` was implemented to exclude only `trending_pids`, failing to exclude `deals_pids`.
3. **Deals of the Day Data Inconsistencies:**
   - **Product ID 6 (*"Jacket"*):** Exhibits an inverted price anomaly. The catalog base price in `products` is **$99.00**, while the active promotional offer price in `seller_offers` is **$699.00**, resulting in a negative discount (-606.1%) displayed on the storefront.
   - **Product ID 4073 (*"laptop"*):** Has a discount of **9.5%** ($100,000.00 down to $90,500.00), which falls below the stated 10.0% promotional threshold because `homepage_service.py:371` calls `get_eligible_deals` without specifying `min_discount`.
   - **Seller Concentration:** Seller *"Zam Zam Electronics"* supplies **5 out of 6 (83.3%)** products in Deals of the Day due to automatic backfill relaxation when insufficient distinct sellers exist in the active offer pool.
4. **Popular Picks Diversity:** Category and seller caps are **not implemented** in `calculate_popular_scores()`. Consequently, **5 out of 8** popular products belong to category *"Electronics"* and **5 out of 8** are sold by *"Zam Zam Electronics"*.
5. **Stock and Approval Eligibility:** **Zero** inactive, unapproved, or out-of-stock products are exposed across any section. All 31 distinct products across all sections have `stock_quantity > 0`, `is_active = True`, and `moderation_status = 'APPROVED'`.

---

## 1. Actual Frontend Homepage Section Order

Inspecting `src/modules/storefront/routes/StorefrontRoutes.tsx` (lines 159–283) and `src/App.tsx` (lines 360–373) confirms the actual rendering sequence:

| Pos | Section Key | UI Title | Frontend Component | Nature | Content Type | Count |
|:---:|:---|:---|:---|:---|:---|:---:|
| **1** | `hero` | *Hero Banner* | `HeroSection.tsx` | Static/Config | Promotional Carousel | N/A |
| **2** | `categories` | **Shop by Category** | `CategoryShowcase.tsx` | Dynamic API | Department Cards | 8 cats |
| **3** | `trending` | **Trending Now** | `TrendingSection.tsx` | Dynamic API | Product Cards (Carousel) | 10 prods |
| **4** | `deals` | **Deals of the Day** | `DealsSection.tsx` | Dynamic API | Discounted Product Cards | 6 prods |
| **5** | `featured` | **Featured Products** | `FeaturedProductsSection.tsx` | Dynamic API | Curated Product Grid | 8 prods |
| **6** | `new_arrivals` | **New Arrivals** | `NewArrivalsSection.tsx` | Dynamic API | Chronological Product Grid | 8 prods |
| **7** | `popular` | **Popular Picks** | `PopularPicksSection.tsx` | Dynamic API | High-Volume Product Grid | 8 prods |
| **8** | `newsletter` | *Newsletter* | `NewsletterSection.tsx` | Static UI | Subscription Banner | N/A |

> **Note on Orphaned Component:** `src/components/home/SellerDiscoverySection.tsx` exists on disk but is not rendered in `StorefrontRoutes.tsx`.

---

## 2. Actual Live Product Distribution Across Sections

The live database was queried for all 31 unique products currently returned by `GET /api/homepage`.

### 2.1 Trending Now (10 Products)
- **Endpoint:** `GET /api/homepage` (`section_key == "trending"`) & `GET /api/homepage/rankings/trending`
- **Frontend Target:** `src/components/home/TrendingSection.tsx`
- **Cache Table:** `trending_now_cache` (Version 1, 30 candidates precomputed)

| # | ID | Product Name | Category | Seller | Base Price | Sale Price | Disc | Stock | Moderation | Active | Score | Selection Reason |
|:---:|:---:|:---|:---|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---|
| 1 | **5530** | Water Bottle | Kitchen & Dining (1198) | Zam Zam Electronics (148) | $20.00 | None | None | 15 | APPROVED | True | 0.2980 | Phase 3 Trending Engine: Emerging Trend (+100% 24h surge) |
| 2 | **1732** | Heritage Bespoke Signed Silk Screen Print | Art & Collectibles (5) | Shop Approve 28b4b2 (166) | $113.32 | None | None | 50 | APPROVED | True | 0.4800 | Phase 3 Trending Engine: Seasonal Pick (Winter Wedding Season) |
| 3 | **1337** | Ceramica Organic Wool Throw Blanket | Home & Living (3) | Shop Approve 2d3ffe (548) | $159.99 | None | None | 12 | APPROVED | True | 0.4800 | Phase 3 Trending Engine: Seasonal Pick (Winter Season) |
| 4 | **1334** | Oasis Zen Wool Throw Blanket | Home & Living (3) | Test Boutique 779d29f0 (538) | $126.66 | None | None | 72 | APPROVED | True | 0.4800 | Phase 3 Trending Engine: Seasonal Pick (Winter Season) |
| 5 | **1333** | Earthy Natural Wool Throw Blanket | Home & Living (3) | Shop Approve a2852b (528) | $115.55 | None | None | 61 | APPROVED | True | 0.4800 | Phase 3 Trending Engine: Seasonal Pick (Winter Season) |
| 6 | **1135** | Nordic Bespoke Pleated Silk Blouse | Fashion (2) | Approved Shop d2e6f6 (980) | $165.55 | None | None | 83 | APPROVED | True | 0.4800 | Phase 3 Trending Engine: Seasonal Pick (Winter Wedding Season) |
| 7 | **541** | Classic Wool Trench Coat | Fashion (2) | Blue Lagoon (2) | $289.00 | None | None | 10 | APPROVED | True | 0.4800 | Phase 3 Trending Engine: Seasonal Pick (Winter Season) |
| 8 | **1123** | Kashmir Vintage Chunky Cable-Knit Cardigan | Fashion (2) | Approved Shop ca6c36 (808) | $167.77 | None | None | 54 | APPROVED | True | 0.4495 | Phase 3 Trending Engine: Seasonal Pick (Winter Season) |
| 9 | **1787** | Curator Bespoke Sculptural Ceramic Vessel | Artisan Crafts (53) | Shop Approved 123483 (523) | $199.99 | None | None | 47 | APPROVED | True | 0.3585 | Phase 3 Trending Engine: Seasonal Pick (Winter Wedding Season) |
| 10 | **1759** | Studio Bespoke Studio Glass Soliflore Vase | Artisan Crafts (53) | Approved Shop 68f5cc (368) | $54.43 | None | None | 38 | APPROVED | True | 0.3585 | Phase 3 Trending Engine: Seasonal Pick (Winter Wedding Season) |

---

### 2.2 Deals of the Day (6 Products)
- **Endpoint:** `GET /api/homepage` (`section_key == "deals"`)
- **Frontend Target:** `src/components/home/DealsSection.tsx`
- **Source Service:** `backend/app/services/offer_service.py:get_eligible_deals`
- **Backing Table:** `seller_offers`

| # | ID | Product Name | Category | Seller | Base Price | Sale Price | Disc | Stock | Moderation | Active | Score | Selection Reason |
|:---:|:---:|:---|:---|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---|
| 1 | **817** | Lumina Pro Slim Ultrabook | Electronics (1) | Zam Zam Electronics (148) | $50,031.51 | $5.00 | **100.0%** | 21 | APPROVED | True | N/A | Active promotional offer (offer ID 4) |
| 2 | **451** | Bed | Home & Living (3) | Zam Zam Electronics (148) | $999.00 | $99.00 | **90.1%** | 26 | APPROVED | True | N/A | Active promotional offer (offer ID 3) |
| 3 | **6** | Jacket | Fashion (2) | Blue Lagoon (2) | **$99.00** | **$699.00** | **-606.1%** | 56 | APPROVED | True | N/A | **DATA ANOMALY:** Offer original price was $799, but product base is $99 |
| 4 | **1045** | Nordic Classic Waterproof Trench Coat | Fashion (2) | Zam Zam Electronics (148) | $678.87 | $600.00 | **11.6%** | 20 | APPROVED | True | N/A | Active promotional offer (offer ID 7) |
| 5 | **46** | Iphone 16 Pro | Electronics (1) | Zam Zam Electronics (148) | $55,799.00 | $50,000.00 | **10.4%** | 46 | APPROVED | True | N/A | Active promotional offer (offer ID 8) |
| 6 | **4073** | laptop | Electronics (1) | Zam Zam Electronics (148) | $100,000.00 | $90,500.00 | **9.5%** | 21 | APPROVED | True | N/A | Active promotional offer (offer ID 5, < 10% discount) |

---

### 2.3 Featured Products (8 Products)
- **Endpoint:** `GET /api/homepage` (`section_key == "featured"`) & `GET /api/homepage/rankings/featured`
- **Frontend Target:** `src/components/home/FeaturedProductsSection.tsx`
- **Cache Table:** `homepage_rankings_cache` (`section_key == "featured"`, Version 1)
- **Algorithm:** Multi-signal Bayesian quality formula with round-robin category interleaving.

| # | ID | Product Name | Category | Seller | Base Price | Sale Price | Disc | Stock | Moderation | Active | Score | Selection Reason |
|:---:|:---:|:---|:---|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---|
| 1 | **3034** | Audit Mechanical Keyboard Pro 946551 | Electronics (1) | Audit Boutique 946551 (3356) | $179.99 | None | None | 9 | APPROVED | True | 0.5580 | Top Bayesian rating + high conversion efficiency |
| 2 | **1141** | Solstice Vintage Titanium Aviator Sunglasses | Fashion (2) | Blue Lagoon (2) | $109.99 | None | None | 46 | APPROVED | True | 0.5406 | Interleaved Fashion candidate: high seller trust |
| 3 | **1767** | Curator Archival Studio Glass Soliflore Vase | Artisan Crafts (53) | Shop Approved 66b707 (425) | $129.99 | None | None | 33 | APPROVED | True | 0.5282 | Interleaved Artisan Crafts candidate: verified sales |
| 4 | **1273** | Earthy Organic Fluted Glass Pendant Light | Home & Living (3) | Zam Zam Electronics (148) | $116.11 | None | None | 19 | APPROVED | True | 0.5327 | Interleaved Home & Living candidate: high review rating |
| 5 | **5400** | Beta Noise Cancelling Headphones | High-End Audio (52) | Beta Boutique (7134) | $149.99 | None | None | 15 | APPROVED | True | 0.5445 | Interleaved High-End Audio candidate: verified sales |
| 6 | **1766** | Epoch Signed Studio Glass Soliflore Vase | Artisan Crafts (53) | Shop Approve 917cb2 (409) | $120.55 | None | None | 22 | APPROVED | True | 0.5282 | Round-robin pass 2 Artisan Crafts |
| 7 | **1368** | Nordic Timeless Minimalist Wall Clock | Home & Living (3) | MarketHub Admin's Boutique (1) | $29.99 | None | None | 34 | APPROVED | True | 0.5311 | Round-robin pass 2 Home & Living |
| 8 | **1712** | Heritage Archival Cast Brass Sculptural Figurine | Art & Collectibles (5) | Hesinberg (3) | $143.88 | None | None | 36 | APPROVED | True | 0.5286 | Interleaved Art & Collectibles candidate |

---

### 2.4 New Arrivals (8 Products)
- **Endpoint:** `GET /api/homepage` (`section_key == "new_arrivals"`)
- **Frontend Target:** `src/components/home/NewArrivalsSection.tsx`
- **Source:** Direct database query ordered by `created_at DESC, id DESC`.

| # | ID | Product Name | Category | Seller | Base Price | Sale Price | Disc | Stock | Moderation | Active | Created At | Selection Reason |
|:---:|:---:|:---|:---|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---|:---|
| 1 | **5530** | Water Bottle | Kitchen & Dining (1198) | Zam Zam Electronics (148) | $20.00 | None | None | 15 | APPROVED | True | 2026-11-23 18:28:34 | Most recently created catalog product |
| 2 | **5400** | Beta Noise Cancelling Headphones | High-End Audio (52) | Beta Boutique (7134) | $149.99 | None | None | 15 | APPROVED | True | 2026-11-16 12:58:01 | Created chronologically #2 |
| 3 | **5399** | Alpha Mechanical Keyboard | Electronics (1) | Alpha Emporium (7133) | $79.99 | None | None | 25 | APPROVED | True | 2026-11-16 12:58:01 | Created chronologically #3 |
| 4 | **4073** | laptop | Electronics (1) | Zam Zam Electronics (148) | $100,000.00 | $90,500.00 | 9.5% | 21 | APPROVED | True | 2026-11-12 17:54:51 | Created chronologically #4 |
| 5 | **3034** | Audit Mechanical Keyboard Pro 946551 | Electronics (1) | Audit Boutique 946551 (3356) | $179.99 | None | None | 9 | APPROVED | True | 2026-11-06 11:59:11 | Created chronologically #5 |
| 6 | **2789** | Minimalist Ceramic Vase | Artisan Crafts (53) | Solaris Ceramics (2957) | $120.00 | None | None | 5 | APPROVED | True | 2026-11-05 12:52:36 | Created chronologically #6 |
| 7 | **1873** | Walnut Cutting Board | Kitchen & Dining (1198) | Atelier Woodworks (1137) | $75.00 | None | None | 8 | APPROVED | True | 2026-11-03 12:46:59 | Created chronologically #7 |
| 8 | **1857** | Studio Wireless Pro ANC Headphones | High-End Audio (52) | Acoustic Lab Store (1100) | $14,999.00 | None | None | 45 | APPROVED | True | 2026-11-03 11:50:41 | Created chronologically #8 |

---

### 2.5 Popular Picks (8 Products)
- **Endpoint:** `GET /api/homepage` (`section_key == "popular"`) & `GET /api/homepage/rankings/popular`
- **Frontend Target:** `src/components/home/PopularPicksSection.tsx`
- **Cache Table:** `homepage_rankings_cache` (`section_key == "popular"`, Version 1)
- **Algorithm:** Net verified sales volume over 90 days with Bayesian return penalties and rating dampening.

| # | ID | Product Name | Category | Seller | Base Price | Sale Price | Disc | Stock | Moderation | Active | Score | Selection Reason |
|:---:|:---:|:---|:---|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---|
| 1 | **45** | Iphone 15 Pro | Electronics (1) | Zam Zam Electronics (148) | $40,699.00 | None | None | 54 | APPROVED | True | 8.9438 | Highest net verified order volume |
| 2 | **451** | Bed | Home & Living (3) | Zam Zam Electronics (148) | $999.00 | $99.00 | 90.1% | 26 | APPROVED | True | 7.0000 | 2nd highest net sales volume (**OVERLAPS WITH DEALS**) |
| 3 | **1857** | Studio Wireless Pro ANC Headphones | High-End Audio (52) | Acoustic Lab Store (1100) | $14,999.00 | None | None | 45 | APPROVED | True | 6.4657 | High distinct buyer ratio |
| 4 | **5399** | Alpha Mechanical Keyboard | Electronics (1) | Alpha Emporium (7133) | $79.99 | None | None | 25 | APPROVED | True | 3.0000 | Verified orders in 90d window |
| 5 | **2789** | Minimalist Ceramic Vase | Artisan Crafts (53) | Solaris Ceramics (2957) | $120.00 | None | None | 5 | APPROVED | True | 3.0000 | Verified orders in 90d window |
| 6 | **931** | Kromium Carbon Power Bank | Electronics (1) | Zam Zam Electronics (148) | $50,001.27 | None | None | 29 | APPROVED | True | 3.0000 | Verified orders in 90d window |
| 7 | **47** | Iphone 17 Pro | Electronics (1) | Zam Zam Electronics (148) | $50,899.00 | None | None | 44 | APPROVED | True | 3.0000 | Verified orders in 90d window |
| 8 | **46** | Iphone 16 Pro | Electronics (1) | Zam Zam Electronics (148) | $55,799.00 | $50,000.00 | 10.4% | 46 | APPROVED | True | 3.0000 | Verified orders in 90d window (**OVERLAPS WITH DEALS**) |

---

## 3. Section Selection Logic & Formulas

### 3.1 Trending Now
- **Location:** `backend/app/services/trending_engine_service.py` & `backend/app/services/homepage_service.py:270-368`
- **Formulas:**
  $$\text{Composite Trend Score} = 0.40 \cdot \text{DemandScore} + 0.30 \cdot \text{GrowthRate} + 0.15 \cdot \text{Confidence} + 0.15 \cdot \text{ContextRelevance}$$
- **Diversity Rules:** Progressive 3-pass relaxation:
  - *Pass 1:* Strict category cap $\le 3$, seller cap $\le 2$.
  - *Pass 2:* Relax seller cap if count $< 10$, preserve category cap $\le 3$.
  - *Pass 3:* Relax category cap if candidate pool has $< 10$ items across categories.

### 3.2 Deals of the Day
- **Location:** `backend/app/services/offer_service.py:354-490`
- **Logic:** Queries `seller_offers` where `status IN ('ACTIVE', 'APPROVED', 'SCHEDULED')` and `start_date <= now <= end_date`.
- **Sorting:** Sorted by `discount_desc` (calculated as $\frac{\text{original\_price} - \text{offer\_price}}{\text{original\_price}}$).
- **Diversity Logic:** Enforces maximum 2 items per seller; however, if total matching offers are fewer than `limit` (6), lines 479–487 backfill remaining slots from the same seller.

### 3.3 Featured Products
- **Location:** `backend/app/services/ranking_service.py:532-680`
- **Formula:**
  $$\text{Featured Score} = 0.35 \cdot B_R + 0.20 \cdot V_S + 0.15 \cdot S_Q + 0.15 \cdot R_S + 0.10 \cdot V_P + 0.05 \cdot R_B$$
- **Category Interleaving:** Groups ranked candidates by `category_id` and performs round-robin interleaving to prevent category monopolies.
- **Exclusion:** Deduplicates against `deals_pids | trending_pids | popular_pids`.

### 3.4 New Arrivals
- **Location:** `backend/app/services/homepage_service.py:399-408`
- **Logic:** Queries `products` filtered by `public_product_filters()` (active, approved, in-stock), ordered strictly by `created_at DESC, id DESC`, limited to 8 items.

### 3.5 Popular Picks
- **Location:** `backend/app/services/ranking_service.py:338-420`
- **Formula:**
  $$\text{Popular Score} = \left(\text{NetUnits} \cdot 1.0 + \text{DistinctBuyers} \cdot 2.0 + \text{RepeatBuyers} \cdot 3.0\right) \cdot \text{ReturnPenalty} + \left(\text{AvgRating} \cdot \ln(1 + \text{ReviewCount})\right)$$
  $$\text{ReturnPenalty} = \max\left(0.1, 1.0 - 2.0 \cdot \frac{\text{ReturnedUnits}}{\max(\text{TotalUnits}, 1)}\right)$$
- **Exclusion Flaw:** In `ranking_service.py:889`, `popular_ranked` excludes `trending_pids` only. It does **not** exclude `deals_pids`.

---

## 4. Cross-Section Duplicate Overlap Matrix

A complete 5-way set intersection was computed across all 5 active product sections:

```
                  Trending (10)   Deals (6)   Featured (8)   Popular (8)   New Arrivals (8)
Trending (10)          --             0            0              0               1 [5530]
Deals (6)               0            --            0              2 [451, 46]     1 [4073]
Featured (8)            0             0           --              0               2 [5400, 3034]
Popular (8)             0             2 [451, 46]  0             --               3 [1857, 2789, 5399]
New Arrivals (8)        1 [5530]      1 [4073]     2 [5400, 3034] 3 [1857, 2789, 5399]  --
```

### 4.1 Detailed Breakdown of Overlaps

1. **Deals $\cap$ Popular Overlap (2 Products – UNEXPECTED DEFECT):**
   - **Product ID 451 ("Bed"):** Displayed as Deal #2 (90.1% discount) AND Popular Pick #2 (Score: 7.000).
   - **Product ID 46 ("Iphone 16 Pro"):** Displayed as Deal #5 (10.4% discount) AND Popular Pick #8 (Score: 3.000).
   - *Impact:* The buyer sees the exact same products repeated in two sections separated by only two intervening blocks.
   - *Root Cause:* In `backend/app/services/ranking_service.py:889`:
     ```python
     # Line 889:
     popular_ranked = calculate_popular_scores(
         db,
         now=now,
         limit=30,
         excluded_product_ids=trending_pids,  # BUG: Missing 'deals_pids | trending_pids'
     )
     ```
     Because Deals product IDs were not passed into `excluded_product_ids`, any product on sale with high sales volume leaks into Popular Picks.

2. **Trending, Featured, and Popular (0 Overlap – AS DESIGNED):**
   - Trending $\cap$ Featured = **0**
   - Trending $\cap$ Popular = **0**
   - Featured $\cap$ Popular = **0**
   - Featured $\cap$ Deals = **0**
   - Trending $\cap$ Deals = **0**

3. **New Arrivals Overlap (7 Products – BY DESIGN):**
   - New Arrivals is purely catalog chronological (`created_at DESC`) and deliberately displays newly added products regardless of their ranking status in other sections.

---

## 5. Diversity Audit

| Section | Max Items per Category | Dominant Category | Max Items per Seller | Dominant Seller | Diversity Status |
|:---|:---:|:---|:---:|:---|:---:|
| **Trending Now** | 3 | Fashion (3), Home & Living (3) | 1 | 10 distinct sellers | **COMPLIANT** ($\le 3$ cat, $\le 2$ seller) |
| **Featured Products** | 2 | Artisan Crafts (2), Home (2) | 1 | 8 distinct sellers | **COMPLIANT** ($\le 3$ cat, $\le 2$ seller) |
| **Deals of the Day** | 3 | Electronics (3), Fashion (2) | **5** | Zam Zam Electronics (5 / 6) | **RELAXED** (Seller pool exhausted) |
| **New Arrivals** | 3 | Electronics (3), Audio (2) | 2 | Zam Zam Electronics (2 / 8) | **COMPLIANT** |
| **Popular Picks** | **5** | Electronics (5 / 8) | **5** | Zam Zam Electronics (5 / 8) | **NON-COMPLIANT** (No diversity capping) |

### Key Observation on Popular Picks:
Unlike Trending Now and Featured Products, `calculate_popular_scores()` does not implement category interleaving or seller throttling. As a result:
- Category **Electronics (ID 1)** occupies **62.5% (5/8)** of the section (IDs: 45, 5399, 931, 47, 46).
- Seller **Zam Zam Electronics (ID 148)** occupies **62.5% (5/8)** of the section (IDs: 45, 451, 931, 47, 46).

---

## 6. Product Eligibility & Data Integrity Audit

| Audit Check | Status | Details |
|:---|:---:|:---|
| **Out-of-Stock Products** | **PASS** | 0 out-of-stock items displayed. Minimum stock across all displayed items is 5 units (Product 2789). |
| **Inactive Products** | **PASS** | 0 inactive items displayed. All 31 products have `is_active = True`. |
| **Unapproved Products** | **PASS** | 0 unapproved items displayed. All 31 products have `moderation_status = 'APPROVED'`. |
| **Missing Images** | **PASS** | All 31 products have valid `image_url` or `images` JSON arrays. |
| **Pricing Integrity** | **FAIL** | **Product ID 6 ("Jacket")** in Deals has `base_price = $99.00` and `sale_price = $699.00` (-606.1% discount). The promotional offer price exceeds the catalog base price. |
| **Discount Threshold** | **PARTIAL** | **Product ID 4073 ("laptop")** has a **9.5% discount**, below the intended 10% threshold, because `min_discount` was not passed in `homepage_service.py:371`. |

---

## 7. Cache vs Database vs API Consistency

1. **`GET /api/homepage` vs Database Tables:**
   - Precomputed `trending_now_cache` holds 30 rows. The top 10 eligible, diversity-compliant rows are selected and served in `trending` in exact ranking order.
   - Precomputed `homepage_rankings_cache` holds 90 rows (30 per section). The top 8 eligible rows are served in `featured` and `popular` respectively.
2. **`GET /api/homepage` vs Individual Ranking Endpoints:**
   - `GET /api/homepage/rankings/trending` top 10 IDs: `[5530, 1732, 1337, 1334, 1333, 1135, 541, 1123, 1787, 1759]` $\equiv$ `/api/homepage` `trending` IDs (**100% Match**).
   - `GET /api/homepage/rankings/popular` top 8 IDs: `[45, 451, 1857, 5399, 2789, 931, 47, 46]` $\equiv$ `/api/homepage` `popular` IDs (**100% Match**).
   - `GET /api/homepage/rankings/featured` top 8 IDs: `[3034, 1141, 1767, 1273, 5400, 1766, 1368, 1712]` $\equiv$ `/api/homepage` `featured` IDs (**100% Match**).
3. **Frontend Rendering Consistency:**
   - `TrendingSection.tsx` consumes `products.slice(0, 10)` $\to$ Renders all 10 items.
   - `DealsSection.tsx` consumes `products.slice(0, 8)` $\to$ Renders all 6 returned items.
   - `FeaturedProductsSection.tsx` consumes `products` $\to$ Renders all 8 items.
   - `NewArrivalsSection.tsx` consumes `products` $\to$ Renders all 8 items.
   - `PopularPicksSection.tsx` consumes `products.slice(0, 8)` $\to$ Renders all 8 items.

---

## 8. Discrepancies Against the 26 November Implementation Report

| Report Claim (26 Nov 2026) | Live Observation | Verification Status | Explanation |
|:---|:---|:---:|:---|
| *"Zero overlap across Deals, Trending, Popular, and Featured"* | **Overlaps found between Deals and Popular (2 items)** | **DISCREPANCY** | Product 451 and Product 46 appear in both Deals and Popular. `calculate_popular_scores` did not exclude `deals_pids`. |
| *"Seller cap <= 2 across all recommendation pools"* | Zam Zam Electronics has 5 products in Deals and 5 products in Popular | **DISCREPANCY** | Deals relaxed seller cap due to candidate scarcity. Popular has no seller cap logic implemented. |
| *"Category cap <= 3 across all recommendation pools"* | Electronics has 5 products in Popular Picks | **DISCREPANCY** | Popular Picks ranks purely by raw sales score without category capping. |
| *"Minimum 10% discount in Deals of the Day"* | Product 4073 has a 9.5% discount; Product 6 has a -606.1% discount | **DISCREPANCY** | `min_discount=10.0` was omitted in `homepage_service.py:371`. Product 6 has conflicting base vs offer prices. |
| *"Trending cache synchronization verified"* | Top 10 product IDs identical between `/api/homepage` and individual ranking endpoints | **VERIFIED** | Implementation matches report perfectly. |
| *"Stock attrition backfill fetches 30 to guarantee 10 valid items"* | 30 candidates fetched from cache; exactly 10 in-stock, approved items served | **VERIFIED** | Implementation matches report perfectly. |

---

## 9. Final Section-by-Section Verdict

| Homepage Section | Verdict | Primary Justification |
|:---|:---:|:---|
| **Shop by Category** | **PASS** | 8 active departments dynamically served with live cached product counts. |
| **Trending Now** | **PASS** | 10 valid products, perfectly synchronized with ranking cache, compliant with category ($\le 3$) and seller ($\le 1$) diversity. |
| **Deals of the Day** | **PARTIAL** | Functional and populated, but suffers from Product 6 price anomaly (-606.1%), Product 4073 discount violation (9.5% < 10%), and seller concentration (Zam Zam Electronics has 5/6 items). |
| **Featured Products** | **PASS** | 8 curated products, zero cross-section duplicates, compliant with category ($\le 2$) and seller ($\le 1$) diversity. |
| **New Arrivals** | **PASS** | 8 freshest products ordered chronologically by `created_at DESC`. Non-exclusion from other sections is by design. |
| **Popular Picks** | **PARTIAL** | Net sales ranking works, but leaks 2 duplicate products from Deals of the Day (451 and 46) and lacks category/seller diversity capping (62.5% Electronics, 62.5% Zam Zam Electronics). |

---

## 10. Recommendations (Non-Destructive Guidance)

1. **Fix Deals $\to$ Popular Deduplication:**
   - In `backend/app/services/ranking_service.py:889`, pass `excluded_product_ids = deals_pids | trending_pids` into `calculate_popular_scores()`. This will immediately prevent Product 451 and Product 46 from repeating across Deals and Popular Picks.
2. **Correct Pricing Anomaly on Product 6:**
   - Synchronize Product 6 (`Jacket`): either update `products.price` from $99.00 to $799.00, or update `seller_offers` offer price to a value below $99.00.
3. **Pass `min_discount=10.0` to Homepage Deals:**
   - In `backend/app/services/homepage_service.py:371`, call `get_eligible_deals(db, limit=limit, enforce_diversity=True, min_discount=10.0)`.
4. **Introduce Diversity Capping to Popular Picks:**
   - Add category ($\le 3$) and seller ($\le 2$) diversity filtering to `calculate_popular_scores()` to prevent single-merchant / single-department dominance.
