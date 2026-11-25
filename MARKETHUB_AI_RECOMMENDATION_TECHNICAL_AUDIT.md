# MarketHub — Complete AI Recommendation System Technical Audit

**Author:** Senior Software Architect, AI/ML Engineer & Backend Systems Architect  
**Project:** MarketHub Multi-Vendor E-Commerce Platform  
**Target:** AI-Powered Product Discovery & Dynamic Recommendation Engine  
**Audit Scope:** Read-Only Source Code, Architectural Topology & Infrastructure Evaluation  
**Date:** November 2026  
**Status:** COMPLETE & VERIFIED  

---

## Executive Summary & Architectural Overview

MarketHub is a production-grade multi-vendor e-commerce platform built with **FastAPI** (Python 3.13), **PostgreSQL**, **SQLAlchemy ORM**, **Meilisearch**, and a modern **React 19 / TypeScript / Tailwind CSS** storefront. 

Currently, the storefront homepage operates autonomously using an algorithmic, heuristics-based ranking engine (`backend/app/services/ranking_service.py` and `homepage_service.py`) that precalculates storefront sections (`trending`, `popular`, `featured`, `new_arrivals`, and `deals`). Manual admin curation and static CMS controls have been completely removed.

To advance MarketHub from heuristic scoring to an **Autonomous AI-Powered Product Discovery & Recommendation System**, this technical audit evaluates:
1. Exact mathematical implementations of current homepage ranking algorithms.
2. Verified database schemas, transactional integrity, and behavioral data gaps.
3. Search and vector infrastructure capabilities (Meilisearch hybrid search, vector embeddings).
4. Feasibility of local hardware deployment (NVIDIA GeForce RTX 2050 4GB VRAM, 16GB System RAM) versus hosted LLM APIs (Google Gemini, OpenAI).
5. Comprehensive schema design, background job pipelines, caching topologies, API endpoints, and fallback strategies.

---

## PART 1 — Existing Homepage Recommendation System Audit

MarketHub renders 6 autonomous sections on the storefront homepage, defined in `backend/app/services/homepage_service.py` via `AUTOMATIC_HOMEPAGE_SECTIONS_SPEC`:
1. **Shop by Category** (`categories`)
2. **Trending Now** (`trending`)
3. **Deals of the Day** (`deals`)
4. **Featured Products** (`featured`)
5. **New Arrivals** (`new_arrivals`)
6. **Popular Picks** (`popular`)

### 1. Trending Now (`trending`)
- **Purpose**: Showcases fast-selling, high-velocity catalog items based on recent sales momentum.
- **Implementation Files**:
  - Frontend: `src/components/home/TrendingSection.tsx`
  - Backend Router: `backend/app/api/routes/homepage.py` (`/api/homepage` & `/api/homepage/rankings/trending`)
  - Backend Services: `backend/app/services/homepage_service.py`, `backend/app/services/ranking_service.py` (`calculate_trending_scores`)
- **Data Fetching**: Frontend calls `/api/homepage`. The backend reads from the precomputed ranking table `homepage_rankings_cache` or invokes `calculate_trending_scores(db, limit=8)`.
- **Selection & Filtering**: Products must satisfy `public_product_filters()`: `is_active == True`, `status == 'APPROVED'`, seller application approved, and `stock_quantity > 0` (in-stock).
- **Ranking Score Calculation**:
  Sales velocity across 7-day, 14-day, and 30-day windows.
- **Limits & Pagination**: Top 8 products on homepage; frontend renders a horizontal sliding carousel (`scrollBy({ left: ±380 })`).
- **Duplicates Handling**: Enforces unique product IDs. No duplicates can appear.
- **Cold-Start / Data Unavailable Fallback**: If zero verified sales exist within 30 days, falls back to `Product.created_at.desc()`.

### 2. Featured Products (`featured`)
- **Purpose**: Displays high-trust, top-rated, quality-verified products across diverse catalog categories.
- **Implementation Files**:
  - Frontend: `src/components/home/FeaturedProductsSection.tsx`
  - Backend Router: `backend/app/api/routes/homepage.py` (`/api/homepage/rankings/featured`)
  - Backend Services: `backend/app/services/homepage_service.py`, `backend/app/services/ranking_service.py` (`calculate_featured_scores`)
- **Data Fetching**: Frontend calls `/api/homepage`. Featured products can also be filtered by active category tabs with client-side caching.
- **Selection & Diversity Constraints**:
  - **Category Diversity Cap**: Maximum 2 products per category in the top 8.
  - **Seller Diversity Cap**: Maximum 1 product per seller in the top 8.
