# MarketHub — Pre-Fix Stability, Theme & Audit Log Audit Report

**Scope:** Complete Stabilization, Theme Consistency & Audit Log Completeness  
**Audit Date:** November 23, 2026  
**Auditor:** Quality & Safety Engineering Team  
**Git Branch:** `refactor/codebase-cleanup`  
**Database Migration Head:** `0023_dynamic_collections (head)`  

---

## 1. Executive Summary

In preparation for system stabilization prior to any future phases, a comprehensive codebase and runtime audit was conducted across the **Buyer Storefront**, **Seller Dashboard**, **Admin Dashboard**, and **Backend/Database API & Service Layer**.

The pre-fix audit confirms that MarketHub's core architectural business flows (catalog search, product variants, checkout, orders, returns, seller offers, admin deal management, featured multi-signal ranking, and dynamic collections) are fundamentally solid, with **184/184 backend tests passing** and **zero TypeScript build errors**.

However, several high-impact UI defects, dark/light theme inconsistencies, and audit logging omissions were uncovered that directly compromise user experience and administrative compliance:
1. **Severe Dark Mode Theme Breakage:** Due to an unmapped CSS custom property (`--card-bg`), all cards, filter toolbars, and search inputs on the `/deals` page, as well as deal action modals in the Admin and Seller dashboards, fall back to pure `#FFFFFF` in Dark Mode.
2. **Collection Detail Page Inverted in Light Mode:** `CollectionDetailPage.css` relies on non-existent tokens (`--color-bg`, `--color-text`), falling back to a dark slate background (`#0f172a`) in Light Mode with hardcoded dark slate headers and toolbars.
3. **Invisible Text in Seller Dashboard (Dark Mode):** `SellerDashboard.css` contains hardcoded `[data-theme="dark"] .seller-shop-name { color: #0F172A; }` and `.seller-nav-badge { color: #0F172A; }`, rendering the seller's boutique shop name and navigation badges completely invisible against the dark sidebar (`#161B22`).
4. **Missing Admin Audit Logging on Collections:** All dynamic collection mutations (`POST /api/admin/collections`, `PUT /api/admin/collections/{id}`, `DELETE /api/admin/collections/{id}`) execute without recording entries in `AdminAuditLog`.
5. **Incomplete Seller Activity Log Filtering for Offers & Deals:** `SellerActivityHistoryTab.tsx` and `backend/app/api/routes/seller.py` do not support `OFFER` in category filtering; offer creation was categorized under `PRODUCT` instead of `OFFER`; and human-readable summaries for deal events are unmapped.

---

## 2. Modules Inspected

| Subsystem | Components & Files Audited |
|---|---|
| **Buyer Storefront** | `src/styles/variables.css`, `src/styles/components/Navbar.css`, `DealsPage.css`, `CollectionDetailPage.css`, `ProductDetailPage.css`, `BuyerModals.css`, `CheckoutModal.css` |
| **Seller Dashboard** | `src/styles/components/SellerDashboard.css`, `src/components/seller/SellerOffersTab.tsx`, `SellerActivityHistoryTab.tsx`, `backend/app/api/routes/seller.py`, `backend/app/services/seller_service.py` |
| **Admin Dashboard** | `src/styles/components/AdminDashboard.css`, `src/components/admin/AdminOffersTab.tsx`, `AdminCollectionsTab.tsx`, `AdminAuditLogsTab.tsx`, `backend/app/api/routes/admin.py`, `collections.py`, `backend/app/core/dependencies.py` |
| **Backend & Services**| `backend/app/models/seller.py`, `admin.py`, `collection.py`, `seller_offer.py`, `backend/app/services/offer_service.py`, `collection_service.py`, `ranking_service.py` |

---

## 3. Existing Functionality Verified

