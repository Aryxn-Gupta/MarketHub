# MarketHub Complete Technical Audit

**Audit date:** 2026-11-03  
**Scope:** Active frontend, backend, database model/migration source, API integration, workflows, security-sensitive paths, and available tests.  
**Mode:** Read-only with respect to application code and databases. This report is the only requested deliverable created by the audit.

## Scope, evidence, and limitations

- The initial worktree contained **224 Git status entries**, including staged, unstaged, and untracked work. Those changes were treated as pre-existing and preserved; no application source file was edited.
- Final verification found **225 Git status entries**; the only additional entry is this untracked report. All pre-existing staged, unstaged, and untracked application work remains untouched. The production build output was directed to a temporary directory outside the repository.
- No migration was run and no database data was read or changed. The actual configured database revision and live schema therefore remain unknown. Credential values in local environment files were not inspected or included.
- Runtime verification was limited to checks that do not access project services. The full database-backed pytest suite was not run: tests use the configured `SessionLocal`, create and commit records, and interact with Meilisearch. Running them against the local configuration could change existing data.
- Findings based on code inspection are labeled as such. Product/business behavior requiring PostgreSQL, Meilisearch, payment, email, or Shiprocket was not represented as end-to-end verified.
- Existing audit documents were not treated as current test evidence; this session's actual test and build output is recorded in section 14.

## 1. Executive Summary

MarketHub is a React/TypeScript single-page application backed by a FastAPI/SQLAlchemy service. The active application includes substantial catalog, seller/admin, buyer cart/checkout/order, review, support, search, and return-related code. It is not accurate to classify the current project as only a storefront: buyer commerce routes and interfaces are present. However, the checkout/payment and post-order return paths have material correctness gaps, and none of these service-backed workflows was exercised end-to-end in this audit.

**Health assessment:** **At risk / not release-ready for a transactional marketplace** until the high-severity inventory, fulfillment timestamp, and eligibility findings are resolved and verified. Search and seller/admin subsystems are comparatively mature in source, but remain operationally unverified without their external services.

The audit recorded **26 actionable or unresolved findings**: 0 Critical, 4 High, 13 Medium, and 9 Low. The High findings affect returns eligibility, inventory consistency, cancellation concurrency, and visibility/purchase eligibility. No general SQL injection, XSS, or universal IDOR defect was established by this static review; that is not equivalent to a penetration test.

| Area | Total Issues | Critical | High | Medium | Low |
|---|---:|---:|---:|---:|---:|
| Frontend | 8 | 0 | 0 | 3 | 5 |
| Backend | 4 | 0 | 3 | 0 | 1 |
| Database | 2 | 0 | 0 | 2 | 0 |
| API Integration | 3 | 0 | 0 | 3 | 0 |
| Security | 3 | 0 | 1 | 2 | 0 |
| Testing / environment | 5 | 0 | 0 | 3 | 2 |
| Documentation / quality | 1 | 0 | 0 | 0 | 1 |
| **Total** | **26** | **0** | **4** | **13** | **9** |

These are assigned to one primary area each to avoid double-counting cross-cutting issues.

**Classification key:** “Confirmed bug” means a deterministic defect is evident from source or tool output; “Potential risk” means impact depends on a race/deployment/data state that was not exercised; “Incomplete feature” means a workflow is present only partially or intentionally not wired; “Unverified behavior” means the current runtime outcome could not safely be tested. For source findings, “confirmed” is source-confirmed, not a claim of live production reproduction.

## 2. Project Architecture

```text
Browser
  React 19 + TypeScript + Vite + CSS
    App.tsx (manual history/popstate route dispatcher)
    components -> services -> API_BASE_URL / fetch
                         |
                         v
FastAPI application (backend/main.py; routes, dependencies, business logic)
  auth.py / schemas.py / models.py / database.py
       |                 |                 |
       v                 v                 +--> PostgreSQL via SQLAlchemy
 Search services       Uploads / static files
  Meilisearch, semantic embeddings, PostgreSQL fallback
  SearchSync outbox + worker
       |
       +--> external Meilisearch service
       +--> optional Shiprocket / notification integrations
```

The frontend is a single Vite project, not a separately routed multi-page app. Navigation is implemented in `src/App.tsx` with browser history APIs rather than a router dependency. Backend API routes and business logic are concentrated in `backend/main.py`; persistence structures are in `backend/models.py`, request/response contracts in `backend/schemas.py`, and connection/session setup in `backend/database.py`.

The design uses a mix of persistent database-backed state and browser storage: auth tokens use tab-scoped `sessionStorage`; cart, theme, recently viewed, and wishlist behavior includes browser-local storage. Product images and return evidence use the local upload/static-files path. Search is a separate integration path with Meilisearch, PostgreSQL fallback, embeddings, synchronization, and an outbox worker.

## 3. Complete Module Inventory and Dependency Overview

### Frontend

- **Entry and navigation:** `src/main.tsx`, `src/App.tsx`
- **Global state and configuration:** `src/context/ThemeContext.tsx`, `src/constants/auth.ts`
- **Components:** root catalog/product/search pages; `src/components/buyer/`; `src/components/cart/`; `src/components/checkout/`; `src/components/seller/`; `src/components/admin/`; store pages; auth, support, and theme components
- **API services:** auth, admin, seller, product, cart, order, address, review, support, store, wishlist, and recently-viewed service modules under `src/services/`
- **Contracts and styles:** `src/types/`, `src/styles/`, `index.html`, Vite and TypeScript configuration
- **Routing:** `/`, search, category, product, store, admin, seller, and seller-registration paths are dispatched by the app. Unknown routes fall back to the storefront.
- **Test coverage:** no frontend test script or React/TypeScript test suite is declared in `package.json`.

### Backend

- **API/application:** `backend/main.py` registers application setup, middleware, startup tasks, route handlers, and business logic.
- **Auth and database:** `backend/auth.py`, `backend/database.py`, `backend/create_admin.py`, `backend/create_tables.py`
- **Contracts and domain:** `backend/schemas.py`, `backend/models.py`
- **Search:** `search_service.py`, `search_sync.py`, `search_sync_worker.py`, `meilisearch_client.py`, `product_document.py`, `query_understanding.py`, `taxonomy.py`, `embeddings.py`, and reindex/reconciliation/embedding scripts
- **Integrations/support:** `shipping_providers.py`, `notifications.py`
- **Schema history:** `backend/alembic.ini`, `backend/alembic/env.py`, and the version scripts listed below
- **Tests and data utilities:** root `tests/`, `backend/tests/search/`, seed scripts, and maintenance scripts. `backups/` contains historical snapshots, not active runtime modules.

### Database domain inventory

The active model imports and migration history cover users and seller applications; categories, products, variants, and inventory adjustments; orders and order items; return requests, pickup and tracking events, and refunds; support queries/replies; product reviews/votes; addresses; carts/items; wishlists/items; and search synchronization outbox records. A static model/migration mismatch is detailed in DB-001 and DB-002.

### API inventory and integration status

The FastAPI application has route groups for auth; public product catalog/search/reviews/delivery/inquiries; seller applications, product/inventory/variant management, orders, returns, refunds, reviews, inquiries, store profile and analytics; admin users, seller applications, products, support and orders; buyer addresses, cart, checkout, orders and returns; public seller stores; and a tracking webhook. Frontend services also wire wishlist-related paths, while the wishlist UI itself is browser-local. The exact browser-side endpoint families found include:

