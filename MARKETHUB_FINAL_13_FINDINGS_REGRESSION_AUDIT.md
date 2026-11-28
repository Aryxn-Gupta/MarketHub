# MarketHub — Final Read-Only Regression Audit (13 Findings)

**Audit Date:** 2026-11-28  
**Mode:** Read-only regression audit (no application code, tests, configs, or git state modified; only this report was created).  
**Verdict:** **NOT READY TO COMMIT** (1 critical double-discounting regression in `search_products`, plus `backend/tests/search/` environment/sandbox hangs and missing dedicated regression tests for the new fixes).

---

## 1. Test, Lint & Production Build Results

### Backend Test Suite (`backend/tests/`)
- **Complete `backend/tests/` run (`backend\.venv\Scripts\python.exe -m pytest backend/tests -q --tb=short`):**
  - **Did not complete** within 90s in the sandbox; stalled after 18 passing tests (`test_ai_product_discovery.py` + `test_hybrid_search.py`) at `backend/tests/search/test_search_relevance_fixes.py::TestHybridSearchModesAndFallback::test_zero_keyword_with_semantic_is_semantic_not_hybrid` (and `test_index_sync.py` / `test_search_compatibility.py` also stalled after 30s when run separately).
- **All non-search `backend/tests/` (`backend\.venv\Scripts\python.exe -m pytest backend/tests --ignore=backend/tests/search -q --tb=short`):**
  - **Exact Result:** **`331 passed in 139.22s (0:02:19)`** (0 failures, 0 errors).
  - Covers all core APIs, deal lifecycle (`test_admin_deal_management.py`, `test_phase3_seller_offers.py`), pricing architecture (`test_pricing_architecture.py`), PDP AI (`test_pdp_ai_features.py`), reviews/inquiries (`test_reviews_inquiries_delivery.py`), homepage/featured (`test_homepage_management.py`, `test_personalized_featured.py`), seller QA & audit logging (`test_phase4_seller_qa.py`, `test_seller_complete_audit_logging.py`), and Google Auth (`test_google_auth.py`).

### Frontend Lint & Production Build
- **`npm run lint` (`eslint .`):** **Passed** (exit code 0, 0 errors/warnings).
- **`npm run build` (`tsc -b && vite build`):** **Passed** in **776ms** (163 modules transformed, clean `dist/` output).

---

## 2. Specific Regression Findings (7 Requested Areas)

### 2.1 Multi-Variant Meilisearch Effective-Price Filtering & Sorting — **CRITICAL REGRESSION**
1. **Double-Discounting in `search_products` (`backend/search_service.py:199-213, 1403-1408` + `backend/app/services/offer_service.py:463-496`):**
   - `build_product_document` (`backend/product_document.py:283-286`) and `build_product_documents` (`backend/product_document.py:363-366`) already write the discounted `offer_price` into Meilisearch `doc["price"]`.
   - `normalize_meilisearch_hit` (`backend/search_service.py:199-213`) maps `hit["price"]` directly to `PublicProductItem.price` **without** setting `specifications["has_deal"]` or `specifications["original_price"]`.
   - `search_products` (`backend/search_service.py:1403-1408`) then calls `apply_active_offers_to_public_items(db, resp.products)`. Because `specs.get("has_deal") and specs.get("original_price")` is `False` (`offer_service.py:468`), `apply_active_offers_to_public_items` treats the already-discounted `it.price` as `base_price` and applies `compute_offer_price_for_base` a **second time** (e.g., 20% OFF on ₹1,000 → ₹800 in Meilisearch → ₹640 in API response).
2. **Multi-Variant & Percentage Deal Indexing Gaps (`backend/product_document.py:211-229, 268-286, 344-366`):**
   - `build_product_document` / `build_product_documents` read `active_offer.offer_price` (the parent/lowest-offer snapshot) rather than calling `compute_offer_price_for_base(min_variant_price, active_offer)` for product-level `PERCENTAGE` or `FIXED_PRICE` deals on multi-variant products.
   - `min_price` / `max_price` in `_format_row_to_document` (`product_document.py:213-214, 228-229`) still store raw `min_variant_price` / `max_variant_price` and are not in `FILTERABLE_ATTRIBUTES` or `SORTABLE_ATTRIBUTES` (`backend/meilisearch_client.py:50-63`).
   - `PostgresqlRetriever` (`search_service.py:675-693`) filters/sorts on `Product.price` before `apply_active_offers_to_public_items` mutates `resp.products`.

