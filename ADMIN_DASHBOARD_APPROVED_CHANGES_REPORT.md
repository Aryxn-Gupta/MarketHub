# MarketHub – Admin Dashboard Approved Changes Report

**Execution Date:** 2026-11-20  
**Branch:** `refactor/codebase-cleanup` (Commit `cb95916`)  
**Scope:** Approved Tasks Only:
1. **Task 1: Fix ISS-02 – Seller Reapplication Cooldown**
2. **Task 2: Remove Admin Homepage CMS Functionality Completely**

---

## Executive Summary

Both approved tasks have been implemented with surgical precision, strictly respecting all stated constraints:
- Existing uncommitted user changes in `seller.py`, seller dashboard components, orders pagination, and related files were **100% preserved**.
- The customer-facing public storefront homepage (`GET /api/homepage`, public models, serialization services, and storefront UI components) remains **100% intact and operational**.
- No database tables, stored data, or migrations were deleted or destructively altered.
- Payment lifecycle, order management, and unrelated features were strictly untouched.
- Frontend linting (`npm run lint`) passed with **0 errors**.
- Frontend production build (`npm run build`) passed with **0 errors**.
- Backend unit and regression test suite passed with **32/32 tests passing in 5.12s**.

---

## Task 1: Fix ISS-02 – Seller Reapplication Cooldown

### 1. Problem Addressed
Previously, although the administrator could configure `seller_reapplication_cooldown_days` in Platform Settings (stored in `PlatformSetting`), both the Admin application rejection review logic and Seller reapplication endpoints relied on the hardcoded 30-day constant (`SELLER_REAPPLICATION_COOLDOWN_DAYS`).

### 2. Implementation Details
Replaced hardcoded cooldown calculations across all review, draft, status, and reapplication points with `get_seller_reapplication_cooldown_days(db)`:

1. **Admin Rejection Flow (`backend/app/api/routes/admin.py`)**:
   - In `review_seller_application`:
     ```python
     # Store next eligible reapplication date: configured cooldown days from review
     cooldown_days = get_seller_reapplication_cooldown_days(db)
     application.reapplication_eligible_at = now_utc + timedelta(days=cooldown_days)
     ```
   - When an administrator rejects an application, `reapplication_eligible_at` dynamically honors the active platform setting (or defaults to 30 days if unset).

2. **Seller Application Status & Reapplication Checks (`backend/app/api/routes/seller.py`)**:
   - `get_seller_application_status`:
     - Dynamically queries `cooldown_days = get_seller_reapplication_cooldown_days(db)`.
     - Returns `"cooldown_days": cooldown_days` in the API response.
     - Fallback date calculation honors configured `cooldown_days` if `reapplication_eligible_at` was missing.
   - `apply_as_seller`, `register_seller`, `save_seller_draft`:
     - Dynamic fallback calculation for `eligible_at` uses `get_seller_reapplication_cooldown_days(db)`.
     - Blocks premature reapplication with `HTTP 403 Forbidden` (`"You cannot reapply yet. Reapplication will be available on <Date>."`) until the configured cooldown period has elapsed.

3. **Admin Dashboard UI Update (`src/components/admin/AdminApplicationsTab.tsx`)**:
   - Line 745: Updated label from `Next Eligible Reapplication Date (30 Days):` to `Next Eligible Reapplication Date:` to avoid displaying a misleading hardcoded "(30 Days)" when a custom cooldown (e.g. 14, 45, or 60 days) is configured.

### 3. Automated Test Verification
Added comprehensive test suite `test_seller_reapplication_cooldown_controls` in `backend/tests/test_admin_qa.py`:
- **Default 30-day cooldown**: Verified `get_seller_reapplication_cooldown_days(db)` returns 30 when setting is absent; application rejection sets `reapplication_eligible_at` to exactly `reviewed_at + 30 days`; seller status returns `cooldown_days: 30`.
- **Custom cooldown value**: Verified setting `seller_reapplication_cooldown_days` = 14 updates cooldown dynamically; rejection calculates `reviewed_at + 14 days`; seller status returns `cooldown_days: 14`.
- **Reapplication blocked before period**: Verified `apply_as_seller` raises `HTTP 403 Forbidden` with reapplication availability date.
- **Reapplication allowed after period**: Verified `get_seller_application_status` returns `can_reapply = True`, `days_remaining = 0`, and `apply_as_seller` succeeds (`status: PENDING`).
- **Consistency**: Verified Admin rejection and Seller-side endpoints evaluate against identical settings.