| Domain | Frontend calls / paths |
|---|---|
| Auth | `POST /api/auth/signup`, `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout` |
| Catalog/search | `GET /api/products`, `GET /api/products/{id}`, `GET /api/search/products`, delivery check, `GET` product inquiries, and product reviews; product questions are submitted through support with a product ID |
| Seller | Registration/draft/apply/status, dashboard and overview, categories, profile/store, upload, products, inventory, fulfillment, returns/pickups, refunds, reviews and inquiries |
| Admin | Stats, users, seller applications/review, support queries/replies, and product moderation; admin order constants exist but are unused by the UI |
| Buyer | Cart/sync/items, addresses/default address, checkout summary, order create/list/detail/cancel, item return/options/evidence, and buyer return status |
| Store | Public seller store and seller store/analytics operations |
| Wishlist/recently viewed | Browser-local behavior; no account-backed API synchronization in the inspected services |

This table inventories active service families, not a claim that every frontend request/response pair was executed against every backend handler. API schema compatibility and production deployment behavior remain unverified.

### Active FastAPI method/path inventory

The following inventory is from active route decorators in `backend/main.py`; line numbers identify the decorator/handler area. `POST /api/admin/products` and a dedicated `POST /api/products/{product_id}/inquiries` were specifically checked and were **not found**. Product questions nevertheless have a submission path: `POST /api/support/queries` accepts `product_id`, associates the support query with the product and seller, and sets it public for the product inquiry listing; seller read/reply routes are separate.

| Domain | Method | Path | Source line |
|---|---|---|---:|
| Root | GET | `/` | 472 |
| Catalog | GET | `/api/products` | 478 |
| Search | GET | `/api/search/products` | 617 |
| Product detail | GET | `/api/products/{product_id}` | 652 |
| Reviews | GET | `/api/products/{product_id}/reviews` | 850 |
| Reviews | POST | `/api/products/{product_id}/reviews` | 945 |
| Reviews | PUT | `/api/products/{product_id}/reviews/{review_id}` | 1022 |
| Reviews | DELETE | `/api/products/{product_id}/reviews/{review_id}` | 1087 |
| Reviews | POST | `/api/products/{product_id}/reviews/{review_id}/helpful` | 1114 |
| Delivery | POST | `/api/products/{product_id}/check-delivery` | 1159 |
| Product inquiries | GET | `/api/products/{product_id}/inquiries` | 1225 |
| Auth | POST | `/api/auth/signup` | 1291 |
| Auth | POST | `/api/auth/login` | 1332 |
| Auth | GET | `/api/auth/me` | 1408 |
| Auth | POST | `/api/auth/logout` | 1436 |
| Seller onboarding | POST | `/api/seller/draft` | 1449 |
| Seller onboarding | GET | `/api/seller/draft` | 1690 |
| Seller onboarding | POST | `/api/seller/register` | 1763 |
| Seller onboarding | POST | `/api/seller/apply` | 1962 |
| Seller onboarding | GET | `/api/seller/application-status` | 2095 |
| Seller dashboard | GET | `/api/seller/dashboard` | 2167 |
| Seller dashboard | GET | `/api/seller/overview-stats` | 2184 |
| Seller catalog | GET | `/api/seller/categories` | 2293 |
| Seller uploads | POST | `/api/seller/upload-image` | 2351 |
| Seller products | GET | `/api/seller/products` | 2407 |
| Seller products | POST | `/api/seller/products` | 2459 |
| Seller products | GET | `/api/seller/products/{product_id}` | 2553 |
| Seller products | PATCH | `/api/seller/products/{product_id}` | 2620 |
| Seller products | DELETE | `/api/seller/products/{product_id}` | 2760 |
| Seller inventory | GET | `/api/seller/inventory` | 2817 |
| Seller inventory | POST | `/api/seller/inventory/{product_id}/adjust` | 2849 |
| Seller inventory | GET | `/api/seller/inventory/adjustments` | 2916 |
| Seller orders | GET | `/api/seller/orders` | 2953 |
| Seller orders | PATCH | `/api/seller/orders/{order_item_id}/fulfillment` | 3011 |
| Seller returns | GET | `/api/seller/returns` | 3268 |
| Seller returns | PATCH | `/api/seller/returns/{return_id}` | 3291 |
| Seller pickup | POST | `/api/seller/returns/{return_id}/pickup/schedule` | 3363 |
| Tracking webhook | POST | `/api/webhooks/returns/tracking` | 3437 |
| Seller pickup | PATCH | `/api/seller/returns/{return_id}/pickup` | 3532 |
| Seller tracking | GET | `/api/seller/returns/{return_id}/tracking` | 3607 |
| Seller returns | POST | `/api/seller/returns/{return_id}/inspection` | 3643 |
| Seller returns | POST | `/api/seller/returns/{return_id}/replacement-dispatch` | 3726 |
| Seller refunds | GET | `/api/seller/refunds` | 3769 |
| Seller refunds | PATCH | `/api/seller/refunds/{refund_id}` | 3810 |
| Seller profile | GET | `/api/seller/profile` | 3871 |
| Seller profile | PATCH | `/api/seller/profile` | 3893 |
| Seller reviews | GET | `/api/seller/reviews` | 3913 |
| Seller inquiries | GET | `/api/seller/inquiries` | 3948 |
| Seller inquiries | POST | `/api/seller/inquiries/{query_id}/replies` | 4006 |
| Seller variants | POST | `/api/seller/products/{product_id}/variants` | 4048 |
| Seller variants | PUT | `/api/seller/variants/{variant_id}` | 4092 |
| Seller variants | DELETE | `/api/seller/variants/{variant_id}` | 4137 |
| Admin | GET | `/api/admin/stats` | 4158 |
| Admin | GET | `/api/admin/users` | 4279 |
| Admin | GET | `/api/admin/seller-applications` | 4356 |
| Admin | PATCH | `/api/admin/seller-applications/{application_id}` | 4416 |
| Admin | POST | `/api/admin/seller-applications/{application_id}/notify` | 4506 |
| Support | POST | `/api/support/queries` | 4553 |
| Admin products | GET | `/api/admin/products` | 4654 |
| Admin products | PATCH | `/api/admin/products/{product_id}/moderate` | 4747 |
| Admin support | GET | `/api/admin/support/queries` | 4800 |
| Admin support | GET | `/api/admin/support/queries/{query_id}` | 4881 |
| Admin support | PATCH | `/api/admin/support/queries/{query_id}` | 4925 |
| Admin support | POST | `/api/admin/support/queries/{query_id}/replies` | 4978 |
| Admin support | GET | `/api/admin/support/queries/{query_id}/replies` | 5038 |
| Addresses | GET | `/api/addresses` | 5072 |
| Addresses | POST | `/api/addresses` | 5087 |
| Addresses | PUT | `/api/addresses/{address_id}` | 5119 |
| Addresses | DELETE | `/api/addresses/{address_id}` | 5164 |
| Addresses | PATCH | `/api/addresses/{address_id}/default` | 5197 |
| Cart | GET | `/api/cart` | 5290 |
| Cart | POST | `/api/cart` | 5300 |
| Cart | POST | `/api/cart/items` | 5301 |
| Cart | PATCH | `/api/cart/items/{item_id}` | 5360 |
| Cart | DELETE | `/api/cart/items/{item_id}` | 5386 |
| Cart | DELETE | `/api/cart` | 5404 |
| Cart | POST | `/api/cart/sync` | 5417 |
| Wishlist | GET | `/api/wishlist` | 5487 |
| Wishlist | POST | `/api/wishlist` | 5515 |
| Wishlist | DELETE | `/api/wishlist/items/{product_id}` | 5539 |
| Wishlist | POST | `/api/wishlist/move-to-cart` | 5559 |
| Checkout | POST | `/api/checkout/summary` | 5599 |
| Orders | POST | `/api/orders` | 5709 |
| Orders | GET | `/api/orders` | 6023 |
| Orders | GET | `/api/orders/{order_id:int}` | 6039 |
| Orders | POST | `/api/orders/{order_id:int}/cancel` | 6056 |
| Returns | POST | `/api/orders/items/{order_item_id}/return` | 6114 |
| Returns | GET | `/api/orders/items/{order_item_id}/return-options` | 6252 |
| Return evidence | POST | `/api/orders/returns/evidence` | 6288 |
| Returns | GET | `/api/orders/returns` | 6318 |
| Returns | GET | `/api/orders/returns/{return_id}` | 6356 |
| Public stores | GET | `/api/stores/{seller_id}` | 6412 |
| Seller store | PATCH | `/api/seller/store` | 6503 |
| Seller analytics | GET | `/api/seller/analytics` | 6537 |
| Admin orders | GET | `/api/admin/orders` | 6598 |
| Admin orders | GET | `/api/admin/orders/{order_id}` | 6628 |