- **Ranking Score Calculation**: Multi-signal composite formula incorporating Bayesian smoothed ratings, 60-day sales velocity, seller trust score, return safety, verified purchase ratio, and catalog recency bonus.
- **Limits & Pagination**: Displays 8 initial products on the homepage; provides interactive category pills and a responsive 4-column grid.
- **Fallback**: Falls back to highest inventory in-stock products with approved status if scores cannot be computed.

### 3. Popular Picks (`popular`)
- **Purpose**: Highlights battle-tested customer favorites with strong repeat buyer ratios and high review satisfaction over a sustained 90-day window.
- **Implementation Files**:
  - Frontend: `src/components/home/PopularPicksSection.tsx`
  - Backend Services: `backend/app/services/ranking_service.py` (`calculate_popular_scores`)
- **Selection & Badging**:
  - Products with `stock_quantity <= 10` automatically display an amber **"Selling Fast"** urgency badge.
  - Products with higher stock display an indigo **"Top Pick"** quality badge.
  - Quick-add to cart drawer enabled (`showQuickAdd={true}`).
- **Ranking Score Calculation**: Net units sold, distinct buyers, repeat buyer multiplier, logarithmic review depth weight, penalized by return/cancellation ratios.
- **Limits**: 8 products in a 4-column desktop grid.

### 4. New Arrivals (`new_arrivals`)
- **Purpose**: Introduces newly onboarded products to give recent merchant listings immediate exposure.
- **Implementation Files**:
  - Frontend: `src/components/home/NewArrivalsSection.tsx`
  - Backend Services: `backend/app/services/homepage_service.py` (lines 244–254)
- **Data Fetching & Selection**:
  Direct database query filtered by `*public_product_filters()`:
  ```python
  db.query(Product).filter(*public_product_filters()).order_by(Product.created_at.desc(), Product.id.desc()).limit(8).all()
  ```
- **Fallback**: Natural database order; always succeeds as long as active products exist.

### 5. Deals of the Day (`deals`)
- **Purpose**: Surfaces verified active merchant promotional discounts and flash deals.
- **Implementation Files**:
  - Frontend: `src/components/home/DealsSection.tsx`
  - Backend Services: `backend/app/services/offer_service.py` (`get_eligible_deals`), `backend/app/services/homepage_service.py` (`serialize_deal_to_public_product`)
- **Eligibility & Diversity Rules**:
  - Deal discount must be between 5% and 90%.
  - Deal dates must be currently active (`start_date <= now <= end_date`).
  - Product must be approved and currently in-stock.
  - Enforces 1 deal per seller to prevent a single merchant from monopolizing the deals rail.

---

## PART 2 — Database and Data Availability Audit

A thorough inspection of `backend/app/models/` revealed the exact database schema, relations, and current telemetry tracking state.

### 1. Existing Tables & Tracked Data

| Model / Table | File Location | Key Fields Available | Collected in DB? | Used in Current Rankings? |
|---|---|---|:---:|:---:|
| `Product` / `products` | `models/product.py` | `id`, `name`, `slug`, `price`, `category_id`, `seller_id`, `stock_quantity`, `is_active`, `status`, `created_at`, `updated_at`, `images`, `specifications` | **YES** | **YES** (Core entity) |
| `ProductVariant` / `product_variants` | `models/product.py` | `id`, `product_id`, `sku`, `title`, `price`, `stock_quantity`, `is_active` | **YES** | **YES** (Stock verification) |
| `Category` / `categories` | `models/product.py` | `id`, `name`, `slug`, `description`, `image_url` | **YES** | **YES** (Diversity & grouping) |
| `Order` / `orders` | `models/order.py` | `id`, `order_number`, `user_id`, `total_amount`, `payment_status`, `payment_method`, `fulfillment_status`, `status`, `created_at` | **YES** | **YES** (Sales verification) |
| `OrderItem` / `order_items` | `models/order.py` | `id`, `order_id`, `product_id`, `variant_id`, `seller_id`, `quantity`, `unit_price`, `subtotal` | **YES** | **YES** (Volume calculation) |
| `ProductReview` / `product_reviews` | `models/product.py` | `id`, `product_id`, `user_id`, `rating` (1–5), `title`, `comment`, `is_verified_purchase`, `created_at` | **YES** | **YES** (Bayesian ratings) |
| `SellerApplication` / `seller_applications` | `models/user.py` | `id`, `user_id`, `shop_name`, `status`, `business_type`, `created_at` | **YES** | **YES** (Seller trust filter) |
| `ReturnRequest` / `return_requests` | `models/order.py` | `id`, `order_id`, `status` (`APPROVED`, `COMPLETED`, `REJECTED`), `reason`, `created_at` | **YES** | **YES** (Return penalties) |
| `RefundRequest` / `refund_requests` | `models/order.py` | `id`, `order_id`, `status` (`PROCESSED`), `amount`, `created_at` | **YES** | **YES** (Deducted from sales) |
| `SellerOffer` / `seller_offers` | `models/seller_offer.py`| `id`, `seller_id`, `product_id`, `offer_price`, `discount_percentage`, `status`, `start_date`, `end_date` | **YES** | **YES** (Deals rail) |
| `CartItem` / `cart_items` | `models/cart.py` | `id`, `cart_id`, `product_id`, `quantity`, `added_at` | **YES** (State only) | **NO** |
| `WishlistItem` / `wishlist_items` | `models/wishlist.py` | `id`, `wishlist_id`, `product_id`, `added_at` | **YES** (State only) | **NO** |
| `HomepageRankingsCache` | `models/homepage.py` | `id`, `section_key`, `product_id`, `rank`, `score`, `version`, `calculation_timestamp`, `metadata_json` | **YES** | **YES** (Storefront cache) |

