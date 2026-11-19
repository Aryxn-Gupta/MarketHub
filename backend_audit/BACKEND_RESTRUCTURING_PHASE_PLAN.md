# MarketHub – Phased Backend Restructuring Execution Plan

**Execution Strategy:** Zero-downtime, contract-preserving, incremental restructuring with continuous regression verification gates.  
**Rule:** No phase begins until the previous phase passes all verification tests with 100% test success.

---

## Restructuring Roadmap Overview

```mermaid
flowchart LR
    P0["Phase 0<br/>Pre-Flight & Baseline"] --> P1["Phase 1<br/>Core & Config"]
    P1 --> P2["Phase 2<br/>Models & Schemas"]
    P2 --> P3["Phase 3<br/>Subsystems"]
    P3 --> P4["Phase 4<br/>Routers & main.py"]
    P4 --> P5["Phase 5<br/>Scripts & Tests"]
    P5 --> P6["Phase 6<br/>Final Verification"]
```

---

## Phase 0: Pre-Flight Cleanup & Baseline Verification

### Objectives
1. Commit or stash current uncommitted working tree changes on `refactor/codebase-cleanup`.
2. Purge orphan `.pyc` files from `backend/app` and `backend/scripts/operational`.
3. Run the existing test suite to establish an unquestionable green baseline.

### File Actions
- **Files Created:** None.
- **Files Removed:**
  - `backend/app/**/__pycache__/*.pyc` (47 orphan files)
  - `backend/scripts/operational/__pycache__/*.pyc` (2 orphan files)
- **Files Affected:** Cleaned empty directories in `backend/app/` and `backend/scripts/`.

### Tests to Execute
```bash
python -m pytest tests/test_role_login_matrix.py tests/test_stabilization_regressions.py tests/test_multi_vendor_marketplace.py
```
- **Expected Result:** 100% passed. Baseline verified.

### Rollback Procedure
If any unexpected test failure occurs, inspect local virtual environment. Do not proceed to Phase 1 until baseline tests pass.

---

## Phase 1: Core Infrastructure, Security & Configuration

### Objectives
1. Create `backend/app/core/config.py` using Pydantic `BaseSettings`.
2. Move Argon2 password hashing, JWT encoding, and token revocation from `backend/auth.py` to `backend/app/core/security.py`.
3. Move SQLAlchemy engine and session factory to `backend/app/db/session.py`.
4. Provide backward-compatible shims at `backend/auth.py` and `backend/database.py`.

### File Actions
- **Files Created:**
  - `backend/app/__init__.py`
  - `backend/app/core/__init__.py`
  - `backend/app/core/config.py`
  - `backend/app/core/security.py`
  - `backend/app/core/dependencies.py`
  - `backend/app/db/__init__.py`
  - `backend/app/db/base.py`
  - `backend/app/db/session.py`
- **Files Modified (Backward-Compatible Shims):**
  - `backend/auth.py`: Re-exports symbols from `app.core.security`.
  - `backend/database.py`: Re-exports `engine`, `SessionLocal`, `Base`, and `get_db` from `app.db.session`.

### Import Changes
- Application code can use `from app.core.security import hash_password` or continue using `from auth import hash_password`.
- No existing external code breaks due to root-level re-exports.

### Tests to Execute
```bash
python -m pytest tests/test_role_login_matrix.py tests/test_forced_logout_and_session_expiration.py tests/test_tab_navigation_and_logout_isolation.py
```
- **Expected Result:** All authentication, token issuance, and revocation tests pass.

### Rollback Procedure
Revert `backend/auth.py` and `backend/database.py` from git. Remove `backend/app/core/` and `backend/app/db/`.

---

## Phase 2: Domain Partitioning of Models & Schemas

### Objectives
1. Partition 28 models from `backend/models.py` into 11 domain files under `backend/app/models/`.
2. Re-export all 28 models in `backend/app/models/__init__.py` to guarantee complete `Base.metadata`.
3. Provide backward-compatible shim in `backend/models.py` (`from app.models import *`).
4. Partition 130 active schemas from `backend/schemas.py` into domain modules under `backend/app/schemas/`.
5. Remove the 2 dead schemas (`OrderReturnRequestCreate`, `SellerOrdersListResponse`).
6. Provide backward-compatible shim in `backend/schemas.py` (`from app.schemas import *`).
7. Verify that Alembic detects ZERO schema changes.

### File Actions
- **Files Created:**
  - `backend/app/models/*.py` (11 domain model files + `__init__.py`)
  - `backend/app/schemas/*.py` (12 domain schema files + `__init__.py`)
- **Files Modified (Backward-Compatible Shims):**
  - `backend/models.py` (`from app.models import *`)
  - `backend/schemas.py` (`from app.schemas import *`)
- **Alembic Verification:**
  Run `alembic check` or dry-run revision to confirm zero drift between models and database tables.

### Tests to Execute
```bash
python -m pytest tests/test_multi_vendor_marketplace.py tests/test_pdp_full_functional.py tests/test_return_workflow.py tests/test_category_deletion.py
```
- **Expected Result:** 100% tests pass. All ORM relationships, foreign keys, and Pydantic validators resolve seamlessly.

### Rollback Procedure
Revert `backend/models.py` and `backend/schemas.py` from git. Delete `backend/app/models/` and `backend/app/schemas/`.

---

## Phase 3: Subsystem Consolidation (Notifications & Search)

