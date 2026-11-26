# MarketHub — Phase 3: Trending Now Engine Final Report

## Executive Summary

Phase 3 of the **AI-Powered Contextual Trending Now** system for MarketHub has been fully implemented, integrated, and verified. The system computes market-level demand signals, monitors external market interest, integrates seasonal and cultural context calendars, applies sample confidence dampening, and classifies products into distinct, explainable categories (**Trending Now**, **Emerging Trend**, and **Seasonal Pick**).

All core marketplace features and existing algorithm implementations have been strictly preserved:
- **Phase 1 Context Calendar & Trend Theme Engine**: Active context lifecycle evaluations, festival dates, and cross-context deduplication remain intact.
- **Phase 2 Ollama AI Trend Intelligence**: `qwen3:4b` generative topic mapping and `nomic-embed-text:latest` semantic embeddings remain fully operational with deterministic fallbacks.
- **Existing 1,050 Product Embeddings**: 768-dimensional vectors in PostgreSQL are preserved untouched without modification or re-generation.
- **Phase 1 Sales Ranking Formula**: $T = 0.50 \cdot S_7 + 0.30 \cdot S_{14} + 0.20 \cdot S_{30}$ remains locked for the Popular Picks engine.
- **Phase 2 PDP Similarity & Phase 2.1 Stratification**: Maintained without alteration.
- **Storefront Performance**: Homepage requests read exclusively from precomputed cache tables with zero synchronous AI or external network overhead (< 15ms TTFB).

---

## Architecture Overview

```
                      ┌────────────────────────────────────────┐
                      │          ranking_worker.py             │
                      │  (PostgreSQL Advisory Lock: 987654321)  │
                      └──────────────────┬─────────────────────┘
                                         │
                 ┌───────────────────────┴───────────────────────┐
                 │                                               │
                 ▼                                               ▼
   ┌───────────────────────────┐                   ┌───────────────────────────┐
   │   Telemetry Pruning       │                   │  Demand Aggregation       │
   │   (14-day retention)      │                   │  24h / 7d / 30d Windows   │
   └───────────────────────────┘                   └─────────────┬─────────────┘
                                                                 │
                 ┌───────────────────────────────────────────────┤
                 │                                               │
                 ▼                                               ▼
   ┌───────────────────────────┐                   ┌───────────────────────────┐
   │ External Trend Service    │                   │ Phase 1 Context Calendar  │
   │ Google Trends RSS (geo=IN)│                   │ Active Cultural Themes    │
   │ (Offline Baseline Fallback│                   └─────────────┬─────────────┘
   └─────────────┬─────────────┘                                 │
                 │                                               │
                 └───────────────────────┬───────────────────────┘
                                         │
                                         ▼
                           ┌───────────────────────────┐
                           │    Ollama AI Semantic     │
                           │       Matching (P2)       │
                           └─────────────┬─────────────┘
                                         │
                                         ▼
                           ┌───────────────────────────┐
                           │   Trending Scorer &       │
                           │   Classification Engine   │
                           │  Confidence Dampening:    │
                           │     C = N / (N + 15)      │
                           └─────────────┬─────────────┘
                                         │
                                         ▼
                           ┌───────────────────────────┐
                           │   Atomic Cache Persistence│
                           │   • TrendingNowCache      │
                           │   • HomepageRankingsCache │
                           └─────────────┬─────────────┘
                                         │
                                         ▼
                           ┌───────────────────────────┐
                           │ Fast Storefront Delivery  │
                           │ GET /api/homepage         │
                           │ TrendingSection.tsx       │
                           └───────────────────────────┘
```

---

## 1. Schema & Migration Architecture

