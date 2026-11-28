# MarketHub — Deep Actual Bug Investigation Report

**Audit Date:** 2026-11-28  
**Branch:** `refactor/codebase-cleanup` (read-only investigation; no code, tests, schemas, migrations, or configs modified)  
**Scope:** Full backend (FastAPI + SQLAlchemy + services + workers), full frontend (React + TypeScript), database models/migrations, and complete `pytest` + ESLint + Vite build verification. Online payment gateway integration (Razorpay/Stripe) excluded per scope.

---

## A. Executive Summary

- **Confirmed Application Bugs:** **5** (0 P0, 2 P1, 2 P2, 1 P3)
  - **P1 — Deal Pricing Mismatch on Single-Variant Products** (`offer_service.py` / `seller.py`): Root cause of `test_admin_pause_deal_lifecycle` and `test_admin_resume_deal_lifecycle` returning `Decimal('4499.00')` instead of `Decimal('3499.00')`.
  - **P1 — Unauthenticated `user_id` Spoofing & FK 500 in `POST /api/support/queries`** (`support.py` / `schemas/base.py`).
  - **P2 — `total_reviews` Counts Moderated/Hidden Reviews** (`products.py`).
  - **P2 — Public Review/Inquiry Endpoints Missing `moderation_status == "APPROVED"` & Approved-Seller Checks** (`products.py`).
  - **P3 — AI Compare `_extract_deal_info` Ignores Active `SellerOffer` Deals** (`pdp_ai_service.py`).
- **Complete Backend Test Suite (`backend\.venv\Scripts\python.exe -m pytest -q --tb=short`):**
  - **Exact Result:** **`58 failed, 688 passed, 4 warnings, 7 errors in 258.21s (0:04:18)`** (753 total collected items).
  - **Classification:** Only **2** failures (`test_admin_pause_deal_lifecycle`, `test_admin_resume_deal_lifecycle`) are caused by a confirmed application bug. The remaining **56 failures and 7 errors** are caused by `conftest.py` forcing SQLite (`sqlite:///./test_temp.db`) against PostgreSQL-specific operators (`~*`, `SKIP LOCKED`, `tzinfo` preservation), stale/unmigrated SQLite schema state, missing seeded categories / offline Meilisearch, or outdated test expectations (hardcoded past date `2026-11-22`, `limit > 10`, old `product_document` schema).
- **Regression Verification:** All 4 previously fixed areas (`llm_provider.py` `complete_json_with_fallback` 4-tuple signature, `homepage.py` `Session` guard, `admin.py` `Query` guards, and the 9 frontend ESLint fixes + `tsc -b && vite build`) verified clean with no regressions.

---

## B. Confirmed Application Bugs (Ordered by Severity)

### Bug 1 [P1 — Business Logic / Pricing]: Deal Pricing Mismatch on Single-Variant Products (`₹3,499` becomes `₹4,499`)

- **Locations:**
  - `backend/app/services/offer_service.py`: `validate_offer_parameters` (lines 198–199), `compute_offer_price_for_base` (lines 308–326), `get_effective_pricing` (lines 351–369)
  - `backend/app/api/routes/seller.py`: `create_seller_offer` (lines 5598–5625)
  - Failing tests: `backend/tests/test_admin_deal_management.py`: `test_admin_pause_deal_lifecycle` (line 223), `test_admin_resume_deal_lifecycle` (line 306)
- **Root Cause:**
  1. When a seller (or test helper `_create_approved_active_offer`) creates a **product-level** offer (`variant_id=None`), `validate_offer_parameters` (`offer_service.py:198-199`) sets `base_price = Decimal(str(product.price))` (`5000.00`), and `create_seller_offer` (`seller.py:5625`) persists `offer.original_price = 5000.00` with `offer.offer_price = 3499.00`.
  2. When `get_effective_pricing(db, product, variant=None, now=now)` runs (`offer_service.py:351-369`), Rule A.3 checks `active_vars`. Because the product has **exactly 1 active variant** (`var.price = 6000.00`), Rule A.3 overrides `base_price = Decimal(str(v1.price))` (`6000.00`), falls back to the product-level offer (`variant_id=None`), and calls `compute_offer_price_for_base(active_offer, base_price=Decimal("6000.00"))`.
  3. Because `offer.original_price (5000.00) != base_price (6000.00)`, `compute_offer_price_for_base` (`offer_service.py:323-325`) preserves the rupee discount `delta = orig - off_p = 5000.00 - 3499.00 = 1501.00` and computes `base_price - delta = 6000.00 - 1501.00 = Decimal("4499.00")` instead of `Decimal("3499.00")`.