## 4. Frontend Audit Findings

### FE-001 — Medium — Checkout can act on a stale summary

**Classification: Confirmed bug (source-level; runtime unverified).**

- **Location:** `src/components/checkout/CheckoutModal.tsx`, summary state/effect and place-order control (lines 52, 87-108, 556).
- **Observed/evidence:** Changing the selected address or direct-buy input initiates another summary request without first setting loading, clearing the prior summary, or clearing an earlier error after success. The prior total can remain visible and order submission can stay enabled while the new request is pending.
- **Reproduction:** Load checkout, wait for a summary, change the address, then submit before the new summary resolves; also force a failed summary request and retry successfully to observe stale error state.
- **Expected/recommended fix:** Tie the displayed summary to the current request inputs; set pending state and disable submission until the matching result succeeds, and clear stale errors on success.
- **Regression dependencies:** Cart and direct-buy checkout, address selection, COD eligibility, and order submission. Backend revalidation should remain authoritative.

### FE-002 — Medium — Buyer-service 401s do not enter session-expiration handling

**Classification: Confirmed bug (source-level; runtime unverified).**

- **Location:** `src/services/addressService.ts` (6-21), `src/services/orderService.ts` (50-68), and the session-expiration listener in `src/App.tsx` (276-289).
- **Observed/evidence:** Address/order calls throw on non-OK responses but do not invoke the shared session-expired event. Seller/admin services handle 401 differently. A buyer can therefore retain a stale frontend user/token after the backend rejects the token.
- **Reproduction:** Expire/revoke a token, then fetch addresses/orders or submit checkout. The request returns an operation error, while app auth state is not cleared by these services.
- **Expected/recommended fix:** Route buyer-service 401s through the same shared expiration handler used by seller/admin requests.
- **Regression dependencies:** Address management, checkout, orders/returns, and intentional logout/session isolation.

### FE-003 — Low — Invalid category paths can remain in a loading state

**Classification: Confirmed bug (source-level; runtime unverified).**

- **Location:** `src/components/CategoryPage.tsx` (59, 75-76, 181, 223).
- **Observed/evidence:** Loading starts as true; when a category slug cannot be resolved, the effect returns without clearing loading, and the loading render precedes the not-found branch.
- **Reproduction:** Open `/categories/not-a-category`.
- **Expected/recommended fix:** Resolve invalid slugs to a not-found state and clear loading on every effect exit.
- **Regression dependencies:** Direct category links, slug resolution, and category navigation.

### FE-004 — Low — Review/inquiry request failures can masquerade as empty content

**Classification: Confirmed bug (source-level; runtime unverified).**

- **Location:** `src/components/ProductDetailPage.tsx` (210-216, 243-249), `src/services/productService.ts` (393-410).
- **Observed/evidence:** Review/inquiry load failures are swallowed and stop loading without an error state. `fetchProductInquiries` returns an empty list for any non-OK response, making server/auth/network failures look like a legitimate empty Q&A section.
- **Reproduction:** Make the review or inquiry endpoint return a non-OK response and open a product page; the UI can render empty content instead of an error.
- **Expected/recommended fix:** Preserve the error result and render a recoverable error/retry state distinct from the legitimate empty state.
- **Regression dependencies:** Product detail, review submission, seller inquiry replies, and accessibility of feedback.

### FE-005 — Low — Production JavaScript exceeds the configured bundle warning threshold

**Classification: Potential risk (build warning measured; user impact not runtime-measured).**

- **Location:** Frontend import graph rooted at `src/main.tsx` / `src/App.tsx`; observed from the production build.
- **Observed/evidence:** Vite emitted a 647.59 kB minified JavaScript chunk (156.37 kB gzip) and warned that chunks exceed 500 kB. This is a build-time measurement, not a browser performance benchmark.
- **Reproduction:** Run `npm run build -- --outDir <temporary-directory>`.
- **Expected/recommended fix:** Consider route/component-level dynamic imports for large seller/admin/product-detail flows; measure route loading and cache impact before splitting.
- **Regression dependencies:** Shared state, route loading, and CSS/assets; avoid splitting modules whose state must remain mounted.

### FE-006 — Medium — Cart edits can be lost while background server synchronization is pending

**Classification: Confirmed bug (source-level race; runtime unverified).**

- **Location:** `src/services/cartService.ts` (`addToCart`, `syncItemToBackend`, `updateQuantity`) and `src/App.tsx:676`.
- **Observed/evidence:** Adding an item immediately writes it locally and starts an asynchronous backend POST. `backendItemId` is assigned only after that POST returns. If the buyer changes quantity before the response, `updateQuantity` sees no `backendItemId` and sends no PATCH. The POST still persists the original quantity; its response only attaches the ID and does not reconcile the newer local quantity. The app invokes cart sync on login but suppresses its errors.
- **Reproduction:** While authenticated, add a product then immediately increase its quantity before the add request resolves. The local cart can show the new quantity while the persistent cart retains the original quantity; checkout reads the backend cart.
- **Expected/recommended fix:** Serialize or reconcile cart mutations; after POST response, compare the latest local quantity and persist it, and surface synchronization errors rather than silently presenting divergent state.
- **Regression dependencies:** Guest-to-user merge, concurrent add/update/remove operations, backend stock clamping, and cart checkout.

### FE-007 — Low — Wishlist is not synchronized with its persistent API

**Classification: Incomplete feature (if account-persistent wishlist is intended).**

- **Location:** `src/services/wishlistService.ts` (localStorage-only implementation); `src/constants/auth.ts:223` (`WISHLIST_ENDPOINTS`); `backend/main.py:5487-5559` (persistent wishlist routes).
- **Observed/evidence:** Active wishlist UI calls `wishlistService`, which reads/writes localStorage. It never uses the declared endpoints or loads the authenticated user's backend wishlist. Backend GET/add/remove/move-to-cart routes exist but are not wired into the frontend.
- **Reproduction:** Save an item, sign in on another browser/device or clear local storage, and observe that the UI does not retrieve the server-side wishlist.
- **Expected/recommended fix:** Either explicitly define wishlist as device-local and remove/document the unused persistent contract, or sync/merge the backend wishlist on login and use it as the authenticated source of truth.
- **Regression dependencies:** Guest wishlists, duplicate merging, account switching, and server-side product availability.

### FE-008 — Low — Admin categories, analytics, and settings are placeholders

**Classification: Incomplete feature.**

- **Location:** `src/components/admin/AdminDashboard.tsx:436-458`; `src/components/admin/AdminPlaceholderTab.tsx:11-31`.
- **Observed/evidence:** Categories, analytics, and settings tabs render static descriptions instead of management interfaces or API requests. Admin order endpoint constants also have no active UI/service consumer.
- **Reproduction:** Open the admin dashboard and select Categories, Analytics, or Settings; only placeholder content is rendered.
- **Expected/recommended fix:** Mark these explicitly as planned/not available in product scope, or implement the related APIs and UI before representing the dashboard as complete.
- **Regression dependencies:** Admin navigation, permissions, category/product moderation, financial reporting, and configuration ownership.

### Frontend implementation status

