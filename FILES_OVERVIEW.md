# MarketHub — Complete Codebase & Files Reference

MarketHub ek full-stack, multi-vendor e-commerce platform hai jisme 3 primary user roles hain:
* **Buyer (Customer)**: Products browse, search, cart, checkout (INR ₹), orders & returns tracking.
* **Seller (Merchant)**: Dedicated boutique storefront, catalog CRUD, stock/inventory management, order fulfillment, sales analytics.
* **Admin (Platform Owner)**: Seller verification & approvals, user moderation, commission/platform settings, homepage curation, audit logs.

**Tech Stack**:
* **Frontend**: React 19, TypeScript, Vite, Vanilla CSS Design Tokens (Dark & Light theme support).
* **Backend**: FastAPI (Python 3.13), SQLAlchemy 2.0 ORM, PostgreSQL, Pydantic v2, SlowAPI.
* **Search & Sync**: Meilisearch (typo-tolerant search) + PostgreSQL FTS Fallback + Transactional Outbox Pattern Worker.
* **Auth & Security**: Argon2id password hashing, PyJWT authentication tokens, Google OAuth 2.0.

---

## Table of Contents
1. [Project Root Configuration](#1-project-root-configuration)
2. [Backend Architecture (`backend/`)](#2-backend-architecture-backend)
   - [Backend Root Files & Scripts](#a-backend-root-files--scripts)
   - [Database Migrations (`backend/alembic/`)](#b-database-migrations-backendalembic)
   - [Backend Modular Core (`backend/app/`)](#c-backend-modular-core-backendapp)
3. [Frontend Architecture (`src/`)](#3-frontend-architecture-src)
   - [Root Files & App Orchestration](#a-root-files--app-orchestration)
   - [Pages (`src/pages/`)](#b-pages-srcpages)
   - [Reusable UI Components (`src/components/`)](#c-reusable-ui-components-srccomponents)
   - [API Client Services (`src/services/`)](#d-api-client-services-srcservices)
   - [TypeScript Types & Contracts (`src/types/`)](#e-typescript-types--contracts-srctypes)
   - [Styling & Design Tokens (`src/styles/`)](#f-styling--design-tokens-srcstyles)
   - [Utilities (`src/utils/`)](#g-utilities-srcutils)
4. [Automated Test Suite (`tests/`)](#4-automated-test-suite-tests)

---

## 1. Project Root Configuration

| File | Purpose / Description |
| :--- | :--- |
| `package.json` | Frontend dependencies (React 19, Lucide-React, Vite) aur scripts (`npm run dev`, `build`, `lint`) define karta hai. |
| `package-lock.json` | Installed npm packages ke exact version lock-in aur dependency tree ensure karta hai. |
| `vite.config.ts` | Vite bundler config — React plugin integration, dev server port aur proxying handle karta hai. |
| `tsconfig.json` | Base TypeScript compiler options aur configuration. |
| `tsconfig.app.json` | Frontend application code ke strict type-checking aur module resolution rules. |
| `tsconfig.node.json` | Vite build tool aur Node scripts ke TypeScript rules. |
| `eslint.config.js` | Code quality, formatting aur linting rules. |
| `index.html` | Single Page Application (SPA) HTML entry point jisme React root mount hota hai (`<div id="root">`). |
| `pytest.ini` | Backend Python automated testing configuration aur test paths definition. |
| `.env` | Local environment variables (DB URLs, JWT secrets, Meilisearch keys, Google OAuth IDs). |
| `.gitignore` | Git version control se cache, node_modules, `.venv` aur sensitive files ko exclude karta hai. |
| `README.md` | Platform overview, setup instructions aur feature summary. |
| `ARCHITECTURE.md` | Deep-dive architectural diagrams, data flow aur multi-vendor checkout lifecycle. |

---

## 2. Backend Architecture (`backend/`)

### A. Backend Root Files & Scripts

| File | Purpose / Description |
| :--- | :--- |
| `main.py` | **FastAPI Application Entry Point**. CORS middleware, SlowAPI rate limiting, static `/uploads` mounting, lifecycle events aur API routers register karta hai. |
| `database.py` | SQLAlchemy database engine, session factory (`SessionLocal`), aur route dependency `get_db()` provide karta hai. |
| `auth.py` | Argon2id password hashing aur PyJWT token creation/verification utilities. |
| `models.py` | Relational tables ka backward-compatibility mapping point. |
| `schemas.py` | Pydantic validation schemas ka backward-compatibility point. |
| `requirements.txt` | Python packages list (FastAPI, SQLAlchemy, psycopg, meilisearch, argon2-cffi, pyjwt, slowapi, etc.). |
| `alembic.ini` | Alembic migration tool ka database connection aur logging configuration. |
| `meilisearch_client.py` | Meilisearch singleton client connection, index attributes setup, synonyms aur typo-tolerance config. |
| `search_service.py` | **Hybrid Search Engine**. Queries pehle Meilisearch ko bhejta hai; agar Meilisearch unavailable ho to PostgreSQL full-text search fallback execute karta hai. |
| `search_sync.py` | **Outbox Pattern Producer**. Jab bhi product create/update/delete hota hai, sync event ko DB outbox table mein atomically add karta hai. |
| `search_sync_worker.py` | **Outbox Pattern Consumer**. Background worker jo outbox table se un-synced events padhkar Meilisearch index update karta hai. |
| `query_understanding.py` | Search NLP parsing — query intent, price filters ("under ₹1000"), category mapping aur tokenization handle karta hai. |
| `product_document.py` | SQLAlchemy Product model ko Meilisearch indexable JSON document mein transform karta hai. |
| `product_visibility.py` | Business rule evaluation: Product buyer ko dikhna chahiye ya nahi (Seller status approved, stock > 0, published status). |
| `shipping_providers.py` | Courier partners simulation, tracking number generation aur shipping rates calculate karna. |
| `notifications.py` | Order aur account related notifications dispatch karta hai. |
| `email_templates.py` | Transactional emails (Order confirmation, Shipped, Seller approval, Password reset) ke HTML aur text templates. |
| `test_brevo.py` | Brevo (Sendinblue) email API gateway integration testing script. |
| `taxonomy.py` | E-commerce categories aur subcategories ka hierarchical tree define karta hai. |
| `create_admin.py` | Platform ka initial superadmin user create karne ka CLI script. |
| `create_tables.py` | SQLAlchemy models ke base par direct tables create karne ka utility script. |
| `seed_marketplace_products.py` | Demo boutique merchants, categories aur products database mein populate karta hai. |
| `seed_1000_products.py` | Load testing aur search benchmark ke liye 1,000 demo products generate karta hai. |
| `reindex_meilisearch.py` | Entire database product catalog ko scratch se Meilisearch index mein batch re-index karta hai. |
| `reconcile_meilisearch.py` | PostgreSQL database aur Meilisearch index ke beech document count differences detect aur fix karta hai. |
| `embeddings.py` & `generate_embeddings.py` | Semantic vector embeddings generate karne ke scripts (AI search feature). |

---

### B. Database Migrations (`backend/alembic/`)

* **`alembic/env.py`**: Alembic ko database engine aur SQLAlchemy metadata models se bind karta hai.
* **`alembic/versions/`**: Database schema evolution history:
  * `0001_baseline_schema.py`: Base tables (Users, Products, Categories, Orders, Cart).
  * `0002_phase_1_critical_fixes.py`: Schema fixes aur initial constraints.
  * `0005_search_sync_outbox.py`: Meilisearch outbox synchronization queue table.
  * `0006_product_embeddings.py`: AI vector embeddings support column.
  * `0007_product_reviews.py`: Customer reviews aur star ratings table.
  * `0008_pdp_functional_enhancements.py`: Product Detail Page attribute fields.
  * `0009_multi_vendor_marketplace.py`: Multi-vendor architecture (Seller profiles, isolated SubOrders per merchant).
  * `0010_review_defaults.py`: Default review counts aur rating aggregates.
  * `0011_admin_account_controls_and_audit.py`: Immutable security audit logs aur account lock columns.
  * `0012_platform_settings.py`: Admin dynamic platform configuration table.
  * `0013_seller_review_replies.py`: Sellers ke liye customer reviews ka direct reply feature.
  * `0014_homepage_management.py`: Dynamic homepage banner slides aur layout sections table.
  * `0015_add_google_oauth_fields.py`: Google One-Tap / OAuth2 authentication fields (`google_id`, `avatar_url`).
  * `0016_password_reset_tokens.py`: Secure password reset token tracking table.
  * `0017_user_profile_and_settings.py`: User profile attributes aur notification preferences.
  * `ada6ba64881e_add_return_pickup_and_tracking_workflow.py`: Returns handling, reverse pickup tracking aur refund status workflow.

---

### C. Backend Modular Core (`backend/app/`)

#### 1. Core (`app/core/`)
* **`config.py`**: App configuration, environment variables loader, CORS domain whitelisting, rate limit rates.
* **`security.py`**: Password verification (Argon2id) aur JWT token create/validate karne ke core helpers.
* **`dependencies.py`**: FastAPI route guards:
  * `get_db`: Database session dependency.
  * `get_current_user`: JWT token parse karke logged-in user nikalna.
  * `require_seller`: Ensure karta hai ki user verified seller ho.
  * `require_admin`: Ensure karta hai ki user platform admin ho.

#### 2. Database Session (`app/db/`)
* **`session.py`**: SQLAlchemy engine connection pool config aur `SessionLocal` generator.

#### 3. Database Models (`app/models/`)
* **`user.py`**: `User` (credentials, role), `SellerProfile` (store details, KYC), `Address` (delivery addresses), `PasswordResetToken`.
* **`product.py`**: `Product`, `Category`, `ProductImage`, `ProductReview`, `ReviewReply`.
* **`order.py`**: `Order` (parent order), `SubOrder` (vendor-specific isolated order), `OrderItem`, `ReturnRequest`.
* **`cart.py`**: `Cart` aur `CartItem` (user cart persistence).
* **`wishlist.py`**: `Wishlist` aur `WishlistItem` (user saved favorites).
* **`homepage.py`**: `HeroSlide`, `HomepageSection`, `BannerPromotion`.
* **`support.py`**: `SupportTicket`, `CustomerInquiry`.
* **`admin.py`**: `AuditLog` (admin security actions record), `PlatformSetting`.

#### 4. Pydantic Schemas (`app/schemas/`)
* **`auth.py`**: Sign in, registration, Google auth, password change payload validators.
* **`product.py`**: Product creation, update, pagination aur product detail response schemas.
* **`order.py`**: Multi-vendor checkout request, order history, tracking response, return submission.
* **`cart.py`**: Add to cart, quantity update, item deletion, total price breakdown schemas.
* **`seller.py`**: Seller registration, inventory stock adjustments, shipping tracking update.
* **`admin.py`**: Seller verification, user ban/unban, platform setting update payloads.
* **`address.py`**: Delivery address create/edit schemas.
* **`homepage.py`**: Homepage hero banner aur section curation schemas.
* **`support.py`**: Support ticket submission schemas.
* **`wishlist.py`**: Wishlist response schemas.
* **`common.py`** & **`base.py`**: Common paginated wrappers aur base schemas.

#### 5. Services Layer (`app/services/`)
* **`order_service.py`**: Checkout orchestration — multi-vendor order split, row-level locking (`with_for_update`) se stock deduction, invoice calculation.
* **`cart_service.py`**: Cart items calculation, dynamic price validation, guest cart to user cart merge.
* **`product_service.py`**: Product catalog retrieval, search aggregation, review statistics.
* **`seller_service.py`**: Merchant metrics, sales breakdown, low stock items calculation.
* **`homepage_service.py`**: Homepage active banners aur curated sections build karna.
* **`google_auth_service.py`**: Google OAuth token exchange aur automated user provisioning.
* **`wishlist_service.py`**: Wishlist items addition/deletion.

#### 6. API Routes (`app/api/` & `app/api/routes/`)
* **`router.py`**: Master API router jo sabhi sub-routes ko `/api/v1` prefix par mount karta hai.
* **`routes/auth.py`**: Registration, Login, Logout, Google One-Tap, Refresh Token, Password Reset.
* **`routes/products.py`**: Public product catalog, PDP endpoint, reviews & ratings submission.
* **`routes/cart.py`**: Add to cart, update quantity, remove item, clear cart, guest cart merge.
* **`routes/checkout.py`** & **`routes/orders.py`**: Order placement, order history, order tracking, return creation.
* **`routes/seller.py`**: Seller dashboard endpoints (Catalog CRUD, stock update, fulfill order, sales graph).
* **`routes/admin.py`**: Admin controls (Approve/Reject seller, manage categories, ban user, view audit logs).
* **`routes/search.py`**: Full-text and faceted search queries, search suggestions.
* **`routes/homepage.py`**: Active homepage slides, featured collections, banner promotions.
* **`routes/addresses.py`**: Buyer delivery address book CRUD.
* **`routes/wishlist.py`**: Customer wishlist toggle item, list items.
* **`routes/stores.py`**: Public merchant boutique storefront details & store products.
* **`routes/support.py`**: Contact form submission, customer support tickets.
* **`routes/user.py`**: User profile details, update name/phone, notification settings.
* **`routes/categories.py`**: Public categories taxonomy listing.
* **`routes/system.py`**: Server health check (`/health`) aur system status.
* **`routes/webhooks.py`**: Payment gateway webhooks aur delivery courier webhooks.

---

## 3. Frontend Architecture (`src/`)

### A. Root Files & App Orchestration

| File | Purpose / Description |
| :--- | :--- |
| `main.tsx` | React 19 root bootstrap (`ReactDOM.createRoot`) aur global CSS injection point. |
| `App.tsx` | **Frontend Central Orchestrator**. User session state, active modals (Auth, Cart, Checkout, Profile), route rendering aur role-based access control handle karta hai. |

---

### B. Pages (`src/pages/`)

* **Buyer Routes (`src/pages/buyer/`)**:
  * `ProductDetailPage.tsx`: Product detail view (Image zoom gallery, price in ₹, stock counter, reviews list, review submission form, Add to Cart/Buy Now).
  * `SearchResultsPage.tsx`: Search results listing with live price slider, category filters, in-stock filter, sort dropdown.
  * `CategoryPage.tsx`: Specific category ke products display karta hai with subcategory breadcrumbs.
  * `WishlistPage.tsx`: User ke saved wishlist items with 1-click "Move to Cart".
* **Seller Routes (`src/pages/seller/`)**:
  * `SellerDashboardPage.tsx`: Merchant management panel with navigation tabs (Overview, Products, Inventory, Orders, Returns, Analytics).
  * `SellerRegistrationPage.tsx`: New seller onboarding form (Boutique name, GSTIN, PAN, Bank details, store bio).
* **Store Routes (`src/pages/store/`)**:
  * `SellerStorePage.tsx`: Dedicated public brand boutique storefront displaying merchant bio, banner and full catalog.
* **Admin Routes (`src/pages/admin/`)**:
  * `AdminDashboardPage.tsx`: Platform superadmin panel with moderation tabs, audit trails, and system toggles.

---

### C. Reusable UI Components (`src/components/`)

#### Global & Common Components:
* `Navbar.tsx`: Top header navigation bar (Logo, live search input with autocomplete, categories bar, cart drawer toggle badge, theme toggle, user profile dropdown).
* `ProductCard.tsx`: Standardized product card used across homepage and search results (Image, discount badge, title, localized INR ₹ price, wishlist heart icon).
* `AuthModal.tsx`: Buyer login and sign-up popup modal with form validation.
* `SellerAuthModal.tsx`: Seller login modal with quick link to registration.
* `GoogleSignInButton.tsx`: Google One-Tap / OAuth2 sign-in button component.
* `ContactSupportModal.tsx`: Customer query / support ticket creation popup.
* `ProfileNotice.tsx`: Alert notification strip (e.g., Pending seller verification status).
* `common/ThemeToggle.tsx`: Dark Mode / Light Mode switch toggle button.

#### Cart & Checkout:
* `cart/CartDrawer.tsx`: Right slide-over drawer showing selected cart items, quantity increment/decrement, free shipping progress bar, checkout CTA.
* `checkout/CheckoutModal.tsx`: Step-by-step multi-vendor checkout modal (Saved address selection, new address form, payment method, vendor order summary).

#### Buyer Modals (`src/components/buyer/`):
* `AddressManagementModal.tsx`: Manage delivery addresses (Add, Edit, Delete, Set Default).
* `BuyerOrdersModal.tsx`: View past order history, courier tracking status, request item return.

#### Profile Modals (`src/components/profile/`):
* `UserProfileModal.tsx`: User account personal details view/edit (Name, Email, Phone, Avatar).
* `UserSettingsModal.tsx`: Password change, two-factor settings, and email notification toggles.

#### Homepage Components (`src/components/home/`):
* `HeroSection.tsx`: Swiper carousel hero banner showcasing current editorial campaigns.
* `CategoryShowcase.tsx`: Circular category navigation rail.
* `FeaturedProductsSection.tsx`: Hand-picked curated boutique collection.
* `TrendingSection.tsx`: Trending products based on buyer activity.
* `DealsSection.tsx`: Promotional discounted deals strip.
* `NewArrivalsSection.tsx`: Freshly published products.
* `PopularPicksSection.tsx`: Top-selling products.
* `SellerDiscoverySection.tsx`: Spotlight on top boutique merchants.
* `NewsletterSection.tsx`: Customer email subscription box.
* `Footer.tsx`: Bottom navigation links, brand mission, platform policies and payment badges.

#### Seller Portal Components (`src/components/seller/`):
* `SellerSidebar.tsx`: Navigation menu for seller portal.
* `SellerOverviewTab.tsx`: Quick metrics (Today's Sales, Pending Orders, Low Stock warnings).
* `SellerProductsTab.tsx`: Full catalog table, publish/draft toggle, add/edit product modal.
* `SellerInventoryTab.tsx`: Bulk and quick stock quantity adjuster.
* `SellerOrdersTab.tsx`: Order fulfillment pipeline (Mark Shipped, Enter tracking ID & courier).
* `SellerReturnsTab.tsx`: Review customer return requests, approve/reject return.
* `SellerRefundsTab.tsx`: Process refunds on received returns.
* `SellerReviewsTab.tsx`: Customer feedback and seller reply thread.
* `SellerAnalyticsTab.tsx`: Revenue, units sold, and top product charts.
* `SellerProfileTab.tsx`: Boutique profile editing (Logo, banner, bio, social links).
* `SellerNotification.tsx` & `useAutoDismissNotification.ts`: Toast alerts for seller actions.

#### Admin Portal Components (`src/components/admin/` & `analytics/`):
* `AdminSidebar.tsx`: Navigation sidebar for admin controls.
* `AdminOverviewTab.tsx`: Platform GMV, total sellers count, active orders KPI cards.
* `AdminApplicationsTab.tsx`: Review pending merchant KYC documents and Approve/Reject seller applications.
* `AdminCategoriesTab.tsx`: Create, edit, and delete marketplace categories.
* `AdminHomepageTab.tsx`: Visual homepage content editor (Add hero slides, change featured slots).
* `AdminInventoryTab.tsx`: Platform-wide inventory oversight.
* `AdminOrdersTab.tsx`: Global orders monitoring across all sellers.
* `AdminReturnsTab.tsx`: Dispute resolution for escalated buyer returns.
* `AdminReviewsTab.tsx`: Toxic/spam review moderation and removal.
* `AdminUsersTab.tsx`: User management (View buyer/seller accounts, lock/ban users).
* `AdminAuditLogsTab.tsx`: Security audit trail of every administrative action taken.
* `AdminSettingsTab.tsx`: Platform commission percentage, maintenance mode, system toggles.
* `analytics/AdminProductAnalyticsTab.tsx`: Top performing products report.
* `analytics/AdminSalesAnalyticsTab.tsx`: Platform-wide sales and financial graphs.
* `analytics/AdminSellerAnalyticsTab.tsx`: Merchant ranking and performance leaderboard.

---

### D. API Client Services (`src/services/`)

All backend HTTP communication happens cleanly through modular service files:

| File | Purpose / Description |
| :--- | :--- |
| `authService.ts` | Login, register, Google auth, token refresh, logout, session restoration. |
| `productService.ts` | Fetch products, search query calls, PDP details, category filtering. |
| `cartService.ts` | Fetch user cart, add to cart, update quantity, remove item, merge guest cart. |
| `orderService.ts` | Place checkout order, fetch order history, track shipment, submit return. |
| `sellerService.ts` | Seller dashboard KPIs, product CRUD, inventory update, order status update. |
| `adminService.ts` | Approve/reject seller, update platform settings, ban user, audit logs. |
| `addressService.ts` | Delivery address book APIs (add, edit, delete, default). |
| `wishlistService.ts` | Wishlist items fetch, add item, remove item. |
| `userService.ts` | User profile details, update name, phone, notification preferences. |
| `reviewService.ts` | Submit product review, fetch ratings breakdown, seller reply to review. |
| `homepageService.ts` | Fetch active hero banners and homepage curated sections. |
| `storeService.ts` | Fetch public seller store profile and merchant products. |
| `supportService.ts` | Submit contact form inquiries and fetch support responses. |
| `recentlyViewedService.ts`| Local storage tracking of recently viewed products. |

---

### E. TypeScript Types & Contracts (`src/types/`)

* **`auth.ts`**: `User`, `UserRole` ('buyer' | 'seller' | 'admin'), `AuthResponse`, `TokenPayload`.
* **`product.ts`**: `Product`, `Category`, `ProductImage`, `ProductReview`, `ProductDetailResponse`.
* **`order.ts`**: `Order`, `SubOrder`, `OrderItem`, `OrderStatus`, `ReturnRequest`, `CheckoutPayload`.
* **`seller.ts`**: `SellerProfile`, `SellerStats`, `InventoryItem`, `SellerApplication`.
* **`admin.ts`**: `AuditLog`, `PlatformSetting`, `AdminKPIs`.
* **`user.ts`**: `Address`, `UserProfile`, `UserSettings`.
* **`homepage.ts`**: `HeroSlide`, `HomepageSectionConfig`.
* **`support.ts`**: `SupportTicket`, `CustomerInquiry`.

---

### F. Styling & Design Tokens (`src/styles/`)

* **`variables.css`**: Central design tokens — semantic CSS variables for background colors, text colors, borders, shadows, and fonts with instant **Light Mode** and **Dark Mode** support.
* **`global.css`**: Global CSS reset, responsive typography, scrollbar styling, button base classes.
* **`styles/components/`**: Scoped CSS stylesheets for each component and modal (`Navbar.css`, `ProductDetailPage.css`, `CartDrawer.css`, `CheckoutModal.css`, `AdminDashboard.css`, `SellerDashboard.css`, `AuthModal.css`, etc.).

---

### G. Utilities (`src/utils/`)

* **`currency.ts`**: Numeric currency values ko Indian Rupee format mein convert karta hai (e.g. `1499` ➔ `₹ 1,499.00`).

---

## 4. Automated Test Suite (`tests/`)

Backend functionality aur edge cases ko verify karne ke liye Pytest test suites:

* `test_role_login_matrix.py`: Buyer, Seller aur Admin authentication and permission boundary tests.
* `test_multi_vendor_marketplace.py`: Multi-vendor single-checkout order split into isolated sub-orders per vendor.
* `test_search_service.py` & `test_search_sync.py`: Meilisearch outbox sync event creation, background processing aur PostgreSQL fallback verification.
* `test_pdp_full_functional.py`: Product page data loading, reviews aggregation, inventory locking during checkout.
* `test_seller_approval_system.py`: Seller onboarding lifecycle (Draft ➔ Pending ➔ Approved/Rejected).
* `test_seller_dashboard.py` & `test_seller_analytics_endpoints.py`: Seller metrics, stock updates aur order fulfillment verification.
* `test_admin_comprehensive_controls.py`: Platform settings, category management aur user ban enforcement.
* `test_user_profile_and_account_management.py`: User profile updates, address CRUD, and settings persistence.
* `test_return_workflow.py`: Return request submission, seller approval, reverse pickup courier tracking, and refund status updates.
* `test_email_infrastructure.py` & `test_new_email_workflows.py`: Transactional email triggers and rendering verification.
* `test_wishlist_system.py`: Wishlist addition, duplicate prevention, and deletion.
* `test_cart_sync_409_fix.py`: Concurrent cart modification and stock sync verification.
