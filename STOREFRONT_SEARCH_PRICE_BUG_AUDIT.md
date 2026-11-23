# MarketHub Storefront Search & Pricing Bug Investigation Audit Report

**Date:** November 23, 2026  
**Auditor:** Antigravity AI Engineering Team  
**Scope:** Customer-Facing Storefront Search, Product Detail Page (PDP) Pricing, Seller Dashboard Pricing, Category Taxonomy, and Data Synchronization  
**Investigation Mode:** READ-ONLY (No code, database records, or index documents modified)  
**Target Environment:** MarketHub Monorepo (FastAPI / PostgreSQL / Meilisearch / React Vite)

---

## Executive Summary

An exhaustive investigation was conducted on MarketHub's storefront to diagnose two critical customer-facing defects and an unexpected taxonomy pollution anomaly:

1. **Bug 1 (Search Not Working):** Searching `"iphone"` on the customer storefront returns *"No products found"*, despite the presence of 4 eligible iPhone listings (`Iphone 15 Pro`, `Iphone 16 Pro`, `Iphone 17 Pro`, `Iphone 18 Pro`) in PostgreSQL.
   - **Root Cause:** A test run on `2026-11-20 07:16:54` (Meilisearch Tasks 14068–14077) deleted and recreated the `products` Meilisearch index. The catalog of 1,189 eligible database products was never reindexed. Only 25 isolated documents exist in Meilisearch. Because Meilisearch is operational and returns HTTP 200 with 0 hits, `HybridSearchCoordinator` treats this as a clean empty match and **never falls back to PostgreSQL**. Directly querying PostgreSQL fallback returns all 4 iPhones with 100% accuracy.

2. **Bug 2 (Product Price Mismatch):** Seller Dashboard displays `Iphone 17 Pro` at **₹50,018.90**, whereas Customer PDP (`/products/47`) displays **₹899.00**.
   - **Root Cause:** Data discrepancy between `products.price` (parent table, ₹50,018.90) and `product_variants.price` (child table, ₹899.00 for Variant 23). A historical bulk price adjustment on `2026-11-17 17:09:07` added ₹50,000 to Category 1 parent listings. On the frontend, `SellerProductsTab.tsx` and `ProductCard.tsx` bind to `product.price`, whereas `ProductDetailPage.tsx` binds to `selectedVariant.price`. Stale responses or caching are **not** involved; both APIs return accurate but divergent database records.

3. **Taxonomy Anomaly ("Audit Category ec91e5aef9"):**
   - **Root Cause:** Test fixture leakage from `tests/test_phase1_pagination.py`. The test suite writes directly to the primary database without rollback or teardown. The category filter in `backend/app/api/routes/categories.py` only excludes `~Category.name.ilike("%test%")`, failing to filter out `"Audit Category ..."`.

---

## BUG 1: Search Not Working

### 1.1 Symptoms & Customer Experience
- A shopper types `"iphone"` in the navbar search input or searches at `/search?q=iphone`.
- The storefront displays the empty state: *"No products found matching 'iphone'"*.
- Simultaneously, the merchant dashboard (`Zam Zam Electronics`, Seller ID: 148) shows active, approved inventory for `Iphone 15 Pro`, `Iphone 16 Pro`, `Iphone 17 Pro`, and `Iphone 18 Pro`.

### 1.2 Complete End-to-End Search Flow Trace