The core UI is fetch-backed rather than a demo catalog in the inspected flows. Auth tokens are tab-scoped; cart/wishlist/theme/recently viewed include browser-local state. Admin categories, analytics, and settings are static pending placeholders (`src/components/admin/AdminDashboard.tsx`, 436-458; `AdminPlaceholderTab.tsx`, 11-31). Wishlist is explicitly local-only (`src/services/wishlistService.ts`); endpoint constants are unused. Admin order endpoint constants likewise have no service/UI consumer.

## 5. Backend Audit Findings

### BE-001 — High — Fulfillment does not set delivery timestamps, blocking buyer returns

**Classification: Confirmed bug (source-level; normal workflow not runtime-executed).**

- **Location:** `backend/main.py`, seller fulfillment handler `PATCH /api/seller/orders/{order_item_id}/fulfillment` (3012-3050), buyer return handler `POST /api/orders/items/{order_item_id}/return` (6146-6155).
- **Observed/evidence:** Fulfillment updates status but does not populate `shipped_at` or `delivered_at`; return creation rejects items without `delivered_at`. No other active writer for these timestamps was found in the reviewed backend.
- **Reproduction:** Mark an order item `DELIVERED` through seller fulfillment and then submit a buyer return request; the return path sees a missing delivery timestamp and rejects it.
- **Expected/recommended fix:** Stamp timestamps on the corresponding state transitions, update aggregate order status consistently, and verify return-window calculations against the same committed transition.
- **Regression dependencies:** Existing delivered records may have no trustworthy timestamp. Coordinate with provider/manual tracking and avoid inventing historical delivery dates.

### BE-002 — High — Variant purchases can desynchronize parent and variant inventory

**Classification: Confirmed bug (source-level invariant mismatch; runtime unverified).**

- **Location:** `backend/main.py` order creation (5799, 5859, 5883-5885); `backend/product_document.py` stock/availability derivation (151-177).
- **Observed/evidence:** Checkout validates variant stock but decrements the parent product quantity separately, clamping it at zero; it also decrements variant stock. Inventory adjustment records use parent-stock values even for variant sales, while search availability is derived from parent stock.
- **Reproduction:** Give a variant positive stock while its parent quantity is zero, then purchase the variant. Variant stock can fall while parent stock stays zero, so availability and audit values disagree with the purchasable variant.
- **Expected/recommended fix:** Define one stock invariant for products with variants and apply it consistently to checkout, cancellation, adjustments, and search documents; record accurate before/after values.
- **Regression dependencies:** Existing parent/variant quantities need reconciliation; preserve non-variant purchase behavior and add tests for concurrent variant orders.

### BE-003 — High — Concurrent cancellation can restock one order more than once

**Classification: Potential risk (concurrency window inferred from missing locking/idempotency; not stress-tested).**

- **Location:** `backend/main.py`, `cancel_buyer_order` (6057-6088).
- **Observed/evidence:** The cancellation path reads/updates the order and restores item quantities without locking the order/items/products or demonstrating an idempotency guard before restocking.
- **Reproduction:** Send two cancellation requests concurrently while the order is still cancellable. Both can read the original state before either commits and both can restock.
- **Expected/recommended fix:** Lock the order and inventory rows in a consistent order, re-check cancellation state after acquiring locks, and make the restock transition atomic and idempotent.
- **Regression dependencies:** Use lock ordering compatible with checkout to avoid deadlocks; test concurrent checkout/cancel and retry behavior.

### BE-004 — Low — Seller store update can select a historical application

**Classification: Potential risk (requires multiple application rows; not runtime-tested).**

- **Location:** `backend/main.py`, seller context (418-439), public profile (6423-6435), `PATCH /api/seller/store` (6504-6510).
- **Observed/evidence:** Seller context/public profile select an approved/latest application, but store update uses an unordered `.first()` for the user. Sellers with multiple applications can update a different row from the one rendered publicly.
- **Reproduction:** Create multiple applications for one seller, then update the store profile; compare the returned row with the public profile.
- **Expected/recommended fix:** Update the approved application already selected for the authenticated seller context, explicitly ordering/selecting the intended record.
- **Regression dependencies:** Historical applications and admin review flows; ensure approved seller profile remains the public source of truth.

### Backend service status

Persistent search outbox/worker code and role/ownership checks exist. The static review found buyer/seller/admin scoping in the main reviewed order, address, return, seller-product, and admin query paths, with the specific exceptions above; it did not establish a general IDOR. No backend endpoint or external integration was live-tested.

## 6. Database and Migration Findings

### DB-001 — Medium — `create_tables.py` bootstrap can conflict with the Alembic chain

**Classification: Potential risk (fresh-database sequence inferred from source; never run).**

- **Location:** `backend/create_tables.py:22`; `backend/models.py`; `backend/alembic/versions/0001_baseline_schema.py:158-177`, `0002_phase_1_critical_fixes.py:68-84`, and `0004_remove_customer_queries.py:20-27`.
- **Observed/evidence:** `create_tables.py` uses current `Base.metadata.create_all`; the current model set does not include `CustomerQuery`. The baseline creates legacy `customer_queries`; revision 0002 expects that table/foreign key; revision 0004 later removes it. On a fresh database where current metadata is created first, the conditional baseline can see existing tables and skip creation, while revision 0002 still expects the missing legacy table.
- **Reproduction:** Static scenario only: on a disposable empty DB, run current table creation, then apply the migration chain. No database was created or modified for this audit.
- **Expected/recommended fix:** Define one supported bootstrap procedure and make migrations robust to the documented starting states. Do not mix `create_all` bootstrap with a migration chain unless that path is explicitly tested.
- **Regression dependencies:** Existing installations may be at different revisions; inspect actual version table and constraints before any corrective DDL.

### DB-002 — Medium — Migration/model constraints and defaults diverge

**Classification: Potential risk (migration-source mismatch confirmed; live schema impact unverified).**

- **Location:** `backend/alembic/versions/0007_product_reviews.py:29,34`; `0008_pdp_functional_enhancements.py:79-83,104-113`; `backend/models.py:561-571`.
- **Observed/evidence:** Migration and model definitions differ for review-user delete behavior (`SET NULL` versus `CASCADE`) and verified-purchase default (`true` server default versus `false` Python default). A migration silently swallows failure while adding the review uniqueness constraint; its downgrade drops tables without reversing all added columns/constraints.
- **Reproduction:** Compare migration operations and ORM declarations; determine live schema only by a read-only inspection of a known DB revision (not performed here).
- **Expected/recommended fix:** Align ORM and DDL foreign-key/default semantics, make migration failures explicit, and make downgrade operations symmetric or explicitly irreversible.
- **Regression dependencies:** Existing reviews/user deletion and populated databases. Do not apply a corrective migration without schema/data inventory and a tested backup/restore plan.

### Migration history

The static revision declarations form a single linear chain:

`0001_baseline -> 0002_phase_1 -> 0003_customer_query_inquiries -> 0004_remove_customer_queries -> 0005_search_sync_outbox -> 0006_product_embeddings -> 0007_product_reviews -> 0008_pdp_functional_enhancements -> 0009_multi_vendor_marketplace -> ada6ba64881e_add_return_pickup_and_tracking_workflow`

This is the source-declared chain only. The installed environment had no Alembic CLI/module, so heads/history/current could not be run. The deployed database revision and schema drift are **unknown**.

## 7. API Integration Findings

### API-001 — Medium — API URL default points production browsers at loopback

**Classification: Confirmed bug (conditional on deployment omitting the API-base environment variable; deployment not tested).**

- **Location:** `src/constants/auth.ts:3-4`, `vite.config.ts:5-12`, and `src/services/reviewService.ts:5`.
- **Observed/evidence:** The shared API base defaults to `http://127.0.0.1:8000`; the Vite proxy exists only for development. Review service instead defaults to a relative URL, so services are not configured consistently.
- **Reproduction:** Build/deploy without `VITE_API_BASE_URL`; a browser on another machine attempts to call its own loopback rather than the deployed API.
- **Expected/recommended fix:** Require/document the production API base or use a consistent same-origin deployment strategy; test dev, preview, and production configuration.
- **Regression dependencies:** All API services and image URL resolution; retain working Vite proxy behavior for local development.