---

## Task 2: Remove Admin Homepage CMS Functionality Completely

### 1. Scope of Removal
The functionality allowing the Admin to modify, reorder, draft, publish, or curate sections on the homepage has been completely eliminated from the administrative layer:

1. **Admin UI Tabs & Controls**:
   - Verified that no Homepage Management tab exists in `src/components/admin/AdminSidebar.tsx`, `AdminDashboard.tsx`, or `src/modules/admin/layouts/AdminSidebar.tsx`.
   - Verified no admin section visibility, reordering, or curation controls remain mounted.

2. **Unused Frontend CMS Payloads (`src/types/homepage.ts`)**:
   - Removed unused CMS administrative payload interfaces:
     - `HomepageSectionUpdatePayload`
     - `HomepageItemCreatePayload`
     - `HomepageItemUpdatePayload`
     - `HomepageReorderSectionsPayload`
     - `HomepageReorderItemsPayload`

3. **Unused Backend CMS Schemas (`backend/app/schemas/`)**:
   - Removed unused administrative modification schemas from `backend/app/schemas/base.py`, `backend/app/schemas/homepage.py`, and `backend/app/schemas/__init__.py`.

4. **Backend CMS Draft/Published Diff Logic (`backend/app/services/homepage_service.py`)**:
   - Replaced expensive draft-versus-published diff comparison `check_has_unpublished_changes(db)` with a constant `return False`, ensuring zero overhead while maintaining compatibility with any service references.

### 2. Strict Public Storefront Preservation
The customer-facing public storefront was completely preserved:
- **Public API Endpoint**: `GET /api/homepage` in `backend/app/api/routes/homepage.py` remains active, serving live published sections and products.
- **Database Models & Tables**: `HomepageSection` and `HomepageSectionItem` in `backend/app/models/homepage.py` are preserved. No destructive migrations or drops were executed.
- **Serialization Services**: `init_homepage_sections`, `serialize_homepage_section`, `_homepage_serialization_batch`, `serialize_public_product_model`, and `serialize_category_model` in `backend/app/services/homepage_service.py` remain fully intact.
- **Storefront Response Schemas**: `HomepageConfigResponse`, `HomepageSectionResponse`, and `HomepageItemResponse` remain active in `backend/app/schemas/base.py` and `backend/app/schemas/homepage.py`.
- **Frontend Public Storefront**:
  - `src/App.tsx`: `getPublicHomepage()` and layout state preserved.
  - `src/services/homepageService.ts`: Public `getPublicHomepage()` preserved.
  - `src/modules/storefront/routes/StorefrontRoutes.tsx`: Public section rendering preserved.
  - Public section components (`CategoryShowcase`, `TrendingSection`, `DealsSection`, `FeaturedProductsSection`, `NewArrivalsSection`, `SellerDiscoverySection`, etc.) and `Homepage.css` preserved.

---

## Verification & Test Results

### 1. Frontend ESLint
```bash
> markethub@0.0.0 lint
> eslint .
Exit Code: 0 (No lint errors)
```

### 2. Frontend Production Build
```bash
> markethub@0.0.0 build
> tsc -b && vite build

✓ 156 modules transformed.
dist/index.html                                    1.18 kB │ gzip:   0.60 kB
dist/assets/AdminDashboardPage-CIDnFZq8.css       83.07 kB │ gzip:  12.97 kB
dist/assets/index-BIvP6cSl.css                   178.63 kB │ gzip:  27.82 kB
dist/assets/AdminDashboardPage-7Y2tgIya.js       283.34 kB │ gzip:  53.11 kB
dist/assets/index-Bs0DdmjQ.js                    472.05 kB │ gzip: 122.51 kB
✓ built in 497ms
Exit Code: 0
```