### Objectives
1. Move `notifications.py` and `email_templates.py` into a unified `backend/notifications/` package.
2. Move search utilities (`meilisearch_client.py`, `product_document.py`, `product_visibility.py`, `query_understanding.py`, `taxonomy.py`, `embeddings.py`, `search_sync.py`, `search_sync_worker.py`, `search_service.py`) into a unified `backend/search/` package.
3. Provide root-level re-export shims for all moved files to guarantee zero breakage.

### File Actions
- **Files Moved / Consolidated:**
  - `backend/notifications/notifications.py`
  - `backend/notifications/email_templates.py`
  - `backend/search/search_service.py`
  - `backend/search/meilisearch_client.py`
  - `backend/search/product_document.py`
  - `backend/search/product_visibility.py`
  - `backend/search/query_understanding.py`
  - `backend/search/taxonomy.py`
  - `backend/search/embeddings.py`
  - `backend/search/search_sync.py`
  - `backend/search/search_sync_worker.py`
- **Root Shims Created:**
  - `backend/notifications.py` (`from notifications.notifications import *`)
  - `backend/email_templates.py` (`from notifications.email_templates import *`)
  - Root search shims for search service and document builder.

### Tests to Execute
```bash
python -m pytest tests/test_email_infrastructure.py tests/test_email_integration.py tests/test_product_document.py tests/test_search_service.py tests/test_search_sync.py tests/test_persistent_outbox.py
```
- **Expected Result:** All email generation and search sync outbox tests pass.

### Rollback Procedure
Move files back to `backend/` root from git.

---

## Phase 4: Router Decomposition (Deconstructing `backend/main.py`)

### Objectives
1. Extract the 146 routes from `backend/main.py` into 13 modular route modules in `backend/app/api/routes/`.
2. Connect domain business logic through `backend/app/services/`.
3. Mount all 13 routers inside `backend/app/api/router.py`.
4. Shrink `backend/main.py` from 11,669 lines to a clean ASGI bootstrap (< 200 lines) mounting the central router, SlowAPI rate limiters, CORS, and lifespan hooks.

### File Actions
- **Files Created:**
  - `backend/app/api/router.py`
  - `backend/app/api/routes/auth.py` (4 routes)
  - `backend/app/api/routes/products.py` (9 routes)
  - `backend/app/api/routes/categories.py` (2 routes)
  - `backend/app/api/routes/search.py` (1 route)
  - `backend/app/api/routes/addresses.py` (5 routes)
  - `backend/app/api/routes/cart.py` (7 routes)
  - `backend/app/api/routes/wishlist.py` (4 routes)
  - `backend/app/api/routes/checkout.py` (1 route)
  - `backend/app/api/routes/orders.py` (10 routes)
  - `backend/app/api/routes/stores.py` (1 route)
  - `backend/app/api/routes/seller.py` (40 routes)
  - `backend/app/api/routes/admin.py` (58 routes)
  - `backend/app/api/routes/homepage.py` (1 route)
  - `backend/app/api/routes/support.py` (1 route)
  - `backend/app/api/routes/webhooks.py` (1 route)
  - `backend/app/services/*.py` (Domain services)
- **Files Modified:**
  - `backend/main.py` rewritten as a clean, lean ASGI application (~180 lines).

### Tests to Execute
Run the **ENTIRE** regression test suite across all 49 test files:
```bash
python -m pytest
```
- **Expected Result:** 100% test passing rate across all domain test suites.

### Rollback Procedure
Restore the original `backend/main.py` (11,669 lines) from git.

---

## Phase 5: Operational Scripts & Test Suite Consolidation

### Objectives
1. Move operational CLI scripts to `backend/scripts/operational/`.
2. Move `seed_1000_products.py` to `backend/scripts/seed/`.
3. Archive `shipping_providers.py`, `seed_marketplace_products.py`, and `test_brevo.py` to `backend/archive/`.
4. Move `backend/tests/test_homepage_management.py` to `tests/`.
5. Move `backend/tests/search/` to `tests/search/`.
6. Convert `tests/test_product_and_inventory_system.py` into a proper pytest suite (`tests/test_seller_image_upload.py`).
7. Update `pytest.ini` and `tests/conftest.py` with shared fixtures.

### File Actions
- **Files Moved:**
  - `backend/create_admin.py` → `backend/scripts/operational/`
  - `backend/create_tables.py` → `backend/scripts/operational/`
  - `backend/generate_embeddings.py` → `backend/scripts/operational/`
  - `backend/reindex_meilisearch.py` → `backend/scripts/operational/`
  - `backend/reconcile_meilisearch.py` → `backend/scripts/operational/`
  - `backend/seed_1000_products.py` → `backend/scripts/seed/`
  - `backend/tests/test_homepage_management.py` → `tests/`
  - `backend/tests/search/` → `tests/search/`
- **Files Archived:**
  - `backend/shipping_providers.py` → `backend/archive/`
  - `backend/test_brevo.py` → `backend/archive/`
  - `backend/seed_marketplace_products.py` → `backend/archive/`
- **Files Created:**
  - `tests/test_seller_image_upload.py` (Extracted from `test_product_and_inventory_system.py`)

### Tests to Execute
```bash
python -m pytest
```
- **Expected Result:** Clean test execution with unified testpaths (`testpaths = tests`).

---

## Phase 6: Final Verification, Performance & Sign-off

### Objectives
1. Verify frontend SPA functionality against all 146 endpoints.
2. Execute end-to-end user workflows (Buyer signup → Browse → Search → Cart → Checkout → Order → Seller fulfillment → Return request → Admin moderation).
3. Validate OpenAPI documentation (`/docs` and `/redoc`).
4. Update `.gitignore` with `.pytest-tmp/` and benchmark artifacts.
5. Create production verification artifact.

