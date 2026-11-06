# MarketHub Bug Fix & Stabilization Report

## Executive summary

Implemented fixes for the order lifecycle, variant inventory, cancellation, sellability checks, payment-state honesty, search synchronization, return-evidence authorization, API configuration, frontend session handling, checkout/cart state, wishlist persistence, and route bundle size.

**Issue count:** 25 tracked IDs from the stabilization request; 20 addressed, 4 partially addressed or awaiting safe verification, and 1 incomplete feature group retained as an explicit placeholder.

**Final verification:** 15 isolated SQLite regression tests passed; 1 isolated search-normalization test passed; frontend lint, TypeScript checking, production build, Python syntax checks, and static Alembic history/heads passed. The full database/search integration suite was not run because the configured database and Meilisearch service were not confirmed disposable. No database was queried or changed, and no migration was applied.

## Finding-by-finding results

### Backend and business workflows

#### BE-001 — Order delivery timestamps
- **Severity/status:** High — fixed.
- **Original issue/root cause:** Shipment and delivery state changes could omit timestamps or overwrite lifecycle dates, making return eligibility unreliable.
- **Files modified:** `backend/main.py`; `tests/test_stabilization_regressions.py`.
- **Fix:** Fulfillment transitions validate the previous state, set `shipped_at` and `delivered_at` once, and update aggregate order status. Return eligibility requires the persisted delivery timestamp.
- **Evidence/tests:** `test_fulfillment_timestamps_enable_return_eligibility` verifies PROCESSING → SHIPPED → DELIVERED → return request; `test_invalid_delivery_transition_does_not_stamp_timestamps` verifies an invalid direct delivery transition is rejected.
- **Remaining limits:** No live PostgreSQL lifecycle test was run.

#### BE-002 — Variant inventory synchronization
- **Severity/status:** High — fixed.
- **Original issue/root cause:** Parent product stock and variant stock could diverge; variant orders could be accepted or indexed using parent stock, and guest-cart merge discarded variant lines.
- **Files modified:** `backend/main.py`; `backend/product_document.py`; `tests/test_stabilization_regressions.py`.
- **Fix:** Purchases and cart writes validate the active selected variant, reserve/restore that variant, recompute parent stock from active variants, and require a variant for variant products. Search documents derive availability from active variant stock. Guest-cart synchronization now keeps valid variant IDs and caps quantity to variant stock.
- **Evidence/tests:** `test_variant_order_reserves_variant_and_updates_parent_and_search`, `test_variant_order_rejects_insufficient_stock_and_non_variant_fulfillment`, `test_multiple_variant_stock_appears_in_search_document`, and `test_guest_cart_sync_preserves_variant_and_caps_variant_quantity`.
- **Remaining limits:** Search-document generation and outbox enqueue were tested locally; processing against a live Meilisearch index was not.

#### BE-003 — Duplicate stock restoration during cancellation
- **Severity/status:** High — fixed for supported database locking semantics.
- **Original issue/root cause:** Repeated cancellation could restore the same order item more than once.
- **Files modified:** `backend/main.py`; `tests/test_stabilization_regressions.py`.
- **Fix:** Cancellation locks order/items and inventory rows where supported, restores only items making a valid transition to CANCELLED, commits inventory and outbox changes in one transaction, and returns idempotently for an already-cancelled order.
- **Evidence/tests:** `test_buyer_cancellation_is_idempotent_and_restocks_once`, `test_variant_cancellation_restores_variant_and_parent_once`, and `test_seller_cancellation_restores_inventory_once`.
- **Remaining limits:** Concurrent PostgreSQL requests were not executed; SQLite does not provide equivalent row-level locking. The PostgreSQL concurrency behavior still needs a disposable integration test.