### 2.2 Suspended Seller Product Rejection in Cart & Checkout
- **Protected at Mutation & Checkout (`backend/app/core/dependencies.py:359-362`):** `_sellable_products_query` enforces `User.account_status == "ACTIVE"` and `User.deleted_at.is_(None)`. `add_to_cart`, `update_cart_item_quantity`, `get_checkout_summary`, `create_customer_order`, and `add_to_wishlist` all use `_get_sellable_product`.
- **Remaining UX Gap (`backend/app/services/cart_service.py:27-37`):** `build_cart_response` (`GET /api/cart`) queries `Product` directly without checking `User.account_status == "ACTIVE"`, `User.deleted_at.is_(None)`, or `Product.moderation_status == "APPROVED"`, so pre-existing cart items from a newly suspended seller still display `is_available=True` until quantity update or checkout rejects them.

### 2.3 Hidden Review Filtering
- **Schema Observation:** `ProductReview` (`backend/app/models/product.py:106-131`) has no `moderation_status` or `is_hidden` column; hiding is stored by overwriting `comment` with `"[This review has been removed by platform moderation for violating guidelines.]"` (`backend/app/api/routes/admin.py:4055`).
- **Filtered Endpoints:** `get_seller_reviews` (`seller.py:3456-3466, 3523`), `get_public_product` (`products.py:495-498`), `get_product_reviews` (`products.py:755-756, 806`), `get_public_store_profile` (`stores.py:177-180`), and `moderate_admin_review` (`admin.py:4114-4118`) all exclude hidden reviews consistently.
- **Minor Gaps:** `seller.py:5152-5157` (demand insights review count/avg) does not filter hidden reviews, and `products.py:801` (`can_review`) evaluates `True` when a user's own review was hidden (though `POST /reviews` at line 842 still blocks duplicates).

### 2.4 Homepage Metadata Cache Invalidation Timing & Transaction Safety
- `backend/search_sync.py:90-113` calls `_invalidate_homepage_cache_safe()` inside `enqueue_product_sync`, `enqueue_product_removal`, and `enqueue_seller_sync` **before** `db.commit()`.
- **Risks:**
  1. **Pre-commit race / rollback:** A concurrent `GET /api/homepage` between `enqueue_*` and `db.commit()` (or a subsequent rollback) can repopulate `_METADATA_CACHE` with pre-commit DB state for up to 5 minutes (`_METADATA_CACHE_TTL_SECONDS`).
  2. **Multi-worker:** `_METADATA_CACHE` (`homepage_service.py:209-221`) is an in-memory per-process dict; in multi-worker deployments, other workers retain stale metadata until their 5-minute TTL expires.

### 2.5 Expired Deal Resume & Outbox Atomicity
- **Expired branch (`backend/app/api/routes/admin.py:4708-4716`):** Fixed — `offer.status = "EXPIRED"` and `search_sync.enqueue_product_sync` now commit atomically before raising `HTTPException(400)`.
- **Non-expired resume branch (`admin.py:4724-4750`):** Still calls `db.commit()` at line 4724 **before** `search_sync.enqueue_product_sync` at line 4727, relying on a second `db.commit()` at line 4750.

### 2.6 Percentage Deals Across Single-Variant & Multi-Variant Products
- **Backend (`offer_service.py:317-405`):** `compute_offer_price_for_base` and `get_effective_pricing` handle single-variant and multi-variant percentage deals accurately. `get_eligible_deals` (`offer_service.py:578-596`) still returns stored `off.original_price` / `off.offer_price` and has a guard at line 591 (`off_price > float(prod.price)`) that can exclude a variant-level deal whose `offer_price > product.price`.
- **Frontend (`src/components/seller/SellerOffersTab.tsx:175, 227-252`):** `discount_value` is now sent for `PERCENTAGE` deals. However, `currentBasePrice` uses `selectedProduct.price` when no variant is selected, which can differ from `active_vars[0].price` validated by `validate_offer_parameters` (`offer_service.py:205-206`) on single-variant products.

### 2.7 Deals Page Add-to-Cart & CartDrawer
- **Deals Page (`src/pages/buyer/DealsPage.tsx:167-209`):** `handleQuickAdd` now calls `cartService.addToCart` with `variantId: deal.variant_id ?? null` and checks `!res.success`.
  - **Remaining caveats:** `cartService.addToCart` (`src/services/cartService.ts:191-249`) returns `{ success: true }` synchronously and syncs to backend asynchronously (`void this.syncItemToBackend(...)`), so backend rejections (e.g., suspended seller 409/400) occur after the UI toast. Also, product-level deals (`deal.variant_id == null`) on multi-variant products do not prompt for variant selection on `/deals` (`POST /api/cart` assigns `_get_default_variant` on backend while local state has `variantId: null` until sync).
- **CartDrawer (`src/components/cart/CartDrawer.tsx:176-218`):** Clicking a cart item's image or name now closes the drawer and opens its PDP via `onSelectProduct`.

---

## 3. Unaffected Core Surfaces & Test Coverage Review

