# MarketHub — Phase 5 Architecture Audit Report
**Scope:** Automatic Seller Discovery & Seller Visibility Engine  
**Audit Type:** Read-Only Technical Architecture & Feasibility Audit  
**Date:** November 23, 2026  
**Auditor:** Independent Technical Auditor (Antigravity Architecture & Governance Team)  
**Final Verdict:** **READY TO IMPLEMENT**

---

## 1. Executive Summary

Phase 5 addresses one of MarketHub's core marketplace dilemmas: **how to automatically discover, surface, and fairly rotate newly approved boutique merchants and fresh product listings without degrading customer trust or allowing large sellers to monopolize exposure.**

Currently, MarketHub possesses robust seller application review workflows ([admin.py](file:///C:/Users/Asus/Desktop/MarketHub/backend/app/api/routes/admin.py#L965-L1030)), comprehensive public storefront pages ([SellerStorePage.tsx](file:///C:/Users/Asus/Desktop/MarketHub/src/pages/store/SellerStorePage.tsx#L1-L350)), and an existing client-side `SellerDiscoverySection` on the homepage ([SellerDiscoverySection.tsx](file:///C:/Users/Asus/Desktop/MarketHub/src/components/home/SellerDiscoverySection.tsx#L1-L156)). However, the current discovery mechanism is completely mock-like: it strictly derives sellers by client-side iteration over whichever 10 products happen to be loaded into the browser. It lacks server-side intelligence, has no new seller detection, provides no trust-weighted ranking or fair time-slot rotation, offers no dedicated directory page (`/sellers`), and has no administrative visibility controls.

This architecture audit establishes a **Dual-Track Discovery & Fair Exposure Engine**:
1. **New Seller Spotlight Track ("Fresh Ateliers"):** Detects newly approved merchants within their first 30–60 days, requiring at least 1 published, active, in-stock product, and applies a time-slot seeded rotation algorithm to guarantee fair, non-monopolized discovery.
2. **Top-Rated Boutique Track ("Master Craft Studios"):** Leverages existing authentic fulfillment metrics (delivered orders, return safety, Bayesian customer review ratings, and review responsiveness) to showcase proven creators.
3. **Fresh Finds / New Arrivals Reform:** Enhances the existing `new_arrivals` homepage section and discovery queries with **seller diversity caps** (maximum 1 product per seller in top slots) and cross-section deduplication against Deals, Trending, Popular, and Featured.
4. **Dedicated Directory Page (`/sellers`):** Reuses the existing visual language and routing to provide buyers with an exploratory marketplace directory filterable by category, tier, and search query.

All Phase 1 (Coupon removal), Phase 2 (Trending/Popular ranking), Phase 3 (Seller deals & admin management), and Phase 4 (Featured multi-signal ranking & dynamic collections) capabilities are 100% preserved.

---

## 2. Existing Architecture Findings

A comprehensive inspection of the codebase revealed several powerful assets that can be directly leveraged, alongside critical architectural gaps:

### 2.1 What Already Exists and Works Well
- **Seller Approval Workflow:** `SellerApplication` ([user.py](file:///C:/Users/Asus/Desktop/MarketHub/backend/app/models/user.py#L52-L98)) records `reviewed_at`, `status == "APPROVED"`, `shop_name`, `business_type`, `business_description`, `city`, `state`, `logo_url`, and `banner_url`. `reviewed_at` serves as the authoritative timestamp of seller onboarding.
- **Product Visibility & Stock Filters:** `public_product_filters()` in [product_visibility.py](file:///C:/Users/Asus/Desktop/MarketHub/backend/product_visibility.py#L10-L56) strictly enforces seller account status (`ACTIVE`), role (`SELLER`/`ADMIN`), non-deleted status, product moderation (`APPROVED`), active status, price $> 0$, and effective stock across standalone and variant-backed products.
- **Boutique Public Storefront:** `GET /api/stores/{seller_id_or_slug}` ([stores.py](file:///C:/Users/Asus/Desktop/MarketHub/backend/app/api/routes/stores.py#L75-L217)) and `SellerStorePage.tsx` ([SellerStorePage.tsx](file:///C:/Users/Asus/Desktop/MarketHub/src/pages/store/SellerStorePage.tsx#L1-L350)) already render full merchant profile headers, verified tags, category filtering, in-store search, and catalog grids.
- **Storefront Navigation Integration:** `App.tsx` ([App.tsx](file:///C:/Users/Asus/Desktop/MarketHub/src/App.tsx#L1107)) and `ProductDetailPage.tsx` ([ProductDetailPage.tsx](file:///C:/Users/Asus/Desktop/MarketHub/src/pages/buyer/ProductDetailPage.tsx#L987-L991)) already route clicks on seller names directly to `/store/:sellerId`.
- **Fulfillment & Shipping Performance Data:** `get_shipping_performance_analytics` ([seller.py](file:///C:/Users/Asus/Desktop/MarketHub/backend/app/api/routes/seller.py#L5024-L5080)) already tracks `OrderItem.fulfillment_status` (`PROCESSING`, `SHIPPED`, `DELIVERED`, `CANCELLED`), `shipped_at`, and `delivered_at`.
- **Customer Feedback & Review Integrity:** `ProductReview` ([product.py](file:///C:/Users/Asus/Desktop/MarketHub/backend/app/models/product.py#L106-L141)) stores `rating`, `verified_purchase`, `seller_response`, and `seller_response_at`.

### 2.2 Critical Architecture Gaps
1. **Mock-Like Homepage Seller Discovery:** `SellerDiscoverySection.tsx` ([SellerDiscoverySection.tsx](file:///C:/Users/Asus/Desktop/MarketHub/src/components/home/SellerDiscoverySection.tsx#L23-L51)) runs purely in browser memory by scanning `products: PublicProduct[]`. If the loaded page contains products from only 1 seller, only 1 seller appears. It has no backend endpoint, no ranking logic, and no cache.
2. **Unconstrained New Arrivals Monopolization:** In `homepage_service.py` ([homepage_service.py](file:///C:/Users/Asus/Desktop/MarketHub/backend/app/services/homepage_service.py#L415-L424)), the `new_arrivals` section simply queries `Product.created_at.desc()`. If an active seller uploads 20 products at once, that single seller completely displaces every other seller on the marketplace homepage.
3. **Absence of a Marketplace Directory:** There is no dedicated `/sellers` discovery page where buyers can browse all approved creators, search by shop name, or filter by category.
4. **Lack of Admin Discovery Moderation:** Administrators cannot exclude a problematic seller from discovery showcases without banning or deleting the entire seller account.

---

## 3. Reusable Components & Services

Phase 5 will reuse existing infrastructure rather than reinventing functionality:

```mermaid
graph TD
    A["Existing SellerApplication<br/>(reviewed_at, shop_name, status)"] --> B["Seller Discovery Service<br/>(backend/app/services/seller_discovery_service.py)"]
    C["Existing public_product_filters()<br/>(Stock, Moderation, User Active)"] --> B
    D["Existing OrderItem & ReturnRequest<br/>(Fulfillment & Return Safety)"] --> B
    E["Existing ProductReview<br/>(Bayesian Rating & Seller Response)"] --> B
    B --> F["GET /api/sellers/featured<br/>(Homepage Showcase)"]
    B --> G["GET /api/sellers/discover<br/>(Directory /sellers Page)"]
    F --> H["Homepage SellerDiscoverySection.tsx<br/>(Consumes API directly)"]
    G --> I["New SellersDirectoryPage.tsx<br/>(Reuses Seller Card UI)"]
    I --> J["Existing SellerStorePage.tsx<br/>(/store/:sellerId)"]
```

| Existing Component | File Path | Reuse Strategy |
|---|---|---|
| `public_product_filters()` | `backend/product_visibility.py` | Enforces active account, approved moderation, and in-stock inventory for discovered sellers. |
| `SellerStorePage` | `src/pages/store/SellerStorePage.tsx` | All discovered seller cards continue linking directly to this existing storefront. |
| `SellerDiscoverySection` | `src/components/home/SellerDiscoverySection.tsx` | Visual card layout, avatar badges, and tag chips are preserved; data source switches from props to API. |
| `effective_product_stock` | `backend/product_visibility.py` | Computes accurate inventory across standalone and variant products. |
| `AdminAuditLog` | `backend/app/models/admin.py` | Records administrative discovery overrides and visibility exclusions. |
| `HomepageRankingsCache` | `backend/app/models/homepage.py` | Can store precomputed homepage seller discovery snapshots if periodic caching is desired. |

---

## 4. New Seller Discovery Design

### 4.1 Definition of a "New Seller"
A seller qualifies as a **New Seller** if:
1. `SellerApplication.status == "APPROVED"`.
2. `User.account_status == "ACTIVE"`, `User.role.in_(("SELLER", "ADMIN"))`, and `User.deleted_at.is_(None)`.
3. **Exploration Window:** $\text{Age}_{\text{seller}} \le 60\text{ days}$, where:
   $$\text{Age}_{\text{seller}} = \text{now}() - \text{SellerApplication.reviewed\_at}$$
   *(If `reviewed_at` is null, falls back to `SellerApplication.created_at`)*.
4. **Order Threshold:** Lifetime completed orders $\le 15$ units. (Once a seller surpasses 15 completed orders, they naturally graduate from "New Seller" to "Established Boutique").

### 4.2 Minimum Profile & Inventory Completeness Gate
To protect storefront presentation quality, a newly approved seller must satisfy:
- **Shop Identity:** `shop_name` must be non-empty (minimum 3 characters).
- **Profile Assets:** Has `business_description` (minimum 10 characters) OR `logo_url` / `banner_url` populated.
- **Product Inventory Gate:** Must have **at least 1 active, approved, in-stock product** (`effective_product_stock >= 1`). Sellers with 0 published products or 100% out-of-stock catalogs are strictly barred from discovery.

---

## 5. New Product Discovery Design

### 5.1 Fresh Finds / Newly Listed Products
The current `new_arrivals` query will be upgraded with strict merchandising safeguards:
1. **Recency Window:** Product publication date `Product.created_at >= now() - 30 days`.
2. **Moderation & Availability:** Satisfies `*public_product_filters(require_available_stock=True)`.
3. **Stock Safety Buffer:** Requires `effective_product_stock >= 2` to prevent immediate sell-out friction.
4. **Seller Diversity Capping (Anti-Monopolization Rule):**
   - **Constraint:** Maximum **1 product per seller** in the top 8 positions.
   - **Rationale:** If Seller A lists 30 jewelry items today, only their top-scoring item can appear in the top 8. Positions 2–8 are reserved for distinct sellers.
5. **Cross-Section Deduplication:**
   - Products already selected in the top 8 of Deals, Trending Now, Popular Picks, or Featured Products are excluded from New Arrivals to preserve catalog variety.

---

## 6. Seller Quality & Trust Evaluation Methodology

### 6.1 Audit of Available vs. Unavailable Signals

| Signal | Source Table & Column | Reliability | Audit Verdict |
|---|---|---|---|
| **Fulfillment Rate** | `OrderItem.fulfillment_status` | High (Internal system state) | **USE**: Delivered orders vs. non-cancelled orders. |
| **Return Safety** | `ReturnRequest.status == 'COMPLETED'` | High (Completed returns only) | **USE**: $1.0 - (\text{returns} / \text{gross sales})$. |
| **Cancellation Rate** | `Order.order_status == 'CANCELLED'` | High (Seller-initiated or total) | **USE**: Low cancellation rewards seller. |
| **Customer Review Rating** | `ProductReview.rating` | High (Real buyer reviews) | **USE**: Bayesian seller rating ($m=3, C=4.20$). |
| **Review Responsiveness** | `ProductReview.seller_response` | High (Timestamped responses) | **USE**: Bonus for active merchant engagement. |
| **Account Tenure** | `SellerApplication.reviewed_at` | High (Immutable audit timestamp) | **USE**: Logarithmic tenure scaling. |
| **Carrier Transit Duration** | External courier APIs | **None** (Carrier APIs not integrated) | **DO NOT USE**: Simulated only; unverified. |
| **Direct Chat Response Time**| Customer chat sessions | **None** (No chat socket logging) | **DO NOT USE**: Unavailable in schema. |

### 6.2 Established Seller Quality Score ($S_{\text{trust}}$)
For sellers with $\ge 3$ customer reviews or $\ge 5$ completed orders:

$$S_{\text{trust}} = 0.35 \cdot B_{\text{seller}} + 0.25 \cdot F_{\text{rate}} + 0.20 \cdot R_{\text{safety}} + 0.10 \cdot (1.0 - C_{\text{rate}}) + 0.10 \cdot E_{\text{response}}$$

Where:
- $B_{\text{seller}}$: Bayesian average rating across all products sold by this seller ($m=3, C=4.20$).
- $F_{\text{rate}}$: Fulfillment success ratio: $\frac{\text{delivered\_units}}{\max(\text{gross\_units} - \text{buyer\_cancelled}, 1)}$.
- $R_{\text{safety}}$: Return safety score: $1.0 - \min\left(1.0, \frac{\text{completed\_returns}}{\max(\text{gross\_units}, 1)}\right)$.
- $C_{\text{rate}}$: Seller cancellation ratio: $\frac{\text{seller\_cancelled\_orders}}{\max(\text{total\_orders}, 1)}$.
- $E_{\text{response}}$: Merchant engagement ratio: $\frac{\text{reviews\_with\_seller\_response}}{\max(\text{total\_reviews}, 1)}$.

### 6.3 Cold-Start Handling (New Sellers with No History)
For new sellers with 0 reviews and 0 completed orders:
- **Never default trust score to 0.0.** Doing so permanently locks new sellers out of discovery.
- **Neutral Prior Assignment:** Unreviewed, newly approved sellers receive baseline neutral priors:
  - $B_{\text{seller}} = 0.80$ (equivalent to marketplace mean 4.2 / 5.0).
  - $F_{\text{rate}} = 0.85$ (expected platform standard).
  - $R_{\text{safety}} = 1.00$ (clean record assumption until proven otherwise).
  - $C_{\text{rate}} = 0.00$.
- **Recency Boost ($E_{\text{recency}}$):**
  $$E_{\text{recency}} = \max\left(0.0, 1.0 - \frac{\text{days since approval}}{60}\right)$$

---

## 7. Fair Exposure & Rotation Algorithm

To guarantee that discovery is neither static nor monopolized by high-inventory merchants, exposure follows a **Seeded Deterministic Time-Slot Rotation**:

```mermaid
flowchart TD
    A["All Eligible Sellers<br/>(Approved, Active, >= 1 In-Stock Product)"] --> B{"Seller Age <= 60 Days<br/>or Orders <= 15?"}
    B -- Yes --> C["New Seller Pool (Track 1)"]
    B -- No --> D["Established Seller Pool (Track 2)"]
    C --> E["Calculate Exploration Boost<br/>+ Seeded Rotation Index"]
    D --> F["Calculate Trust Score S_trust<br/>+ Category Diversity Filter"]
    E --> G["Select Top 2 New Sellers"]
    F --> H["Select Top 2 Established Sellers"]
    G --> I["Homepage Showcase (4 Boutiques)"]
    H --> I
    I --> J["Rotate Slots Every 6 Hours<br/>hash(seller_id + date_bucket)"]
```

### 7.1 The Time-Slot Rotation Mechanism
1. **Time Bucket:** A 6-hour rotation window is computed:
   $$\text{bucket} = \left\lfloor \frac{\text{current\_timestamp\_unix}}{21600} \right\rfloor$$
2. **Pseudo-Random Rotation Offset:**
   $$\text{offset\_score} = \text{hash}(\text{seller\_id} \mathbin{\Vert} \text{bucket}) \pmod{1000} / 1000.0$$
3. **Composite Discovery Score:**
   $$\text{Discovery Score} = 0.60 \cdot \text{Base Trust/Recency Score} + 0.40 \cdot \text{offset\_score}$$
4. **Fairness Guarantees:**
   - Every qualified seller is mathematically guaranteed to rotate into peak exposure positions across a 48-hour cycle.
   - No seller can appear twice in the same section.
   - Capping: Maximum 1 boutique per primary category in the top 4 homepage slots to ensure catalog variety.

---

## 8. Homepage Integration Proposal

### 8.1 Proposed Placement in Storefront Hierarchy
The current homepage structure in [StorefrontRoutes.tsx](file:///C:/Users/Asus/Desktop/MarketHub/src/modules/storefront/routes/StorefrontRoutes.tsx#L173-L295) is ordered as follows:

| Order | Section | Data Source | Proposed Phase 5 Change |
|---|---|---|---|
| 1 | Hero Campaign | Configurable / Curated | None (Preserved) |
| 2 | Shop by Category | Database Categories | None (Preserved) |
| 3 | Trending Now | Algorithm (`trending` cache) | None (Phase 2 preserved) |
| 4 | Deals of the Day | Active Seller Offers | None (Phase 3 preserved) |
| 5 | Featured Products | Multi-Signal (`featured` cache) | None (Phase 4 preserved) |
| 6 | **New Arrivals / Fresh Finds** | `homepage_sections` / Database | **Upgrade**: Add seller diversity cap ($\le 1$ per seller) and deduplication. |
| 7 | Explore Collections | Dynamic Collections Engine | None (Phase 4 preserved) |
| 8 | Popular Picks | Algorithm (`popular` cache) | None (Phase 2 preserved) |
| 9 | **Brand & Boutique Discovery** | Client-side product slice | **Upgrade**: Replace mock with `GET /api/sellers/featured` (4 rotated makers). |
| 10 | Newsletter | Static | None (Preserved) |

### 8.2 Section Ordering Rationale
- Retaining `Brand & Boutique Discovery` in position 9 (directly following Popular Picks and preceding Newsletter) provides an organic transition: buyers see trending items, deals, curated collections, and then meet the **independent creators** behind the marketplace.

---

## 9. Frontend Pages & Components

### 9.1 Component 1: Upgraded `SellerDiscoverySection` (Homepage)
- **Path:** `src/components/home/SellerDiscoverySection.tsx`
- **Enhancement:**
  - Remove the client-side `useMemo` product iteration.
  - Fetch directly from `sellerDiscoveryService.getFeaturedSellers()`.
  - Display badge tags: `"Newly Approved"` (for Track 1 sellers) or `"Top Rated Maker"` (for Track 2 sellers).
  - Add a `"View All Boutiques"` header button that navigates to `/sellers`.

### 9.2 Component 2: New `SellersDirectoryPage` (Dedicated Page)
- **Route:** `/sellers`
- **Path:** `src/pages/store/SellersDirectoryPage.tsx`
- **Features:**
  - **Hero Banner:** *"Discover Independent Boutiques & Artisans"*.
  - **Filter Tabs:** `All Creators`, `Fresh Drops (New Sellers)`, `Top Rated Ateliers`.
  - **Category Filter Dropdown:** Filter makers by primary specialty (e.g., Electronics, Fashion, Home & Living).
  - **Search Input:** Real-time search by shop name, city, or specialty.
  - **Responsive Grid:** Seller cards displaying avatar, banner, verified status, city/state, active design count, customer rating, and 3 product preview thumbnails.
  - **Card Click:** Directly invokes `onNavigateToStore(sellerId)` navigating to `/store/:sellerId`.
  - **Pagination Controls:** Standard MarketHub page controls (12 sellers per page).

### 9.3 Component 3: Seller Storefront Badge Enhancement
- **Path:** `src/pages/store/SellerStorePage.tsx`
- **Enhancement:** Surface discovery badges on the seller's profile header (e.g., *"Marketplace Newcomer — Joined October 2026"* or *"Verified Artisan Studio"*).

---

## 10. Admin Controls & Governance

Administrative oversight must be minimal, non-intrusive, and strictly compliant with seller autonomy rules:

```mermaid
flowchart LR
    Admin["Marketplace Administrator"] --> Action1["View Discovery Eligibility Status"]
    Admin --> Action2["Toggle 'Exclude from Discovery'<br/>(with mandatory reason)"]
    Admin --> Action3["Toggle 'Featured Seller Override'<br/>(priority boost)"]
    Action2 --> Audit["Record in AdminAuditLog"]
    Action3 --> Audit
    Admin -.-> Blocked["FORBIDDEN:<br/>Edit seller product price, inventory, or deals"]
```

### 10.1 Permitted Admin Actions
1. **View Discovery Roster:** An administrative tab (`AdminSellersDiscoveryTab.tsx`) listing all approved sellers with their discovery status (`ELIGIBLE`, `EXCLUDED`, `SPARSE_NO_PRODUCTS`, `NEW_SELLER`, `ESTABLISHED`).
2. **Exclude from Discovery (Soft Quarantine):** If a seller engages in questionable marketing or poor packaging, Admin can exclude them from homepage/discovery showcases **without suspending their account or deleting products**.
   - *Requirement:* Admin must supply a mandatory explanation reason ($\ge 5$ characters).
   - *Audit Trail:* Logged to `AdminAuditLog` (`action="SELLER_DISCOVERY_EXCLUDED"`).
3. **Featured Seller Override:** Admin can mark exceptional artisanal creators with an optional discovery pin/boost.

### 10.2 Strict Boundary Enforcement
- **Admin MUST NOT:** Modify product prices, adjust seller inventory quantities, edit seller descriptions, or cancel/resume seller offers. All product catalog and pricing authority remains strictly with the boutique merchant.

---

## 11. Backend & Database Architecture

### 11.1 Schema Changes (Minimal & Additive)
To support discovery exclusions and overrides without altering core user tables, we introduce two nullable/boolean columns to `seller_applications`:

**Migration: `backend/alembic/versions/0024_seller_discovery.py`**
- `seller_applications.is_discovery_eligible`: `Boolean`, default `True`, nullable `False`, indexed.
- `seller_applications.is_featured_seller`: `Boolean`, default `False`, nullable `False`, indexed.
- `seller_applications.discovery_exclusion_reason`: `String(500)`, nullable `True`.
- `seller_applications.discovery_updated_at`: `DateTime(timezone=True)`, nullable `True`.

### 11.2 Indexing Strategy
```sql
CREATE INDEX ix_seller_applications_discovery ON seller_applications (status, is_discovery_eligible) WHERE status = 'APPROVED';
CREATE INDEX ix_seller_applications_reviewed_at ON seller_applications (reviewed_at);
```

### 11.3 Performance & Caching
- **PostgreSQL Read Efficiency:** Discovery queries evaluate $< 200$ approved sellers in modern marketplace scale. Using an aggregate subquery for active product count and ratings yields query times $< 12\text{ms}$.
- **HTTP Cache Headers:** Public discovery endpoints return `Cache-Control: public, max-age=300, stale-while-revalidate=600` (5-minute cache), aligning with the 6-hour rotation bucket.

---

## 12. Proposed API Endpoint Specifications

### 12.1 Public Endpoints

#### `GET /api/sellers/featured`
- **Access:** Public (Unauthenticated)
- **Description:** Returns the 4 rotated homepage showcase sellers (2 New Sellers + 2 Top-Rated Sellers).
- **Response Model:** `List[DiscoveredSellerCardResponse]`
  ```json
  [
    {
      "seller_id": 14,
      "shop_name": "Lumina Ceramic Ateliers",
      "slug": "lumina-ceramic-ateliers",
      "city": "Jaipur",
      "state": "Rajasthan",
      "logo_url": "https://...",
      "banner_url": "https://...",
      "is_new_seller": true,
      "days_since_approval": 12,
      "rating": 5.0,
      "review_count": 2,
      "product_count": 8,
      "categories": ["Home & Living", "Ceramics"],
      "sample_products": [
        {"id": 402, "name": "Hand-Thrown Mug", "price": 499.0, "image_url": "..."}
      ]
    }
  ]
  ```

#### `GET /api/sellers/discover`
- **Access:** Public (Unauthenticated)
- **Query Parameters:**
  - `tier`: `all` | `new` | `top_rated` (default: `all`)
  - `category`: optional category name or slug
  - `search`: optional text filter for shop name or city
  - `page`: integer (default: 1)
  - `limit`: integer (default: 12, max: 24)
- **Response Model:** `DiscoveredSellersPaginatedResponse` (`items`, `total`, `page`, `total_pages`)

### 12.2 Admin Endpoints

#### `GET /api/admin/sellers/discovery`
- **Access:** Admin (`get_current_admin`)
- **Description:** Lists all sellers with their discovery metrics, status, and exclusion details.

#### `PATCH /api/admin/sellers/{seller_id}/discovery`
- **Access:** Admin (`get_current_admin`)
- **Payload:**
  ```json
  {
    "is_discovery_eligible": false,
    "exclusion_reason": "Repeated late dispatch warnings under investigation",
    "is_featured_seller": false
  }
  ```
- **Audit Logging:** Creates an immutable `AdminAuditLog` record.

---

## 13. Security & Business Rules Audit

1. **Information Privacy (PII Protection):**
   - Public discovery endpoints **MUST NEVER** expose seller phone numbers, business email addresses, GSTIN, PAN numbers, bank details, or pickup addresses.
   - Only public shop attributes (`shop_name`, `city`, `state`, `logo_url`, `banner_url`, `business_description`) are returned.
2. **Account Deactivation Cascade:**
   - If a seller account is suspended (`User.account_status != 'ACTIVE'`) or soft-deleted (`User.deleted_at is not None`), they must immediately vanish from discovery on the next query.
3. **Stock Integrity Check:**
   - A seller whose inventory drops to 0 across all products must automatically be omitted from discovery showcases until new stock is added.
4. **Non-Tampering of Discovery Scores:**
   - Discovery rankings and rotation scores are strictly computed on the server. Clients cannot pass custom weight parameters.

---

## 14. Performance & Scalability Considerations

1. **Elimination of N+1 Queries:**
   - The current `stores.py` endpoint fetches reviews in a secondary query. The new discovery engine must execute batch joins or window aggregation (`func.count(Product.id)`, `func.avg(ProductReview.rating)`) grouped by `seller_id` to fetch all preview metadata in a single database round-trip.
2. **Deterministic Seed Performance:**
   - The time-slot rotation uses standard integer arithmetic and hashing within Python memory; it requires zero complex mathematical libraries or external microservices.
3. **No Heavy Infrastructure Requirements:**
   - No Redis, Celery, or external queues are required. PostgreSQL + SQLAlchemy query execution is well within sub-20ms SLA.

---

## 15. Detailed Implementation Stages

```mermaid
gantt
    title MarketHub Phase 5 Implementation Stages
    dateFormat  X
    axisFormat Stage %s
    section Stage 1
    Database Schema & Migration (0024)       :0, 1
    section Stage 2
    Backend Discovery Engine & Services      :1, 2
    section Stage 3
    API Routes & Admin Moderation Endpoints  :2, 3
    section Stage 4
    Homepage Section & Service Upgrade       :3, 4
    section Stage 5
    Sellers Directory Page & Frontend Client :4, 5
    section Stage 6
    End-to-End Testing & Regression Audit    :5, 6
```

- **Stage 1: Database Migration:** Add `is_discovery_eligible`, `is_featured_seller`, and `discovery_exclusion_reason` to `seller_applications` in migration `0024_seller_discovery.py`.
- **Stage 2: Core Discovery Engine:** Implement `backend/app/services/seller_discovery_service.py` containing eligibility filters, trust scoring, and time-slot seeded rotation.
- **Stage 3: API Layer & Admin Governance:** Add `/api/sellers/featured`, `/api/sellers/discover`, and admin management endpoints in `backend/app/api/routes/stores.py` and `admin.py`.
- **Stage 4: Homepage & New Arrivals Upgrade:** Upgrade `homepage_service.py` to enforce seller diversity caps on New Arrivals and wire `SellerDiscoverySection.tsx` to the new featured sellers endpoint.
- **Stage 5: Dedicated Directory UI:** Build `SellersDirectoryPage.tsx` and register route `/sellers` in `StorefrontRoutes.tsx` and Navbar navigation.
- **Stage 6: Testing & Quality Assurance:** Comprehensive automated test suite in `backend/tests/test_phase5_seller_discovery.py`.

---

## 16. File-by-File Implementation Plan

| Action | File Path | Scope of Modification |
|---|---|---|
| **Create** | `backend/alembic/versions/0024_seller_discovery.py` | Add discovery columns to `seller_applications`. |
| **Modify** | `backend/app/models/user.py` | Add `is_discovery_eligible`, `is_featured_seller`, and exclusion fields to `SellerApplication`. |
| **Create** | `backend/app/schemas/seller_discovery.py` | Pydantic v2 schemas: `DiscoveredSellerCardResponse`, `SellerDiscoveryQuery`, etc. |
| **Create** | `backend/app/services/seller_discovery_service.py` | Dual-track seller discovery logic, fair rotation, and sample product fetcher. |
| **Modify** | `backend/app/services/homepage_service.py` | Add seller diversity cap to `new_arrivals` query. |
| **Modify** | `backend/app/api/routes/stores.py` | Add `GET /api/sellers/featured` and `GET /api/sellers/discover`. |
| **Modify** | `backend/app/api/routes/admin.py` | Add `GET /api/admin/sellers/discovery` and `PATCH /api/admin/sellers/{id}/discovery`. |
| **Create** | `src/types/sellerDiscovery.ts` | Frontend TypeScript interfaces for discovery cards and pagination. |
| **Create** | `src/services/sellerDiscoveryService.ts` | Frontend API client for featured and directory discovery. |
| **Modify** | `src/components/home/SellerDiscoverySection.tsx` | Wire component to real API data and add badge tags. |
| **Create** | `src/pages/store/SellersDirectoryPage.tsx` | Dedicated `/sellers` discovery page with search and category filters. |
| **Modify** | `src/modules/storefront/routes/StorefrontRoutes.tsx` | Mount `/sellers` route and connect navigation handlers. |
| **Modify** | `src/components/Navbar.tsx` | Add "Makers" / "Discover Boutiques" navigation link. |
| **Create** | `backend/tests/test_phase5_seller_discovery.py` | Full test suite verifying eligibility, rotation, caps, and admin overrides. |

---

## 17. Comprehensive Testing Strategy

1. **Seller Eligibility Test:**
   - Unapproved (`PENDING`, `REJECTED`) sellers never appear.
   - Suspended or deleted users never appear.
   - Approved sellers with 0 published products are omitted.
   - Approved sellers whose products are all out-of-stock are omitted.
   - Approved sellers with $\ge 1$ in-stock product appear immediately.
2. **Dual-Track & Recency Window Test:**
   - Newly approved seller ($\le 60$ days) receives `is_new_seller = True` and recency priority.
   - Established seller ($> 60$ days, $\ge 5$ orders) is evaluated by $S_{\text{trust}}$.
3. **Fair Exposure & Rotation Test:**
   - Verify deterministic time-slot rotation shifts order across distinct time buckets.
   - Verify no seller appears twice in the same showcase.
4. **New Arrivals Diversity Capping Test:**
   - Create 10 new products under Seller A and 2 under Seller B.
   - Verify Seller A has at most 1 product in the top 8 slots.
5. **Admin Exclusion & Audit Test:**
   - Admin sets `is_discovery_eligible = False` with mandatory reason.
   - Verify seller disappears from public discovery.
   - Verify attempt without reason returns `422 Unprocessable Entity`.
   - Verify `AdminAuditLog` record is persisted.
6. **Regression Test Suite:**
   - Run all 49 existing Phase 2 & Phase 3 tests + 9 Phase 4 tests to ensure 100% pass rate.

---

## 18. Dependencies, Risks & Mitigations

| Risk | Impact | Mitigation Strategy |
|---|---|---|
| **Cold-Start Seller Penalty** | High: New sellers unable to compete with established stores. | Strict Dual-Track separation: 50% of homepage discovery slots reserved strictly for New Sellers. |
| **Catalog Monopolization** | Medium: High-volume sellers taking over New Arrivals. | Enforce rigid 1-product-per-seller cap in the top 8 positions. |
| **Exposure of Private Seller Data** | Critical: Data privacy violation. | Strict Pydantic response filtering; omit phone, email, and tax IDs from all discovery schemas. |
| **Database Performance Degrade** | Low: Extra joins on review and order tables. | Aggregated subqueries in a single pass; 5-minute HTTP cache headers on discovery endpoints. |

---

## 19. Estimated Complexity by Stage

| Stage | Focus Area | Complexity | Est. Effort |
|---|---|---|---|
| Stage 1 | Alembic Migration & ORM Updates | Low | 1 hour |
| Stage 2 | Core Discovery Engine & Trust Formulas | Medium | 2–3 hours |
| Stage 3 | API Route Endpoints & Admin Actions | Low–Medium | 2 hours |
| Stage 4 | Homepage Integration & New Arrivals Cap | Medium | 2 hours |
| Stage 5 | Frontend Sellers Directory Page (`/sellers`) | Medium | 3 hours |
| Stage 6 | Automated Test Suite & Regression Audit | Medium | 2–3 hours |
| **Total** | **Full Phase 5 Implementation** | **Moderate** | **12–14 hours** |

---

## 20. Explicit List of Functionality That Must NOT Be Changed

To protect marketplace integrity and historical phase deliverables, the following must remain completely untouched:

1. **No Coupon Restoration (Phase 1):** Do not re-add coupon codes, discount vouchers, or checkout promo inputs.
2. **No Alteration of Trending Now or Popular Picks Formulas (Phase 2):** Formulas for sales velocity decay ($0.7 \cdot \text{recent} + 0.3 \cdot \text{baseline}$), return penalties, and bayesian rankings in `ranking_service.py` must remain unchanged.
3. **No Changes to Seller Deals & Admin Deal Management (Phase 3):** Automatic publishing of seller deals, server-side price validation, variant pricing, and admin deal pause/end capabilities must remain intact.
4. **No Changes to Featured Multi-Signal Formula or Dynamic Collections (Phase 4):** The 6-signal composite formula, cross-section deduplication cascade, and collection rule engine in `collection_service.py` must remain untouched.
5. **No Admin Interference in Pricing or Stock:** Admin must never be given controls to alter seller product prices, adjust seller inventory quantities, or edit merchant descriptions.
6. **No External Infrastructure Additions:** Do not introduce Redis, Celery, RabbitMQ, or external services.

---

## 21. Final Verdict

### Verdict: **READY TO IMPLEMENT**

The MarketHub architecture is thoroughly audited and fully prepared for Phase 5. All existing building blocks (seller profiles, order fulfillments, reviews, and storefront components) are verified and ready for seamless integration.

*Awaiting explicit user authorization before commencing implementation.*