#### BE-004 — Seller store update context
- **Severity/status:** Medium — fixed; not runtime-tested against PostgreSQL.
- **Original issue/root cause:** Store updates could select a seller application other than the approved application associated with the authenticated seller context.
- **Files modified:** `backend/main.py`.
- **Fix:** Store updates use the approved `SellerContext.application` rather than independently selecting an arbitrary application.
- **Evidence/tests:** The route now receives `get_current_approved_seller`; code-path inspection confirmed the context is used.
- **Remaining limits:** No dedicated regression test was added for multiple historical seller applications.

### Product eligibility, APIs, and security

#### SEC-001 — Product and seller eligibility
- **Severity/status:** High — fixed for represented account/product states.
- **Original issue/root cause:** Eligibility checks were not consistently shared by public catalog, cart, checkout, and order creation.
- **Files modified:** `backend/main.py`; `tests/test_stabilization_regressions.py`.
- **Fix:** A shared sellable-product query requires an eligible seller role, an APPROVED seller application, an active product, APPROVED moderation status, valid price, and a non-empty name. Cart, checkout, direct order creation, and search/catalog paths revalidate eligibility. Any non-approved seller application, including a future SUSPENDED state, fails the approved-application check.
- **Evidence/tests:** `test_unapproved_seller_product_is_not_sellable` and `test_order_eligibility_and_cod_are_revalidated`.
- **Remaining limits:** `User` has no dedicated `is_active`/suspension field or seller-suspension administration workflow. A separate account-suspension feature would require a model/API and reversible migration; current role/application eligibility is enforced.

#### API-001 — Production API base URL
- **Severity/status:** Medium — fixed.
- **Original issue/root cause:** Production requests could fall back to a development-only localhost API URL.
- **Files modified:** `src/constants/auth.ts`; `src/services/reviewService.ts`; `src/services/authService.ts`.
- **Fix:** `VITE_API_BASE_URL` is used when configured; development defaults to localhost; production defaults to same-origin. Review requests use the shared base, and auth connection errors no longer report a hard-coded localhost URL.
- **Evidence/tests:** Production build and TypeScript checks pass; source search finds only the development localhost fallback.
- **Remaining limits:** Deployment still needs a same-origin API reverse proxy or a production `VITE_API_BASE_URL`.

#### API-002 — Payment confirmation and COD validation
- **Severity/status:** High — fixed without inventing a payment gateway.
- **Original issue/root cause:** Prepaid checkout could imply payment completion without verified provider confirmation, and COD eligibility needed backend validation.
- **Files modified:** `backend/schemas.py`; `backend/models.py`; `backend/main.py`; `backend/alembic/versions/0010_review_defaults.py`; `src/components/checkout/CheckoutModal.tsx`; `tests/test_stabilization_regressions.py`.
- **Fix:** Payment input is limited to COD or `PREPAID_PENDING`; prepaid orders remain PENDING and cannot be fulfilled until verified as paid. COD is rejected when any item is ineligible. Checkout copy states that payment is pending and dispatch is blocked.
- **Evidence/tests:** `test_prepaid_orders_remain_pending_and_cannot_be_fulfilled` and `test_order_eligibility_and_cod_are_revalidated`.
- **Remaining limits:** No payment provider, confirmation callback, or refund processor is integrated.

#### API-003 — Search index freshness after inventory changes
- **Severity/status:** Medium — code-side fix implemented.
- **Original issue/root cause:** Inventory changes could commit without a durable search refresh event.
- **Files modified:** `backend/main.py`; `backend/product_document.py`; `tests/test_stabilization_regressions.py`.
- **Fix:** Order reservation/cancellation, variant create/update/delete, and inventory adjustment enqueue product synchronization in the same transaction. Search availability uses active variant stock when variants exist.
- **Evidence/tests:** Variant order test confirms a `SYNC_PRODUCT` outbox row and the refreshed product document reflects remaining stock.
- **Remaining limits:** Background worker processing and live Meilisearch parity were not run.