### API-002 — Medium — Prepaid order confirmation is not tied to payment confirmation

**Classification: Incomplete feature (no payment handoff was found in the inspected code; provider behavior unverified).**

- **Location:** `src/components/checkout/CheckoutModal.tsx` (56, 154-169, 234-246, 509-513); `backend/schemas.py:1201-1219`; order creation in `backend/main.py:5842`.
- **Observed/evidence:** The UI submits `PREPAID_PENDING` directly and then presents an order-confirmed/paid-or-due message without an inspected gateway handoff. The backend accepts `payment_method` as unrestricted `str` and does not enforce the checkout summary's COD eligibility at order creation. No payment gateway was tested.
- **Reproduction:** Choose prepaid or COD for a checkout whose summary disallows COD; inspect the request/response and confirmation state. Source shows no provider confirmation gate.
- **Expected/recommended fix:** Use a constrained payment-method type and enforce COD eligibility server-side; do not mark prepaid as paid/confirmed until a trusted provider confirmation is recorded.
- **Regression dependencies:** Payment-state vocabulary, order status transitions, checkout messaging, and any future payment provider.

### API-003 — Medium — Order stock changes do not enqueue search document refreshes

**Classification: Confirmed bug (source-level missing enqueue in stock-mutating paths; live index freshness unverified).**

- **Location:** `backend/main.py` order creation (5859) and cancellation (6088); product/inventory outbox calls (2508, 2706, 2897); `backend/product_document.py:151-177`.
- **Observed/evidence:** Product CRUD/inventory adjustment paths enqueue outbox synchronization, but order decrement/restock paths do not. Search documents include stock and availability, so indexed availability can become stale after a purchase or cancellation.
- **Reproduction:** Order the last unit or cancel/restock a unit, then search the product before any unrelated product sync.
- **Expected/recommended fix:** Enqueue deduplicated product sync jobs within the same database transaction as each inventory mutation.
- **Regression dependencies:** Outbox volume, retry behavior, search consistency, and transaction rollback.

## 8. Authentication and Security Findings

### SEC-001 — High — Public-store and checkout/order paths bypass product/seller eligibility

**Classification: Confirmed bug (source-level eligibility inconsistency; not exercised against live data).**

- **Location:** Public catalog filter in `backend/main.py:518-523`; public seller store `:6438`; checkout/order creation `:5611, :5781`.
- **Observed/evidence:** Public catalog requires approved moderation status, while the public store path filters active products only. Checkout/order creation likewise checks `is_active` without the same moderation or seller-approval checks.
- **Reproduction:** With an active but unapproved/suspended-seller product, request the seller store or submit the product ID via direct-buy/order creation. This is code-inspected; it was not run against live data.
- **Expected/recommended fix:** Centralize product/seller eligibility and apply it consistently to catalog, store, checkout, and order creation, including revalidation at order commit.
- **Regression dependencies:** Existing cart contents, moderation changes, seller suspension, and admin visibility rules.

### SEC-002 — Medium — Rate-limit keys trust caller-provided forwarded IP headers

**Classification: Potential risk (depends on reverse-proxy trust configuration).**

- **Location:** `backend/main.py:36-41`, `get_client_ip`.
- **Observed/evidence:** The limiter uses the first `X-Forwarded-For` value directly. If an untrusted client can reach the app without a trusted proxy replacing/validating this header, it can vary the value and obtain new rate-limit keys.
- **Reproduction:** In a deployment without trusted-proxy enforcement, send repeated auth requests with different `X-Forwarded-For` values.
- **Expected/recommended fix:** Trust forwarded addresses only behind explicitly configured trusted proxy hops; otherwise key by the peer address.
- **Regression dependencies:** Reverse-proxy topology; incorrect trust configuration can rate-limit all users under the proxy IP.

### SEC-003 — Medium — Return evidence is served from a public static mount

**Classification: Confirmed bug (return evidence is mounted publicly in source; live retrieval not exercised).**

- **Location:** Static upload mount `backend/main.py:314`; authenticated evidence upload/URL generation `:6289-6313`.
- **Observed/evidence:** Uploaded return evidence receives a URL under the shared public `StaticFiles` mount, with no authorization check on fetch. UUID filenames reduce guessability but do not provide access control.
- **Reproduction:** Obtain a return evidence URL and request it without a buyer/seller token.
- **Expected/recommended fix:** Store evidence privately and serve through authorization-checked buyer/seller routes or private object storage. Add retention and deletion policy.
- **Regression dependencies:** Frontend evidence display, existing evidence URLs, and privacy/retention expectations.

### Other security checks and limits

Password hashing and JWT helpers are present in `backend/auth.py`; protected routes use role dependencies. The reviewed order/address/return paths include ownership scoping in their main queries. No SQL injection or XSS exploit was demonstrated, and no dynamic penetration testing was performed. CORS, file content validation, secret rotation, and token/session behavior need deployment-specific review; this report does not certify them secure. `backend/.env` exists locally but its values were not read or reported.

### Authentication workflow status

| Step | Status | Evidence / limitation |
|---|---|---|
| Signup / password hashing | Implemented; runtime unverified | `POST /api/auth/signup` hashes with the auth helper and issues a token in `backend/main.py`; no live user was created. |
| Login / role context | Implemented; runtime unverified | Backend checks entry context and role; frontend validates response role before saving token. |
| Token persistence | Implemented | Frontend stores token in `sessionStorage` (per tab); `authService.getCurrentUser` verifies via `/api/auth/me`. |
| Protected UI | Partially implemented | Admin/seller routes have UI role gating; API handlers also use role dependencies. API authorization was source-reviewed, not dynamically probed. |
| Logout | Implemented; runtime unverified | Frontend calls backend logout and clears token; server revocation path exists. No token was created/revoked during this audit. |
| Expired session handling | Partially implemented | Shared expiry handling exists, but address/order service 401 paths do not call it (FE-002). |

## 9. Buyer Workflow Findings

| Step | Status | Evidence / limitation |
|---|---|---|
| Browse catalog/category/product | Implemented; runtime unverified | Frontend service calls catalog/product APIs; invalid category slug can remain loading (FE-003). |
| Search | Implemented; runtime unverified | Meilisearch and PostgreSQL fallback code exists; no live index/search request was performed. Stock index freshness issue is API-003. |
| Cart | Partially implemented | Guest cart uses localStorage; authenticated sync and persistent cart APIs exist. Best-effort sync errors are swallowed, and a quantity edit before add response can leave the backend with the earlier quantity (FE-006). |
| Wishlist | Incomplete for cross-device/account persistence | Active UI uses localStorage even though persistent wishlist APIs exist (FE-007). |
| Address | Implemented in code; runtime unverified | Buyer address endpoints and UI exist; 401 handling issue FE-002. |
| Checkout summary | Partially implemented | FE-001 can display stale totals while a new summary is pending. |
| Place order | Partially implemented | API route/schema exists; payment/COD enforcement gap is API-002. |
| Order history/cancel | Implemented in code; runtime unverified | Cancellation double-restock race is BE-003. |
| Return request | Broken for normal delivered transition | BE-001: fulfillment does not set `delivered_at`, but return creation requires it. |

No checkout-to-database-to-order-history workflow was executed because test fixtures write to the configured project database.

## 10. Seller Workflow Findings

