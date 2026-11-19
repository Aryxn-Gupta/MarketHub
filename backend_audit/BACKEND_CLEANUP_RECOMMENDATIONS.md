# MarketHub – Backend Cleanup Recommendations & Action Plan

**Audit Policy:** Strict, evidence-based recommendations. Zero breaking changes to existing business logic, user data, or database schema integrity.

---

## 1. Master Cleanup & Disposition Table

| File / Folder | Current Purpose | Current Status | Replacement | Recommended Action | Risk |
|---|---|:---:|---|:---:|:---:|
| `backend/app/**/__pycache__/*.pyc` | Ghost bytecode from prior branch switch | **GENERATED** | None (Orphan cache) | **REMOVE** | **ZERO** |
| `backend/scripts/operational/__pycache__/*.pyc` | Ghost bytecode from prior branch switch | **GENERATED** | None (Orphan cache) | **REMOVE** | **ZERO** |
| `backend/shipping_providers.py` | Shiprocket reverse-shipping API client | **UNUSED / OBSOLETE** | Manual pickup workflow in `main.py` | **ARCHIVE / REMOVE** | **ZERO** |
| `backend/test_brevo.py` | Standalone manual SMTP sending script | **UNUSED / AD-HOC** | `tests/test_email_infrastructure.py` | **ARCHIVE / REMOVE** | **ZERO** |
| `backend/seed_marketplace_products.py` | 30-product seeder with hardcoded seller names | **LEGACY / DUPLICATE** | `backend/seed_1000_products.py` | **ARCHIVE / REMOVE** | **LOW** |
| `tests/test_product_and_inventory_system.py` | Standalone integration runner (not a pytest test) | **LEGACY / AD-HOC** | `tests/test_seller_improvements.py` | **ARCHIVE / CONSOLIDATE** | **LOW** |
| `tests/test_seller_approval_system.py` | Standalone integration runner (not a pytest test) | **LEGACY / AD-HOC** | `tests/test_admin_seller_management.py` | **ARCHIVE / CONSOLIDATE** | **LOW** |
| `tests/test_seller_dashboard.py` | Standalone integration runner (not a pytest test) | **LEGACY / AD-HOC** | `tests/test_seller_dashboard_audit.py` | **ARCHIVE / CONSOLIDATE** | **LOW** |
| `backend/tests/search/test_meilisearch_200.py` | 200-scenario search runner (requires live port) | **LEGACY / BENCHMARK** | `backend/tests/search/test_hybrid_search.py` | **ARCHIVE / CONSOLIDATE** | **LOW** |
| `backend/tests/search/results_200.json` | 80 KB JSON benchmark dump | **GENERATED** | None (Output artifact) | **EXCLUDE (.gitignore)** | **ZERO** |
| `backend/private_uploads/returns/*` | 38 test defect images (`return_*.png/jpg`) | **GENERATED / TEST ARTIFACT** | Runtime uploads | **REMOVE (Clean directory)** | **ZERO** |
| `.pytest-tmp/` | Temporary pytest directory | **GENERATED** | None | **EXCLUDE (.gitignore)** | **ZERO** |
| `OrderReturnRequestCreate` in `schemas.py` | Duplicate schema definition | **UNUSED (DEAD)** | `ReturnRequestCreate` | **REMOVE (from schemas.py)** | **ZERO** |
| `SellerOrdersListResponse` in `schemas.py` | Unused response model | **UNUSED (DEAD)** | Adopt as response model in `main.py` | **CONSOLIDATE** | **ZERO** |
| `backend/tests/test_homepage_management.py` | Split test file located under `backend/tests` | **ACTIVE** | Move to `tests/test_homepage_management.py` | **MOVE** | **ZERO** |
| `backend/tests/search/` | Split search test suite under `backend/tests` | **ACTIVE** | Move to `tests/search/` | **MOVE** | **ZERO** |
| `backend/create_admin.py` | CLI admin setup script | **ACTIVE** | Move to `backend/scripts/operational/` | **MOVE** | **LOW** |
| `backend/create_tables.py` | CLI schema upgrade & seed script | **ACTIVE** | Move to `backend/scripts/operational/` | **MOVE** | **LOW** |
| `backend/generate_embeddings.py` | CLI product embeddings generator | **ACTIVE** | Move to `backend/scripts/operational/` | **MOVE** | **LOW** |
| `backend/reindex_meilisearch.py` | CLI Meilisearch index rebuilder | **ACTIVE** | Move to `backend/scripts/operational/` | **MOVE** | **LOW** |
| `backend/reconcile_meilisearch.py` | CLI Meilisearch index auditor | **ACTIVE** | Move to `backend/scripts/operational/` | **MOVE** | **LOW** |
| `backend/seed_1000_products.py` | CLI 1,000 product catalog seeder | **ACTIVE** | Move to `backend/scripts/seed/` | **MOVE** | **LOW** |
| `backend/main.py` | 11,669-line monolithic application | **ACTIVE** | Decompose into modular APIRouters | **CONSOLIDATE / RESTRUCTURE** | **MODERATE** |
| `backend/models.py` | 28 ORM models in one file | **ACTIVE** | Split into domain modules under `app/models/` | **CONSOLIDATE / RESTRUCTURE** | **LOW** |
| `backend/schemas.py` | 132 Pydantic schemas in one file | **ACTIVE** | Split into domain modules under `app/schemas/` | **CONSOLIDATE / RESTRUCTURE** | **LOW** |
| `backend/auth.py` | Password & JWT security utilities | **ACTIVE** | Move to `app/core/security.py` | **CONSOLIDATE / RESTRUCTURE** | **LOW** |
| `backend/database.py` | Engine & Session factory | **ACTIVE** | Move to `app/db/session.py` | **CONSOLIDATE / RESTRUCTURE** | **LOW** |
| `backend/alembic/versions/*.py` | 15 Alembic migration files | **ESSENTIAL** | Keep unchanged | **KEEP UNTOUCHED** | **HIGH (If altered)** |
| `backend/.env` & `.env.example` | Runtime & template configuration | **ESSENTIAL** | Keep unchanged | **KEEP UNTOUCHED** | **HIGH (If altered)** |