#### SEC-002 — Unverified X-Forwarded-For
- **Severity/status:** High — fixed.
- **Original issue/root cause:** Client IP/rate-limit identity could trust a caller-supplied forwarding header.
- **Files modified:** `backend/main.py`; `tests/test_stabilization_regressions.py`.
- **Fix:** Forwarded addresses are considered only when the immediate peer is in configured `TRUSTED_PROXY_CIDRS`; trusted hops are removed from the right side of the chain.
- **Evidence/tests:** `test_client_ip_ignores_untrusted_forwarded_header_and_trusts_configured_proxy`.
- **Remaining limits:** Production operators must configure only actual proxy CIDRs; default behavior trusts no proxy.

#### SEC-003 — Public return evidence
- **Severity/status:** High — fixed.
- **Original issue/root cause:** Return evidence stored under a public upload path could be fetched without return ownership checks.
- **Files modified:** `backend/main.py`; `src/components/seller/SellerReturnsTab.tsx`; `tests/test_stabilization_regressions.py`.
- **Fix:** New evidence is stored privately, the public static mount blocks the legacy returns directory, and an authenticated endpoint authorizes buyers by ownership, sellers by approved seller ownership, and admins by role. Seller UI fetches protected evidence with its token.
- **Evidence/tests:** `test_return_evidence_requires_ownership` verifies the buyer can access their evidence and a different buyer receives 404.
- **Remaining limits:** The test uses a temporary local file and SQLite; no deployment storage integration was exercised.

### Database and migrations

#### DB-001 — `create_tables.py` and Alembic consistency
- **Severity/status:** Medium — fixed in bootstrap path; live schema remains unverified.
- **Original issue/root cause:** Bootstrap used direct table creation/raw alterations and could hide migration errors, creating a second schema path.
- **Files modified:** `backend/create_tables.py`; `README.md`.
- **Fix:** Bootstrap calls Alembic upgrade and requires `MARKETHUB_ALLOW_SCHEMA_UPGRADE=1`; silent migration-error swallowing was removed. Documentation now warns against upgrading an unidentified or production database.
- **Evidence/tests:** Static Alembic `heads` and `history` complete successfully with `0010_review_defaults` as the sole head.
- **Remaining limits:** Neither `current` nor schema introspection was run because either would connect to the configured database. No migration was applied.

#### DB-002 — Model/migration foreign keys, defaults, and downgrade completeness
- **Severity/status:** Medium — partially addressed; remaining model-to-live-schema comparison is unverified.
- **Original issue/root cause:** Some model defaults/FK delete behavior and migration downgrade operations did not match the migration history.
- **Files modified:** `backend/models.py`; `backend/alembic/versions/0008_pdp_functional_enhancements.py`; `backend/alembic/versions/0010_review_defaults.py`.
- **Fix:** Review-user FK delete behavior now matches the baseline migration; migration 0008 no longer silently swallows unique-constraint failures and now downgrades its added columns/constraints/indexes/tables; migration 0010 establishes safe defaults for unverified reviews and pending payments.
- **Evidence/tests:** Static Alembic history succeeds; Python syntax check passes.
- **Remaining limits:** No live database schema comparison or upgrade/downgrade cycle was performed. Validate against a disposable PostgreSQL database before deployment.

### Frontend

#### FE-001 — Checkout stale summary and submit state
- **Severity/status:** High — fixed.
- **Original issue/root cause:** A previous checkout summary could remain visible/submittable while address or direct-buy inputs changed or the latest summary request failed.
- **Files modified:** `src/components/checkout/CheckoutModal.tsx`.
- **Fix:** Summary state is invalidated when its request key changes, loading/error state is reset, and submission requires a current valid summary.
- **Evidence/tests:** TypeScript build and lint pass; asynchronous behavior was not browser-tested.
- **Remaining limits:** Add browser coverage for address changes, failed summary requests, and rapid submit clicks.