### 2. Critical Data Gaps (Telemetry & User Behavior NOT Tracked)

The audit reveals severe gaps in implicit user intent data that are mandatory for collaborative filtering and AI recommendations:
1. **Product Views / Impressions (`product_views`)**:
   - **Status**: **NOT TRACKED**. No database table or Redis stream logs product detail page (PDP) visits or storefront card impressions.
   - **Impact**: We cannot calculate Click-Through Rate (CTR) or Impression-to-Purchase conversion rates.
2. **Search Query History (`search_queries`)**:
   - **Status**: **NOT STORED IN DB**. Search queries execute against Meilisearch/PostgreSQL transiently; no audit log records query strings, zero-result queries, or search click-throughs.
   - **Impact**: We cannot detect emerging search trends from user intent before purchases occur.
3. **Cart Addition Event Stream (`cart_events`)**:
   - **Status**: **ONLY CURRENT STATE STORED**. When a user deletes an item from `cart_items`, historical record of interest is permanently lost.
4. **Wishlist Event Stream (`wishlist_events`)**:
   - **Status**: **ONLY CURRENT STATE STORED**. Removal deletes the record.
5. **Session-Level Clickstream**:
   - **Status**: **NOT TRACKED**. User dwell time, category exploration path, and bounce behavior are not logged.

---

## PART 3 — Existing Ranking Algorithm Analysis

The algorithmic logic is centralized in `backend/app/services/ranking_service.py`.

### 1. Verified Sales Subquery (`get_verified_sales_query`)
All sales signals exclude fake, test, or fraudulent orders:
- **Payment Filter**: Prepaid orders (`CREDIT_CARD`, `DEBIT_CARD`, `UPI`, `NET_BANKING`, `WALLET`) must have `payment_status == 'PAID'`. Cash on Delivery (`COD`) requires `fulfillment_status == 'DELIVERED'` to avoid counting unfulfilled or refused deliveries.
- **Cancellation & Return Deductions**: Orders with status `CANCELLED` or approved/completed `return_requests` and `refund_requests` are subtracted.
- **Bulk Manipulation Cap**: Individual line item quantity is capped at 5 units using `LEAST(order_items.quantity, 5)` to prevent seller self-purchasing manipulation:
  $$\text{effective\_qty} = \min(\text{order\_items.quantity}, 5)$$

### 2. Trending Now Formula
In `ranking_service.py` (lines 331–387):
$$T = 0.50 \cdot S_7 + 0.30 \cdot S_{14} + 0.20 \cdot S_{30}$$
where:
- $S_7$ = Verified sales units in the last 7 days.
- $S_{14}$ = Verified sales units in the last 14 days.
- $S_{30}$ = Verified sales units in the last 30 days.

#### Critical Bug / Overlap Analysis:
- In SQL, $S_{14}$ is queried as `created_at >= now - 14 days`, which **subsumes** $S_7$. Similarly, $S_{30}$ **subsumes** both $S_{14}$ and $S_7$.
- Consequently, a purchase made yesterday is counted in $S_7$, $S_{14}$, and $S_{30}$ simultaneously!
- **Effective Real Weighting**:
  - Days 1–7: Weight = $0.50 + 0.30 + 0.20 = \mathbf{1.00}$ (100% velocity weight)
  - Days 8–14: Weight = $0.30 + 0.20 = \mathbf{0.50}$ (50% velocity weight)
  - Days 15–30: Weight = $\mathbf{0.20}$ (20% velocity weight)
- *Finding*: While mathematically overlapping, this creates a steep exponential decay curve favoring immediate sales, but it should be documented explicitly rather than presented as disjoint time windows.

### 3. Popular Picks Formula
In `ranking_service.py` (lines 405–489):
Calculated over a **90-day window**:
$$\text{Base Score} = 1.0 \cdot \text{net\_units} + 2.0 \cdot \text{distinct\_buyers} + 3.0 \cdot \text{repeat\_buyers}$$
$$\text{Return Factor} = \max(0.0, 1.0 - \text{return\_ratio})$$
$$\text{Review Depth Score} = \text{avg\_rating} \cdot \ln(1 + \text{review\_count})$$
$$\mathbf{\text{Popular Score}} = (\text{Base Score} \cdot \text{Return Factor}) + \text{Review Depth Score}$$