| Step | Status | Evidence / limitation |
|---|---|---|
| Application/draft/submit | Implemented in code; runtime unverified | Frontend and `/api/seller` route families are present. |
| Admin approval/rejection | Implemented in code; runtime unverified | Admin review routes/UI exist; no live role transition was performed. |
| Product create/edit/upload | Implemented in code; runtime unverified | Seller product, image, inventory, and moderation paths exist. |
| Inventory and variants | Partially implemented | BE-002 shows variant/parent stock invariant mismatch. |
| Fulfill order | Partially implemented | Status update exists, but timestamps needed by returns are not set (BE-001). |
| Seller returns/refunds | Partially implemented | Workflow routes exist; payment refund processing is explicitly unavailable without a payment gateway. |
| Store profile | Partially implemented | BE-004: update can target an unordered historical seller application. |

## 11. Admin Workflow Findings

Admin login and APIs for dashboard stats, user management, seller applications, product moderation, support queries, and admin order operations are present in source. Their end-to-end behavior and data permissions were not runtime-tested. Admin categories, analytics, and settings screens are placeholders; admin order endpoint constants have no frontend service/UI consumer. Product eligibility bypass through store/order paths is SEC-001.

## 12. Search System Findings

- Meilisearch client, product-document builder, synchronization functions, persistent outbox and worker, reconciliation/reindex scripts, semantic embeddings, query understanding, taxonomy, and PostgreSQL fallback are present.
- Runtime Meilisearch reachability, index settings, embedding credentials, indexing parity, and fallback latency were not tested.
- Order stock decrement/restock is not enqueued for search refresh (API-003).
- Search result availability is derived from parent product stock; variant availability therefore inherits the parent/variant mismatch in BE-002.
- Test coverage includes search unit/integration suites, but the cached previous failure set includes multiple search tests; details appear in section 14.

## 13. Order, Return, Refund, Pickup, and Tracking Workflow Findings

| Step | Status | Evidence / limitation |
|---|---|---|
| Order placement | Partially implemented | Order/cart/checkout routes exist; payment state and COD validation are incomplete (API-002). |
| Seller fulfillment | Partially implemented | Fulfillment status route exists but does not stamp shipped/delivered timestamps (BE-001). |
| Buyer return request | Broken after the described fulfillment path | Requires `delivered_at`, which that path does not set (BE-001). |
| Pickup scheduling | Partially implemented | Manual path exists; Shiprocket reverse pickup explicitly returns HTTP 501 (`backend/main.py:3363-3375`). |
| Tracking webhook | Implemented in code; unverified | `POST /api/webhooks/returns/tracking` exists; signature/configuration behavior was not exercised. |
| Inspection/refund | Partially implemented | Approved inspections can create refund requests; `PROCESSED` is blocked absent a payment gateway (`backend/main.py:3680-3705, 3810-3824`). |
| Return evidence | Security gap | Evidence URLs are served under the public static mount (SEC-003). |

## 14. Test and Build Results

### Checks run

| Check | Result | Exact scope / note |
|---|---|---|
| `npm run lint` | **PASS** | ESLint exited 0 with no diagnostics. |
| `npm run build -- --outDir C:\Users\Asus\AppData\Local\Temp\markethub-audit-build-20261103` | **PASS with warning** | `tsc -b` passed; Vite transformed 78 modules and built in 417 ms. Output was directed outside the repository to avoid overwriting local `dist/`. JS chunk warning: 647.59 kB minified, 156.37 kB gzip. |
| Focused backend unit tests | **20 passed in 3.26s** | `python -m pytest -q -o filterwarnings=ignore::DeprecationWarning backend/tests/search/test_hybrid_search.py backend/tests/search/test_search_compatibility.py` |
| Python syntax check | **PASS** | In-memory compilation of 68 active backend/test Python files; 0 syntax errors. |
| `pytest --collect-only -q -o filterwarnings=ignore::DeprecationWarning` | **PASS (collection only)** | 143 tests collected in 2.41 seconds; no test bodies executed. |
| `python -m pytest --collect-only -q -o filterwarnings=ignore::DeprecationWarning backend/tests` | **PASS (collection only)** | 25 backend search tests collected in 1.33 seconds; no test bodies executed. |
| Standard `pytest --collect-only -q` | **BLOCKED** | Pytest fails while parsing `pytest.ini`, before collection/test execution. |
| Full pytest suite | **NOT RUN** | Existing tests use `SessionLocal`, write/commit test records, and may call Meilisearch. Running against configured services would not satisfy the no-database-change requirement. |
| Alembic heads/history/current | **BLOCKED** | Neither global Python nor `.venv` has the Alembic module/CLI. No database revision was queried. Static migration chain reviewed only. |
| `git diff --check` and `git diff --cached --check` | **FAIL on pre-existing worktree diffs** | Existing changed files have extra blank lines at EOF and trailing whitespace. No cleanup was applied. |

### Pytest configuration failure

The standard pytest invocation exits with code 4 before running tests:

```text
ERROR: while parsing the following warning configuration:
  ignore::starlette.exceptions.StarletteDeprecationWarning
AttributeError: module 'starlette.exceptions' has no attribute 'StarletteDeprecationWarning'
```

The invalid filter is `pytest.ini:6`. The collection-only override above suppresses the warning filter to inspect test discovery; it does not validate the test suite.

### Previously reported 17 failures

**Classification: Unverified behavior (historical/cache metadata; current test outcomes not established).**

`.pytest_cache/v/cache/lastfailed` was last written at 2026-11-03 18:00:40 and contained 17 test IDs. It stores names/booleans, not original tracebacks, command output, or reliable provenance. The timestamp is evidence of cache metadata only; it does not prove that the tests failed in the current run. The IDs match the previously reported failures, but none was safely rerun against configured project services. Their current pass/fail status and exact causes remain **unverified**, not classified as fixed or unrelated. No test case failed in the 20 isolated backend unit tests that were executed; ordinary pytest collection itself still fails as QA-001.

The groups have concrete dependencies:

| Cached test group | Tests | Source-level dependency / why not safely rerun here |
|---|---|---|
| Discovery/catalog expectations | `test_clothing_and_apparel_discovery`, `test_strict_precision_no_false_positives`, `test_postgresql_fallback_full_parity`, `test_thematic_intent_winter_wear` | `tests/test_intelligent_discovery.py` uses `SessionLocal`; expected result counts/category/product names are tied to the seeded catalog, and fallback cases call live DB search. |
| Search filters/facets | `test_postgresql_fallback_faceting_parity`, `test_faceting_unaffected_by_pagination_limit` | `tests/test_search_optimization_phase_1.py` opens `SessionLocal` and asserts particular catalog facet counts; surrounding fixtures insert and commit test rows, and cleanup may update Meilisearch. |
| Search relevance and synonyms | `test_multi_word_query`, `test_synonym_queries`, `test_strict_matching_no_irrelevant_results`, `test_postgresql_fallback_synonym_parity` | `tests/test_search_relevance.py` uses a module-scoped real DB session and invokes Meilisearch for non-fallback cases. |
| Search API/index lifecycle | `test_actual_search_flow_keywords_and_typos`, `test_full_product_lifecycle_synchronization`, `test_postgresql_fallback_when_meilisearch_offline`, `test_index_consistency_and_parity`, `test_reliability_and_outbox_queue_behavior`, `test_search_performance_benchmarks` | `tests/test_stage_7_e2e_audit.py` uses `SessionLocal`, HTTP client routes, and the configured Meilisearch index; lifecycle tests commit product writes, parity reads the live index, and performance tests issue repeated requests. |
| Removed endpoint/schema checks | `test_01_removed_inquiry_endpoints_return_404` | `tests/test_removal_verification.py` creates/commits seller, buyer, and product records and inspects the configured database schema. |

`test_reliability_and_outbox_queue_behavior` does assert on an in-memory `_jobs` retry buffer. That assertion is not, by itself, an obsolete expectation: active `backend/search_sync.py` contains both a persistent transactional outbox and a separate `InMemorySearchSyncOutbox` used for failed-sync retries. The test also uses database and search behavior, so its outcome is still unverified.

