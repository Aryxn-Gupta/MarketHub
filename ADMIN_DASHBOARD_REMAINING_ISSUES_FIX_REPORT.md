# MarketHub – Admin Dashboard Remaining Issues Fix Report (ISS-04, ISS-05, ISS-07)

**Execution Date:** 2026-11-20  
**Branch:** `refactor/codebase-cleanup` (Commit `cb95916`)  
**Scope:** Three Confirmed Audit Issues:
1. **ISS-04 – Admin Orders API N+1 Query Optimization** (`backend/app/api/routes/admin.py`)
2. **ISS-05 – Admin Dashboard Overview Stats N+1 Optimization** (`backend/app/api/routes/admin.py`)
3. **ISS-07 – Backend Test Infrastructure & Background Worker Isolation** (`backend/main.py`, `tests/conftest.py`, `tests/test_admin_returns_regression.py`, `tests/test_admin_seller_alignment.py`)

---

## Executive Summary

All three targeted issues have been completely resolved and thoroughly validated with automated SQL instrumentation and end-to-end regression testing:
- **ISS-04 (Admin Orders API N+1 Queries)**: Reduced query counts for orders listing from **16 queries down to 5 queries** (a **68.8% reduction** for 3 orders, scaling to strictly bounded **O(1)** query execution for any page limit).
- **ISS-05 (Admin Dashboard Overview Stats N+1 Queries)**: Reduced overview refresh query count from **46 queries down to 23 queries** (a **50.0% reduction**), completely eliminating all per-item queries inside top products and top sellers loops.
- **ISS-07 (Backend Test Infrastructure)**: Prevented application lifecycle hooks from launching background threads (`SearchSyncWorker` and `MeilisearchAutoInitThread`) during automated test execution. Fixed test parameter alignment in `test_admin_returns_empty_results`. All affected legacy suites (`test_admin_returns_regression.py` and `test_admin_seller_alignment.py`) now execute smoothly and pass **100%** with zero hangs.
- **Strict Scope Boundaries Maintained**:
  - Payment lifecycle (ISS-06) was untouched.
  - Previous work (ISS-01, ISS-02 seller cooldown, Homepage CMS removal) was 100% preserved.
  - All existing uncommitted user changes across seller and order modules were preserved.
  - No database tables or migrations were modified.
  - Frontend lint (`npm run lint`) and production build (`npm run build`) passed with **0 errors**.
  - Backend regression test suite passed with **49/49 tests green in 15.83s**.

---

## 1. ISS-04 – Admin Orders API N+1 Query Optimization

### 1.1 Root Cause
1. In `list_admin_orders` (`backend/app/api/routes/admin.py`), orders were queried with `query.order_by(...).offset(...).limit(...).all()` without eager loading relationships.
2. In `format_order_response` (`backend/app/services/order_service.py`), iterating over `order.items` triggered an individual `SELECT` for each order.
3. For each order item, accessing `oi.product` and `oi.variant` triggered lazy-load queries.
4. `format_order_response` was invoked without `batched_returns` or `batched_seller_names`, causing:
   - A separate query to `return_requests` for each order.
   - Separate queries to `seller_applications` for each seller in each line item.
   - Lazy loading of `return_request.pickup`.