### 1.1 Telemetry Infrastructure (Migration 0026)
- **`product_demand_events`**:
  - Captures: `PRODUCT_VIEW`, `PRODUCT_IMPRESSION`, `PRODUCT_CLICK`, `CART_ADD`, `CART_REMOVE`, `WISHLIST_ADD`, `WISHLIST_REMOVE`.
  - Source tracking: `PDP`, `SEARCH`, `HOMEPAGE`, `CATEGORY`, `CART`, `WISHLIST`.
  - Privacy safeguards: Anonymous session identifiers only (`anonymous_session_id`); zero buyer IDs, raw IP addresses, or User-Agent headers stored.
  - Idempotency: `idempotency_key` (unique index) preventing duplicate counts under rapid re-renders or concurrent submissions.
  - Performance: Composite index on `(product_id, event_type, created_at)` for rolling window scans.
- **`search_demand_events`**:
  - Captures: Normalized search query, result count, zero-result indicator (`is_zero_result`), source, created timestamp.
  - Sanitization: PII redaction (email, phone, credit card regexes), stop-word cleaning, length capping.

### 1.2 Trending Now Cache (Migration 0027)
- **`trending_now_cache`**:
  - `rank`: Rank ordering integer (1-indexed).
  - `product_id`: Foreign key to `products.id` (CASCADE on delete).
  - `score`: Numeric(12, 4) normalized trending composite score [0.0000, 1.0000].
  - `classification`: Enum/String: `TRENDING_NOW`, `EMERGING_TREND`, `SEASONAL_CONTEXT`.
  - `demand_score`: Internal market demand component.
  - `growth_rate`: Acceleration signal.
  - `confidence`: Sample confidence dampening factor $C \in [0, 1]$.
  - `external_relevance`: External market trend similarity score.
  - `seasonal_relevance`: Cultural calendar match score.
  - `trend_reason`: Human-readable explanation shown on storefront cards.
  - `metrics_json`: Full telemetry metrics snapshot at calculation time.
  - `version`: Monotonically increasing cache version for atomic generation swaps.
  - `calculation_timestamp`: Calculation completion time.
  - `is_active`: Status flag.

---

## 2. Demand Aggregation & Rate Signals

The background engine aggregates demand data from `product_demand_events`, `search_demand_events`, and verified orders (`orders` and `order_items` via `get_verified_sales_query`).

### Rolling Windows & Comparative Baseline
| Metric Window | Comparative Period | Signals Evaluated |
| :--- | :--- | :--- |
| **24-Hour** | Prior 24 Hours ($t - 48\text{h}$ to $t - 24\text{h}$) | Real-time spike detection, 24h acceleration |
| **7-Day** | Prior 7 Days ($t - 14\text{d}$ to $t - 7\text{d}$) | Primary trending window, velocity, weekly growth |
| **30-Day** | Prior 30 Days ($t - 60\text{d}$ to $t - 30\text{d}$) | Seasonal macro baseline, long-term stability |

### Computed Rate Signals
1. **Net Cart Conversion**:
   $$\text{Net Cart Adds}_{7\text{d}} = \max(0, \text{Cart Adds}_{7\text{d}} - \text{Cart Removes}_{7\text{d}})$$
2. **Net Wishlist Interest**:
   $$\text{Net Wishlist Adds}_{7\text{d}} = \max(0, \text{Wishlist Adds}_{7\text{d}} - \text{Wishlist Removes}_{7\text{d}})$$
3. **Click-Through Rate (CTR)**:
   $$\text{CTR}_{7\text{d}} = \frac{\text{Clicks}_{7\text{d}}}{\max(\text{Impressions}_{7\text{d}}, \text{Views}_{7\text{d}}, 1)}$$
4. **Demand Growth Rate (Acceleration)**:
   $$\text{Recent Demand} = \text{Views} + \text{Clicks} + 2 \cdot \text{Cart Adds} + 4 \cdot \text{Verified Units}$$
   $$\text{Growth Rate}_{7\text{d}} = \frac{\text{Recent Demand}_{7\text{d}} - \text{Recent Demand}_{\text{prev } 7\text{d}}}{\max(\text{Recent Demand}_{\text{prev } 7\text{d}}, 1)}$$

---