- **184/184 Backend Tests Passing:** All tests across hybrid search, index sync, admin ID search, seller analytics date ranges, seller complete audit logging, phase 2 ranking, phase 3 deals, and phase 4 dynamic collections pass with 100% compliance.
- **Frontend Production Compilation:** `tsc -b && vite build` compiles cleanly in 1.69s with zero errors or warnings.
- **Role-Based Access Control:** Admin endpoints reject buyer and seller tokens with HTTP 403; seller routes enforce approved seller applications with HTTP 403; and buyer cart/checkout endpoints validate authorization.
- **Phase 1–4 Integrity:** Zero coupon tables or routes exist; Trending/Popular formulas remain intact; variant-specific offer resolution and checkout pricing tampering protection remain active; and dynamic collection sparse suppression remains enforced.

---

## 4. Confirmed Bugs & Issues

### A. Dark Mode & Light Mode Deficiencies (P1)
- **BUG-T01: Missing `--card-bg` CSS Token:** `variables.css` defines `--bg-card` and `--bg-surface`, but lacks `--card-bg`. Multiple components referencing `var(--card-bg, #FFFFFF)` fail dark theme switching and render pure white containers in dark mode.
- **BUG-T02: Inverted Theme on `/collections/:slug`:** `CollectionDetailPage.css` uses `var(--color-bg, #0f172a)` and hardcoded `rgba(30, 41, 59, 0.6)` / `rgba(15, 23, 42, 0.9)`, rendering a completely dark page and dark toolbars when the user is in Light Mode.
- **BUG-T03: Invisible Seller Shop Name & Navigation Badges:** `SellerDashboard.css` (lines 291–293 and 824–827) sets `color: #0F172A` in `[data-theme="dark"]`, rendering dark text on a dark background.
- **BUG-T04: Hardcoded Dark Inline Styles in Admin Collections Tab:** `AdminCollectionsTab.tsx` modal (lines 280–375) hardcodes `background: '#1e293b'`, inputs to `background: '#0f172a'`, and text to `#fff`, failing to adapt to Light Mode.
- **BUG-T05: White Modals in Admin & Seller Offers Tabs in Dark Mode:** `AdminOffersTab.tsx` (modals on lines 486, 565, 643, 722) and `SellerOffersTab.tsx` (modal on line 527) use `background: 'var(--card-bg, #FFF)'`, popping up as bright white boxes in Dark Mode.
- **BUG-T06: Unstyled Native Select Options in Dark Mode:** `AdminDashboard.css` (lines 2217–2220) defines `.admin-input option { background-color: #FFFFFF; color: #1A1D1F; }` without dark theme scoping.

### B. Audit Logging Deficiencies (P0 / P1)
- **BUG-A01: Dynamic Collections Mutations Omit Admin Audit Logs:** `backend/app/api/routes/collections.py` routes (`POST /api/admin/collections`, `PUT /api/admin/collections/{id}`, `DELETE /api/admin/collections/{id}`) do not invoke `record_admin_audit()`.
- **BUG-A02: Seller Offer Creation Categorized Incorrectly:** In `backend/app/api/routes/seller.py:5435`, `create_seller_offer` logs `category="PRODUCT"`, while update, publish, pause, resume, and delete log `category="OFFER"`.
- **BUG-A03: Seller Activity Log Category Filter Missing Offers:** In `SellerActivityHistoryTab.tsx`, `CATEGORY_FILTERS` lacks an `OFFER` option, and `backend/app/api/routes/seller.py:5283-5298` does not map `OFFER` / `OFFERS` in `cat_variants`.
- **BUG-A04: Unformatted Deal & Collection Summaries in UI:**
  - `SellerActivityHistoryTab.tsx` lacks formatted summaries for `CREATE_OFFER`, `UPDATE_OFFER`, `PUBLISH_OFFER`, `PAUSE_OFFER`, `RESUME_OFFER`, `DELETE_OFFER`.
  - `AdminAuditLogsTab.tsx` lacks formatted summaries for `deal.paused`, `deal.resumed`, `deal.ended`, `collection.created`, `collection.updated`, `collection.deleted`.

---

## 5. Prioritized Fix Plan

