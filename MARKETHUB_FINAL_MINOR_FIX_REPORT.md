# MarketHub — Final Minor Bug Fix & Pre-Staging Cleanup Report

**Date:** 26 November 2026  
**Branch:** `refactor/codebase-cleanup`  
**Status:** ALL 3 MINOR ISSUES FIXED & VERIFIED  

---

## 1. Issues Fixed, Root Causes & Exact Changes

### Issue 1: Desktop Homepage Horizontal Overflow at `1280x800`
- **Root Cause:** At `1280px` viewport width, fixed gaps in `.navbar-inner` (`1.5rem`), `.navbar-left` (`2rem`), `.nav-links` (`1.75rem`), and `.navbar-search` (`min-width: 200px`) combined with `.navbar-right` (`403px`, `flex-shrink: 0`) totaled `1351px`, pushing `.navbar-right` (`profile-dropdown-container`) to `right: 1318px` (`scrollWidth = 1318 > clientWidth = 1280`).
- **Fix Applied (`src/styles/components/Navbar.css`):**
  - `.navbar-inner`: `gap: clamp(0.75rem, 1.4vw, 1.5rem);`
  - `.navbar-left`: `gap: clamp(1rem, 1.6vw, 2rem);`
  - `.nav-links`: `gap: clamp(0.85rem, 1.35vw, 1.75rem);`
  - `.navbar-search`: `min-width: 140px;`
- **Verification:** Playwright at `1280x800` and `390x844` both confirmed `overflow=False` (`scrollWidth <= clientWidth`).

### Issue 2: Unhandled Promise Rejection on Unavailable PDP Products (`/products/99999999`)
- **Root Cause:** In `src/services/productService.ts`, `fetchPublicProductsResponse`, `fetchProductById`, and `searchProducts` attached a detached `sharedPromise.finally(() => { inFlight...Requests.delete(...) })` cleanup chain without `.catch(() => {})`. In JavaScript, `.finally()` returns a derived promise that also rejects when `sharedPromise` rejects (e.g., HTTP 404 on `/products/99999999`), firing an unhandled `pageerror` even though `ProductDetailPage.tsx` caught `fetchProductById(...)` cleanly.
- **Fix Applied (`src/services/productService.ts`):**
  - Attached `.catch(() => {})` to all 3 detached `.finally(...)` cleanup chains (`inFlightPublicProductRequests`, `inFlightProductDetailRequests`, `inFlightSearchRequests`).
- **Verification:** Playwright navigating to `/products/99999999` rendered the not-found UI with **`Page uncaught errors: 0`**.

### Issue 3: Starlette / `httpx` Deprecation Warning in Pytest
- **Root Cause:** In Starlette `1.9.0` (with `httpx 0.28.1`), `starlette.exceptions.StarletteDeprecationWarning` inherits from `UserWarning` rather than `DeprecationWarning`, so `ignore::DeprecationWarning` in `pytest.ini` did not match it.
- **Fix Applied (`pytest.ini`):**
  - Added `ignore:Using \`httpx\` with \`starlette\.testclient\` is deprecated:UserWarning` under `filterwarnings` without upgrading or altering any dependencies.
- **Verification:** Full pytest suite ran with **0 warnings**.

---

## 2. Files Modified (Only for These 3 Fixes)

| File | Diff Summary |
|---|---|
| `src/styles/components/Navbar.css` | `8` lines (`4 insertions(+)/4 deletions(-)`): fluid `clamp()` gaps & `min-width: 140px` |
| `src/services/productService.ts` | `24` lines (`15 insertions(+)/9 deletions(-)`): `.catch(() => {})` on detached `.finally()` cleanup chains |
| `pytest.ini` | `1` line (`1 insertion(+)`): targeted Starlette `UserWarning` filter |

All existing uncommitted changes (`backend/.env.example`, `backend/app/core/config.py`, `backend/app/services/*`, `backend/app/__init__.py`, `backend/app/main.py`, `backend/tests/test_groq_llm_integration.py`) remain preserved. No commits or pushes were made.

---

## 3. Regression Test Results (Executed After Final Edits)

| Suite / Check | Result | Timing |
|---|---|---|
| **Backend Pytest (`backend\.venv\Scripts\pytest backend\tests`)** | **342 passed, 0 failed, 0 skipped, 0 warnings** | 59.42s |
| **TypeScript (`npx tsc --noEmit`)** | **PASSED (0 errors)** | <10s |
| **ESLint (`npm run lint`)** | **PASSED (0 errors/warnings)** | <10s |
| **Vite Build (`npm run build`)** | **PASSED (160 modules transformed)** | 636ms |
| **Playwright E2E (`e2e_browser_verify.py`)** | **PASSED** — Desktop `1280x800` `overflow=False`, Mobile `390x844` `overflow=False`, Search, Category, PDP `/products/835`, CartDrawer, Checkout trigger, PDP 404 `/products/99999999` (`Page uncaught errors: 0`), Seller `/seller`, Admin `/admin`, `0` HTTP 500s, `0` unexpected 4xxs | ~20s |