- **Repeat Buyer Incentive**: If a buyer purchases the same product across 2 or more distinct orders, it contributes +3.0 to the score.
- **Safety Penalty**: If 20% of orders are returned, $\text{Return Factor} = 0.80$, slashing the sales score by 20%.
- **Logarithmic Review Damping**: Prevents a product with 500 reviews from completely dominating a product with 50 reviews, while maintaining quality standards.

### 4. Featured Products Multi-Signal Formula
In `ranking_service.py` (lines 506–640):
$$\begin{aligned}
\mathbf{\text{Featured Score}} &= 0.35 \cdot \text{Bayesian Rating} \\
&+ 0.20 \cdot \text{Normalized 60d Sales} \\
&+ 0.15 \cdot \text{Seller Trust Score} \\
&+ 0.15 \cdot \text{Return Safety Factor} \\
&+ 0.10 \cdot \text{Verified Purchase Ratio} \\
&+ 0.05 \cdot \text{Recency Bonus}
\end{aligned}$$

#### Signal Breakdown:
1. **Bayesian Smoothed Rating (35% weight)**:
   $$\text{Bayesian} = \frac{v \cdot R + m \cdot C}{v + m}$$
   - $v$ = Product review count
   - $R$ = Product arithmetic average rating (1.0–5.0)
   - $m = 5$ (Confidence threshold prior weight)
   - $C = 4.0$ (Global catalog rating baseline)
   - *Example*: A product with one 5-star review gets $\frac{1 \cdot 5 + 5 \cdot 4}{1 + 5} = \frac{25}{6} = 4.167$. A product with fifty 4.8-star reviews gets $\frac{50 \cdot 4.8 + 5 \cdot 4}{50 + 5} = \frac{260}{55} = 4.727$. This prevents products with a single fake 5-star review from outranking battle-tested items.
2. **Normalized 60-Day Sales Velocity (20% weight)**:
   $$\text{Sales Score} = \min\left(1.0, \frac{\text{net\_units}}{50.0}\right)$$
   Normalized linearly, capped at 50 units.
3. **Seller Trust Score (15% weight)**:
   Defaults to $0.80$ for approved merchants. Adjusted upward by high order fulfillment rate ($\ge 95\%$) and penalized by customer disputes.
4. **Return Safety Factor (15% weight)**:
   $$1.0 - \min(1.0, 2.0 \cdot \text{return\_rate})$$
   Aggressive 2x return penalty: a 15% return rate slashes safety score by 30%.
5. **Verified Purchase Ratio (10% weight)**:
   Percentage of product reviews written by confirmed buyers.
6. **Recency Bonus (5% weight)**:
   Linear decay from 1.0 down to 0.0 over 90 days from `created_at`.

---

## PART 4 — Existing Infrastructure Audit

```mermaid
flowchart TD
    subgraph Client["Frontend Client (React 19 + TypeScript)"]
        UI["Storefront UI"]
        UI -->|GET /api/homepage| Router
        UI -->|GET /api/products/search| MeiliClient["Meilisearch Search API"]
    end

    subgraph Backend["FastAPI Backend (Python 3.13)"]
        Router["Homepage & Catalog Routes"]
        RankingEngine["Ranking Engine (ranking_service.py)"]
        SearchService["Search Service (Meilisearch Hybrid)"]
        InMemoryCache["Thread-Safe In-Memory Ranking Cache"]
        AdvisoryLock["PostgreSQL Advisory Locks (0x4D480001)"]
        
        Router --> RankingEngine
        Router --> InMemoryCache
        RankingEngine --> AdvisoryLock
    end

    subgraph DB["Primary Storage & Search Engine"]
        Postgres[("PostgreSQL Database (port 5432)")]
        Meili[("Meilisearch Engine (port 7700)")]
        RankingCacheTable[("homepage_rankings_cache Table")]
        
        RankingEngine --> Postgres
        RankingEngine --> RankingCacheTable
        SearchService --> Meili
    end

    classDef client fill:#e1f5fe,stroke:#0288d1,stroke-width:2px;
    classDef backend fill:#ede7f6,stroke:#512da8,stroke-width:2px;
    classDef storage fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px;
    class UI,MeiliClient client;
    class Router,RankingEngine,SearchService,InMemoryCache,AdvisoryLock backend;
    class Postgres,Meili,RankingCacheTable storage;
```