```
[Storefront UI]
       │
       ▼ (1) GET /api/search/products?q=iphone&page=1&limit=10&sort=relevance
[Search API Route: backend/app/api/routes/search.py]
       │
       ▼ (2) search_service.search_products(db, q='iphone', ...)
[Query Understanding: backend/query_understanding.py]
       │  - raw_query: 'iphone'
       │  - normalized_query: 'iphone'
       │  - is_broad_category_intent: False
       │  - search_strategy: 'direct'
       ▼ (3) _hybrid_coordinator.search(...)
[Hybrid Search Coordinator: backend/search_service.py]
       │
       ├───► (3a) MeilisearchRetriever.search()
       │          │
       │          ▼ GET http://localhost:7700/indexes/products/search
       │            Query: "iphone", filter: "is_in_stock = true", matchingStrategy: "all"
       │            Response: HTTP 200 OK, hits: [], totalHits: 0
       │
       ├───► (3b) SemanticVectorRetriever: Disabled / 0 vector candidates
       │
       ▼ (4) Coordinator Decision Matrix (Lines 753–755):
             `meili_response is not None` (HTTP 200 received with 0 hits)
             Returns meili_response with search_mode="keyword", total=0, products=[]
       │
       X (5) PostgresqlRetriever is BYPASSED (Never triggered because Meilisearch did not throw an exception)
       │
       ▼ (6) HTTP 200 JSON Response: { "total": 0, "products": [], "search_mode": "keyword" }
[Frontend: src/pages/buyer/SearchResultsPage.tsx]
       │
       ▼ Renders "No products found" empty state
```

### 1.3 Technical Audit of Components

#### A. PostgreSQL Catalog State
Querying PostgreSQL for products matching `%iphone%`:
```sql
SELECT id, name, price, stock_quantity, is_active, moderation_status, seller_id, category_id 
FROM products 
WHERE name ILIKE '%iphone%';
```
**Actual Database Records Found (4 products):**
| ID | Product Name | Parent Price | Stock | Active | Moderation | Seller ID | Shop Name | Variants Count |
|---|---|---|---|---|---|---|---|---|
| **45** | Iphone 15 Pro | ₹50,014.70 | 54 | `true` | `APPROVED` | 148 | Zam Zam Electronics | 4 variants |
| **46** | Iphone 16 Pro | ₹50,016.79 | 46 | `true` | `APPROVED` | 148 | Zam Zam Electronics | 3 variants |
| **47** | Iphone 17 Pro | ₹50,018.90 | 44 | `true` | `APPROVED` | 148 | Zam Zam Electronics | 3 variants |
| **48** | Iphone 18 Pro | ₹50,021.00 | 45 | `true` | `APPROVED` | 148 | Zam Zam Electronics | 3 variants |

All 4 products satisfy all criteria of `public_product_filters()`:
- Seller (User 148: Jamal Bhai) has role `SELLER`, `account_status = ACTIVE`, and approved `SellerApplication` (ID 80: Zam Zam Electronics).
- `Product.is_active = true`, `Product.moderation_status = 'APPROVED'`, `Product.price > 0`.
- Each product has multiple active, stocked variants with `stock_quantity > 0`.
- **PostgreSQL Fallback Execution:** When `search_service.execute_postgresql_fallback_search(db, q="iphone")` is executed directly, it returns **all 4 products** (`total: 4, search_mode: 'postgresql_fallback'`).

#### B. Meilisearch State & Index Audit
- **Connection & Health:** Meilisearch server at `http://localhost:7700` is healthy (Version: `1.30.1`, commit `7d0633df`).
- **Index Configuration:** Index `products` exists. Primary key: `id`.
  - `searchableAttributes`: `["name", "sku", "category_name", "description", "seller_name"]`
  - `filterableAttributes`: `["category_id", "price", "stock_quantity", "seller_id", "is_in_stock"]`
  - `sortableAttributes`: `["created_at", "price"]`
- **Total Documents in Index:** **25 documents** (compared to 1,248 total products and 1,189 eligible products in PostgreSQL).
- **Index Document Lookup for ID 47:**
  ```
  MeilisearchApiError: Document `47` not found (code: document_not_found, status_code: 404)
  ```