Cached IDs:

1. `tests/test_intelligent_discovery.py::test_clothing_and_apparel_discovery`
2. `tests/test_intelligent_discovery.py::test_strict_precision_no_false_positives`
3. `tests/test_intelligent_discovery.py::test_postgresql_fallback_full_parity`
4. `tests/test_intelligent_discovery.py::test_thematic_intent_winter_wear`
5. `tests/test_search_optimization_phase_1.py::test_postgresql_fallback_faceting_parity`
6. `tests/test_search_optimization_phase_1.py::test_faceting_unaffected_by_pagination_limit`
7. `tests/test_search_relevance.py::test_multi_word_query`
8. `tests/test_search_relevance.py::test_synonym_queries`
9. `tests/test_search_relevance.py::test_strict_matching_no_irrelevant_results`
10. `tests/test_search_relevance.py::test_postgresql_fallback_synonym_parity`
11. `tests/test_stage_7_e2e_audit.py::test_actual_search_flow_keywords_and_typos`
12. `tests/test_stage_7_e2e_audit.py::test_full_product_lifecycle_synchronization`
13. `tests/test_stage_7_e2e_audit.py::test_postgresql_fallback_when_meilisearch_offline`
14. `tests/test_stage_7_e2e_audit.py::test_index_consistency_and_parity`
15. `tests/test_stage_7_e2e_audit.py::test_reliability_and_outbox_queue_behavior`
16. `tests/test_stage_7_e2e_audit.py::test_search_performance_benchmarks`
17. `tests/test_removal_verification.py::test_01_removed_inquiry_endpoints_return_404`

`test_reliability_and_outbox_queue_behavior` asserts an in-memory `_jobs` retry buffer. That assertion is not, by itself, an obsolete expectation: active `backend/search_sync.py` contains both a persistent transactional outbox and a separate `InMemorySearchSyncOutbox` used for failed-sync retries. The test also uses database and search behavior, so its outcome is still unverified.

### Python/build/test command output

```text
> markethub@0.0.0 lint
> eslint .
(exit 0)

> markethub@0.0.0 build
> tsc -b && vite build --outDir C:\Users\Asus\AppData\Local\Temp\markethub-audit-build-20261103
vite v8.3.5 building client environment for production...
transforming...
✓ 78 modules transformed.
../../AppData/Local/Temp/markethub-audit-build-20261103/index.html                   0.66 kB │ gzip:   0.42 kB
../../AppData/Local/Temp/markethub-audit-build-20261103/assets/index-DblhNR9T.css  168.18 kB │ gzip:  24.37 kB
../../AppData/Local/Temp/markethub-audit-build-20261103/assets/index-uOJKj0zE.js   647.59 kB │ gzip: 156.37 kB
✓ built in 417ms
(!) Some chunks are larger than 500 kB after minification.

20 passed in 3.26s
Active backend/test Python files checked: 68; syntax errors: 0
143 tests collected in 2.41s (collection-only with incompatible warning filter overridden)
```

### Environment and diff-check findings

#### QA-001 — Medium — pytest warning-filter configuration prevents ordinary collection

**Classification: Confirmed bug (pytest configuration).**

- **Evidence:** `pytest.ini:6` names `starlette.exceptions.StarletteDeprecationWarning`. The active command uses system Python 3.13.7, pytest 9.1.1, and Starlette 0.50.0; `hasattr(starlette.exceptions, "StarletteDeprecationWarning")` is false. `python -m pytest --collect-only -q` exits 4 before collection with `AttributeError: module 'starlette.exceptions' has no attribute 'StarletteDeprecationWarning'`.
- **Reproduction:** Run standard `python -m pytest --collect-only -q` from repository root.
- **Expected/recommended fix:** Remove or update the stale warning filter to a category available in the supported Starlette version, and validate pytest configuration across the intended environment.
- **Regression dependencies:** Keep warning policy compatible with installed/tested Starlette versions; collection-only override is a diagnostic workaround, not a source fix.

#### QA-002 — Medium — Cached 17 failure IDs lack current results and tracebacks

**Classification: Unverified behavior.**

- **Evidence:** `.pytest_cache/v/cache/lastfailed` contains 17 IDs and a 2026-11-03 18:00:40 timestamp but no traceback/output; the 17 tests are detailed and grouped above. Current full pytest bodies were not run.
- **Reproduction:** Cannot reproduce from cache metadata alone. A safe reproduction requires a disposable PostgreSQL database and isolated/test Meilisearch index, then running the named test IDs and saving complete output.
- **Expected/recommended fix:** Capture historical CI/local tracebacks if available; otherwise rerun those tests in isolated services after resolving QA-001. Triage each result separately rather than treating cache entries as current failures.
- **Regression dependencies:** The test modules insert and commit fixture rows, depend on seeded catalog contents, or query/write Meilisearch. Do not point them at a user/development database.

#### QA-003 — Low — staged and unstaged diffs fail whitespace checks

**Classification: Confirmed bug (repository whitespace-check failures; pre-existing changes were not edited).**

- **Evidence / reproduction:** Both `git diff --cached --check` and `git diff --check` exited 2. Staged changes report extra blank lines at EOF in `backend/create_tables.py:8`, `backups/clean-jwt-auth-2026-10-22/auth.py:54`, `backups/clean-jwt-auth-2026-10-22/main.py:170`, `backups/clean-jwt-auth-2026-10-22/schemas.py:33`, `backups/pre-admin-dashboard-baseline-2026-10-23/src/constants/auth.ts:19`, `src/constants/auth.ts:70`, `src/services/adminService.ts:162`, `src/services/authService.ts:188`, `src/types/admin.ts:115`, and `src/types/auth.ts:45`. Staged trailing whitespace is reported at `backups/markethub-bold-funky-ui/src/styles/global.css:177`, `backups/markethub-ui-before-genz-redesign/src/styles/variables.css:16`, `backups/pre-admin-dashboard-baseline-2026-10-23/src/styles/variables.css:16`, and `src/styles/variables.css:16`.
- **Unstaged evidence:** Extra blank lines at EOF are reported at `backend/models.py:691`, `src/services/adminService.ts:314`, `src/services/sellerService.ts:549`, `src/styles/components/AdminDashboard.css:1918`, `src/styles/components/ProfileNotice.css:97`, and `src/styles/global.css:1354`.
- **Expected/recommended fix:** Review and clean only the relevant staged/unstaged hunks as separately authorized work; do not normalize or overwrite unrelated user changes. Git also emitted LF-to-CRLF working-copy warnings for changed files; those warnings were not the whitespace-check exit cause.
- **Regression dependencies:** Preserve the existing staged/unstaged split and inspect each patch before editing so cleanup does not alter user-authored behavior.

#### QA-004 — Medium — Alembic CLI/module is absent from both Python environments

**Classification: Unverified behavior (migration-head verification blocked by tooling).**

- **Evidence:** `alembic` is not a recognized command; `python -m alembic -c backend\alembic.ini heads` and `.venv\Scripts\python.exe -m alembic -c backend\alembic.ini heads` both exit 1 with `No module named alembic`. No migration command or database connection was made.
- **Reproduction:** Run either command from repository root.
- **Expected/recommended fix:** Restore the project-declared backend dependency environment, then run `heads` and `history` without `upgrade`/`downgrade`. No Alembic installation or migration was attempted during this audit.
- **Regression dependencies:** Use the intended requirements/lockfile and verify the DB revision only via a read-only query; do not infer deployed revision from source files.

#### QA-005 — Low — Default pytest discovery omits backend-specific tests

**Classification: Confirmed bug (test-configuration coverage gap).**