1. **Phase 1: Design Tokens & Global CSS Variables (P1)**
   - In `src/styles/variables.css`, add compatibility aliases in `:root`, `[data-theme="light"]`, and `[data-theme="dark"]`:
     - `--card-bg: var(--bg-card);`
     - `--color-bg: var(--bg-primary);`
     - `--color-text: var(--text-primary);`
     - `--border-color: var(--border-subtle);`
   - Fix `SellerDashboard.css` dark mode rules: remove the `#0F172A` text colors for `.seller-shop-name` and `.seller-nav-badge`, setting them to `var(--text-primary)` and `var(--seller-sidebar-text)`.
   - Fix `AdminDashboard.css` native option styles to use `var(--bg-surface)` and `var(--text-primary)`.

2. **Phase 2: Component Dark/Light Mode Fixes (P1)**
   - Replace all `var(--card-bg, #FFF)` fallbacks in `src/components/admin/AdminOffersTab.tsx` and `src/components/seller/SellerOffersTab.tsx` with `var(--bg-surface)`.
   - Update `AdminCollectionsTab.tsx` inline modal styles to use semantic tokens (`var(--admin-surface-bg)`, `var(--input-bg)`, `var(--input-border)`, `var(--input-text)`).
   - In `src/styles/components/DealsPage.css`, replace hardcoded `#FFFFFF` with `var(--bg-card)` and `var(--text-primary)`.
   - In `src/styles/components/CollectionDetailPage.css`, adapt the breadcrumb bar, hero banner, toolbar, and sort select to respect light/dark mode variables.

3. **Phase 3: Admin & Seller Audit Log Completion (P0)**
   - In `backend/app/api/routes/collections.py`:
     - Import `record_admin_audit` from `app.core.dependencies`.
     - Record audit logs on collection creation (`action="collection.created"`), update (`action="collection.updated"`), and deletion (`action="collection.deleted"`).
   - In `backend/app/api/routes/seller.py`:
     - Correct `category="OFFER"` in `create_seller_offer` (line 5435).
     - Add `OFFER` and `DEAL` variants to category filter handler (lines 5283–5298).
   - In `src/components/seller/SellerActivityHistoryTab.tsx`:
     - Add `{ id: 'OFFER', label: 'Deals & Offers' }` to `CATEGORY_FILTERS`.
     - Add human-readable activity formatters for `CREATE_OFFER`, `UPDATE_OFFER`, `PUBLISH_OFFER`, `PAUSE_OFFER`, `RESUME_OFFER`, `DELETE_OFFER`.
   - In `src/components/admin/AdminAuditLogsTab.tsx`:
     - Add human-readable activity formatters for `deal.paused`, `deal.resumed`, `deal.ended`, `collection.created`, `collection.updated`, `collection.deleted`.

4. **Phase 4: Regression Testing & Final Verification (P0)**
   - Run full backend test suite (`pytest backend/tests/`).
   - Add new audit log regression tests for Dynamic Collections and Seller Offers in `test_phase4_featured_and_collections.py` and `test_admin_deal_management.py`.
   - Run frontend linter (`npm run lint`), type check, and build (`npm run build`).
   - Produce final stabilization report `MARKETHUB_STABILIZATION_FINAL_REPORT.md`.

---

## 6. Files to be Modified

- `src/styles/variables.css`
- `src/styles/components/SellerDashboard.css`
- `src/styles/components/AdminDashboard.css`
- `src/styles/components/DealsPage.css`
- `src/styles/components/CollectionDetailPage.css`
- `src/components/admin/AdminCollectionsTab.tsx`
- `src/components/admin/AdminOffersTab.tsx`
- `src/components/seller/SellerOffersTab.tsx`
- `src/components/seller/SellerActivityHistoryTab.tsx`
- `src/components/admin/AdminAuditLogsTab.tsx`
- `backend/app/api/routes/collections.py`
- `backend/app/api/routes/seller.py`
- `backend/tests/test_phase4_featured_and_collections.py`
- `backend/tests/test_admin_deal_management.py`