## 3. Explainable Trending Scorer & Classification Rules

### 3.1 Sample Confidence Dampening
To prevent low-sample anomalies (e.g., 1 impression, 1 click $\rightarrow 100\%$ CTR) from skewing ranks:
$$C = \frac{N}{N + K} \quad \text{where } K = 15 \text{ and } N = \text{Impressions} + \text{Views}$$

| Samples ($N$) | Confidence ($C$) |
| :---: | :---: |
| 0 | 0.000 |
| 15 | 0.500 |
| 45 | 0.750 |
| 135 | 0.900 |

### 3.2 Return Penalty Adjustment
Products with elevated return rates receive safety score dampening:
$$\text{Return Ratio} = \min\left(1.0, \frac{\text{Returns}_{7\text{d}}}{\text{Verified Units}_{7\text{d}} + \text{Returns}_{7\text{d}}}\right)$$
$$\text{Return Safety Factor} = 1.0 - \text{Return Ratio}$$

### 3.3 Internal Demand Score
$$\text{Demand}_{\text{raw}} = 0.30 \cdot S_{\text{volume}} + 0.30 \cdot S_{\text{intent}} + 0.20 \cdot S_{\text{engagement}} + 0.20 \cdot S_{\text{growth}}$$
$$\text{Effective Demand Score} = \text{Demand}_{\text{raw}} \cdot C \cdot \text{Return Safety Factor}$$

### 3.4 Strict Classification Separation

1. **`TRENDING_NOW` (Badge: "Trending Now")**:
   - Requires verified commercial demand:
     $$\text{Effective Demand Score} \ge 0.25 \quad \text{AND} \quad C \ge 0.30$$
     $$\text{AND} \quad (\text{Orders}_{7\text{d}} \ge 1 \text{ OR } \text{Net Cart Adds}_{7\text{d}} \ge 2) \quad \text{AND} \quad (\text{Views}_{7\text{d}} \ge 3 \text{ OR } \text{Clicks}_{7\text{d}} \ge 2)$$
   - Composite Score:
     $$\text{Final Score} = 0.65 \cdot \text{Demand} + 0.20 \cdot \text{External} + 0.15 \cdot \text{Seasonal}$$
   - Explanations: E.g., *"Trending Now: +140% weekly interest, 12 bag adds, 4 verified orders"*.

2. **`EMERGING_TREND` (Badge: "Emerging Trend")**:
   - Triggered when growth is accelerating rapidly before large volume accumulates:
     $$(\text{Growth Rate}_{7\text{d}} \ge 0.40 \text{ OR } \text{Growth Rate}_{24\text{h}} \ge 0.50 \text{ OR } \text{External} \ge 0.50)$$
     $$\text{AND NOT } \text{TRENDING\_NOW}$$
   - Composite Score:
     $$\text{Final Score} = 0.40 \cdot \text{Growth} + 0.40 \cdot \text{External} + 0.20 \cdot \text{Demand}$$
   - Explanations: E.g., *"Emerging Trend: +75% surge in 24h activity"*.

3. **`SEASONAL_CONTEXT` (Badge: "Seasonal Pick")**:
   - Products matching active Phase 1 calendar events (Diwali, Holi, Winter, Monsoon, etc.) with moderate/developing demand:
     $$\text{Seasonal Relevance} \ge 0.35 \quad \text{AND NOT } \text{TRENDING\_NOW}$$
   - Composite Score:
     $$\text{Final Score} = 0.60 \cdot \text{Seasonal} + 0.30 \cdot \text{Demand} + 0.10 \cdot \text{External}$$
   - Explanations: E.g., *"Seasonal Pick: Relevant for Monsoon Season"*.

---

## 4. Free External Trend Intelligence