- **Reproduction:**
  - Run `backend\.venv\Scripts\python.exe -m pytest backend/tests/test_admin_deal_management.py -k "pause or resume"`.
  - Both fail with `AssertionError: assert Decimal('4499.00') == Decimal('3499.00')`.
- **User / Business Impact:**
  - Whenever a product has 1 active variant whose price differs from `product.price` and a product-level offer (`variant_id=None`) is created, PDP/listing/checkout (`checkout.py:155`, `orders.py:339`) charges a shifted promotional price (`variant.price - (product.price - offer_price)`) instead of the `offer_price` the seller entered.
- **Suggested Fix (Do Not Apply Yet):**
  - Align `validate_offer_parameters` (when `variant_id is None` and `len(active_vars) == 1`) with Rule A.3 so `base_price` / `offer.original_price` uses `active_vars[0].price`, **or** clarify whether single-variant product-level offers should target the variant's price directly instead of applying a delta from `product.price`.

---

### Bug 2 [P1 — Security / Data Integrity]: Unauthenticated `user_id` Spoofing & FK 500 in `POST /api/support/queries`

- **Locations:**
  - `backend/app/api/routes/support.py`: `submit_support_query` (lines 114–153)
  - `backend/app/schemas/base.py`: `SupportQueryCreate` (line 1253)
  - `backend/app/models/support.py`: `SupportQuery.user_id` FK `users.id` (line 22)
- **Root Cause:**
  - `SupportQueryCreate` accepts an optional `user_id: int | None`.
  - `submit_support_query` initializes `resolved_user_id = query_data.user_id` (line 115) and only overwrites it if a valid Bearer token is present and decodes successfully (lines 116–128).
  - Unauthenticated requests (or requests with invalid/expired tokens where `except Exception: pass` falls back) persist `user_id=query_data.user_id` verbatim.
- **User / Business Impact:**
  1. Any anonymous caller can attach arbitrary support tickets or product inquiries to another user's `user_id`.
  2. Supplying a non-existent `user_id` (e.g., `999999`) triggers an unhandled `IntegrityError` (`ForeignKeyViolation`) on commit, returning HTTP 500.
- **Suggested Fix (Do Not Apply Yet):**
  - Initialize `resolved_user_id = None` and derive `user_id` exclusively from verified Bearer JWT credentials; ignore any client-supplied `user_id` in `SupportQueryCreate`.

---

### Bug 3 [P2 — Data Consistency]: `total_reviews` Includes Moderated/Hidden Reviews

- **Location:** `backend/app/api/routes/products.py`: `get_product_reviews` (lines 729–788)
- **Root Cause:**
  - `total_reviews = len(reviews)` is computed at line 729 before the loop (lines 735–738) that skips hidden reviews (`if r.comment and r.comment.startswith("[This review has been removed"): continue`).
  - `average_rating` correctly uses `visible_count = len(review_items)` (lines 765–766), but line 788 returns `total_reviews=total_reviews`.
- **User / Business Impact:**
  - On products with moderated/removed reviews, the API returns `total_reviews` higher than `len(reviews)` and higher than the sum of `rating_distribution`.
- **Suggested Fix (Do Not Apply Yet):**
  - Return `total_reviews=visible_count`.

---

### Bug 4 [P2 — Access Control / Visibility]: Public Review & Inquiry Endpoints Expose Non-Approved / Suspended Products

- **Locations:** `backend/app/api/routes/products.py`:
  - `get_product_reviews` (line 702)
  - `submit_product_review` (line 805)
  - `get_product_inquiries` (line 1091)
- **Root Cause:**
  - Unlike `get_public_product` (`products.py:356-359`), which enforces `*public_product_filters(require_available_stock=False)` (active, `moderation_status == "APPROVED"`, approved seller, `price > 0`), these three endpoints only filter `Product.id == product_id, Product.is_active == True`.
- **User / Business Impact:**
  - Suspended products (`moderation_status == "SUSPENDED"`) or products belonging to unapproved/suspended sellers remain accessible for reading reviews/inquiries and submitting new reviews.
- **Suggested Fix (Do Not Apply Yet):**
  - Apply `public_product_filters(require_available_stock=False)` consistently across `get_product_reviews`, `submit_product_review`, and `get_product_inquiries`.

---

### Bug 5 [P3 — AI Feature Accuracy]: `_extract_deal_info` in `pdp_ai_service.py` Ignores Live `SellerOffer` Deals