#### FE-002 — Shared session expiration for 401 responses
- **Severity/status:** High — fixed across protected services.
- **Original issue/root cause:** Some authenticated API calls returned 401 without clearing the shared session.
- **Files modified:** `src/services/addressService.ts`; `src/services/orderService.ts`; `src/services/reviewService.ts`; `src/services/cartService.ts`; `src/services/wishlistService.ts`; `src/App.tsx`.
- **Fix:** Protected request paths call centralized `handleSessionExpired`; App clears user-scoped wishlist state and displays sync/session errors.
- **Evidence/tests:** Lint and production build pass; no browser-level session-expiry test was available.
- **Remaining limits:** A mocked API browser test should verify concurrent 401 responses produce one logout notice.

#### FE-003 — Invalid category slug loading state
- **Severity/status:** Medium — fixed.
- **Original issue/root cause:** A missing category could leave category products in a loading state.
- **Files modified:** `src/components/CategoryPage.tsx`.
- **Fix:** Category/slug/page changes reset state during render; invalid slugs do not launch a product request and show the not-found state.
- **Evidence/tests:** Lint and production build pass; no component test was present.

#### FE-004 — Review and inquiry errors shown as empty results
- **Severity/status:** Medium — fixed.
- **Original issue/root cause:** Request failures were not surfaced distinctly from legitimate empty review/inquiry lists.
- **Files modified:** `src/components/ProductDetailPage.tsx`; `src/services/productService.ts`; `src/services/reviewService.ts`.
- **Fix:** Errors render recoverable retry states; inquiry service failures propagate; request IDs prevent stale responses replacing newer product data.
- **Evidence/tests:** Lint and production build pass.
- **Remaining limits:** No browser/API-mock test was run.

#### FE-005 — Large JavaScript bundle
- **Severity/status:** Medium — fixed by route splitting.
- **Original issue/root cause:** Administrative, seller, search, product, category, and store pages were eagerly loaded by the application entry.
- **Files modified:** `src/App.tsx`.
- **Fix:** Route views now use React lazy loading and a loading fallback.
- **Evidence/tests:** Production bundle’s largest JavaScript chunk is 341.65 kB (96.57 kB gzip), down from the earlier 654.81 kB single chunk; Vite emits no large-chunk warning.

#### FE-006 — Cart quantity mutation races
- **Severity/status:** High — implemented; browser race behavior remains unverified.
- **Original issue/root cause:** Overlapping add/update/remove requests could persist stale quantities or recreate removed items.
- **Files modified:** `src/services/cartService.ts`; `src/App.tsx`.
- **Fix:** Per-item operations serialize and reconcile against the latest local item; login synchronization detects local changes during the request and queues backend reconciliation; sync failures are surfaced. Clear-cart errors and 401s are no longer silently ignored.
- **Evidence/tests:** TypeScript build and lint pass.
- **Remaining limits:** No frontend unit/browser test executed for overlapping network responses; the configured backend race test remains necessary.

#### FE-007 — Wishlist frontend/backend synchronization
- **Severity/status:** Medium — implemented; frontend runtime remains unverified.
- **Original issue/root cause:** Wishlist state existed only in guest local storage despite authenticated wishlist endpoints.
- **Files modified:** `src/services/wishlistService.ts`; `src/constants/auth.ts`; `src/App.tsx`.
- **Fix:** Guest lists merge with authenticated API data on login; authenticated updates persist through existing endpoints; browser storage is separated by account and active user tracking is tab-scoped; failures and 401s are surfaced centrally.
- **Evidence/tests:** TypeScript build and lint pass; API contract was checked against backend wishlist routes and schemas.
- **Remaining limits:** Add browser/API-mock tests for login merge, rapid add/remove, account switching, and failed requests.