- **Task History Audit:**
  - Tasks 14068 to 14077 executed on `2026-11-20 07:16:54`:
    - `Task 14068`: `type=indexDeletion, status=succeeded, deletedDocuments=30`
    - `Task 14070`: `type=indexCreation, status=succeeded, primaryKey='id'`
    - `Task 14071-14075`: `type=settingsUpdate, status=succeeded`
    - `Task 14077`: `type=indexDeletion, status=succeeded, deletedDocuments=30`
  - Following the recreation of the index, bulk reindexing (`reindex_meilisearch.py`) was **never executed**.
  - Subsequent tasks (14078–14094) only inserted 25 individual test products.
  - As a result, 1,164 active catalog products (including all iPhones) are completely absent from Meilisearch.

#### C. Synchronization & Outbox Mechanism
- **Transactional Outbox (`search_sync_outbox`):**
  - Table exists and contains 1,298 historical jobs (`SUCCEEDED: 1298`).
  - Products 45–48 have 54 historical sync jobs in the outbox; however, their last jobs were completed on `2026-11-17 17:09:07`—**three days prior to the index wipe on Nov 20**.
  - The incremental sync worker (`SearchSyncWorker`) is designed to capture updates when seller actions occur. When tested via `build_product_document(db, 47)`, the document generation completed with zero errors and produced a valid document with `is_in_stock = True`.
  - However, incremental synchronization cannot compensate for a completely unpopulated bulk index.

#### D. Fallback Logic Flaw in Backend
In `backend/search_service.py` (lines 753–784):
```python
# Case B: Meilisearch succeeded and semantic produced no results (or disabled) -> keyword mode
if meili_response is not None:
    meili_response.search_mode = "keyword"
    return meili_response
...
# Case D: Both Meilisearch and Semantic failed/unavailable -> postgresql_fallback mode
logger.warning("Meilisearch and semantic retrieval unavailable. Executing postgresql_fallback search.")
pg_resp = self.postgres_retriever.search(...)
```
The fallback mechanism conflates **engine connectivity** with **result completeness**. When Meilisearch is reachable but missing index records, it returns `hits: []`. The backend treats this as a valid search completion, preventing the PostgreSQL fallback from ever engaging.

---

## BUG 2: Product Price Mismatch