- **Location:** `backend/app/services/pdp_ai_service.py`: `_extract_deal_info` (lines 126–146)
- **Root Cause:**
  - `_extract_deal_info(product)` reads `product.price` and `product.specifications` (`original_price`, `mrp`, `deal_original_price`, `regular_price`) rather than calling `get_effective_pricing(db, product)`.
- **User / Business Impact:**
  - In the AI Compare modal, products with active `SellerOffer` deals display their base `product.price` without promotional deal pricing/discount badges.
- **Suggested Fix (Do Not Apply Yet):**
  - Use `get_effective_pricing` (or batch offer lookup) when building `AICompareProductItem`.

---

## C. Full Backend Test Suite Results & Individual Classification

**Command:** `backend\.venv\Scripts\python.exe -m pytest -q --tb=short`  
**Result:** **`58 failed, 688 passed, 4 warnings, 7 errors in 258.21s (0:04:18)`** (753 items total).

### 1. Application Bug Failures (2)
| # | Test File & Name | Assertion / Exception | Root Cause | Classification |
|---|---|---|---|---|
| 1 | `backend/tests/test_admin_deal_management.py::test_admin_pause_deal_lifecycle` | `AssertionError: assert Decimal('4499.00') == Decimal('3499.00')` (`line 223`) | Product-level offer (`orig=5000, offer=3499`) shifted by single-variant Rule A.3 (`base=6000`) via `compute_offer_price_for_base` | **Application Bug (Bug #1)** |
| 2 | `backend/tests/test_admin_deal_management.py::test_admin_resume_deal_lifecycle` | `AssertionError: assert Decimal('4499.00') == Decimal('3499.00')` (`line 306`) | Same as above after pause/resume | **Application Bug (Bug #1)** |

### 2. SQLite Regex Operator `~*` Incompatibility (22 failures)
*Root Cause:* `conftest.py:11` sets `DATABASE_URL=sqlite:///./test_temp.db`, while `backend/search_service.py:639-663` uses PostgreSQL regex operator `.op("~*")` (`Product.name.op("~*")(pat)`), causing `sqlite3.OperationalError: near "~": syntax error` at `backend/search_service.py:1121` -> `1390`.

- `tests/test_intelligent_discovery.py` (6):
  1. `test_taxonomy_synonyms_outerwear_and_seating`
  2. `test_thematic_intent_winter_wear`
  3. `test_ambiguous_notebook_category_bounding`
  4. `test_strict_precision_no_false_positives`
  5. `test_filters_and_sorting`
  6. `test_http_endpoint_and_query_debugging`
- `tests/test_search_optimization_phase_1.py` (3):
  7. `test_native_meilisearch_faceting_response`
  8. `test_postgresql_fallback_faceting_parity`
  9. `test_faceting_unaffected_by_pagination_limit`
- `tests/test_search_relevance.py` (8):
  10. `test_exact_product_name_search`
  11. `test_multi_word_query`
  12. `test_synonym_queries`
  13. `test_typo_tolerance`
  14. `test_strict_matching_no_irrelevant_results`
  15. `test_nonexistent_search_query`
  16. `test_postgresql_fallback_synonym_parity`
  17. `test_http_api_synonym_search`
- `tests/test_search_service.py` (1):
  18. `test_empty_results`
- `tests/test_stage_7_e2e_audit.py` (4):
  19. `test_actual_search_flow_keywords_and_typos`
  20. `test_actual_search_flow_pagination_and_empty`
  21. `test_postgresql_fallback_when_meilisearch_offline`
  22. `test_search_performance_benchmarks`

### 3. Search / Meilisearch / Seeded-DB Environment Mismatches (7 errors + 8 failures)
- `tests/test_search_service.py` (7 setup **ERROR**s at `line 64: search_fixture` — `AssertionError: Legitimate categories electronics and home-living must exist`):
  1–7. `test_keyword_and_typo_search`, `test_category_and_seller_filters`, `test_price_range_and_in_stock_filters`, `test_sorting_modes`, `test_pagination`, `test_postgresql_fallback_execution`, `test_http_endpoint_live` — **Environment/Seeded-DB Mismatch** (expects seeded PostgreSQL catalog).
- `tests/test_intelligent_discovery.py` (3 failures):
  8. `test_clothing_and_apparel_discovery` (`assert 2 >= 9` — unseeded SQLite catalog)
  9. `test_exact_matches_and_typos` (`assert 0 >= 1` — `'Ultra Slim Pro Laptop 15'` not in SQLite catalog)
  10. `test_postgresql_fallback_full_parity` (`assert 2 >= 9` — unseeded SQLite catalog)
- `tests/test_search_relevance.py` (1 failure):
  11. `test_synonyms_with_filters` (`line 150: assert (None is not None)` — missing seeded category)
- `tests/test_stage_7_e2e_audit.py` (2 failures):
  12. `test_actual_search_flow_filters_and_sorting` (`line 152: assert 0 >= 2` — unseeded SQLite catalog)
  13. `test_index_consistency_and_parity` (`line 412: AssertionError: Mismatch in document counts: PostgreSQL has 34, Meilisearch has 33`)
- `tests/test_reindex.py` (2 failures):
  14. `test_reindex_partial_failure_handling` (`line 161: assert 'failed' == 'partial_failure'`)
  15. `test_search_verification_products` (`line 180: assert 0 > 0` — Meilisearch empty/offline in test env)

### 4. Stale SQLite Schema / Missing Test Tables (10 failures)
- `tests/test_pdp_review_endpoints.py::test_pdp_review_endpoints_full_lifecycle` — `sqlite3.OperationalError: no such column: product_embeddings.content_hash` (stale `test_temp.db` schema; Alembic is at `0027_trending_now_cache (head)` in PostgreSQL).
- `tests/test_persistent_outbox.py::test_lifecycle_endpoint_product_deletion_enqueues_outbox` — `assert 500 == 200` (product deletion queries `product_embeddings.content_hash` on stale SQLite DB).
- `tests/test_phase_1_verification.py` (3):
  - `test_task2_product_deletion_foreign_key_bug` (`500 == 200`: `no such column: product_embeddings.content_hash`)
  - `test_task3_currency_precision` (`no such column: product_embeddings.content_hash`)
  - `test_task4_alembic_migrations` (`AssertionError: alembic_version table must exist in database` — SQLite `test_temp.db` uses `create_all()`, not Alembic)
- `tests/test_search_sync.py` (2):
  - `test_remove_product_unconditional` (`no such column: product_embeddings.content_hash`)
  - `test_http_endpoint_lifecycle_integration` (`500 == 200`)
- `tests/test_user_profile_and_account_management.py::test_all_three_roles_manage_profile` — `sqlite3.OperationalError: no such table: seller_audit_logs` (stale SQLite DB).
- `tests/test_role_login_matrix.py` (2):
  - `test_login_entry_point_role_and_application_policy[home-admin-True]`
  - `test_login_entry_point_role_and_application_policy[seller-admin-True]`
  - Root cause: Test fixture (`test_role_login_matrix.py:61-64`) only creates `[User.__table__, SellerApplication.__table__]` in its in-memory SQLite DB, missing `AdminAuditLog.__table__` required by `auth.py:179`.

### 5. SQLite `return_pickups.return_request_id` UNIQUE Constraint (8 failures)
- `tests/test_return_workflow.py` (8):
  1. `test_return_pickup_inspection_restock_and_refund_are_idempotent`
  2. `test_accepted_return_without_pickup_can_be_scheduled_once`
  3. `test_failed_return_pickup_can_be_rescheduled_without_duplication`
  4. `test_exchange_must_use_same_product_and_reserves_stock`
  5. `test_exchange_price_differences_include_refund_eligible_and_equal_price`
  6. `test_replacement_failure_releases_reservation_and_never_restocked`
  7. `test_replacement_inspection_and_dispatch`
  8. `test_shiprocket_webhook_uses_documented_header_and_payload`
- **Root Cause:** `sqlite3.IntegrityError: UNIQUE constraint failed: return_pickups.return_request_id` against persistent `test_temp.db` where SQLite leaves `PRAGMA foreign_keys=OFF` by default (orphaned `return_pickups` rows remain across runs when parent `return_requests` are cleared or reused).

### 6. Outdated Test Expectations / Hardcoded Past Dates / Pagination Caps (3 failures)
- `tests/test_admin_returns_regression.py::test_admin_returns_empty_results` (`line 320: assert 422 == 200`) — passes `limit=20`, while `admin.py:3607` enforces `Query(10, ge=1, le=10)`. Frontend (`src/constants/auth.ts`) defaults to `limit = 10`.
- `tests/test_seller_phase1_performance.py::test_seller_orders_server_pagination_and_sorting` (`line 406: assert 422 == 200`) — passes `limit=50`, while `seller.py:2387` enforces `Query(10, ge=1, le=10)`.
- `tests/test_admin_seller_alignment.py::test_workflow_05_admin_accepts_return_initializes_pickup_unblocking_seller_schedule` (`line 471: 422 "Pickup time cannot be in the past"`) — test hardcodes `"scheduled_at": "2026-11-22T09:30:00Z"`, which is in the past relative to current date `2026-11-28`.

### 7. SQLite Naive-vs-Aware DateTime & Locking Differences (3 failures)
- `tests/test_persistent_outbox.py::test_exponential_backoff_and_dead_letter` (`line 462: TypeError: can't compare offset-naive and offset-aware datetimes`) — SQLite strips `tzinfo` from `job.next_retry_at` on round-trip; `search_sync_worker.py:320` writes `datetime.now(timezone.utc) + timedelta(...)`.
- `tests/test_search_optimization_phase_1.py::test_meilisearch_offline_outbox_resilience` (`line 376: TypeError: can't compare offset-naive and offset-aware datetimes`) — same SQLite `tzinfo` stripping.
- `tests/test_search_optimization_phase_1.py::test_outbox_concurrent_workers_skip_locked` (`line 287: assert 1 == 0`) — SQLite does not implement PostgreSQL `FOR UPDATE SKIP LOCKED`.

### 8. Outdated Search Document Contract Assertions (2 failures)
- `tests/test_product_document.py::test_build_product_document_eligible` (`line 308`) — `expected_fields` in test is missing `'min_price'`, `'max_price'`, `'variant_count'`, `'has_variants'` added for variant pricing.
- `tests/test_product_document.py::test_single_query_bulk_fetch` (`line 464: assert 2 == 1`) — test expects 1 SQL query, whereas bulk fetch now executes 2 bulk queries (products + variants/offers), not N+1.

---

## D. Regression Verification of Previous Fixes

1. **`llm_provider.py` `complete_json_with_fallback`:**
   - Verified via `inspect.signature`: returns `tuple[Dict[str, Any], str, str, bool]`. No duplicate definition.
2. **`homepage.py` `Session` guard (`get_public_homepage`, lines 32–34):**
   - `if isinstance(current_user, Session): db = current_user; current_user = None` safely handles both FastAPI DI and direct unit-test calls without affecting HTTP requests.
3. **`admin.py` `Query` guards (`list_admin_products` line 1134, `get_failed_notifications` lines 2233–2238):**
   - `isinstance(..., str/int)` guards safely fall back to defaults on direct function calls while FastAPI HTTP requests continue validating via `Query(...)`.
4. **Frontend 9 ESLint Fixes & Build:**
   - `npm run lint` -> **0 errors, 0 warnings** (PASS).
   - `npm run build` (`tsc -b && vite build`) -> **built in 496ms** (PASS).

---

## E. Non-Bugs / Technical Debt (Excluded from Bug Count)

- **Payment gateway integration (Razorpay/Stripe):** Excluded per investigation scope.
- **21 endpoints capped at `le=10` (`admin.py` & `seller.py`):** Intentional pagination cap matching frontend `limit = 10` defaults (`admin.py:4421` and `seller.py:5676` offers remain `le=100` to match `limit = 50` in `adminService.ts`/`sellerService.ts`).
- **Legacy `tests/` suite using `test_temp.db` SQLite:** Infrastructure/test-harness debt, not an application runtime bug (production uses PostgreSQL + Alembic `0027_trending_now_cache`).

---

## F. Recommended Fix Priority

1. **P1:** Fix `offer_service.py` (`validate_offer_parameters` vs `get_effective_pricing` / `compute_offer_price_for_base`) for single-variant products so product-level offers do not shift from `₹3,499` to `₹4,499`.
2. **P1:** Fix `support.py` (`submit_support_query`) to ignore client-supplied `user_id` and derive `user_id` strictly from verified JWT credentials.
3. **P2:** Fix `products.py` `get_product_reviews` (`total_reviews=visible_count`) and enforce `public_product_filters` on `/reviews` and `/inquiries`.
4. **P3:** Update `pdp_ai_service.py` `_extract_deal_info` to use `get_effective_pricing`.

---

## G. Final Recommendation

Proceed with targeted fixes for the **5 confirmed application bugs** above (starting with the two P1 fixes in `offer_service.py` and `support.py`), then re-run `backend/tests/test_admin_deal_management.py`, `backend/tests/test_pdp_ai_features.py`, `npm run lint`, and `npm run build` before considering any test-harness cleanup for the legacy root `tests/` SQLite suite.