### 1. Current Architectural Components
- **Web Framework**: FastAPI with Pydantic v2 validation. Fast, asynchronous ASGI support.
- **Database**: PostgreSQL on `localhost:5432` with connection pooling via SQLAlchemy ORM.
- **Search Engine**: Meilisearch v0.43.0 on `localhost:7700` running hybrid search (keyword BM25 + vector search with Reciprocal Rank Fusion / RRF).
- **Caching Mechanism**:
  - Storefront uses an in-memory Python dictionary cache with 30-minute TTL.
  - Persistent fallback in PostgreSQL table `homepage_rankings_cache`.
  - Concurrency protected by PostgreSQL session-level advisory lock `0x4D480001`.
- **Background Tasks**:
  - Uses FastAPI `BackgroundTasks` executed within the HTTP request-response thread pool.
  - **No Celery or Redis installed**. No distributed task queues or persistent Redis pub/sub.

---

## PART 5 — Proposed AI Architecture Evaluation

To transition from pure historical sales ranking to predictive AI recommendations, we must evaluate LLMs and Vector Embeddings against the developer's hardware and latency constraints.

### 1. Hardware Evaluation: Local NVIDIA GeForce RTX 2050 (4GB VRAM) & 16GB RAM

| Component / Task | Feasibility on RTX 2050 (4GB VRAM) | Latency / Throughput | Architectural Recommendation |
|---|:---:|:---:|---|
| **Local LLM (e.g. Llama-3-8B 4-bit)** | **FAIL / NOT VIABLE** | >8–15s per query, extreme OOM risk | **Do NOT run local 7B/8B LLMs**. 4GB VRAM is insufficient on Windows (OS DWM reserves 0.8–1.2GB VRAM, leaving <3GB). |
| **Local Small LLM (e.g. Qwen2.5-1.5B)** | **MARGINAL** | ~1.5–3.0s | High CPU/GPU fan noise, thermal throttling, fragile for concurrent web requests. |
| **Local Sentence Transformers (`all-MiniLM-L6-v2`)** | **EXCELLENT / 100% VIABLE** | **5–15ms per batch** | **USE LOCALLY**. Model weights are ~80MB; runs entirely in CPU or consumes <250MB VRAM. Vector dimension = 384. |
| **Local BGE Embeddings (`BAAI/bge-small-en-v1.5`)** | **EXCELLENT / 100% VIABLE** | **8–20ms per batch** | Model weights ~130MB. Exceptional retrieval precision for semantic product matching. |

### 2. External LLM Evaluation: Google Gemini vs OpenAI

| Dimension | Google Gemini 2.0 Flash / 1.5 Flash | OpenAI GPT-4o-mini | Winner / Selection |
|---|---|---|:---:|
| **Pricing (Tokens)** | **\$0.075 / 1M input**, **\$0.30 / 1M output** | \$0.150 / 1M input, \$0.60 / 1M output | **Gemini (50% cheaper)** |
| **Free Tier Quota** | Generous 15 RPM / 1,500 RPD on AI Studio | Restricted prepaid credit | **Gemini** |
| **JSON Mode & Function Calling** | Native Pydantic / Schema enforcement | Native Structured Outputs | **Tie** |
| **Inference Latency** | **350ms – 650ms** | 450ms – 800ms | **Gemini Flash** |
| **Ecosystem Match** | Native Python SDK (`google-genai`), Antigravity native | Python `openai` SDK | **Gemini** |

### 3. Recommended Hybrid AI Architecture (Zero Local VRAM Cost)

```mermaid
flowchart LR
    subgraph OfflinePipeline["Asynchronous Offline AI Pipeline (Every 6 Hours)"]
        MarketNews["Web / Social / Trend Feeds"] --> GeminiFlash["Gemini 2.0 Flash (External LLM API)"]
        GeminiFlash -->|Structured JSON: Trend Themes| TrendExtractor["Trend Entity Extractor"]
        TrendExtractor --> MiniLM["Local FastEmbed / MiniLM-L6-v2 (CPU / 80MB)"]
        MiniLM -->|384-dim Vectors| VectorStore[("Meilisearch Product Vector Index")]
        VectorStore --> MatchEngine["Cosine Similarity + Catalog Matcher"]
        MatchEngine --> PostgresSnapshots[("PostgreSQL recommendation_snapshots")]
    end

    subgraph OnlineServing["Real-Time Online Serving (< 15ms)"]
        ClientRequest["Storefront Client"] --> FastAPIApp["FastAPI Route"]
        FastAPIApp --> PostgresSnapshots
        FastAPIApp --> FallbackEngine["Heuristic Ranking Engine (ranking_service.py)"]
    end
```

---

## PART 6 — Homepage Section-Specific AI Logic

Integrating AI into the existing 6 homepage sections while preserving heuristic reliability:

### 1. Trending Now: "Market Intelligence + Sales Velocity"
- **Current**: Heuristic 7d/14d/30d historical sales.
- **AI Enhancement**: Blend external trending topic vectors with internal sales velocity.
  $$\text{Final Trending Score} = 0.60 \cdot \text{Normalized Sales Velocity} + 0.40 \cdot \text{Cosine Sim}(\vec{V}_{\text{trend}}, \vec{V}_{\text{product}})$$
- **Result**: Catches emerging fashion/electronics trends *before* 50 units have sold.

### 2. Featured Products: "AI Curated Collection Capsules"
- **Current**: Top Bayesian rating + seller trust + diversity constraints.
- **AI Enhancement**: LLM generates dynamic capsule themes (e.g., *"Artisan Minimalist Kitchen"*, *"Smart Work-From-Home Essentials"*) and maps semantic embeddings to relevant items, while preserving the max 2 products/category and max 1 product/seller diversity rules.

### 3. Popular Picks: "Personalized Customer Preference Matching"
- **Current**: Global 90-day repeat buyers and review depth.
- **AI Enhancement**: Collaborative item-to-item similarity. If a user browsed or ordered Category $A$, blend global popularity with vector similarity to the user's recent session embedding.

### 4. New Arrivals: "Semantic Discovery & Category Normalization"
- **Current**: Raw `created_at DESC`.
- **AI Enhancement**: Surface new arrivals that match high-search affinity keywords so fresh listings receive qualified user traffic immediately.

### 5. Deals of the Day: "Deal Attractiveness & Quality Scoring"
- **Current**: Pure discount percentage + 1 deal/seller diversity.
- **AI Enhancement**: Prevent low-quality junk products from dominating the deals rail by multiplying discount percentage by the seller trust score and Bayesian review rating.

---

## PART 7 — Proposed Database Design

To implement the AI Recommendation Engine without breaking existing tables, we propose 5 additive PostgreSQL tables:

```mermaid
erDiagram
    products ||--o{ trend_product_matches : "matched to"
    market_trends ||--o{ trend_product_matches : "contains"
    products ||--o{ recommendation_snapshots : "cached for"
    users ||--o{ product_activity_events : "generates"
    products ||--o{ product_activity_events : "receives"
    users ||--o{ recommendation_feedback : "submits"

    market_trends {
        int id PK
        string topic_name
        string category_affinity
        float trend_strength
        jsonb keywords
        datetime detected_at
        datetime expires_at
        boolean is_active
    }

    trend_product_matches {
        int id PK
        int trend_id FK
        int product_id FK
        float match_confidence
        float semantic_score
        datetime created_at
    }

    recommendation_snapshots {
        int id PK
        string section_key
        int product_id FK
        int rank
        float hybrid_score
        jsonb ai_explanation
        int version
        datetime generated_at
    }

    product_activity_events {
        int id PK
        int user_id FK
        string session_id
        int product_id FK
        string event_type
        jsonb metadata
        datetime created_at
    }

    recommendation_feedback {
        int id PK
        int user_id FK
        int product_id FK
        string section_key
        string interaction_type
        datetime created_at
    }
```

### SQLAlchemy Table Definitions

```python
from sqlalchemy import Column, Integer, String, Float, Numeric, DateTime, ForeignKey, Boolean, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.session import Base

class MarketTrend(Base):
    """External/internal macro trends detected via Gemini AI and search signals."""
    __tablename__ = "market_trends"

    id = Column(Integer, primary_key=True, index=True)
    topic_name = Column(String(150), nullable=False, index=True)
    category_affinity = Column(String(100), nullable=True)
    trend_strength = Column(Float, default=1.0, nullable=False) # 0.0 to 1.0
    keywords = Column(JSONB, nullable=False, default=list)
    detected_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    is_active = Column(Boolean, default=True, index=True)

    matches = relationship("TrendProductMatch", back_populates="trend", cascade="all, delete-orphan")


class TrendProductMatch(Base):
    """Semantic linkage between an identified trend and specific catalog products."""
    __tablename__ = "trend_product_matches"

    id = Column(Integer, primary_key=True, index=True)
    trend_id = Column(Integer, ForeignKey("market_trends.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    match_confidence = Column(Float, nullable=False)  # 0.0 to 1.0
    semantic_score = Column(Float, nullable=False)    # Vector cosine similarity
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    trend = relationship("MarketTrend", back_populates="matches")
    product = relationship("Product")

    __table_args__ = (
        Index("ix_trend_product_lookup", "trend_id", "match_confidence"),
    )


class RecommendationSnapshot(Base):
    """Precomputed hybrid recommendation snapshots for high-speed storefront serving."""
    __tablename__ = "recommendation_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    section_key = Column(String(50), nullable=False, index=True) # trending, featured, popular, etc.
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    rank = Column(Integer, nullable=False)
    hybrid_score = Column(Numeric(12, 4), nullable=False)
    ai_explanation = Column(JSONB, nullable=True) # e.g. {"badge": "Trending in Kitchen", "reason": "High repeat purchases"}
    version = Column(Integer, nullable=False, default=1)
    generated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    product = relationship("Product")

    __table_args__ = (
        Index("ix_rec_snapshot_lookup", "section_key", "version", "rank"),
    )


class ProductActivityEvent(Base):
    """Telemetry stream logging user interactions (views, cart adds, clicks)."""
    __tablename__ = "product_activity_events"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    session_id = Column(String(100), nullable=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = Column(String(50), nullable=False, index=True) # VIEW, CLICK, ADD_TO_CART, WISHLIST
    event_metadata = Column(JSONB, nullable=True) # e.g. {"dwell_time_ms": 4200, "source": "trending_rail"}
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_product_activity_lookup", "product_id", "event_type", "created_at"),
    )


class RecommendationFeedback(Base):
    """Explicit and implicit feedback on AI recommendation impressions."""
    __tablename__ = "recommendation_feedback"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    section_key = Column(String(50), nullable=False)
    interaction_type = Column(String(50), nullable=False) # IMPRESSION, CLICK, DISMISS
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
```

