# MarketHub – Backend Architecture Second-Pass Audit Validation

**Validation Date:** November 2026  
**Status:** Validated Against Live Runtime Codebase & Execution Engine  
**Mode:** Analysis-Only (Zero Code Modifications)

---

## 1. Resolution of Endpoint Discrepancies (The 146 Routes Proof)

During the initial audit, a discrepancy was noted between the 146 reported endpoints and the manual domain grouping tables. A second-pass programmatic interrogation of `fastapi.FastAPI.routes` was conducted at runtime:

```python
# Interrogation Script Output:
# Total registered APIRoutes: 146
# Total (Method, Path) pairs: 146
# Total unique URLs: 119
```

### 1.1 Why the First-Pass Manual Grouping Summed to 148
1. **Double Counting of Product Inquiries:**  
   The two endpoints `GET /api/products/{product_id}/inquiries` and `POST /api/products/{product_id}/inquiries` reside under the `/api/products` URL path. In the first-pass report, they were counted under the **Public Catalog** domain (9 routes) AND simultaneously counted under the **Support & Inquiries** domain (reported as 3 instead of 1). This added +2 to the manual sum (146 + 2 = 148).
2. **Duplicate Category Route:**  
   Both `GET /api/categories` and `GET /api/public/categories` point to identical logic. In the prefix group they registered as 1 under `/api/categories` and 1 under `/api/public`.

### 1.2 Exact Runtime Route Distribution (Sum = 146)
The table below represents the authoritative runtime registration extracted directly from the live `app.routes` table:

| Route Prefix | Runtime Endpoints | Unique Paths | HTTP Methods | Core Handlers |
|---|:---:|:---:|---|---|
| `/` | 1 | 1 | GET | Health check (`home`) |
| `/api/addresses` | 5 | 3 | GET, POST, PUT, DELETE, PATCH | User address book CRUD, set default address |
| `/api/admin` | 58 | 44 | GET, POST, PUT, DELETE, PATCH | System stats, users, seller reviews, product moderation, categories, inventory, orders, payments, refunds, settings, audit logs, notification retries, homepage layout |
| `/api/auth` | 4 | 4 | POST, GET | Register, login, seller login, logout, me |
| `/api/cart` | 7 | 4 | GET, POST, PUT, DELETE | Get cart, add item, update qty, remove item, sync items, clear cart |
| `/api/categories` | 1 | 1 | GET | Public active categories |
| `/api/checkout` | 1 | 1 | POST | Checkout summary, shipping, multi-vendor splits |
| `/api/homepage` | 1 | 1 | GET | Public dynamic homepage layout & curated sections |
| `/api/orders` | 10 | 7 | GET, POST | Place order, buyer orders, order detail, cancel, return request, return tracking |
| `/api/products` | 9 | 7 | GET, POST | Public catalog, product detail by slug, delivery check, reviews, inquiries |
| `/api/public` | 1 | 1 | GET | `/api/public/categories` (Compatibility alias) |
| `/api/search` | 1 | 1 | GET | Hybrid Meilisearch + Vector + RRF search |
| `/api/seller` | 40 | 38 | GET, POST, PUT, DELETE, PATCH | Seller apply, draft, profile, product CRUD, variants, inventory adjustments, orders, fulfillment, returns, inspections, refunds, review replies, inquiries |
| `/api/stores` | 1 | 1 | GET | Public seller storefront by slug |
| `/api/support` | 1 | 1 | POST | Public contact inquiry submission |
| `/api/webhooks` | 1 | 1 | POST | Shiprocket return tracking webhook callback |
| `/api/wishlist` | 4 | 3 | GET, POST, DELETE | Get wishlist, toggle item, remove item, move to cart |
| **TOTAL** | **146** | **119** | — | **146 Registered APIRoute Handlers** |

---

## 2. Pydantic Schema Validation & Nesting Graph