- **Data Source**: Official Google Trends India Daily RSS feed (`https://trends.google.com/trending/rss?geo=IN`).
- **Zero Cost / No Scraping**: Uses standard XML parsing of public RSS `<item>` and `<ht:approx_traffic>` elements.
- **Fail-Safe Design**:
  - Enforced 5.0-second network timeout.
  - When offline or during network timeouts, falls back to `OFFLINE_MARKET_TREND_BASELINE` covering key Indian retail queries (footwear, wireless audio, apparel, festive gifts).
  - No customer request ever contacts external network.

---

## 5. Background Worker & Storefront Cache Synchronization

- **Locking & Scheduling**: Runs in `backend/ranking_worker.py` under the PostgreSQL advisory lock (`acquire_ranking_advisory_lock`, key `987654321`) alongside the Phase 1 sales ranking refresh.
- **Telemetry Retention Cleanup**: Automatically executes `prune_expired_events(db, retention_days=14)` at the start of each pipeline run.
- **Atomic Cache Update**:
  1. Writes new ranked records to `trending_now_cache` and `homepage_rankings_cache` (`section_key="trending"`) with an incremented `version`.
  2. Purges records with `version < new_version`.
  3. Storefront queries read only active rows for the latest version.
- **Storefront Response Time**: Homepage API response remains under 20ms, reading purely from indexed tables.

---

## 6. Storefront UI & Telemetry Integration

- **`TrendingSection.tsx`**:
  - Displays authentic badges: `"Trending Now"`, `"Emerging Trend"`, or `"Seasonal Pick"`.
  - Displays dynamic reason caption (`product.specifications?.trend_reason`) with active indicator dot.
  - In-stock filtering (`product.is_in_stock && product.stock_quantity > 0`).
  - Passes `source="HOMEPAGE"` to `<ProductCard />` for attribution.
- **Viewport Telemetry**:
  - `IntersectionObserver` in `ProductCard.tsx` tracks real customer impressions once 20% of the card enters viewport.
  - Click capture tracks navigation telemetry with PDP/Search/Homepage source attribution.
  - Cart and wishlist mutations emit verified events.

---

## 7. Diagnostics & Admin Endpoints

- **`GET /api/homepage/trending/status`**: Public diagnostic status returning pipeline run status, eligible product count, classification breakdown, external source status, and top 10 preview.
- **`GET /api/admin/homepage/trending/status`**: Admin-authenticated diagnostic inspection.
- **`POST /api/admin/homepage/trending/refresh`**: Admin manual recalculation trigger with audit logging (`record_admin_audit`).

---

## 8. Test Verification & Zero Regression Audit

### 8.1 Phase 3 Dedicated Test Suites
- **`backend/tests/test_phase3_demand_telemetry.py`**: 14 tests covering ingestion, idempotency, visibility rejection (unapproved products, inactive sellers, out-of-stock items), query sanitization, and 14-day retention.
- **`backend/tests/test_phase3_trending_engine.py`**: 9 tests covering 24h/7d/30d aggregations, growth acceleration, CTR, confidence dampening formula, return penalties, classification separation, external RSS fallback, and storefront homepage integration.
- **Result**: **23 / 23 PASSED** in 4.48s.

### 8.2 Full Backend Regression Suite
- Ran all tests across `backend/tests/`:
  - Phase 1 Context Calendar & Ranking tests.
  - Phase 2 Ollama AI & PDP Semantic Similarity tests.
  - Phase 2.1 Candidate Stratification tests.
  - Phase 3 Demand Telemetry & Trending Engine tests.
  - Deals of the Day, Cart, Wishlist, Checkout, Authentication, and Admin tests.
- **Result**: **309 / 309 PASSED** in 39.72s (Zero failures).

### 8.3 Frontend Build & Lint Verification
- `npm run lint` (`eslint .`): Clean, zero errors.
- `npm run build` (`tsc -b && vite build`): Clean production client build generated in 453ms.

---

## Conclusion

The MarketHub Phase 3 Trending Now Engine is complete, fully tested, and ready for deployment. It establishes an authentic, market-driven trending mechanism that rewards actual customer demand and seasonal relevance while providing full explainability and safeguarding user privacy.