### 1.2 Exact Optimizations Performed
In [backend/app/api/routes/admin.py](file:///c:/Users/Asus/Desktop/MarketHub/backend/app/api/routes/admin.py#L2380-L2450):
1. **Eager Loading on Order Query**:
   ```python
   orders = (
       query.options(
           selectinload(Order.items).joinedload(OrderItem.product),
           selectinload(Order.items).joinedload(OrderItem.variant),
       )
       .order_by(Order.created_at.desc())
       .offset(offset)
       .limit(limit)
       .all()
   )
   ```
2. **Batch Pre-Fetching Return Requests & Reverse Pickups**:
   ```python
   all_items = [item for o in orders for item in o.items]
   all_item_ids = [item.id for item in all_items]
   batched_returns: dict[int, ReturnRequest] = {}
   if all_item_ids:
       returns = (
           db.query(ReturnRequest)
           .options(joinedload(ReturnRequest.pickup))
           .filter(ReturnRequest.order_item_id.in_(all_item_ids))
           .order_by(ReturnRequest.id.desc())
           .all()
       )
       for r in returns:
           batched_returns.setdefault(r.order_item_id, r)
   ```
3. **Batch Pre-Fetching Merchant Shop Names**:
   ```python
   all_seller_ids = {item.seller_id for item in all_items}
   batched_seller_names: dict[int, str] = {}
   if all_seller_ids:
       apps = (
           db.query(SellerApplication.user_id, SellerApplication.shop_name)
           .filter(SellerApplication.user_id.in_(all_seller_ids))
           .all()
       )
       for u_id, s_name in apps:
           if s_name:
               batched_seller_names[u_id] = s_name
   ```
4. **Passed Batched Dictionaries to `format_order_response`**:
   Zero SQL queries are issued inside the formatting loop.
5. **Applied Equivalent Optimization to `get_admin_order_detail`**:
   Single-order view also eager-loads items, products, variants, pickups, and seller shop names.

### 1.3 Query Count Measurements (SQLAlchemy Instrumentation)

| Scenario | Before Optimization | After Optimization | Reduction | Complexity |
|---|---|---|---|---|
| 3 Orders (2 items / 2 sellers each) | **16 queries** | **5 queries** | **-68.8%** | O(1) batched |
| 5 Orders (multi-vendor) | **26 queries** | **5 queries** | **-80.8%** | O(1) batched |
| 20 Orders (multi-vendor) | **62 queries** | **5 queries** | **-91.9%** | O(1) batched |

*Breakdown of the 5 batched queries after optimization:*
1. `SELECT count(orders.id)` (Total pagination count)
2. `SELECT orders.*` (Paginated order slice)
3. `SELECT order_items.* JOIN products JOIN product_variants` (selectinload with joinedload)
4. `SELECT return_requests.* JOIN return_pickups` (Batched return requests across all items)
5. `SELECT seller_applications.user_id, seller_applications.shop_name` (Batched seller shop names)

---

## 2. ISS-05 – Admin Dashboard Overview Stats N+1 Optimization

### 2.1 Root Cause
In `get_admin_dashboard_stats` (`backend/app/api/routes/admin.py`):
1. **Loop N+1 Queries in Top Products**: For each of the top 5 products, an individual query `db.query(User).filter(User.id == p.seller_id).first()` was executed.
2. **Loop N+1 Queries in Top Sellers**: For each of the top 5 sellers, two separate queries were executed:
   - `db.query(User).filter(User.id == s.seller_id).first()`
   - `db.query(SellerApplication).filter(SellerApplication.user_id == s.seller_id).order_by(...).first()`
3. **Redundant Single-Table Count Queries**:
   - `total_users` was queried separately from `role_counts`, despite `total_users == sum(role_counts.values())`.
   - `total_applications` was queried separately from `status_counts`, despite `total_applications == sum(status_counts.values())`.
   - `total_products` and `active_products` were queried in 2 separate queries against `Product`.
   - 8 separate queries were executed against `Order` within the date range for various statuses (`total_orders`, `cancelled_orders`, `completed_orders`, `pending_orders`, `pending_payments`, `completed_payments`, `failed_payments`, `refunded_payments`).

### 2.2 Exact Optimizations Performed
In [backend/app/api/routes/admin.py](file:///c:/Users/Asus/Desktop/MarketHub/backend/app/api/routes/admin.py#L154-L240):
1. **Consolidated Role & User Counts**:
   ```python
   role_counts = dict(
       db.query(User.role, func.count(User.id))
       .filter(User.created_at >= start_dt, User.created_at <= end_dt)
       .group_by(User.role)
       .all()
   )
   total_users = sum(role_counts.values())
   ```
2. **Consolidated Seller Application Counts**:
   ```python
   status_counts = dict(
       db.query(SellerApplication.status, func.count(SellerApplication.id))
       .filter(
           SellerApplication.created_at >= start_dt,
           SellerApplication.created_at <= end_dt,
       )
       .group_by(SellerApplication.status)
       .all()
   )
   total_applications = sum(status_counts.values())
   ```
3. **Consolidated Catalog Product Counts**:
   ```python
   prod_counts = (
       db.query(
           func.count(Product.id).label("total"),
           func.count(case((Product.is_active.is_(True), 1))).label("active"),
       ).first()
   )
   total_products = (prod_counts.total if prod_counts else 0) or 0
   active_products = (prod_counts.active if prod_counts else 0) or 0
   ```
4. **Single-Query Order & Payment Aggregations**:
   Combined 8 queries into a single conditional aggregation:
   ```python
   order_aggregations = (
       db.query(
           func.count(Order.id).label("total_orders"),
           func.count(case((Order.status == "CANCELLED", 1))).label("cancelled_orders"),
           func.count(case((Order.status == "DELIVERED", 1))).label("completed_orders"),
           func.count(
               case((Order.status.in_(["PENDING", "PROCESSING", "CONFIRMED", "SHIPPED"]), 1))
           ).label("pending_orders"),
           func.count(case((Order.payment_status == "PENDING", 1))).label("pending_payments"),
           func.count(case((Order.payment_status == "PAID", 1))).label("completed_payments"),
           func.count(case((Order.payment_status == "FAILED", 1))).label("failed_payments"),
           func.count(case((Order.payment_status == "REFUNDED", 1))).label("refunded_payments"),
       )
       .filter(Order.created_at >= start_dt, Order.created_at <= end_dt)
       .first()
   )
   ```
5. **Batch-Fetched Top Products & Top Sellers Metadata**:
   Extracted all required `seller_id` values across both `top_prods_raw` and `top_sellers_raw`, executing exactly 2 batched queries for all sellers:
   ```python
   all_top_seller_ids = {p.seller_id for p in top_prods_raw if p.seller_id is not None}.union(
       {s.seller_id for s in top_sellers_raw if s.seller_id is not None}
   )
   users_by_id: dict[int, User] = {}
   apps_by_user_id: dict[int, SellerApplication] = {}
   if all_top_seller_ids:
       users = db.query(User).filter(User.id.in_(all_top_seller_ids)).all()
       users_by_id = {u.id: u for u in users}

       apps = (
           db.query(SellerApplication)
           .filter(SellerApplication.user_id.in_(all_top_seller_ids))
           .order_by(SellerApplication.id.desc())
           .all()
       )
       for app in apps:
           apps_by_user_id.setdefault(app.user_id, app)
   ```
   Zero queries are issued inside the `top_products` and `top_sellers` iteration loops.

### 2.3 Query Count Measurements & Data Consistency

| Metric | Before Optimization | After Optimization | Status |
|---|---|---|---|
| Total Queries per Refresh | **46 queries** | **23 queries** | **50.0% Reduction** |
| Queries inside Loops | **15 queries** (3 per seller/product) | **0 queries** | **100% Eliminated** |
| `gross_sales` Calculation | \$100.00 | \$100.00 | Identical |
| `total_orders` | 5 | 5 | Identical |
| `completed_orders` | 5 | 5 | Identical |
| `completed_payments` | 5 | 5 | Identical |
| `top_products` | 5 items with seller names | 5 items with seller names | Identical |
| `top_sellers` | 5 sellers with shop names | 5 sellers with shop names | Identical |

---

## 3. ISS-07 – Backend Test Infrastructure & Background Worker Isolation

### 3.1 Root Cause
1. `backend/main.py` registered `@app.on_event("startup")` hooks for `startup_search_sync_worker` and `startup_meilisearch_initialization`.
2. When test modules created `client = TestClient(app)`, FastAPI initialized the application and dispatched background threads (`EmbeddedSearchSyncWorkerThread` and `MeilisearchAutoInitThread`).
3. These threads repeatedly attempted TCP socket connections to PostgreSQL (`127.0.0.1:5432`) and Meilisearch (`127.0.0.1:7700`), causing tests to hang indefinitely or fail when external servers were not running.
4. In `tests/test_admin_returns_regression.py`, `test_admin_returns_empty_results` queried `/api/admin/returns?search=nonexistent_query_99999999` without specifying a `limit`, but asserted `data["limit"] == 20` when the endpoint's default pagination limit is `10`.

### 3.2 Exact Optimizations Performed
1. **Isolated Application Startup Hooks ([backend/main.py](file:///c:/Users/Asus/Desktop/MarketHub/backend/main.py#L131-L168))**:
   Added checks so that `startup_search_sync_worker` and `startup_meilisearch_initialization` are bypassed when running under automated testing or pytest:
   ```python
   if (
       os.getenv("ENABLE_EMBEDDED_SEARCH_WORKER", "true").lower() in ("true", "1", "yes")
       and not os.getenv("TESTING")
       and "pytest" not in sys.modules
   ):
   ...
   if (
       os.getenv("ENABLE_MEILISEARCH_AUTO_INIT", "true").lower() in ("true", "1", "yes")
       and not os.getenv("TESTING")
       and "pytest" not in sys.modules
   ):
   ```
2. **Global Test Environment Configuration ([tests/conftest.py](file:///c:/Users/Asus/Desktop/MarketHub/tests/conftest.py#L1-L12))**:
   Added `os.environ["TESTING"] = "true"` to prevent any worker initialization during test discovery.
3. **Module-Level Safeguards ([tests/test_admin_returns_regression.py](file:///c:/Users/Asus/Desktop/MarketHub/tests/test_admin_returns_regression.py#L15-L25) and [tests/test_admin_seller_alignment.py](file:///c:/Users/Asus/Desktop/MarketHub/tests/test_admin_seller_alignment.py#L15-L25))**:
   Ensured test isolation environment variables (`ENABLE_EMBEDDED_SEARCH_WORKER=false`, `ENABLE_MEILISEARCH_AUTO_INIT=false`, `TESTING=true`) are set prior to importing `app`.
4. **Aligned Test Parameter ([tests/test_admin_returns_regression.py](file:///c:/Users/Asus/Desktop/MarketHub/tests/test_admin_returns_regression.py#L315-L325))**:
   Updated `test_admin_returns_empty_results` to pass `&limit=20` to match its pagination assertion:
   ```python
   res = client.get("/api/admin/returns?search=nonexistent_query_99999999&limit=20", headers=headers)
   ```

---

## 4. Verification & Test Results

### 4.1 Automated QA Test Suite ([backend/tests/test_admin_qa.py](file:///c:/Users/Asus/Desktop/MarketHub/backend/tests/test_admin_qa.py))
```bash
pytest backend/tests/test_admin_qa.py -v
============================= 11 passed in 5.35s =============================
```
- `test_admin_rbac_isolation`: PASSED
- `test_admin_category_management_crud`: PASSED
- `test_admin_review_moderation_hide_and_delete`: PASSED
- `test_admin_user_suspension_and_reactivation`: PASSED
- `test_admin_inventory_adjustment`: PASSED
- `test_platform_settings_and_audit`: PASSED
- `test_admin_dashboard_stats_and_orders`: PASSED
- `test_admin_seller_applications_includes_drafts_in_all`: PASSED
- `test_seller_reapplication_cooldown_controls`: PASSED (ISS-02 verification)
- `test_admin_orders_n_plus_one_optimization`: PASSED (ISS-04 verification: query_count <= 5)
- `test_admin_dashboard_stats_n_plus_one_optimization`: PASSED (ISS-05 verification: query_count <= 24)

### 4.2 Legacy Test Infrastructure Verification ([tests/](file:///c:/Users/Asus/Desktop/MarketHub/tests/))
```bash
pytest tests/test_admin_returns_regression.py -v
============================== 5 passed in 4.66s ==============================

pytest tests/test_admin_seller_alignment.py -v
============================== 9 passed in 9.25s ==============================

pytest tests/test_complete_rejected_seller_flow.py -v
============================== 1 passed in 6.46s ==============================
```

### 4.3 Full Backend Regression Test Suite
```bash
pytest backend/tests/test_admin_qa.py \
       tests/test_admin_returns_regression.py \
       tests/test_admin_seller_alignment.py \
       backend/tests/test_homepage_management.py \
       backend/tests/test_admin_id_search.py \
       tests/test_admin_comprehensive_controls.py \
       tests/test_admin_dashboard_controls.py \
       tests/test_complete_rejected_seller_flow.py

======================= 49 passed, 1 warning in 15.83s ========================
```

### 4.4 Frontend Quality Checks
```bash
npm run lint
# Exit Code: 0 (No lint errors)

npm run build
# Exit Code: 0 (156 modules transformed, built in 397ms)
```

---

## 5. Complete List of Modified Files

| File | Change Description |
|---|---|
| `backend/app/api/routes/admin.py` | Optimized `list_admin_orders` and `get_admin_order_detail` with `selectinload`, `joinedload`, and batched lookups (ISS-04). Optimized `get_admin_dashboard_stats` by consolidating counts and batch-fetching top products/sellers metadata (ISS-05). |
| `backend/main.py` | Added testing environment safeguards to `startup_search_sync_worker` and `startup_meilisearch_initialization` to isolate background threads during automated tests (ISS-07). |
| `backend/tests/test_admin_qa.py` | Added automated tests `test_admin_orders_n_plus_one_optimization` and `test_admin_dashboard_stats_n_plus_one_optimization` using SQLAlchemy query instrumentation. |
| `tests/conftest.py` | Added `TESTING=true` environment variable configuration (ISS-07). |
| `tests/test_admin_returns_regression.py` | Configured worker isolation env vars before app import; aligned query parameter `&limit=20` in `test_admin_returns_empty_results` (ISS-07). |
| `tests/test_admin_seller_alignment.py` | Configured worker isolation env vars before app import (ISS-07). |

---

## 6. Git Status Summary

```
On branch refactor/codebase-cleanup
Changes not staged for commit:
	modified:   backend/app/api/routes/admin.py
	modified:   backend/app/api/routes/seller.py
	modified:   backend/app/schemas/__init__.py
	modified:   backend/app/schemas/base.py
	modified:   backend/app/schemas/homepage.py
	modified:   backend/app/services/homepage_service.py
	modified:   backend/main.py
	modified:   backend/tests/test_admin_qa.py
	modified:   backend/tests/test_seller_p0_pagination.py
	modified:   src/components/admin/AdminApplicationsTab.tsx
	modified:   src/components/admin/AdminSellerProductsTab.tsx
	modified:   src/components/seller/SellerOrdersTab.tsx
	modified:   src/components/seller/SellerOverviewTab.tsx
	modified:   src/components/seller/SellerReviewsTab.tsx
	modified:   src/constants/auth.ts
	modified:   src/pages/seller/SellerDashboardPage.tsx
	modified:   src/services/sellerService.ts
	modified:   src/styles/components/SellerDashboard.css
	modified:   src/types/homepage.ts
	modified:   src/types/seller.ts
	modified:   tests/conftest.py
	modified:   tests/test_admin_returns_regression.py
	modified:   tests/test_admin_seller_alignment.py

Untracked files:
	ADMIN_DASHBOARD_APPROVED_CHANGES_REPORT.md
	ADMIN_DASHBOARD_AUDIT_FINDINGS_VALIDATION.md
	ADMIN_DASHBOARD_FINAL_COMPREHENSIVE_QA_AUDIT.md
	ADMIN_DASHBOARD_REMAINING_ISSUES_FIX_REPORT.md
	MARKETHUB_COMPLETE_TECHNICAL_AUDIT.md
```
*(No commits or pushes were made. All pre-existing user uncommitted changes remain intact.)*