- **Unaffected Surfaces:**
  - **Featured Products, Popular Now, Trending Now (`homepage_service.py`, `homepage.py`):** Serialize pre-discount prices and apply `apply_active_offers_to_public_items` once — no double-discounting.
  - **Seller & Admin Dashboards:** `AdminOffersTab.tsx`, `AdminSellerProductsTab.tsx`, `SellerOffersTab.tsx`, and `admin.py` defensive guards remain clean.
  - **CategoryPage & SearchResultsPage:** Simplified UI (department/facet pills removed) without broken state.
- **New & Modified Tests Reviewed:**
  - `backend/tests/test_personalized_featured.py`: Added `test_auto_embedding_refresh_worker_routes_approved_vs_ineligible` (unit-tested with mocks, passing).
  - `backend/tests/test_seller_complete_audit_logging.py`: Updated `test_seller_support_ticket_audit_logging` to pass valid Bearer `HTTPAuthorizationCredentials` after `user_id` spoofing fix (passing).
  - **Coverage Gap:** No new automated tests were added for the 13 cross-feature fixes (Meilisearch `search_products` + `apply_active_offers_to_public_items`, `stores.py` suspended seller & deal pricing, `wishlist.py` deal pricing & sellable check, `ask_product_ai` deal pricing, `DealsPage` add-to-cart, `CartDrawer` item PDP click).

---

## 4. Exact Modified & Untracked Files (`git status -s`)

### Modified (`M`)
- `backend/app/api/routes/admin.py`
- `backend/app/api/routes/homepage.py`
- `backend/app/api/routes/products.py`
- `backend/app/api/routes/seller.py`
- `backend/app/api/routes/stores.py`
- `backend/app/api/routes/support.py`
- `backend/app/api/routes/wishlist.py`
- `backend/app/core/dependencies.py`
- `backend/app/schemas/base.py`
- `backend/app/schemas/product.py`
- `backend/app/services/embedding_service.py`
- `backend/app/services/homepage_service.py`
- `backend/app/services/offer_service.py`
- `backend/app/services/similarity_service.py`
- `backend/product_document.py`
- `backend/search_service.py`
- `backend/search_sync.py`
- `backend/taxonomy.py`
- `backend/tests/test_personalized_featured.py`
- `backend/tests/test_seller_complete_audit_logging.py`
- `src/components/Navbar.tsx`
- `src/components/admin/AdminOffersTab.tsx`
- `src/components/admin/AdminSellerProductsTab.tsx`
- `src/components/cart/CartDrawer.tsx`
- `src/components/seller/SellerOffersTab.tsx`
- `src/constants/auth.ts`
- `src/modules/storefront/layouts/StorefrontLayout.tsx`
- `src/pages/buyer/CategoryPage.tsx`
- `src/pages/buyer/DealsPage.tsx`
- `src/pages/buyer/ProductDetailPage.tsx`
- `src/pages/buyer/SearchResultsPage.tsx`
- `src/services/adminService.ts`
- `src/services/productService.ts`
- `src/services/reviewService.ts`
- `src/services/sellerService.ts`
- `src/styles/components/DealsPage.css`
- `src/styles/components/ProductDetailPage.css`
- `src/styles/global.css`
- `src/types/admin.ts`
- `src/types/product.ts`

### Untracked (`??`)
- `MARKETHUB_ACTUAL_BUG_INVESTIGATION.md`
- `MARKETHUB_FINAL_13_FINDINGS_REGRESSION_AUDIT.md`
- `MARKETHUB_FULL_PROJECT_AUDIT_REPORT.md`
- `backend/AI_IMPLEMENT.md`
- `backend/app/services/pdp_ai_service.py`
- `backend/data/`
- `backend/scripts/build_india_catalog_json.py`
- `backend/scripts/fix_catalog_images_and_remove_off.py`
- `backend/scripts/import_catalog_json.py`
- `backend/tests/test_pdp_ai_features.py`
- `backend/uploads/products/` (11 product `.jpg` images)
- `src/components/CompareTray.tsx`
- `src/components/admin/AdminProductInspectModal.tsx`
- `src/components/pdp/`
- `src/services/compareService.ts`

---

## 5. Commit Readiness Decision

**NOT READY TO COMMIT**

**Blockers to resolve before committing:**
1. **Fix double-discounting in `search_products`** (`backend/search_service.py` `normalize_meilisearch_hit` must populate `specifications["has_deal"]` and `specifications["original_price"]` from Meilisearch `hit`, or `apply_active_offers_to_public_items` must not re-discount Meilisearch hits whose `price` is already `offer_price`).
2. **Add targeted regression tests** for the 13 fixes (especially `search_products` deal pricing, `stores.py` suspended seller rejection, and `admin.py` expired deal resume outbox).
3. **Verify `backend/tests/search/`** in an environment with network/Meilisearch/LLM timeouts mocked or configured so the full `backend/tests/` suite completes cleanly without hanging.