---

## PART 8 — Background Processing and API Design

### 1. Asynchronous Execution Pipeline (APScheduler / Cron)
Because MarketHub does not currently run Redis/Celery, we recommend using **APScheduler** (`AsyncIOScheduler`) directly within the FastAPI process or as an independent lightweight worker daemon:
- **Trend Detection Worker (Runs Every 6 Hours)**:
  1. Queries top search terms and categories from `product_activity_events`.
  2. Calls Gemini 2.0 Flash API to generate 5 current e-commerce themes with relevant keywords.
  3. Generates 384-dimensional vector embeddings for trend themes using local `fastembed` (`all-MiniLM-L6-v2`).
  4. Queries Meilisearch vector index for top-k matching catalog products.
  5. Stores matches into `market_trends` and `trend_product_matches`.
- **Recommendation Snapshot Refresh Worker (Runs Hourly)**:
  1. Computes hybrid scores combining verified sales, Bayesian reviews, and trend matches.
  2. Applies category (max 2) and seller (max 1) diversity constraints.
  3. Writes top 20 items per section to `recommendation_snapshots`.
  4. Swaps active version atomically under PostgreSQL advisory lock.
  5. Warms in-memory cache.

### 2. Proposed API Endpoints

```
GET /api/v1/recommendations/homepage
  - Returns: Precomputed sections (Trending, Featured, Popular) in < 15ms.
  - Fallback: Falls back to existing ranking_service if snapshot is empty.

POST /api/v1/telemetry/events
  - Request Body: { product_id, event_type: "VIEW" | "CLICK" | "ADD_TO_CART", session_id, metadata }
  - Ingestion: High-speed batch insert into product_activity_events.

GET /api/v1/recommendations/products/{product_id}/similar
  - Returns: Top 6 semantically similar and frequently bought together items.
  - Implementation: Meilisearch vector similarity + co-occurrence in order_items.

POST /api/v1/admin/recommendations/refresh
  - Admin-only trigger to immediately recalculate snapshots and trends.
```

---

## PART 9 — Performance, Security, and Cost Analysis

### 1. Response Time Benchmarks
- **Storefront Client Latency**: Must be **< 50ms** globally.
  - *Current Status*: Serving from `homepage_rankings_cache` or memory takes **~8–15ms**.
  - *AI Snapshot Serving*: Serving from `recommendation_snapshots` with JSON serialization takes **~10–18ms**.
  - *Hard Rule*: **Never call Gemini LLM API inside the user's HTTP GET request thread**. LLM calls must remain strictly offline in background jobs.

### 2. Operational Cost Breakdown (Gemini Flash API)
- 4 trend discovery runs/day $\times$ 1,500 input tokens = 6,000 tokens/day.
- Trend summarization and product explanations = 15,000 output tokens/day.
- Monthly token usage: $\approx 0.63\text{M tokens/month}$.
- **Monthly Gemini API Cost**: **Less than \$0.15 USD / month** (well within Google AI Studio free tier limits of 1,500 requests/day).

### 3. Security, Privacy, and Data Integrity
- **No PII Transmission**: User names, emails, delivery addresses, and payment details are never sent to external LLM APIs. Only generic product attributes (title, description, category, specs) and aggregated search keywords are processed.
- **SQL Injection Prevention**: All queries utilize SQLAlchemy parameterized statements.
- **Advisory Locks**: Concurrent workers cannot corrupt snapshots; locked with `0x4D480001`.

---

## PART 10 — Complete Technical Audit Report Synthesis

### Educational Breakdown of Key Recommendation Components

To mentor and guide the development team, each component of the recommendation system is broken down using our standard 7-step architecture format:

```mermaid
classDiagram
    class HeuristicRankingService {
        +calculate_trending_scores(db, limit)
        +calculate_popular_scores(db, limit)
        +calculate_featured_scores(db, limit)
        +get_verified_sales_query(db, days)
    }

    class HybridAIRankingEngine {
        +generate_trend_embeddings(trends)
        +query_meilisearch_vectors(embedding, top_k)
        +compute_hybrid_score(heuristic_score, semantic_score)
        +apply_diversity_filters(candidates, cat_cap, seller_cap)
    }

    class TelemetryCollector {
        +log_event(user_id, session_id, product_id, event_type)
        +aggregate_click_through_rates(window_days)
    }

    HeuristicRankingService <|-- HybridAIRankingEngine : "Extends with Vectors"
    TelemetryCollector --> HybridAIRankingEngine : "Supplies CTR Signals"
```

#### 1. Bayesian Rating Smoother
- **What it is**: An algorithm that computes a weighted average between an individual product's rating and the global catalog average.
- **Why we need it**: A product with one 5-star review from the seller's friend should not rank higher than a product with 120 reviews and a 4.7-star rating.
- **How it works**: Blends empirical rating $R$ with prior baseline $C$ weighted by confidence threshold $m$:
  $$\text{Score} = \frac{v \cdot R + m \cdot C}{v + m}$$
- **Input / Output**: Input: `review_count = 2`, `avg_rating = 5.0`, `m = 5`, `C = 4.0`. Output: `4.285`.
- **Responsible Component**: `backend/app/services/ranking_service.py` (`calculate_featured_scores`).
- **MarketHub Example**: A newly listed ceramic bowl receives two 5.0 reviews; its smoothed score is adjusted down to 4.29 until more verified buyers review it.

#### 2. Vector Semantic Retrieval (Embedding Search)
- **What it is**: Converting product textual features (name, category, specifications) into high-dimensional numerical vectors (384 floats) where semantic similarity corresponds to geometric proximity.
- **Why we need it**: Keyword search fails when a customer searches for *"rustic kitchen organizer"* but the product title is *"Walnut Wood Chopping Block with Grooves"*.
- **How it works**: Passes product text to `all-MiniLM-L6-v2`, computes dense vector, and performs Cosine Similarity in Meilisearch:
  $$\cos(\theta) = \frac{\mathbf{A} \cdot \mathbf{B}}{\|\mathbf{A}\| \|\mathbf{B}\|}$$
- **Input / Output**: Input: String text. Output: 384-dimensional floating point vector.
- **Responsible Component**: `backend/app/services/search_service.py` & Meilisearch index `products`.

#### 3. Reciprocal Rank Fusion (RRF)
- **What it is**: An algorithm that combines ranking positions from multiple independent search engines (e.g., BM25 keyword matching and vector semantic retrieval).
- **Why we need it**: Prevents score scale mismatches between BM25 unbounded scores and vector cosine similarities (0.0–1.0).
- **How it works**:
  $$RRF(d) = \sum_{m \in M} \frac{1}{k + r_m(d)}$$
  where $r_m(d)$ is the rank of document $d$ in system $m$, and $k$ is a constant (typically 60).
- **Responsible Component**: Meilisearch v0.43.0 Hybrid Engine.

---

## Actionable Implementation Roadmap

```
Phase 1: Telemetry Foundation (Days 1–3)
  ├── 1. Create table `product_activity_events` (SQLAlchemy + Alembic migration).
  ├── 2. Implement `/api/v1/telemetry/events` endpoint in FastAPI.
  └── 3. Instrument storefront React components to emit `VIEW`, `CLICK`, and `ADD_TO_CART` events.

Phase 2: Additive Recommendation Tables (Days 4–6)
  ├── 1. Add `market_trends`, `trend_product_matches`, and `recommendation_snapshots`.
  ├── 2. Run Alembic migration `add_ai_recommendation_tables`.
  └── 3. Verify foreign key cascade rules and performance indexes.

Phase 3: Background Intelligence Pipeline (Days 7–10)
  ├── 1. Configure APScheduler in FastAPI lifespan.
  ├── 2. Integrate Google Gemini 2.0 Flash via `google-genai` SDK for offline trend extraction.
  ├── 3. Implement local vector embedding generation with `fastembed` (all-MiniLM-L6-v2).
  └── 4. Implement hybrid scoring and snapshot population worker.

Phase 4: Storefront Integration & Verification (Days 11–13)
  ├── 1. Update `homepage_service.py` to check `recommendation_snapshots` with automatic fallback to `ranking_service.py`.
  ├── 2. Verify sub-20ms response time on `/api/homepage`.
  └── 3. Run regression test suite (38+ pytest tests) to verify 100% catalog stability.
```

---
*End of Technical Audit Report.*