#### FE-008 — Admin placeholders and unused integrations
- **Severity/status:** Low — incomplete features deliberately retained.
- **Original issue/root cause:** Categories, analytics, and platform settings are shown as placeholder modules; no matching complete admin workflows were available to wire safely.
- **Files inspected:** `src/components/admin/AdminDashboard.tsx`; `src/components/admin/AdminPlaceholderTab.tsx`; `src/components/admin/AdminSidebar.tsx`; `src/services/adminService.ts`.
- **Fix:** Existing functional users, seller applications, support queries, and seller product administration remain wired. Unsupported areas remain explicitly labeled as pending rather than presenting fake functionality. Route-level admin splitting was added.
- **Evidence/tests:** Code inspection and production build.
- **Remaining limits:** Implement these features only with corresponding backend endpoints and authorization. The exported `getAdminSupportQueryReplies` helper is currently unused; it was retained to avoid removing a potentially intentional API surface.

### Test infrastructure

#### QA-001 — Invalid pytest warning filter
- **Severity/status:** Medium — fixed.
- **Original issue/root cause:** The warning filter prevented reliable pytest initialization.
- **Files modified:** `pytest.ini`.
- **Fix/evidence:** Removed the invalid Starlette warning filter; pytest collection now succeeds.

#### QA-002 — 17 cached historical failure IDs
- **Severity/status:** Medium — investigated; current status unverified.
- **Original issue/root cause:** `.pytest_cache/v/cache/lastfailed` contains 17 results from a prior run; it is historical cache state, not evidence that these tests currently fail.
- **Files inspected:** `.pytest_cache/v/cache/lastfailed`; `tests/test_intelligent_discovery.py`; `tests/test_search_relevance.py`; `tests/test_search_optimization_phase_1.py`; `tests/test_stage_7_e2e_audit.py`; `tests/test_removal_verification.py`.
- **Evidence:** The cached tests use `SessionLocal`, product/catalog data, and/or a live Meilisearch service. The standalone normalization test passed, but the cached database/search cases were not rerun.
- **Remaining limits:** Re-run all 17 only in an explicitly disposable PostgreSQL database with an isolated search service. They are not included in the 15-test in-memory regression run.

#### QA-003 — Staged and unstaged whitespace checks
- **Severity/status:** Low — reported, not cleaned.
- **Original issue/root cause:** Existing staged/unstaged changes contain trailing whitespace and extra blank lines at EOF.
- **Evidence:** Unstaged `git diff --check` reports existing blank-line-at-EOF issues in `backend/models.py`, `src/services/adminService.ts`, `src/services/sellerService.ts`, and stylesheets. Staged `git diff --cached --check` reports existing blank lines in staged application/backup files and trailing whitespace in backup/style files. Git also reports line-ending conversion warnings.
- **Fix:** None; user-owned staged/unstaged whitespace was intentionally preserved.

#### QA-004 — Alembic development environment
- **Severity/status:** Medium — static tooling restored; live DB revision unverified.
- **Original issue/root cause:** Alembic was unavailable in the development environment.
- **Fix/evidence:** Alembic was installed in the existing virtual environment; static `heads` and `history` succeed and show one head, `0010_review_defaults`.
- **Remaining limits:** `current`, migration execution, and schema comparison were not run because they require connecting to the configured database.

#### QA-005 — Root and backend test discovery
- **Severity/status:** Medium — fixed.
- **Original issue/root cause:** Root pytest configuration did not discover both test roots.
- **Files modified:** `pytest.ini`.
- **Fix/evidence:** `testpaths = tests backend/tests`; `python -m pytest --collect-only -q` reports **183 tests collected**.

## Verification results

| Check | Result |
|---|---|
| Focused stabilization regressions | **15 passed** using isolated in-memory SQLite |
| Cached pure normalization test | **1 passed** |
| Current focused tests failed | **0** |
| Full pytest suite | **Not run**; includes tests using the configured database and live search service |
| Cached 17 failure IDs | **Not rerun**; prior outcomes remain historical/unverified |
| Python syntax compilation | **Passed** for changed backend modules, migrations, and regression tests |
| Frontend lint | **Passed** (`npm run lint`) |
| TypeScript + production build | **Passed** (`npm run build`) |
| Largest JS chunk after route splitting | **341.65 kB / 96.57 kB gzip** |
| Pytest discovery | **183 tests collected** |
| Alembic static heads/history | **Passed**; one head, `0010_review_defaults` |
| Unstaged `git diff --check` | Existing whitespace findings; not cleaned |
| Staged `git diff --cached --check` | Existing whitespace findings; not cleaned |
| Database access or migration | **None** |

