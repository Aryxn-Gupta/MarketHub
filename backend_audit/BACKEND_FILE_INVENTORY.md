# MarketHub – Backend File Inventory & Classification

**Audit Scope:** Every Python, configuration, migration, test, script, and artifact file in the backend ecosystem.  
**Classification System (8 Categories):**
1. **ACTIVE:** Currently running in the live application or imported by active execution paths.
2. **LEGACY:** Earlier implementation that has been superseded or bypassed by newer code.
3. **DUPLICATE:** Substantially identical or redundant functionality present elsewhere.
4. **OBSOLETE:** No longer valid or functional within the current architectural context.
5. **UNUSED:** Valid standalone code, but has zero active imports or references across the repository.
6. **GENERATED:** Compiled bytecode, cached results, logs, or runtime test artifacts.
7. **ESSENTIAL:** Hard requirement for startup, database migrations, configuration, or test infrastructure.
8. **UNCERTAIN:** Ambiguous dependency status requiring user business validation.

---

## 1. Complete File Classification Master Inventory

### 1.1 Backend Root Python Files (`backend/*.py`)

| File Path | Lines | Size | Classification | Primary Responsibility & Role |
|---|:---:|:---:|:---:|---|
| [`backend/main.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/main.py) | 11,669 | 460 KB | **ACTIVE / ESSENTIAL** | Monolithic ASGI FastAPI application; defines 146 endpoints, mounts rate limiters, auth guards, and background tasks. |
| [`backend/models.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/models.py) | 784 | 36 KB | **ACTIVE / ESSENTIAL** | Centralized SQLAlchemy ORM declarative models (28 database tables). |
| [`backend/schemas.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/schemas.py) | 1,791 | 60 KB | **ACTIVE / ESSENTIAL** | Centralized Pydantic validation schemas (132 models, 114 actively used). |
| [`backend/database.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/database.py) | 40 | 1 KB | **ACTIVE / ESSENTIAL** | SQLAlchemy database engine, session factory (`SessionLocal`), and `get_db` dependency. |
| [`backend/auth.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/auth.py) | 153 | 5.4 KB | **ACTIVE / ESSENTIAL** | Security utilities for Argon2 password hashing, JWT encoding/decoding, and token revocation. |
| [`backend/notifications.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/notifications.py) | 875 | 30 KB | **ACTIVE** | Asynchronous email dispatching engine via Brevo SMTP / aiosmtplib. |
| [`backend/email_templates.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/email_templates.py) | 1,130 | 44 KB | **ACTIVE** | Transactional HTML email template builder; imported by `notifications.py`. |
| [`backend/product_visibility.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/product_visibility.py) | 72 | 2.5 KB | **ACTIVE** | Shared SQL queries for active/approved product filters with variant stock calculations. |
| [`backend/search_service.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/search_service.py) | 958 | 36 KB | **ACTIVE** | Hybrid search engine: Meilisearch (BM25), Semantic Vector retrieval, Reciprocal Rank Fusion, SQL fallback. |
| [`backend/search_sync.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/search_sync.py) | 516 | 19 KB | **ACTIVE** | Search index synchronization transactional outbox enqueuer. |
| [`backend/search_sync_worker.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/search_sync_worker.py) | 555 | 21 KB | **ACTIVE** | Background worker process polling `search_sync_outbox` and updating Meilisearch. |
| [`backend/meilisearch_client.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/meilisearch_client.py) | 595 | 22 KB | **ACTIVE** | Meilisearch Python SDK wrapper, index initialization, synonyms, and ranking settings. |
| [`backend/product_document.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/product_document.py) | 286 | 9.9 KB | **ACTIVE** | Formats database Product rows into denormalized Meilisearch search documents. |
| [`backend/query_understanding.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/query_understanding.py) | 290 | 10 KB | **ACTIVE** | Text normalization, tokenization, lemmatization, and category intent extraction. |
| [`backend/taxonomy.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/taxonomy.py) | 357 | 14 KB | **ACTIVE** | Hardcoded category hierarchies, thematic intent rules, and synonym mappings. |
| [`backend/embeddings.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/embeddings.py) | 636 | 23 KB | **ACTIVE** | Vector embedding providers (Gemini, OpenAI, Nvidia, Local sentence-transformers). |
| [`backend/generate_embeddings.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/generate_embeddings.py) | 377 | 13 KB | **ACTIVE / OPERATIONAL** | Standalone CLI script to compute and store product embeddings in PostgreSQL. |
| [`backend/reindex_meilisearch.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/reindex_meilisearch.py) | 361 | 14 KB | **ACTIVE / OPERATIONAL** | Standalone CLI script to wipe and repopulate Meilisearch product index from PostgreSQL. |
| [`backend/reconcile_meilisearch.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/reconcile_meilisearch.py) | 338 | 14 KB | **ACTIVE / OPERATIONAL** | Standalone CLI script to detect and fix drift between PostgreSQL and Meilisearch. |
| [`backend/create_admin.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/create_admin.py) | 49 | 1.1 KB | **ACTIVE / OPERATIONAL** | CLI script to seed or reset platform administrator account from `.env`. |
| [`backend/create_tables.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/create_tables.py) | 70 | 2.5 KB | **ACTIVE / OPERATIONAL** | CLI script to trigger Alembic head migration and seed default categories. |
| [`backend/seed_1000_products.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/seed_1000_products.py) | 535 | 39 KB | **ACTIVE / OPERATIONAL** | High-volume database seeder generating 1,000 realistic products across 5 categories. |
| [`backend/seed_marketplace_products.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/seed_marketplace_products.py) | 584 | 25 KB | **LEGACY / DUPLICATE** | Smaller 30-product seeder with hardcoded seller names (`Jamal Bhai`, `Walter White`). |
| [`backend/shipping_providers.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/shipping_providers.py) | 140 | 5.2 KB | **UNUSED / OBSOLETE** | Shiprocket reverse-shipping API client. Unreferenced anywhere and blocked in `main.py`. |
| [`backend/test_brevo.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/test_brevo.py) | 40 | 967 B | **UNUSED / AD-HOC** | Ad-hoc manual verification script for Brevo SMTP. Executes immediately on import. |

---

### 1.2 Configuration & Dependency Files

| File Path | Size | Classification | Purpose & Status |
|---|:---:|:---:|---|
| [`backend/.env`](file:///c:/Users/Asus/Desktop/MarketHub/backend/.env) | 932 B | **ESSENTIAL** | Active environment configuration (Database URL, JWT keys, SMTP credentials). |
| [`backend/.env.example`](file:///c:/Users/Asus/Desktop/MarketHub/backend/.env.example) | 1.9 KB | **ESSENTIAL** | Reference environment template with default values and security guidelines. |
| [`backend/requirements.txt`](file:///c:/Users/Asus/Desktop/MarketHub/backend/requirements.txt) | 580 B | **ESSENTIAL** | Python dependencies manifest (FastAPI, SQLAlchemy, Meilisearch, PyJWT, aiosmtplib). |
| [`backend/alembic.ini`](file:///c:/Users/Asus/Desktop/MarketHub/backend/alembic.ini) | 4.9 KB | **ESSENTIAL** | Configuration for Alembic database migration runner. |
| [`pytest.ini`](file:///c:/Users/Asus/Desktop/MarketHub/pytest.ini) | 115 B | **ESSENTIAL** | Pytest root configuration pointing to `tests` and `backend/tests`. |

---

### 1.3 Alembic Migration Versions (`backend/alembic/versions/*.py`)

All 15 Alembic migration scripts are **ESSENTIAL** for maintaining database schema history. Never delete or edit historical migrations.

| Migration File | Revision ID | Down Revision | Tables / Schema Changes Introduced |
|---|---|---|---|
| `0001_baseline_schema.py` | `0001_baseline` | None | Initial baseline: `users`, `categories`, `products`, `orders`, `order_items`. |
| `0002_phase_1_critical_fixes.py` | `0002_phase1` | `0001_baseline` | Fixes product status, user role constraints, foreign keys. |
| `0003_customer_query_inquiries.py` | `0003_customer_query_inquiries` | `0002_phase1` | Added `customer_queries` table (**SUPERSEDED**). |
| `0004_remove_customer_queries.py` | `0004_remove_customer_queries` | `0003_...` | Dropped `customer_queries` table; created `support_queries` & replies. |
| `0005_search_sync_outbox.py` | `0005_search_sync_outbox` | `0004_...` | Added `search_sync_outbox` table for transactional search sync. |
| `0006_product_embeddings.py` | `0006_product_embeddings` | `0005_...` | Added `product_embeddings` table for semantic vector search. |
| `0007_product_reviews.py` | `0007_product_reviews` | `0006_...` | Added `product_reviews` and `product_review_votes` tables. |
| `0008_pdp_functional_enhancements.py` | `0008_pdp_enhancements` | `0007_...` | Added `product_variants`, `user_addresses`, `carts`, `cart_items`, `wishlists`. |
| `0009_multi_vendor_marketplace.py` | `0009_multi_vendor` | `0008_...` | Added `seller_applications`, `inventory_adjustments`, `return_requests`. |
| `ada6ba64881e_add_return_pickup...py` | `ada6ba64881e` | `0009_multi_vendor` | Added `return_pickups`, `return_tracking_events`, `refund_requests`. |
| `0010_review_defaults.py` | `0010_review_defaults` | `ada6ba64881e` | Added default constraints for reviews and ratings. |
| `0011_admin_account_controls...py` | `0011_admin_controls_audit` | `0010_...` | Added `admin_audit_logs`, user suspension flags, session tracking. |
| `0012_platform_settings.py` | `0012_platform_settings` | `0011_...` | Added key-value `platform_settings` table. |
| `0013_seller_review_replies.py` | `0013_seller_review_replies` | `0012_...` | Added seller response columns to `product_reviews`. |
| `0014_homepage_management.py` | `0014_homepage_management` | `0013_...` | Added `homepage_sections` and `homepage_section_items` tables. |

---

### 1.4 Ghost Directories & Compiled Artifacts (`backend/app/` & `backend/scripts/`)

These directories contain **ZERO `.py` source files** and consist entirely of orphan `.pyc` files generated during the branch switch from `refactor/backend-modular-architecture`.

| Path | File Count | Classification | Recommended Action |
|---|:---:|:---:|---|
| `backend/app/api/routes/__pycache__/*.pyc` | 15 | **GENERATED / OBSOLETE** | Purge orphan bytecode or populate during restructuring. |
| `backend/app/api/__pycache__/*.pyc` | 2 | **GENERATED / OBSOLETE** | Purge orphan bytecode. |
| `backend/app/core/__pycache__/*.pyc` | 4 | **GENERATED / OBSOLETE** | Purge orphan bytecode. |
| `backend/app/db/__pycache__/*.pyc` | 2 | **GENERATED / OBSOLETE** | Purge orphan bytecode. |
| `backend/app/models/__pycache__/*.pyc` | 9 | **GENERATED / OBSOLETE** | Purge orphan bytecode. |
| `backend/app/schemas/__pycache__/*.pyc` | 7 | **GENERATED / OBSOLETE** | Purge orphan bytecode. |
| `backend/app/services/__pycache__/*.pyc` | 7 | **GENERATED / OBSOLETE** | Purge orphan bytecode. |
| `backend/app/__pycache__/*.pyc` | 1 | **GENERATED / OBSOLETE** | Purge orphan bytecode. |
| `backend/scripts/operational/__pycache__/*.pyc` | 2 | **GENERATED / OBSOLETE** | Purge orphan bytecode. |

---

### 1.5 Test Files Inventory (`tests/` & `backend/tests/`)

Total test files: **49 files** (44 in root `tests/`, 5 in `backend/tests/`).

#### Root Test Files (`tests/test_*.py`)
| File Path | Test Count | Classification | Description & Coverage |
|---|:---:|:---:|---|
| `tests/conftest.py` | 0 | **ACTIVE / ESSENTIAL** | Root test setup; sets test env flags and adds backend to `sys.path`. |
| `tests/test_admin_comprehensive_controls.py` | 6 | **ACTIVE** | Tests admin user toggling, suspension, audit logging. |
| `tests/test_admin_dashboard_controls.py` | 4 | **ACTIVE** | Tests admin statistics, role authorization. |
| `tests/test_admin_returns_regression.py` | 5 | **ACTIVE** | Tests admin return requests moderation. |
| `tests/test_admin_seller_management.py` | 1 | **ACTIVE** | Tests admin seller approval/rejection. |
| `tests/test_cart_sync_409_fix.py` | 8 | **ACTIVE** | Tests cart synchronization and HTTP 409 conflict handling. |
| `tests/test_category_deletion.py` | 5 | **ACTIVE** | Tests category deletion constraints and product detachment. |
| `tests/test_category_homepage_sync.py` | 3 | **ACTIVE** | Tests category creation and public homepage sync. |
| `tests/test_complete_rejected_seller_flow.py` | 1 | **ACTIVE** | Tests rejected seller re-application cooldown and status checks. |
| `tests/test_draft_submission_bug_fix.py` | 1 | **ACTIVE** | Tests draft seller application saving and final submission. |
| `tests/test_email_infrastructure.py` | 21 | **ACTIVE** | Tests HTML email builders in `email_templates.py`. |
| `tests/test_email_integration.py` | 27 | **ACTIVE** | End-to-end SMTP integration and fallback dispatching. |
| `tests/test_forced_logout_and_session_expiration.py` | 1 | **ACTIVE** | Tests token revocation and session invalidation. |
| `tests/test_intelligent_discovery.py` | 10 | **ACTIVE** | Tests query understanding, taxonomy, and search intent. |
| `tests/test_meilisearch_client.py` | 6 | **ACTIVE** | Tests Meilisearch index configuration and health checks. |
| `tests/test_multi_vendor_marketplace.py` | 10 | **ACTIVE** | Tests multi-seller isolation, cart grouping, order splitting. |
| `tests/test_pdp_full_functional.py` | 8 | **ACTIVE** | Functional tests for product detail page endpoints. |
| `tests/test_pdp_review_endpoints.py` | 1 | **ACTIVE** | Tests customer review submission and rating aggregation. |
| `tests/test_persistent_outbox.py` | 17 | **ACTIVE** | Tests search sync outbox queue and retry mechanisms. |
| `tests/test_phase1_pagination.py` | 3 | **ACTIVE** | Tests limit/offset pagination across public endpoints. |
| `tests/test_phase_1_verification.py` | 6 | **ACTIVE** | Phase 1 foundation stability verification. |
| `tests/test_product_and_inventory_system.py` | 0 (Runner) | **LEGACY / AD-HOC** | Standalone integration runner hitting `http://127.0.0.1:8000`. Does not define pytest functions. |
| `tests/test_product_document.py` | 9 | **ACTIVE** | Tests document builder transformations for Meilisearch. |
| `tests/test_public_homepage_products.py` | 1 | **ACTIVE** | Tests public product discovery on homepage. |
| `tests/test_reconciliation.py` | 5 | **ACTIVE** | Tests Meilisearch vs PostgreSQL reconciliation logic. |
| `tests/test_reindex.py` | 7 | **ACTIVE** | Tests full database reindexing. |
| `tests/test_removal_verification.py` | 5 | **ACTIVE** | Verifies removal of old `customer_queries` endpoints. |
| `tests/test_return_workflow.py` | 15 | **ACTIVE** | Tests return requests, pickup scheduling, tracking, refunding. |
| `tests/test_role_login_matrix.py` | 5 | **ACTIVE** | Regression matrix for buyer, seller, admin login separation. |
| `tests/test_search_optimization_phase_1.py` | 10 | **ACTIVE** | Tests hybrid search optimizations and RRF weighting. |
| `tests/test_search_relevance.py` | 9 | **ACTIVE** | Tests multi-word search, typos, and synonym expansion. |
| `tests/test_search_service.py` | 9 | **ACTIVE** | Tests `search_service.py` retriever pipeline. |
| `tests/test_search_sync.py` | 7 | **ACTIVE** | Tests lifecycle search synchronization events. |
| `tests/test_seller_analytics_endpoints.py` | 1 | **ACTIVE** | Tests seller revenue and sales statistics. |
| `tests/test_seller_approval_system.py` | 0 (Runner) | **LEGACY / AD-HOC** | Standalone runner hitting port 8000. Superceded by pytest suites. |
| `tests/test_seller_dashboard.py` | 0 (Runner) | **LEGACY / AD-HOC** | Standalone runner hitting port 8000. Superceded by pytest suites. |
| `tests/test_seller_dashboard_audit.py` | 5 | **ACTIVE** | Targeted regression test for seller dashboard. |
| `tests/test_seller_improvements.py` | 5 | **ACTIVE** | Tests inventory adjustments and seller order management. |
| `tests/test_seller_storefront_navigation.py` | 1 | **ACTIVE** | Tests public seller storefront endpoint. |
| `tests/test_stabilization_regressions.py` | 16 | **ACTIVE** | Comprehensive regression suite across multiple domains. |
| `tests/test_stage_7_e2e_audit.py` | 8 | **ACTIVE** | Full end-to-end audit verification suite. |
| `tests/test_support_system.py` | 1 | **ACTIVE** | Tests contact support and admin reply workflow. |
| `tests/test_tab_navigation_and_logout_isolation.py` | 1 | **ACTIVE** | Tests multi-tab token isolation and logout. |
| `tests/test_three_role_system.py` | 5 | **ACTIVE** | Tests 3-role authorization model. |
| `tests/test_wishlist_system.py` | 3 | **ACTIVE** | Tests wishlist add, remove, and duplicate protection. |

#### Backend Test Files (`backend/tests/`)
| File Path | Test Count | Classification | Description & Status |
|---|:---:|:---:|---|
| `backend/tests/test_homepage_management.py` | 5 | **ACTIVE** | Tests admin homepage layout and curation endpoints. |
| `backend/tests/search/fixtures.py` | 0 | **ACTIVE / FIXTURE** | Fixture datasets for search benchmarking. |
| `backend/tests/search/scenarios_data.py` | 0 | **ACTIVE / DATA** | 2,156 lines of 200 search scenario definitions. |
| `backend/tests/search/results_200.json` | 0 | **GENERATED** | 80 KB JSON benchmark results file. Should be in `.gitignore`. |
| `backend/tests/search/test_hybrid_search.py` | 8 | **ACTIVE** | Tests hybrid search engine accuracy and fallback. |
| `backend/tests/search/test_index_sync.py` | 5 | **ACTIVE** | Tests Meilisearch index synchronization. |
| `backend/tests/search/test_search_compatibility.py` | 12 | **ACTIVE** | Tests search parameter backward compatibility. |
| `backend/tests/search/test_meilisearch_200.py` | 0 (Runner) | **LEGACY / AD-HOC** | 1,143-line standalone benchmark script. Requires live Meilisearch. |

---

### 1.6 Upload Directories (`backend/uploads/` & `backend/private_uploads/`)

| Directory Path | Contents | Classification | Policy & Recommended Action |
|---|---|:---:|---|
| `backend/uploads/products/` | `.gitkeep` (1 byte) | **ESSENTIAL** | Target storage for seller uploaded product images. Keep `.gitkeep` to preserve directory in git. |
| `backend/private_uploads/returns/` | 38 images (`return_*.png`, `return_*.jpg`) | **GENERATED / TEST ARTIFACT** | Return defect proofs generated during test executions. Already excluded in `.gitignore`. Safe to clean up. |

---

## 2. In-Depth Removable Files Assessment

### 1. `backend/shipping_providers.py`
- **File Path:** `backend/shipping_providers.py` (140 lines, 5,273 bytes)
- **What it does:** Provides a Python class `ShiprocketProvider` with methods `create_return_order`, `assign_return_awb`, and `request_pickup` for Shiprocket reverse-logistics.
- **Why it was created:** Created during development of the return workflow to support automated courier pickup generation via Shiprocket.
- **Does another file handle it?** Yes. In `backend/main.py`, line 4272 explicitly blocks Shiprocket pickups:
  ```python
  if payload.pickup_mode == "SHIPROCKET":
      raise HTTPException(status_code=400, detail="Shiprocket reverse-pickup operations are not enabled or verified. Use manual pickup scheduling.")
  ```
  Returns are fulfilled using manual pickup scheduling.
- **Is it referenced anywhere?** **NO.** It is imported by 0 files in `backend/` and 0 files in `tests/`.
- **Contains unique logic?** Yes, it contains HTTP client code for the Shiprocket v1 external API.
- **Risk of removal:** **ZERO.** No runtime path or test imports this file.
- **Recommended Action:** **ARCHIVE** to `backend/archive/shipping_providers.py` or **REMOVE** until Shiprocket credentials and contract are operational.

### 2. `backend/test_brevo.py`
- **File Path:** `backend/test_brevo.py` (40 lines, 967 bytes)
- **What it does:** Sends a test email to `BREVO_SENDER_EMAIL` via `aiosmtplib.send()`.
- **Why it was created:** Created as a quick manual developer sanity check during Brevo SMTP setup.
- **Does another file handle it?** Yes. `tests/test_email_infrastructure.py` (21 tests) and `tests/test_email_integration.py` (27 tests) thoroughly test email sending with mocked and live SMTP.
- **Is it referenced anywhere?** **NO.** Not imported by any module. However, because it runs `asyncio.run(test_email())` at top-level module scope, importing it would trigger an actual network call.
- **Contains unique logic?** No. It is a 40-line ad-hoc test.
- **Risk of removal:** **ZERO.**
- **Recommended Action:** **ARCHIVE** to `backend/scripts/operational/test_brevo.py` or **REMOVE**.

### 3. `backend/seed_marketplace_products.py`
- **File Path:** `backend/seed_marketplace_products.py` (584 lines, 25,032 bytes)
- **What it does:** Seeds 30 products with hardcoded seller accounts (`Jamal Bhai #148`, `Walter White #2`, `Jessi Pinkman #3`).
- **Why it was created:** Created early in multi-vendor development to quickly populate a small test catalog.
- **Does another file handle it?** Yes. `backend/seed_1000_products.py` dynamically queries approved sellers and seeds a realistic 1,000-item catalog across all 5 valid categories.
- **Is it referenced anywhere?** Referenced only if manually executed via CLI (`python seed_marketplace_products.py`). Not imported by the application.
- **Contains unique logic?** No. It is a hardcoded subset of product creation logic.
- **Risk of removal:** **LOW.** Only developers relying on hardcoded seller names would notice.
- **Recommended Action:** **CONSOLIDATE** into `backend/scripts/seed/` or **ARCHIVE**.

### 4. Standalone Test Runners (`test_seller_approval_system.py`, `test_seller_dashboard.py`, `test_product_and_inventory_system.py`, `backend/tests/search/test_meilisearch_200.py`)
- **File Paths:**
  - `tests/test_seller_approval_system.py` (371 lines)
  - `tests/test_seller_dashboard.py` (489 lines)
  - `tests/test_product_and_inventory_system.py` (541 lines)
  - `backend/tests/search/test_meilisearch_200.py` (1,143 lines)
- **What they do:** Standalone Python scripts with `def run_tests():` that make HTTP requests to `http://127.0.0.1:8000`. Pytest reports 0 tests collected for these files.
- **Why they were created:** Created before a unified `fastapi.testclient.TestClient` test harness was established.
- **Does another file handle it?** Yes. Comprehensive pytest suites (`test_seller_dashboard_audit.py`, `test_seller_improvements.py`, `test_admin_seller_management.py`, `test_multi_vendor_marketplace.py`) cover the exact same scenarios using in-memory TestClients.
- **Risk of removal:** **LOW.** They are non-pytest legacy artifacts.
- **Recommended Action:** **ARCHIVE** to `tests/legacy/` or convert to proper pytest functions.

### 5. Orphan `__pycache__` Bytecode in `backend/app/` and `backend/scripts/`
- **File Path:** `backend/app/**/__pycache__/*.pyc` (47 files) and `backend/scripts/operational/__pycache__/*.pyc` (2 files)
- **What they do:** Stale Python bytecode compiled during previous branch checkouts.
- **Why they exist:** Left behind when git checked out branch `refactor/codebase-cleanup`.
- **Risk of removal:** **ZERO.** Python automatically re-creates bytecode when modules are executed.
- **Recommended Action:** **REMOVE** immediately.