### 2.1 Symptoms & Customer Experience
- In the Seller Dashboard (`SellerProductsTab.tsx`), `Iphone 17 Pro` (Product #47) displays a price of **₹50,018.90**.
- On the Customer Product Detail Page (`/products/47`), the exact same product displays **₹899.00**.
- Adding the product to the shopping bag or proceeding to checkout bills the buyer at **₹899.00**, representing an unintended 98.2% discount against the seller's expected price.

### 2.2 Deep Data & API Trace

```
PostgreSQL: products (id=47)
  ├── price = 50018.90
  │
  └── PostgreSQL: product_variants (product_id=47)
        ├── Variant 23: Matte Stealth Black  ── price = 899.00 (stock = 28)
        ├── Variant 24: Arctic Platinum White ── price = 999.00 (stock = 12)
        └── Variant 25: Midnight Navy        ── price = 899.00 (stock = 4)
```

#### A. Database Values Comparison
| Entity | ID / SKU | Title / Name | Price in DB | Stock | Created At | Updated At |
|---|---|---|---|---|---|---|
| `products` | ID: 47 / `I-P-17-P` | Iphone 17 Pro | **₹50,018.90** | 44 | 2026-10-30 12:48:31 | 2026-11-17 17:09:07 |
| `product_variants` | ID: 23 / `I-P-17-P-BLK` | Matte Stealth Black | **₹899.00** | 28 | 2026-11-03 11:48:07 | 2026-11-16 17:59:00 |
| `product_variants` | ID: 24 / `I-P-17-P-WHT` | Arctic Platinum White | **₹999.00** | 12 | 2026-11-03 11:48:07 | 2026-11-03 11:48:07 |
| `product_variants` | ID: 25 / `I-P-17-P-NVY` | Midnight Navy | **₹899.00** | 4 | 2026-11-03 11:48:07 | 2026-11-06 12:48:02 |

#### B. API Response Comparison

1. **Seller Products API (`GET /api/seller/products?search=Iphone%2017`):**
   ```json
   {
     "products": [
       {
         "id": 47,
         "name": "Iphone 17 Pro",
         "price": "50018.90",
         "stock_quantity": 44,
         "variants_count": 3
       }
     ]
   }
   ```
   *Behavior:* Returns `Product.price`. Does not return or summarize child variant prices.

2. **Public PDP API (`GET /api/products/47`):**
   ```json
   {
     "id": 47,
     "name": "Iphone 17 Pro",
     "price": "50018.90",
     "stock_quantity": 44,
     "variants": [
       {
         "id": 23,
         "sku": "I-P-17-P-BLK",
         "title": "Matte Stealth Black",
         "price": "899.00",
         "stock_quantity": 28,
         "is_in_stock": true
       },
       {
         "id": 24,
         "sku": "I-P-17-P-WHT",
         "title": "Arctic Platinum White",
         "price": "999.00",
         "stock_quantity": 12,
         "is_in_stock": true
       },
       {
         "id": 25,
         "sku": "I-P-17-P-NVY",
         "title": "Midnight Navy",
         "price": "899.00",
         "stock_quantity": 4,
         "is_in_stock": true
       }
     ]
   }
   ```
   *Behavior:* Returns `Product.price` as well as the complete `variants` array.

#### C. Frontend UI Resolution Discrepancy

1. **Seller Dashboard (`src/components/seller/SellerProductsTab.tsx`, line 1038):**
   ```tsx
   <td style={{ fontWeight: 700, color: 'var(--color-primary-dark)' }}>
     {formatPrice(p.price)}
   </td>
   ```
   Directly formats `p.price` (`50018.90`), rendering **₹50,018.90**.

2. **Customer PDP (`src/pages/buyer/ProductDetailPage.tsx`, lines 243–245, 417–431, 1076):**
   ```tsx
   // 1. Initial selection defaults to first in-stock variant
   if (data.variants && data.variants.length > 0) {
     const firstInStock = data.variants.find((v) => v.stock_quantity > 0) || data.variants[0]
     setSelectedVariantId(firstInStock.id) // selects Variant 23
   }

   // 2. priceMetrics evaluates selectedVariant first:
   const sellingPrice = selectedVariant
     ? typeof selectedVariant.price === 'number'
       ? selectedVariant.price
       : parseFloat(String(selectedVariant.price)) || 0
     : typeof product.price === 'number'
     ? product.price
     : parseFloat(String(product.price)) || 0

   // 3. Rendered output:
   <span className="pdp-selling-price">{priceMetrics.formattedPrice}</span>
   ```
   Because `selectedVariant` is Variant 23, `selectedVariant.price` (`899.00`) overrides `product.price`, rendering **₹899.00**.

3. **Storefront Product Card (`src/components/ProductCard.tsx`, lines 48–51, 271):**
   ```tsx
   const sellingPrice = typeof product.price === 'number'
     ? product.price
     : parseFloat(String(product.price)) || 0
   <span className="product-price">{formatPrice(sellingPrice)}</span>
   ```
   The product card on the homepage and search catalog renders `product.price` (**₹50,018.90**). When a customer clicks on the card, the page transitions to PDP, where the price drops to **₹899.00**.

### 2.3 Historical Cause of the Price Split
Audit logs in `seller_audit_logs` reveal what occurred on `2026-11-17 17:09:07`:
- **Log ID 23:**
  ```json
  {
    "action": "BULK_PRICE_UPDATE",
    "category": "PRODUCT",
    "entity_name": "14 products",
    "new_values": {
      "category_id": 1,
      "fixed": 50000.0,
      "pct": null,
      "updated_count": 14
    },
    "created_at": "2026-11-17 17:09:07.224598+05:30"
  }
  ```
- Before this update, the base product price was ₹18.90 (a test/dummy value). Adding ₹50,000 produced ₹50,018.90.
- In earlier versions of `bulk_update_product_prices` (prior to commit `14b50dd`), variant prices were not updated when fixed price increments were executed on parent products, or the variants had already been created separately with lower prices (₹899 / ₹999).
- While stock has automated synchronization (`_sync_parent_stock_from_variants`), **price has no synchronization mechanism**. `Product.price` and `ProductVariant.price` are decoupled columns.

### 2.4 Caching & Stale Response Verification
- Responses were validated against direct database state.
- Both endpoints (`/api/seller/products` and `/api/products/47`) execute live SQL queries without an HTTP cache layer (e.g., Redis or reverse proxy caching).
- **Conclusion:** Caching and stale responses are **not** involved. The discrepancy originates from differing database column values and divergent frontend field resolution.

---

## ADDITIONAL CHECKS

### 3. Unexpected "Audit Category ec91e5aef9" in Storefront Categories

#### Root Cause Analysis
1. **Source of Creation:**
   In `tests/test_phase1_pagination.py` (lines 28–36):
   ```python
   @pytest.fixture
   def pagination_data():
       db = SessionLocal()
       suffix = uuid.uuid4().hex[:10] # generated "ec91e5aef9"
       ...
       category = models.Category(name=f"Audit Category {suffix}", slug=f"audit-category-{suffix}")
       db.add_all([admin, buyer, other_buyer, seller, other_seller, category])
       db.flush()
   ```
   The test runs against the production/development database instead of an isolated test database, commits rows, and lacks any fixture cleanup or database teardown.
2. **Defective Public Filter:**
   In `backend/app/api/routes/categories.py` (lines 79–86):
   ```python
   categories = (
       db.query(Category)
       .filter(
           ~Category.name.ilike("%test%"),
           ~Category.slug.ilike("%test%"),
       )
       .order_by(Category.name.asc())
       .all()
   )
   ```
   The query only excludes terms containing `"test"`. The category name `Audit Category ec91e5aef9` does not contain `"test"`, so it passes the filter and is served to the storefront via `/api/categories` and `/api/public/categories`.
3. **Associated Products:**
   The test created 4 associated products (IDs 4078, 4079, 4080, 4081) linked to this category with names like `Audit In Stock ec91e5aef9`, which are marked active and approved.

### 4. Product & Category Data Consistency
- Standard catalog categories (Electronics, Fashion, Home & Living, Books & Stationery, Art & Collectibles) each contain ~200 active products.
- Products created by test runs remain permanently in the database due to lack of environment isolation between test fixtures and operational catalog data.

### 5. Seller Updates Reflection on Storefront
- **Direct PDP:** Seller product edits reflect immediately on the PDP for simple products (no variants). For variant products, editing the parent price in the seller form does not modify variant prices, so customer PDP continues displaying the old variant price.
- **Search Catalog:** Seller edits enqueue an outbox job to `search_sync_outbox`. However, because Meilisearch is missing 98% of the catalog, search results remain broken for the majority of products until a full reindex occurs.

### 6. Source of Truth for Price Calculations
- **Cart (`cart_service.py:34`):**
  `unit_price = Decimal(str(var.price)) if var else Decimal(str(prod.price))`
- **Checkout (`checkout.py:153`):**
  `unit_price = Decimal(str(var.price)) if var else Decimal(str(prod.price))`
- **Product Card (`ProductCard.tsx:48`):**
  `sellingPrice = typeof product.price === 'number' ? product.price : ...`
- **PDP (`ProductDetailPage.tsx:419`):**
  `sellingPrice = selectedVariant ? selectedVariant.price : product.price`
- **Seller Dashboard (`SellerProductsTab.tsx:1038`):**
  `formatPrice(p.price)`
- **Inconsistency:** For variant products, the backend billing engines (cart/checkout) and the customer PDP treat `ProductVariant.price` as the source of truth, whereas the Seller Dashboard list table and storefront catalog cards treat `Product.price` as the source of truth.

---

## Comparative Evidence Table

| Check Item | Customer Storefront | Seller Dashboard | PostgreSQL Database | Meilisearch Index |
|---|---|---|---|---|
| **Search `"iphone"`** | "No products found" | Shows 4 iPhone listings | 4 active, approved listings (IDs 45–48) | 0 hits (Document 47 not indexed) |
| **Iphone 17 Pro Price** | **₹899.00** (PDP) / ₹50,018.90 (Card) | **₹50,018.90** (Table) | `products.price` = 50018.90, `variants.price` = 899.00 | Document absent |
| **Catalog Document Count** | 25 products searchable | 1,248 products listed | 1,248 total (1,189 eligible) | **25 documents** |
| **Storefront Categories** | Includes "Audit Category ec91e5aef9" | Category ID 861 present | Category ID 861 present | N/A |
| **Checkout Billed Price** | **₹899.00** | Expects ₹50,018.90 | `order_items.price_at_purchase` = 899.00 | N/A |

---

## File & Table Reference Mapping

### Relevant Backend File Paths
- `backend/search_service.py` (Search retrieval coordinator, Meili retriever, Postgres fallback)
- `backend/product_document.py` (Meilisearch document formatting and eligibility query)
- `backend/reindex_meilisearch.py` (Bulk indexing utility)
- `backend/search_sync.py` & `backend/search_sync_worker.py` (Outbox queue and async sync worker)
- `backend/app/api/routes/products.py` (Storefront product retrieval `/api/products/{id}`)
- `backend/app/api/routes/seller.py` (Seller product management and bulk price updates)
- `backend/app/api/routes/categories.py` (Category listing and exclusion filters)
- `backend/app/api/routes/checkout.py` & `backend/app/services/cart_service.py` (Pricing logic for cart/orders)

### Relevant Frontend File Paths
- `src/pages/buyer/SearchResultsPage.tsx` (Storefront search view and state management)
- `src/pages/buyer/ProductDetailPage.tsx` (PDP pricing and variant selector)
- `src/components/ProductCard.tsx` (Catalog product card pricing display)
- `src/components/seller/SellerProductsTab.tsx` (Seller dashboard product table and bulk pricing)

### API Endpoints & Database Tables Involved
- **Endpoints:**
  - `GET /api/search/products`
  - `GET /api/products/{product_id}`
  - `GET /api/seller/products`
  - `POST /api/seller/products/bulk-price-update`
  - `GET /api/categories`
- **Database Tables:**
  - `products` (Parent catalog items, `price`, `stock_quantity`, `is_active`, `moderation_status`)
  - `product_variants` (SKU variants, `price`, `stock_quantity`, `is_active`)
  - `search_sync_outbox` (Transactional outbox for Meilisearch sync)
  - `categories` (Taxonomy categories)
  - `seller_audit_logs` (Audit trails for bulk updates and product edits)

---

## Recommended Fixes in Execution Order

```
[Phase 1: Immediate Remediation]
  Step 1: Execute Bulk Reindexing (reindex_meilisearch.py)
  Step 2: Clean up Test Fixture Leakage (Category 861 and dummy products)
          │
[Phase 2: Backend Architecture Fixes]
  Step 3: Update HybridSearchCoordinator Fallback Logic
  Step 4: Synchronize Parent Product Price with Variant Prices
  Step 5: Tighten Public Category Query Filters
          │
[Phase 3: Frontend Alignment]
  Step 6: Align ProductCard and Seller Dashboard Variant Pricing
  Step 7: Add Test Isolation Fixtures in pytest
```

### Step 1: Execute Full Catalog Bulk Reindexing (Immediate P0)
- Run `python backend/reindex_meilisearch.py --batch-size 500`.
- This will upsert all 1,189 eligible database products into Meilisearch without modifying any code or database records.
- Immediately restores searchability for `"iphone"`, laptops, apparel, and all merchant listings.

### Step 2: Implement Transparent Fallback on Empty Meilisearch Results (Backend P0)
- In `backend/search_service.py`, update `HybridSearchCoordinator.search`:
  If `meili_response` returns 0 hits (`total == 0`), do not immediately return an empty response. Check `PostgresqlRetriever.search()`.
  If PostgreSQL yields results, serve the fallback results with `search_mode="postgresql_fallback"`.
- This ensures that if the search index is ever desynchronized or wiped, shoppers can still find products.

### Step 3: Align Parent Product and Variant Pricing (Backend P1)
- For products with variants:
  - When variants are created or updated, update the parent `products.price` to match the minimum active variant price:
    `prod.price = min(v.price for v in active_variants)`
  - In `bulk_update_product_prices` (`backend/app/api/routes/seller.py`), ensure both `prod.price` and `var.price` are consistently updated during bulk fixed or percentage price updates.
  - Add validation: prevent a seller from having a parent price of ₹50,000 while active variants sell for ₹899.

### Step 4: Align Frontend Pricing Representation (Frontend P1)
- In `src/components/ProductCard.tsx`:
  If a product has variants, display the starting price: `From ₹{min_variant_price}` rather than the decoupled `product.price`.
- In `src/components/seller/SellerProductsTab.tsx`:
  If `variants_count > 0`, display the variant price range (e.g., `₹899.00 – ₹999.00`) alongside or instead of the raw parent price.

### Step 5: Filter Test & Audit Categories from Public API (Backend P2)
- In `backend/app/api/routes/categories.py`:
  Add filters to exclude audit patterns:
  ```python
  ~Category.name.ilike("%audit%"),
  ~Category.slug.ilike("%audit%"),
  ```
  Additionally, filter out categories that have zero active merchant products (`having count(Product.id) > 0`).

### Step 6: Enforce Test Database Isolation
- Update `tests/test_phase1_pagination.py` and other test files to use transactions with rollback (`db.rollback()` in pytest teardown) or execute against a dedicated test database (`markethub_test`).

---

## Regression Risks & Required Tests

### Regression Risks
1. **Search Response Latency:** Falling back to PostgreSQL on empty Meilisearch results could increase response times for queries that genuinely match nothing.
   - *Mitigation:* Ensure PostgreSQL search uses existing regex and index-backed queries, with a low candidate limit (e.g., 20).
2. **Pricing Disruption on Existing Orders:** Altering parent prices must not affect historical orders or open carts.
   - *Mitigation:* `order_items` already stores `price_at_purchase` as an immutable snapshot. Keep cart pricing variant-bound.
3. **Meilisearch Reindexing Load:** Running bulk indexing against production Meilisearch could introduce temporary indexing load.
   - *Mitigation:* `reindex_meilisearch.py` already supports batching (`--batch-size 500`) and task waiting to avoid saturating memory.

### Required Verification Tests
1. **Search Flow E2E Test:**
   - Execute query `"iphone"`. Verify response returns 4 products with status 200 and `search_mode in ["keyword", "hybrid"]`.
   - Test typo tolerance (`"iphne"`), category filters, and price bounds.
2. **Pricing Consistency Test:**
   - For Product 47, assert that Seller Dashboard price, Product Card price, and PDP price match or clearly reflect the variant price range (₹899.00 – ₹999.00).
   - Simulate `POST /api/cart/items` for Product 47 (Variant 23) and confirm the line item unit price equals ₹899.00.
3. **Category Sanity Test:**
   - Query `GET /api/categories`. Confirm exactly 6 customer-facing production categories are returned and zero `"Audit Category..."` entries appear.
4. **Outbox Synchronization Test:**
   - Create a test product, verify outbox job generation, execute worker step, and confirm document exists in Meilisearch.

---
*Audit completed with zero modifications to codebase and database records.*