During iteration, one proxy test initially expected the wrong forwarded-chain result; the fixture was corrected to mark both proxy hops trusted, and the final regression run passed. An intermediate TypeScript build also caught a missing wishlist event helper, which was added before the final successful build.

## Database and migration details

- Added reversible migration `0010_review_defaults` for safe review-verification and pending-payment server defaults.
- Completed downgrade operations in `0008_pdp_functional_enhancements.py` and removed silent constraint-creation failure handling.
- `create_tables.py` now requires explicit `MARKETHUB_ALLOW_SCHEMA_UPGRADE=1` before the Alembic upgrade path.
- Alembic `heads`/`history` were static operations only. No `current`, upgrade, downgrade, database query, or destructive operation was run.
- **Required before deployment:** apply and verify the migration chain against a disposable/staging PostgreSQL database, compare the live schema to models, and rehearse downgrade on a disposable snapshot.

## Prioritized repair and rollout plan

1. **P0 — Disposable PostgreSQL verification:** Run lifecycle, concurrent cancellation, seller eligibility, and outbox tests against an isolated PostgreSQL database; verify migration 0010 upgrade/downgrade there. Do not use the configured database until its target is explicitly confirmed.
2. **P1 — Browser/API tests:** Cover rapid cart add/update/remove and login synchronization, wishlist merge/account switching, checkout summary invalidation, 401 session expiry, and return-evidence authorization with mocked APIs.
3. **P1 — External service verification:** Start an isolated Meilisearch service and verify outbox processing, index reconciliation, and post-inventory availability.
4. **P1 — Suspension capability decision:** If seller suspension is a product requirement, add a dedicated active/suspended account field and admin workflow with a reversible migration; current eligibility rejects every seller application not APPROVED but there is no dedicated user suspension field.
5. **P2 — Admin feature completion:** Build category management, analytics, and settings only alongside real backend routes and role checks. Review the unused support-replies service helper before removing or wiring it.
6. **P2 — Existing whitespace cleanup:** Handle the staged/unstaged whitespace findings in a separate, explicitly authorized cleanup so this stabilization change does not rewrite user-owned work.

## Final status

- **Tracked issue IDs:** 25
- **Addressed:** 20
- **Partially addressed / awaiting safe verification:** 4
- **Incomplete placeholder feature group:** 1
- **Focused test cases passed:** 16
- **Focused test cases failed in final run:** 0
- **Full-suite tests not executed:** 167 of the 183 collected cases were not executed; database/search integration safety was not established.
- **Manual action required:** Configure trusted proxy CIDRs, configure production API routing, perform migration and integration verification on disposable/staging infrastructure, and integrate a payment provider before enabling prepaid payment confirmation or refunds.

### Files changed during stabilization

`README.md`; `backend/main.py`; `backend/product_document.py`; `backend/schemas.py`; `backend/models.py`; `backend/create_tables.py`; `backend/alembic/versions/0008_pdp_functional_enhancements.py`; `backend/alembic/versions/0010_review_defaults.py`; `pytest.ini`; `tests/test_stabilization_regressions.py`; `src/App.tsx`; `src/constants/auth.ts`; `src/components/CategoryPage.tsx`; `src/components/ProductDetailPage.tsx`; `src/components/checkout/CheckoutModal.tsx`; `src/components/seller/SellerReturnsTab.tsx`; `src/services/addressService.ts`; `src/services/authService.ts`; `src/services/cartService.ts`; `src/services/orderService.ts`; `src/services/productService.ts`; `src/services/reviewService.ts`; `src/services/wishlistService.ts`.

Existing staged and unstaged work was preserved. The report itself is an additional new file.