---

## 2. Categorized Action Breakdown

### Action Category 1: Safe Immediate Removals (Zero Risk)
These files can be cleaned up immediately without impacting any active application code, tests, or database tables:
1. **Ghost `.pyc` files in `backend/app/`:**
   Delete all `.pyc` files and empty subdirectories in `backend/app/` (`routes`, `core`, `db`, `models`, `schemas`, `services`).
2. **Ghost `.pyc` files in `backend/scripts/operational/`:**
   Delete orphan `.pyc` files.
3. **Generated Return Uploads (`backend/private_uploads/returns/`):**
   Delete the 38 stale test image artifacts. Keep `backend/private_uploads/returns/` directory.
4. **Dead Schemas in `backend/schemas.py`:**
   Delete `OrderReturnRequestCreate` (100% superseded by `ReturnRequestCreate`).

### Action Category 2: Candidate Files for Archiving / Deprecation
These files represent legacy experiments, ad-hoc developer tests, or superseded scripts:
1. **`backend/shipping_providers.py`:**
   Shiprocket reverse-shipping client. Since `main.py` explicitly rejects Shiprocket and no code imports this file, move it to `backend/archive/shipping_providers.py` or remove it.
2. **`backend/test_brevo.py`:**
   Ad-hoc test script. Real Brevo SMTP tests are handled properly by `tests/test_email_integration.py`. Move to `backend/archive/test_brevo.py` or remove.
3. **`backend/seed_marketplace_products.py`:**
   Older 30-product seeder with hardcoded seller names. `seed_1000_products.py` is the official, dynamic 1,000-product seeder. Move to `backend/archive/seed_marketplace_products.py`.
4. **Legacy Non-Pytest Test Runners:**
   - `tests/test_product_and_inventory_system.py`
   - `tests/test_seller_approval_system.py`
   - `tests/test_seller_dashboard.py`
   - `backend/tests/search/test_meilisearch_200.py`
   
   Move these 4 files to a dedicated `tests/legacy/` folder so `pytest` does not scan them, or convert them into standard pytest functions using `TestClient`.

### Action Category 3: Files to Reorganize into Dedicated Directories
Currently, 8 operational and seed scripts sit in the root of `backend/`, cluttering the project root:
- Create `backend/scripts/operational/`:
  - Move `create_admin.py`
  - Move `create_tables.py`
  - Move `generate_embeddings.py`
  - Move `reindex_meilisearch.py`
  - Move `reconcile_meilisearch.py`
- Create `backend/scripts/seed/`:
  - Move `seed_1000_products.py`

### Action Category 4: Test Suite Consolidation
Consolidate the fragmented test hierarchy into a single root `tests/` directory:
- Move `backend/tests/test_homepage_management.py` → `tests/test_homepage_management.py`
- Move `backend/tests/search/` → `tests/search/`
- Update [`pytest.ini`](file:///c:/Users/Asus/Desktop/MarketHub/pytest.ini) to specify:
  ```ini
  [pytest]
  testpaths = tests
  pythonpath = backend
  ```
- Enhance [`tests/conftest.py`](file:///c:/Users/Asus/Desktop/MarketHub/tests/conftest.py) to provide shared fixtures:
  - `db_session`: Isolated database session with automatic transaction rollback.
  - `client`: Configured `fastapi.testclient.TestClient(app)`.
  - `admin_token`, `seller_token`, `buyer_token`: Pre-authenticated JWT test headers.

### Action Category 5: `.gitignore` Modernization
Add the following entries to `.gitignore` to prevent generated artifacts from polluting git:
```gitignore
# Pytest temporary output
.pytest-tmp/

# Meilisearch 200 benchmark results dump
backend/tests/search/results_200.json
tests/search/results_200.json

# Stale return proof uploads
backend/private_uploads/returns/*
!backend/private_uploads/returns/.gitkeep
```

---

## 3. Strict Rules & Safety Guardrails During Restructuring

1. **NEVER modify or delete historical Alembic migrations:**
   Migrations `0001` through `0014` and `ada6ba64881e` must remain completely intact. Database migration integrity is non-negotiable.
2. **Preserve Backward-Compatible Root Imports:**
   When decomposing `models.py`, `schemas.py`, `auth.py`, and `database.py` into `app/`, keep backward-compatible re-export shims at `backend/models.py`, `backend/schemas.py`, etc., so existing test files and external scripts do not break:
   ```python
   # backend/models.py (Shim during migration)
   from app.models import *
   ```
3. **Execute Pytest at Every Transition:**
   Run the 49 test suites after every module extraction to verify 100% test passing rate and zero regression before proceeding to the next domain.