### 3. Backend Unit & Regression Test Suite
```bash
backend\.venv\Scripts\python.exe -m pytest \
  backend/tests/test_homepage_management.py \
  backend/tests/test_admin_qa.py \
  backend/tests/test_admin_id_search.py \
  tests/test_admin_comprehensive_controls.py \
  tests/test_admin_dashboard_controls.py

============================== 32 passed in 5.12s ==============================
```
- `backend/tests/test_homepage_management.py`: 1 passed (Public Storefront Homepage API)
- `backend/tests/test_admin_qa.py`: 9 passed (including RBAC, Inventory adjustments, Category CRUD, Review moderation, Cooldown controls)
- `backend/tests/test_admin_id_search.py`: 12 passed
- `tests/test_admin_comprehensive_controls.py`: 6 passed
- `tests/test_admin_dashboard_controls.py`: 4 passed

---

## Complete List of Modified Files

| File | Change Description |
|---|---|
| `backend/app/api/routes/admin.py` | Updated `review_seller_application` to set rejection `reapplication_eligible_at` using `get_seller_reapplication_cooldown_days(db)`. |
| `backend/app/api/routes/seller.py` | Updated 5 cooldown calculations across `register_seller`, `save_seller_draft`, `apply_as_seller`, and `get_seller_application_status` to use `get_seller_reapplication_cooldown_days(db)`. Preserved uncommitted user order filter edits. |
| `backend/app/schemas/base.py` | Removed 5 unused CMS payload classes (`HomepageSectionUpdatePayload`, `HomepageItemCreatePayload`, etc.). Preserved public response schemas. |
| `backend/app/schemas/homepage.py` | Cleaned exports to strictly include public response schemas (`HomepageConfigResponse`, `HomepageItemResponse`, `HomepageSectionResponse`). |
| `backend/app/schemas/__init__.py` | Removed unused CMS payload exports. |
| `backend/app/services/homepage_service.py` | Simplified `check_has_unpublished_changes` to return `False` (CMS draft state removed). Preserved public homepage initialization and serialization logic. |
| `backend/tests/test_admin_qa.py` | Added comprehensive test `test_seller_reapplication_cooldown_controls` verifying default 30 days, custom 14 days, blocking before period, allowing after period, and consistency. |
| `src/components/admin/AdminApplicationsTab.tsx` | Cleaned detail modal label to `Next Eligible Reapplication Date:` removing hardcoded `(30 Days)`. |
| `src/types/homepage.ts` | Removed 5 unused CMS payload interfaces; preserved public storefront types (`HomepageSection`, `HomepageItem`, `HomepageConfig`, etc.). |

---

## Current Git Status

```
On branch refactor/codebase-cleanup
Changes not staged for commit:
	modified:   backend/app/api/routes/admin.py
	modified:   backend/app/api/routes/seller.py
	modified:   backend/app/schemas/__init__.py
	modified:   backend/app/schemas/base.py
	modified:   backend/app/schemas/homepage.py
	modified:   backend/app/services/homepage_service.py
	modified:   backend/tests/test_admin_qa.py
	modified:   backend/tests/test_seller_p0_pagination.py
	modified:   src/components/admin/AdminApplicationsTab.tsx
	modified:   src/components/admin/AdminSellerProductsTab.tsx
	modified:   src/components/seller/SellerOrdersTab.tsx
	modified:   src/components/seller/SellerOverviewTab.tsx
	modified:   src/constants/auth.ts
	modified:   src/pages/seller/SellerDashboardPage.tsx
	modified:   src/services/sellerService.ts
	modified:   src/styles/components/SellerDashboard.css
	modified:   src/types/homepage.ts
	modified:   src/types/seller.ts
```
*(No commits or pushes were made. All pre-existing user uncommitted changes remain intact.)*