- **Evidence:** `pytest.ini:2` sets `testpaths = tests`. A root collection gathers 143 tests from `tests/`; an explicit collection of `backend/tests` gathers another 25 tests. Therefore the normal project-root pytest command does not include this backend search suite.
- **Reproduction:** Compare `python -m pytest --collect-only -q -o filterwarnings=ignore::DeprecationWarning` (143 collected) with the same command plus `backend/tests` (25 collected).
- **Expected/recommended fix:** Ensure the documented CI/test command explicitly collects both test roots or configure discovery so backend tests are included, while retaining a safe isolated service configuration.
- **Regression dependencies:** Avoid accidental double collection and do not execute database/Meilisearch integration tests against development data.

The current npm/lint/build and isolated unit-test results are in the table above. No full integration tests, database mutations, or migrations were run.


## 15. Performance and Code Quality

- Production build has one 647.59 kB minified JS chunk, above Vite's 500 kB warning threshold (FE-005). Gzip is 156.37 kB; route-level download and rendering performance were not browser-tested.
- Order stock changes do not enqueue search document updates (API-003), making search freshness a functional and operational concern.
- `backend/main.py` combines a large number of routes and business domains in one module, increasing review/change coupling. This is a maintainability risk, not a reported runtime defect by itself.
- `npm run lint` and `tsc -b` pass. No frontend unit test suite exists; Python test suites mix database/search integration with isolated unit tests.
- N+1 query behavior, request latency, DB query plans, bundle runtime performance, resource leaks, and concurrent load were not measured; no claim of acceptable performance is made.

## 16. Incomplete Features and Unverified Functionality

- **Payment:** No payment gateway handoff/confirmation was verified. Refund processing is blocked without a payment provider; prepaid/COD status enforcement needs server-side completion.
- **Reverse logistics:** Shiprocket pickup scheduling returns 501; manual pickup/tracking source exists. No Shiprocket credentials or provider call was tested.
- **Admin:** Categories, analytics, settings are static placeholders; admin order endpoint constants are unused in the UI.
- **Wishlist:** Local/browser-only; not account-synchronized.
- **Product inquiries:** Product questions are submitted through `POST /api/support/queries` with `product_id`, then associated with the product/seller and exposed through the public inquiry listing. There is no separate product-inquiry `POST` route; this integration path was inspected but not runtime-tested.
- **External integrations:** Meilisearch, embeddings, email/notifications, PostgreSQL, Shiprocket, and webhook deployment configuration were not contacted.
- **Live role workflows:** Signup, login, seller application/approval, product moderation, cart/order, returns, and refunds are code-present but end-to-end unverified in this run.

## 17. Duplicate and Unused Code

- `backups/` contains historical copies/snapshots and should not be confused with active runtime source. It also contributes whitespace findings in Git diffs.
- `WISHLIST_ENDPOINTS` and admin-order endpoint constants are declared but unused by active services/UI. Wishlist behavior is local-only; admin order flows have no UI consumer.
- The frontend has a `reviewService` URL default that differs from the shared API base (API-001).
- No claim is made that every backend helper or seed/maintenance script is dead code; a complete static call-graph/dependency analysis was not available.

### DOC-001 — Low — README architecture inventory is stale

**Classification: Confirmed bug (documentation defect).**

- **Location:** `README.md:52,66,82` compared with the active `src/` tree and `package.json`.
- **Observed/evidence:** README lists `SellerModal.tsx` and `index.css`, while the active tree has a seller registration page and `src/styles/global.css`; it also documents Vite 6 while the dependency manifest uses Vite 8.
- **Reproduction:** Compare the README tree/technology section with current source filenames and package dependency versions.
- **Expected/recommended fix:** Update the documented entry points, module inventory, and tool versions after the application workflow fixes stabilize.
- **Regression dependencies:** Keep install/run instructions synchronized with package scripts and avoid treating backups as active modules.

## 18. Critical Bugs

**None confirmed at Critical severity** during this audit. This is a static/code and limited-check assessment, not a production penetration test or live data audit.

## 19. Major Bugs (High)

1. **BE-001:** Fulfillment fails to stamp delivery timestamps required for returns.
2. **BE-002:** Variant and parent inventory can diverge.
3. **BE-003:** Concurrent cancellations can restock the same order more than once.
4. **SEC-001:** Public store and checkout/order paths do not consistently enforce product moderation and seller approval.

## 20. Minor and Moderate Bugs (Medium/Low)

- **Medium:** FE-001 stale checkout summary; FE-002 buyer 401 session state; FE-006 cart sync race; API-001 production loopback default; API-002 payment/COD validation; API-003 stale search stock; DB-001 bootstrap/migration conflict; DB-002 model/migration drift; SEC-002 forwarded-IP trust; SEC-003 public return evidence; QA-001 pytest warning filter; QA-002 unresolved cached failures; QA-004 missing Alembic environment.
- **Low:** FE-003 invalid category loading; FE-004 swallowed review/inquiry errors; FE-005 oversized bundle; FE-007 local-only wishlist; FE-008 admin placeholders; BE-004 historical seller application selection; QA-003 diff whitespace; QA-005 backend tests omitted from default discovery; DOC-001 stale README inventory.

The full evidence, reproduction guidance, expected behavior, fix direction, and regression dependencies for each finding are recorded in sections 4-8 and 14.

## 21. Recommended Fix Priority

1. **P0 - Establish safe regression environment:** Repair the pytest warning-filter compatibility, restore the intended backend/Alembic environment, include both configured test roots, and run tests only against disposable PostgreSQL/search services. Capture tracebacks for all 17 cached IDs.
2. **P0 - Restore order/return invariants:** Add and atomically persist fulfillment timestamps; define variant stock invariants; make cancellation locking/idempotency correct; add concurrent tests.
3. **P0 - Enforce purchase eligibility and payment state:** Revalidate product moderation and seller approval at store/checkout/order creation; constrain payment methods and COD eligibility; gate prepaid confirmation on provider proof.
4. **P1 - Protect buyer/seller data:** Stop serving return evidence publicly; configure trusted proxy hops for rate limiting; add authorization tests for evidence links and seller/product status transitions.
5. **P1 - Keep search consistent:** Enqueue stock sync for order decrement and cancellation in the same DB transaction; test index parity after checkout/cancel and variant changes.
6. **P1 - Reconcile schema authority:** Document one bootstrap path, compare live DB revision read-only, align model/migration defaults and FKs, and test migration upgrade/downgrade on disposable databases before any production DDL.
7. **P2 - Fix client state and errors:** Prevent stale-summary submission and cart synchronization races, route buyer 401s through session expiration, show review/inquiry failures, and resolve invalid category state.
8. **P2 - Correct deployment setup:** Require/document API base configuration and verify same-origin/production image/API URLs.
9. **P3 - Improve quality and maintainability:** Clarify local-only wishlist and placeholder admin scope, split large frontend bundles after measurement, document actual current modules, and plan backend route/module boundaries without mixing structural refactors into correctness fixes.

Before implementing any change, record the current branch/worktree state and keep each fix narrowly scoped with tests against disposable data. Migration or inventory correction requires explicit data reconciliation; do not apply schema/inventory changes based solely on this static report.

## 22. Overall Project Health Assessment

MarketHub has broad implemented functionality and a passing frontend lint/type/build gate, but important workflows cannot yet be called end-to-end working. The most serious verified-by-source defects affect the transaction boundary: variant inventory, concurrent cancellation, seller/product eligibility, and the missing delivery timestamps that make returns unreachable after normal fulfillment. Search indexing and payment states also need to track authoritative database transitions.

The current pytest invocation is blocked by an installed Starlette/pytest warning-filter mismatch, and the full suite was deliberately not run against a potentially live, mutating database. The cached 17 test failures remain unresolved pending their original tracebacks and a safe isolated test environment. The actual database migration revision, live schema, production deployment configuration, external services, and payment/refund providers remain unverified.

**Overall rating: Needs remediation and isolated end-to-end verification before production use as a transactional multi-vendor marketplace.**