The initial audit identified 18 schemas that did not appear directly in `backend/main.py`. A second-pass recursive AST and reflection inspection of all 132 Pydantic models in [`backend/schemas.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/schemas.py) was executed to verify field-level child annotations.

### 2.1 Findings: Active Nested Schemas (16 Models)
These 16 models are **NOT dead**. They are required as nested child models inside active top-level API response schemas:

| Model Name | Parent Schema in `schemas.py` | Field Referencing It | Status |
|---|---|---|:---:|
| `AdminApplicationDetail` | `AdminApplicationsListResponse` | `applications: list[AdminApplicationDetail]` | **ACTIVE (Nested)** |
| `AdminDistributionItem` | `AdminStatsResponse` | `role_distribution: list[AdminDistributionItem]` | **ACTIVE (Nested)** |
| `AdminOverviewStats` | `AdminStatsResponse` | `overview: AdminOverviewStats` | **ACTIVE (Nested)** |
| `AdminRecentApplication` | `AdminStatsResponse` | `recent_applications: list[AdminRecentApplication]` | **ACTIVE (Nested)** |
| `AdminRecentUser` | `AdminStatsResponse` | `recent_users: list[AdminRecentUser]` | **ACTIVE (Nested)** |
| `AdminTopProduct` | `AdminStatsResponse` | `top_products: list[AdminTopProduct]` | **ACTIVE (Nested)** |
| `AdminTopSeller` | `AdminStatsResponse` | `top_sellers: list[AdminTopSeller]` | **ACTIVE (Nested)** |
| `AdminTrendItem` | `AdminStatsResponse` | `registration_trends: list[AdminTrendItem]` | **ACTIVE (Nested)** |
| `AdminUserDetail` | `AdminUsersListResponse` | `users: list[AdminUserDetail]` | **ACTIVE (Nested)** |
| `ApplicationDistributionItem`| `AdminStatsResponse` | `application_status_distribution: list[ApplicationDistributionItem]` | **ACTIVE (Nested)** |
| `CartSyncItem` | `CartSyncRequest` | `items: list[CartSyncItem]` | **ACTIVE (Nested)** |
| `RegistrationTrendItem` | `AdminStatsResponse` | `daily_registrations: list[RegistrationTrendItem]` | **ACTIVE (Nested)** |
| `SellerApplicationItem` | `SellerDraftData` | `application_details: SellerApplicationItem` | **ACTIVE (Nested)** |
| `SellerDraftData` | `SellerDraftResponse` | `draft_data: SellerDraftData` | **ACTIVE (Nested)** |
| `SellerOrderItemDetail` | `SellerOrdersListResponse` | `items: list[SellerOrderItemDetail]` | **ACTIVE (Nested)** |
| `SupportQuerySummary` | `SupportQueryListResponse` | `queries: list[SupportQuerySummary]` | **ACTIVE (Nested)** |

### 2.2 Truly Dead Schemas (Exactly 2 Models)
Only two models in `schemas.py` have zero incoming references from routes or other schemas:
1. `OrderReturnRequestCreate`: An obsolete early prototype replaced by `ReturnRequestCreate`.
2. `SellerOrdersListResponse`: Declared for `GET /api/seller/orders`, but `main.py` line 3393 omits `response_model=SellerOrdersListResponse` and returns an unvalidated raw dictionary.

**Correction Applied:** 130 of the 132 schemas are functionally active (114 directly, 16 nested). Only 2 schemas are dead.

---

## 3. Removable Files Dependency Check

A global string, AST, and symbol search was executed across the entire repository (frontend `src/`, backend `backend/`, test suite `tests/`, deployment configs, Dockerfiles, and CI scripts) for candidates flagged for removal:

| Candidate File | Global References Found | Indirect / Runtime Dependencies | Verdict |
|---|---|---|---|
| [`backend/shipping_providers.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/shipping_providers.py) | Mentioned once in `ARCHITECTURE.md`. `ShiprocketProvider` class mentioned 0 times outside its own definition. | **NONE.** `main.py` explicitly rejects Shiprocket with HTTP 400. No tests import it. | **Safe to Archive or Remove** |
| [`backend/test_brevo.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/test_brevo.py) | 0 references anywhere in the repository. | **NONE.** Top-level execution runs `asyncio.run()` immediately when imported. | **Safe to Remove** |
| [`backend/seed_marketplace_products.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/seed_marketplace_products.py) | 0 references in any code or script. | **NONE.** Superseded by `seed_1000_products.py`. | **Safe to Archive** |

---

## 4. Legacy Test Runners Coverage Audit (CRITICAL FINDING)

The initial audit classified 4 files as legacy standalone test runners:
1. `tests/test_product_and_inventory_system.py`
2. `tests/test_seller_approval_system.py`
3. `tests/test_seller_dashboard.py`
4. `backend/tests/search/test_meilisearch_200.py`

### Second-Pass Verification Result:
- **`test_seller_approval_system.py`:** Genuinely superseded by `test_complete_rejected_seller_flow.py`, `test_draft_submission_bug_fix.py`, and `test_admin_seller_management.py`.
- **`test_seller_dashboard.py`:** Genuinely superseded by `test_seller_dashboard_audit.py` and `test_seller_improvements.py`.
- **`test_meilisearch_200.py`:** Standalone benchmarking runner that requires a live Meilisearch port; covered functionally by `test_hybrid_search.py` and `test_search_service.py`.
- **`test_product_and_inventory_system.py` (CRITICAL GAP IDENTIFIED):**  
  While product creation and RBAC are covered by `test_multi_vendor_marketplace.py`, **Criterion 10 and 11 (`/api/seller/upload-image` multipart file validation, magic byte verification, and path traversal rejection)** are tested **ONLY** in `test_product_and_inventory_system.py`!

**Corrected Recommendation:** Do **NOT** delete `test_product_and_inventory_system.py`. Its image upload security test assertions must be converted into a standard pytest suite ([`tests/test_seller_image_upload.py`](file:///c:/Users/Asus/Desktop/MarketHub/tests/test_seller_image_upload.py)) using `TestClient`.

---

## 5. Private Return Uploads Verification

Inspection of the 38 files in [`backend/private_uploads/returns/`](file:///c:/Users/Asus/Desktop/MarketHub/backend/private_uploads/returns/):
- **29 files (`.png`):** Exact file size of 32 bytes. File content:
  `b'\x89PNG\r\n\x1a\n\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'`  
  These are dummy mock PNG headers generated during execution of `tests/test_return_workflow.py`.
- **9 files (`.jpg`):** Exact file size of 129,010 bytes. All 9 files share the identical SHA-256 hash (`0fadf7e130c5e9dd9893f2fd7e9ff41a4d0a2fc8d3a1dbdc9a131ca80e556bcb`). These are identical copies of a single sample defect photo uploaded during test runs.

**Conclusion:** These 38 files are development test artifacts. However, in accordance with the rule to preserve customer data, the cleanup recommendation is to keep the directory tracked with a `.gitkeep` and purge only the verified test hashes during Phase 0 pre-flight.

