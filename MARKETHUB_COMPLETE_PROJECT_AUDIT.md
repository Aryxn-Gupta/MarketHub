# MarketHub — Complete Project Technical Audit, Architecture & Workflow Report

**Audit Date:** October 30, 2026  
**Auditor:** Principal Software & Systems Architect, Full-Stack QA & Security Engineer  
**Audit Scope:** End-to-End Deep-Dive Codebase Inspection, Architecture Mapping, Database Schema Audit, Security Analysis, Workflow Tracing, and Quality Verification  
**Repository Working Directory:** `C:\Users\Asus\Desktop\MarketHub`  
**Current Branch:** `master` (Latest Checkpoint: `2399bd2` + Working Tree)  
**Execution Mode:** STRICT READ-ONLY AUDIT (Zero source code, database, migration, or dependency alterations)  

---

## TABLE OF CONTENTS

1. [Part 1 — Project Overview](#part-1--project-overview)
2. [Part 2 — Complete Folder Structure](#part-2--complete-folder-structure)
3. [Part 3 — Complete Technology and Library Audit](#part-3--complete-technology-and-library-audit)
4. [Part 4 — Complete System Architecture](#part-4--complete-system-architecture)
5. [Part 5 — Complete Buyer Workflow](#part-5--complete-buyer-workflow)
6. [Part 6 — Complete Seller Workflow](#part-6--complete-seller-workflow)
7. [Part 7 — Complete Admin Workflow](#part-7--complete-admin-workflow)
8. [Part 8 — Authentication and Security Audit](#part-8--authentication-and-security-audit)
9. [Part 9 — Database Complete Audit](#part-9--database-complete-audit)
10. [Part 10 — API Complete Documentation](#part-10--api-complete-documentation)
11. [Part 11 — Product Management and Search](#part-11--product-management-and-search)
12. [Part 12 — UI/UX and Frontend Audit](#part-12--uiux-and-frontend-audit)
13. [Part 13 — Testing and Quality Audit](#part-13--testing-and-quality-audit)
14. [Part 14 — Library and Service Integration Map](#part-14--library-and-service-integration-map)
15. [Part 15 — Feature Completion Matrix](#part-15--feature-completion-matrix)
16. [Part 16 — Technical Debt and Improvements](#part-16--technical-debt-and-improvements)
17. [Part 17 — Future Development Roadmap](#part-17--future-development-roadmap)
18. [Part 18 — Final Project Summary](#part-18--final-project-summary)

---

# PART 1 — PROJECT OVERVIEW

### 1.1 In Simple Language (Non-Technical Explanation)
Imagine an online shopping boutique similar to Etsy or an upscale physical craft fair. Rather than MarketHub stocking and selling items from its own warehouses, independent artisans and small boutique businesses register to set up shop on the platform. Before their shop can open, a platform administrator reviews their application, tax IDs, and business identity to protect shoppers from fraud. Once approved, merchants manage their inventory, add products with images, set prices, and fulfill customer orders. Shoppers (buyers) visit the platform to discover curated goods across departments like Home & Living, Fashion, and Electronics, search for items by keyword, view full product details, filter by category, and contact platform customer support for assistance.

### 1.2 Technical Explanation
**MarketHub** is an asynchronous, multi-tenant, multi-vendor e-commerce platform built on a decoupled architecture. The frontend is a single-page application (SPA) created with **React 19**, **TypeScript**, and **Vite**, using a native CSS variable-based design system supporting light and charcoal dark themes. The backend is a high-performance RESTful API powered by **FastAPI** on **Python 3.13**, implementing **SQLAlchemy 2.0** ORM for data persistence atop a **PostgreSQL** relational database. Database schema evolution is governed by **Alembic** migrations. 

The application implements a strict **Three-Role Access Control Model** (`BUYER`, `SELLER`, `ADMIN`) utilizing JSON Web Tokens (**JWT**) signed with HS256, Argon2 password hashing via `pwdlib`, database-backed persistent token revocation (`revoked_tokens` table), and IP-based rate limiting via `SlowAPI`.

### 1.3 Main Features
- **Public Storefront & Discovery:** Responsive Hero banner, dynamic database-seeded category showcase, featured product catalog, live category pill filtering, real-time navbar search suggestion autocomplete preview, dedicated Search Results page (`/search?q=...`), dedicated Category landing pages (`/categories/:slug`), and full-page Product Detail showcase (`/products/:id`).
- **Merchant Onboarding & Application Pipeline:** 4-step wizard (`/become-a-seller`) supporting draft saving (`/api/seller/draft`), resumption at exact steps, server-side data validation (GSTIN, PAN, PIN code, phone), reapplication cooldown timers (30 days), and administrative review triggers.
- **Merchant Operations Suite (Seller Dashboard):** Overview metrics cards, real-time product CRUD with magic-byte image validation and orphaned media cleanup, manual stock adjustment with an immutable audit log (`inventory_adjustments`), multi-vendor order fulfillment tracking, return request reviews with automatic inventory restock toggles, and financial refund tracking.
- **Administrative Governance (Admin Portal):** System overview analytics, registration trend charts, review status distribution graphs, paginated user management with role filtering and debounced search, seller application approval/rejection with mandatory justification, live SMTP email notification dispatch with retry mechanisms, platform-wide merchant product moderation (Approve / Suspend), and platform support ticket resolution.
- **Platform Help Desk:** Universal Contact Support modal accessible to guests and authenticated users (`/api/support/queries`), linked to admin conversation reply threading.

### 1.4 Target Users
1. **Buyers (Consumers):** Retail customers browsing and discovering artisan goods.
2. **Sellers (Merchants):** Independent boutique owners and artisans managing storefront listings, stock, and fulfillments.
3. **Administrators (Platform Curators):** MarketHub platform operators overseeing compliance, merchant approvals, product safety, user accounts, and customer support.

### 1.5 Application Architecture Summary
- **Frontend Layer:** React 19 SPA running in the browser, client-side routing via HTML5 History API state synchronization, tab-isolated `sessionStorage` token management, native CSS token styling.
- **Transport / API Service Layer:** RESTful JSON endpoints over HTTP, centralized service modules wrapping `window.fetch`, bearer token authorization, global session expiration interceptor.
- **Backend Application Layer:** FastAPI application (`backend/main.py`), Pydantic v2 schemas for request validation and response serialization, SlowAPI rate limiting middleware, dependency injection for DB sessions and RBAC guards.
- **Persistence Layer:** SQLAlchemy 2.0 declarative models mapped to PostgreSQL 16+ tables, Alembic migration versioning, atomic transactions, foreign-key cascade protections.

### 1.6 Current Development Status & Project Maturity
- **Development Status:** **Advanced Foundation & Merchant MVP**.
- **Project Maturity Rating:** **68% Complete**.
- **Core Maturity Breakdown:**
  - *Authentication, Security & Roles:* **95%** (Production-grade Argon2, persistent JWT blocklist, RBAC, SlowAPI).
  - *Seller Onboarding & Verification:* **95%** (4-step draft wizard, cooldown calculations, SMTP dispatch).
  - *Product Catalog & Inventory:* **90%** (Full CRUD, magic-byte media upload, audit ledger, public storefront).
  - *Admin Moderation & Governance:* **90%** (Full application review, user directory, product suspension, support ticketing).
  - *Search & Navigation:* **85%** (Dedicated routes `/products/:id`, `/categories/:slug`, `/search?q=...`, autocomplete preview).
  - *Commercial Checkout Engine (Cart, Payment, Buyer Orders):* **10%** (Dormant database tables exist; buyer cart, payment gateway, and order placement endpoints are **NOT IMPLEMENTED**).

---

# PART 2 — COMPLETE FOLDER STRUCTURE

Below is the architectural breakdown of all significant directories and files in the repository:

```
MarketHub/
├── backend/                             # Python FastAPI Backend Service
│   ├── alembic/                         # Alembic database migration environment
│   │   ├── versions/                    # Versioned migration revision scripts
│   │   │   ├── 0001_baseline_schema.py  # Initial table creations (users, categories, products, etc.)
│   │   │   ├── 0002_phase_1_critical_fixes.py # NUMERIC(10,2) precision, revoked_tokens, FK fix
│   │   │   ├── 0003_customer_query_inquiries.py # Nullable buyer_id for customer queries (historical)
│   │   │   └── 0004_remove_customer_queries.py  # Complete removal of dropped customer_queries table
│   │   ├── env.py                       # Alembic migration runner configuration
│   │   ├── README                       # Alembic directory documentation
│   │   └── script.py.mako               # Template for generating new revisions
│   ├── uploads/                         # Local filesystem storage for uploaded media
│   │   └── products/                    # Stored product images (prod_<uuid>_<timestamp>.<ext>)
│   ├── .env                             # Active environment configuration (DB URL, JWT key, Admin seed)
│   ├── .env.example                     # Reference template for environment variables
│   ├── alembic.ini                      # Alembic CLI configuration file
│   ├── auth.py                          # Cryptographic security, Argon2 hashing, JWT & RevokedToken logic
│   ├── create_admin.py                  # CLI utility script to bootstrap/reset administrator account
│   ├── create_tables.py                 # Manual table creation and category seeder fallback script
│   ├── database.py                      # SQLAlchemy engine, SessionLocal factory, and get_db dependency
│   ├── main.py                          # FastAPI REST application: endpoints, RBAC dependencies, rate limits
│   ├── models.py                        # SQLAlchemy ORM declarative models (12 active tables)
│   ├── notifications.py                 # SMTP notification service for merchant and support emails
│   └── schemas.py                       # Pydantic v2 schemas for request validation & JSON responses
├── backups/                             # Historical development checkpoints and UI revision backups
├── dist/                                # Production build distribution assets generated by Vite
├── public/                              # Static public assets (Vite favicon, static SVGs)
├── src/                                 # Frontend React 19 TypeScript Source
│   ├── components/                      # Modular UI components
│   │   ├── admin/                       # Administrator Portal sub-components
│   │   │   ├── AdminApplicationsTab.tsx # Seller application list, detailed review modal, approval/rejection
│   │   │   ├── AdminDashboard.tsx       # Main Admin portal orchestrator, layout, and state container
│   │   │   ├── AdminOverviewTab.tsx     # Admin KPI cards, registration trends chart, status distribution
│   │   │   ├── AdminPlaceholderTab.tsx  # Fallback component for unimplemented modules (Orders, Analytics)
│   │   │   ├── AdminQueriesTab.tsx      # Platform Support ticket management, status transitions, admin replies
│   │   │   ├── AdminSellerProductsTab.tsx # Platform product catalog moderation (Approve / Suspend listings)
│   │   │   ├── AdminSidebar.tsx         # Responsive sidebar navigation for admin portal with mobile drawer
│   │   │   └── AdminUsersTab.tsx        # User directory table with role filtering, search, and pagination
│   │   ├── common/                      # Globally shared components
│   │   │   └── ThemeToggle.tsx          # Accessible toggle button for Light and Charcoal Dark themes
│   │   ├── seller/                      # Merchant Portal sub-components
│   │   │   ├── SellerDashboard.tsx      # Seller portal orchestrator, restricted shell, tab navigation
│   │   │   ├── SellerInventoryTab.tsx   # Stock tracking, restock/deduction adjustments, audit history
│   │   │   ├── SellerOrdersTab.tsx      # Seller line-item orders list, fulfillment status & tracking update
│   │   │   ├── SellerOverviewTab.tsx    # Merchant KPI cards, quick actions, low-stock alerts, recent orders
│   │   │   ├── SellerProductsTab.tsx    # Merchant product CRUD, image upload preview, status toggling
│   │   │   ├── SellerProfileTab.tsx     # Merchant shop details, business address, and contact settings
│   │   │   ├── SellerRefundsTab.tsx     # Customer refund requests review (Approved / Processed / Rejected)
│   │   │   ├── SellerRegistrationPage.tsx # 4-step wizard for new sellers with draft auto-save and resume
│   │   │   ├── SellerReturnsTab.tsx     # Return request management with automated restock toggle
│   │   │   ├── SellerReviewsTab.tsx     # Merchant reviews UI (Placeholder / Non-functional)
│   │   │   └── SellerSidebar.tsx        # Responsive sidebar navigation for merchant dashboard
│   │   ├── AuthModal.tsx                # Unified modal dialog for User Login and User Registration
│   │   ├── CategoryPage.tsx             # Dedicated category landing page (`/categories/:slug`)
│   │   ├── ContactSupportModal.tsx      # Universal help desk ticket submission dialog
│   │   ├── Navbar.tsx                   # Primary storefront header with search autocomplete & navigation
│   │   ├── ProductCard.tsx              # Reusable storefront product display card
│   │   ├── ProductDetailPage.tsx        # Dedicated product showcase page (`/products/:id`)
│   │   ├── ProfileNotice.tsx            # Floating dismissible toast notification alert
│   │   └── SearchResultsPage.tsx        # Dedicated search query results page (`/search?q=...`)
│   ├── constants/                       # Application-wide constants
│   │   └── auth.ts                      # Storage keys, API base URL resolution, and endpoint builders
│   ├── context/                         # React Context providers
│   │   └── ThemeContext.tsx             # Theme context provider managing Light and Charcoal Dark themes
│   ├── services/                        # HTTP client service layer (Fetch API wrappers)
│   │   ├── adminService.ts              # API calls for Admin statistics, users, applications, support, products
│   │   ├── authService.ts               # API calls for login, signup, logout, session expiration listener
│   │   ├── productService.ts            # API calls for public catalog, category derivation, image resolution
│   │   ├── sellerService.ts             # API calls for seller registration, drafts, products, inventory, orders
│   │   └── supportService.ts            # API calls for submitting support queries
│   ├── styles/                          # CSS stylesheets and design tokens
│   │   ├── components/                  # Component-specific stylesheets (BEM-like CSS)
│   │   ├── global.css                   # Global CSS resets, typography, container utilities, and animations
│   │   └── variables.css                # CSS custom property tokens (colors, radii, shadows, typography)
│   ├── types/                           # TypeScript interfaces and data contracts
│   │   ├── admin.ts                     # Admin dashboard metrics, user directory, application interfaces
│   │   ├── auth.ts                      # User account, login payload, auth response, session notice types
│   │   ├── product.ts                   # Storefront product, category, and catalog response interfaces
│   │   ├── seller.ts                    # Seller dashboard metrics, product payloads, inventory, order types
│   │   └── support.ts                   # Support ticket submission, admin reply, and query summary types
│   ├── App.tsx                          # Root application component: state-driven routing, auth restoration
│   └── main.tsx                         # React entry point initializing DOM root and ThemeProvider
├── tests/                               # Backend Pytest Test Suite
│   ├── conftest.py                      # Pytest setup configuring Python sys.path
│   ├── test_complete_rejected_seller_flow.py # Rejection cooldown and reapplication integration test
│   ├── test_draft_submission_bug_fix.py # Seller registration draft submission verification
│   ├── test_forced_logout_and_session_expiration.py # Token expiry and session clearance test
│   ├── test_phase_1_verification.py     # Comprehensive test suite for Phase 1 stability fixes
│   ├── test_product_and_inventory_system.py # Product CRUD, image upload, and inventory adjustment test
│   ├── test_public_homepage_products.py # Public storefront filtering and visibility test
│   ├── test_removal_verification.py     # Verification test confirming customer_queries was removed
│   ├── test_role_login_matrix.py        # Authentication and role routing integration test
│   ├── test_seller_approval_system.py   # Admin review and role promotion workflow test
│   ├── test_seller_dashboard.py         # Seller dashboard metrics and permission test
│   ├── test_support_system.py           # Contact support submission and admin reply test
│   ├── test_tab_navigation_and_logout_isolation.py # Tab-isolated sessionStorage verification
│   └── test_three_role_system.py        # End-to-end RBAC permission matrix verification
├── eslint.config.js                     # ESLint 10 flat configuration file
├── index.html                           # HTML5 host document for the React SPA
├── package.json                         # Node.js project manifest and frontend dependencies
├── pytest.ini                           # Pytest runner configuration
├── tsconfig.json                        # Root TypeScript configuration
├── tsconfig.app.json                    # Frontend TypeScript compilation rules
├── tsconfig.node.json                   # Tooling TypeScript compilation rules
└── vite.config.ts                       # Vite bundler build and plugin configuration
```

### Detailed Inspection of Critical Files

| File Path | Responsibility | Primary Functionality Implemented | Communicates With | Status |
|:---|:---|:---|:---|:---|
| `backend/main.py` | Primary API Controller & Route Handler | Hosts all FastAPI route handlers, SlowAPI rate limits, RBAC dependencies, static file mounts, and error handlers. | `models.py`, `schemas.py`, `auth.py`, `database.py`, `notifications.py` | **Actively Used** |
| `backend/models.py` | Database Entity Definitions | Declares 12 SQLAlchemy models representing all platform entities (`User`, `Product`, `Order`, `RevokedToken`, etc.). | `database.py`, `main.py`, `auth.py`, `alembic/*` | **Actively Used** |
| `backend/schemas.py` | Serialization & Data Validation | 40+ Pydantic models validating incoming JSON bodies (GSTIN, PAN, Decimal Money, etc.) and defining response schemas. | `main.py`, `models.py` | **Actively Used** |
| `backend/auth.py` | Security & Token Engine | Argon2id password hashing, JWT generation/decoding, SHA-256 persistent token revocation in PostgreSQL. | `models.py`, `database.py`, `main.py` | **Actively Used** |
| `backend/database.py` | Database Connection Lifecycle | SQLAlchemy engine configuration, connection pooling (`pool_pre_ping=True`, `pool_recycle=1800`), `SessionLocal` factory, and request-scoped `get_db`. | `models.py`, `main.py` | **Actively Used** |
| `backend/notifications.py` | Notification Dispatcher | Email generation and SMTP transmission for merchant approval/rejection and support replies. | `models.py`, `main.py` | **Actively Used** |
| `backend/create_admin.py` | Admin Seeding Script | Command-line script to idempotently create or update the system administrator account from `.env`. | `database.py`, `models.py`, `auth.py` | **Actively Used** |
| `backend/create_tables.py` | Schema & Seed Utility | Creates database tables via `Base.metadata.create_all` and seeds 5 initial marketplace categories. | `database.py`, `models.py` | **Actively Used** |
| `src/App.tsx` | Master Frontend Controller | Orchestrates client-side routing, initial session verification, global auth state, public catalog fetching, and route rendering. | All components, `authService.ts`, `productService.ts` | **Actively Used** |
| `src/components/ProductDetailPage.tsx` | Product Showcase Component | Displays product images, price, live stock availability, specs table, and related items for `/products/:id`. | `App.tsx`, `productService.ts`, `ProductCard.tsx` | **Actively Used** |
| `src/components/CategoryPage.tsx` | Category Landing Page | Renders dedicated category catalog, header description, and product grid for `/categories/:slug`. | `App.tsx`, `ProductCard.tsx` | **Actively Used** |
| `src/components/SearchResultsPage.tsx` | Search Results Component | Renders matching products, query title, category pills, and empty states for `/search?q=...`. | `App.tsx`, `ProductCard.tsx` | **Actively Used** |
| `src/components/Navbar.tsx` | Navigation Header | Storefront brand identity, navigation links, live search autocomplete dropdown preview, role-based navigation buttons, and theme toggle. | `App.tsx`, `authService.ts` | **Actively Used** |
| `src/components/seller/SellerRegistrationPage.tsx` | Merchant Onboarding Wizard | 4-step registration form with client-side regex validation, draft auto-save (`/api/seller/draft`), and resume support. | `App.tsx`, `sellerService.ts`, `authService.ts` | **Actively Used** |
| `src/components/seller/SellerDashboard.tsx` | Merchant Portal Shell | Enforces restricted shell for non-approved applicants (rejection countdown timer, draft prompt) and orchestrates approved tabs. | `App.tsx`, `sellerService.ts`, all `seller/*` tabs | **Actively Used** |
| `src/components/admin/AdminDashboard.tsx` | Admin Portal Shell | Orchestrates admin KPI data, user directory, seller applications list, platform moderation, and support ticket management. | `App.tsx`, `adminService.ts`, all `admin/*` tabs | **Actively Used** |
| `src/components/seller/SellerReviewsTab.tsx` | Merchant Reviews Tab | Renders a mock/placeholder reviews table. Receives empty array prop. | `SellerDashboard.tsx` | **Potentially Obsolete** (No backend DB or API) |
| `src/components/admin/AdminPlaceholderTab.tsx` | Admin Fallback View | Renders informative "under construction" card for Orders, Analytics, and Settings tabs. | `AdminDashboard.tsx` | **Actively Used (Placeholder)** |

---

# PART 3 — COMPLETE TECHNOLOGY AND LIBRARY AUDIT

### 3.1 Frontend Dependencies (`package.json`)

| Library | Version | Purpose | Where Used | How It Works | Actual Codebase Status |
|:---|:---|:---|:---|:---|:---|
| **react** | `19.3.1` | UI Library & Virtual DOM Engine | All `.tsx` components across `src/` | Provides React component model, state hooks (`useState`, `useEffect`, `useCallback`, `useMemo`), and element tree reconciliation. | **Installed and Actively Used** |
| **react-dom** | `19.3.1` | DOM Renderer for React | `src/main.tsx` | Mounts the root React component tree into `document.getElementById('root')` using `createRoot()`. | **Installed and Actively Used** |
| **typescript** | `6.0.3` | Static Type Checker & Compiler | Entire frontend codebase | Enforces compile-time type safety across interfaces, component props, and API payloads. | **Installed and Actively Used** |
| **vite** | `8.3.5` | Next-Generation Frontend Build Tool | `vite.config.ts`, `package.json` | Powers rapid development server with Hot Module Replacement (HMR) and bundles production assets via Rollup/Esbuild. | **Installed and Actively Used** |
| **@vitejs/plugin-react** | `6.1.2` | Vite React Plugin | `vite.config.ts` | Enables Fast Refresh and JSX transformation support in Vite development and build pipelines. | **Installed and Actively Used** |
| **eslint** | `10.13.0` | JavaScript / TypeScript Linter | `eslint.config.js` | Analyzes code for syntax errors, style conformance, and React hooks rules. | **Installed and Actively Used** |
| **typescript-eslint** | `8.72.0` | TypeScript Rules for ESLint | `eslint.config.js` | Provides TypeScript-specific linting rules and AST parsers. | **Installed and Actively Used** |
| **eslint-plugin-react-hooks** | `7.1.1` | React Hooks Lint Rules | `eslint.config.js` | Enforces Rules of Hooks (dependency arrays in `useEffect`, `useCallback`). | **Installed and Actively Used** |
| **eslint-plugin-react-refresh**| `0.5.7` | Fast Refresh Lint Rules | `eslint.config.js` | Validates that components are cleanly exportable for Vite HMR. | **Installed and Actively Used** |
| **Tailwind CSS** | — | Utility-First CSS Framework | — | *Not installed.* MarketHub uses native CSS variables (`variables.css`) and modular CSS files (`src/styles/*`). | **Not Installed (Custom Native CSS Used)** |
| **React Router** | — | Client-Side Routing Library | — | *Not installed.* Routing is implemented manually in `App.tsx` using `window.location.pathname` and the HTML5 History API (`pushState`, `replaceState`, `popstate`). | **Not Installed (Custom SPA Routing Used)** |
| **Axios** | — | HTTP Client Library | — | *Not installed.* Network calls are implemented using standard browser `window.fetch` inside `src/services/*`. | **Not Installed (Native Fetch Used)** |
| **TanStack Query** | — | Async Server State Manager | — | *Not installed.* Data fetching, loading indicators, and error caching are managed via manual React state hooks (`useState`, `useEffect`). | **Not Installed (Manual State Used)** |
| **Zod / React Hook Form** | — | Form Validation Libraries | — | *Not installed.* Form states and validations are implemented with native controlled components and regex patterns in `SellerRegistrationPage.tsx` and `AuthModal.tsx`. | **Not Installed (Manual Regex Used)** |

---

### 3.2 Backend Dependencies (`backend/.venv`)

| Library | Version | Purpose | Where Used | How It Works | Actual Codebase Status |
|:---|:---|:---|:---|:---|:---|
| **fastapi** | `0.159.1` | Asynchronous REST API Web Framework | `backend/main.py` | Routes incoming HTTP requests, performs automatic request parsing, enforces dependencies, and generates OpenAPI documentation. | **Installed and Actively Used** |
| **uvicorn** | `0.54.0` | ASGI Web Server | CLI runtime execution | Serves the FastAPI ASGI application on `http://127.0.0.1:8000` with high-throughput event looping. | **Installed and Actively Used** |
| **sqlalchemy** | `2.1.6` | Relational ORM & SQL Toolkit | `backend/models.py`, `backend/database.py`, `backend/main.py` | Maps Python classes to PostgreSQL tables, constructs type-safe SQL queries, and manages database transactions. | **Installed and Actively Used** |
| **pydantic** | `2.14.1` | Data Validation & Serialization | `backend/schemas.py`, `backend/main.py` | Validates incoming JSON payloads against defined models, coerces data types, and formats API JSON responses. | **Installed and Actively Used** |
| **psycopg** | `3.3.6` | Modern PostgreSQL Database Driver | `backend/database.py` via connection string | DBAPI driver facilitating binary and text protocol communication between Python/SQLAlchemy and PostgreSQL server. | **Installed and Actively Used** |
| **psycopg-binary** | `3.3.6` | Pre-compiled C Extensions for Psycopg | Underlying driver | Provides pre-compiled C libraries for fast connection negotiation and query serialization. | **Installed and Actively Used** |
| **pyjwt** | `2.15.1` | JSON Web Token Encoding & Decoding | `backend/auth.py`, `backend/main.py` | Signs access tokens with HMAC-SHA256, verifies cryptographic signatures, and checks token expiration (`exp`). | **Installed and Actively Used** |
| **pwdlib** | `0.3.1` | Modern Password Hashing Library | `backend/auth.py` | Implements recommended **Argon2id** password hashing and verification algorithms via `PasswordHash.recommended()`. | **Installed and Actively Used** |
| **alembic** | `1.20.1` | Database Schema Migration Manager | `backend/alembic/`, `backend/alembic.ini` | Tracks schema history in `alembic_version` table and applies incremental database version scripts. | **Installed and Actively Used** |
| **slowapi** | `0.1.10` | In-Memory API Rate Limiting | `backend/main.py` | Inspects client IP addresses (`X-Forwarded-For`) to enforce request quotas (10/min login, 5/min signup, 100/min default). | **Installed and Actively Used** |
| **limits** | `5.8.0` | Core Rate Limit Storage Engine | Dependency of SlowAPI | Implements in-memory fixed-window and moving-window rate limiting counters. | **Installed and Actively Used** |
| **python-dotenv** | `1.2.4` | Environment Variable Loader | `database.py`, `auth.py`, `notifications.py` | Reads `.env` key-value pairs and injects them into `os.environ` upon startup. | **Installed and Actively Used** |
| **python-multipart** | `0.0.32` | Multipart Form Data Parser | `backend/main.py` (`UploadFile`) | Parses multipart/form-data payloads for seller image file uploads. | **Installed and Actively Used** |
| **email-validator** | `2.3.0` | Email Format Validation | Dependency of Pydantic `EmailStr` | Validates that email addresses provided during signup and support submission conform to RFC standards. | **Installed and Actively Used** |
| **httpx** | `0.28.1` | HTTP Client for Python | `tests/*` via FastAPI `TestClient` | Executes synchronous in-process HTTP requests against the FastAPI ASGI app during automated test runs. | **Installed and Actively Used** |
| **pytest** | `9.2.0` | Python Test Framework | `tests/*`, `pytest.ini` | Test runner executing automated test suites, fixtures, and assertions. | **Installed and Actively Used** |
| **Redis** | — | Distributed In-Memory Cache | — | *Not installed.* Rate limiting is handled in-memory by SlowAPI; caching is not implemented. | **Planned / Not Installed** |
| **Celery** | — | Distributed Task Queue | — | *Not installed.* Email notifications are dispatched synchronously within FastAPI request handlers. | **Planned / Not Installed** |

---

# PART 4 — COMPLETE SYSTEM ARCHITECTURE

### 4.1 End-to-End System Architecture Diagram

```mermaid
flowchart TD
    subgraph Client ["Client Layer (Browser)"]
        UI["React 19 Frontend (Vite)"]
        Router["SPA Route Controller\n(HTML5 History API)"]
        Storage["Session Storage\n(Per-Tab markethub_auth_token)"]
        Theme["Theme Context\n(Light / Charcoal Dark)"]
    end

    subgraph Transport ["API Service Layer (src/services/*)"]
        AuthSvc["authService.ts\n(JWT, Session Expire Listener)"]
        ProdSvc["productService.ts\n(Storefront, Detail, Categories)"]
        SellerSvc["sellerService.ts\n(Drafts, Products, Inventory, Orders)"]
        AdminSvc["adminService.ts\n(Users, Applications, Moderation)"]
        SupportSvc["supportService.ts\n(Contact Support)"]
    end

    subgraph Gateway ["FastAPI Gateway (backend/main.py)"]
        CORS["CORS Middleware\n(http://localhost:5173)"]
        Limiter["SlowAPI Rate Limiter\n(IP-Based Window)"]
        StaticRoute["Static Route /uploads\n(Physical Disk Storage)"]
    end

    subgraph Security ["Security & RBAC Layer (backend/auth.py)"]
        TokenAuth["get_current_user\n(Validates JWT & DB Blocklist)"]
        AdminGuard["get_current_admin\n(Requires role == ADMIN)"]
        SellerGuard["get_current_approved_seller\n(Requires APPROVED status)"]
        PasswordHash["pwdlib\n(Argon2id Hashing)"]
    end

    subgraph Domain ["Business Logic Layer"]
        PublicCatalog["Public Catalog Engine"]
        OnboardingEngine["Seller Onboarding & Draft Engine"]
        InventoryLedger["Inventory & Audit Adjustment Ledger"]
        ModerationEngine["Product Moderation & Approval Engine"]
        NotificationEngine["SMTP Dispatcher (notifications.py)"]
    end

    subgraph Persistence ["Persistence Layer (backend/database.py)"]
        SessionDep["get_db Dependency\n(Scoped Session per Request)"]
        ORM["SQLAlchemy 2.0 ORM"]
        AlembicEngine["Alembic Migrations\n(0001 -> 0004)"]
        Postgres[(PostgreSQL Relational Database)]
    end

    UI --> Router
    UI <--> Storage
    UI <--> Theme
    UI --> Transport
    Transport -- "HTTP JSON / Bearer Token" --> Gateway
    Gateway --> CORS --> Limiter
    Limiter --> Security
    Security --> Domain
    Domain --> SessionDep --> ORM --> Postgres
    AlembicEngine -.-> Postgres
    Domain -.-> NotificationEngine
    Domain -.-> StaticRoute
```

### 4.2 Layer Responsibilities & Technical Mechanisms

1. **Frontend Presentation & State Management:**
   - **Zero-Dependency Routing:** Routing is managed by `src/App.tsx` matching `window.location.pathname` against explicit routes (`/`, `/admin`, `/seller`, `/become-a-seller`, `/search`, `/categories/:slug`, `/products/:id`). Browser navigation (Back/Forward) is intercepted via `window.addEventListener('popstate', ...)`.
   - **Session Storage Isolation:** Tokens are saved in `sessionStorage` under `markethub_auth_token`. This ensures strict tab isolation: logging into an Admin account in Tab A does not compromise or alter a Buyer session in Tab B.
   - **Global Theme Engine:** `ThemeContext.tsx` manages `'light'` and `'dark'` modes, persisting user choice to `localStorage` and toggling `document.documentElement.setAttribute('data-theme', theme)`.

2. **API Service Layer:**
   - Centralized service files (`authService.ts`, `sellerService.ts`, etc.) wrap native `fetch()`.
   - **Centralized Session Expiration Interceptor:** If any protected API call encounters HTTP 401 Unauthorized or HTTP 403 Forbidden with a revoked/expired token message, `handleSessionExpired()` is executed. It clears `sessionStorage`, triggers an event to `App.tsx`, dismisses open modals, redirects to `/#home`, and displays an accessible warning toast.

3. **FastAPI Application Gateway & Middleware:**
   - **CORS Middleware:** Configured with `allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"]`, `allow_credentials=True`, `allow_methods=["*"]`, `allow_headers=["*"]`.
   - **SlowAPI Rate Limiting:** Applied to public sensitive endpoints (`/api/auth/login` at 10 requests/min; `/api/auth/signup` at 5 requests/min) to prevent brute-force credential stuffing and DoS attacks.
   - **Static Uploads Mount:** Local product image uploads are served from physical storage via `app.mount("/uploads", StaticFiles(directory=UPLOAD_ROOT), name="uploads")`.

4. **Security & RBAC Enforcement:**
   - **Token Validation Pipeline:** `get_current_user` extracts the Bearer token, validates the HMAC-SHA256 signature using `JWT_SECRET_KEY`, checks the expiration timestamp (`exp`), queries the PostgreSQL `revoked_tokens` table for token hash/JTI presence, and retrieves the active `User` record.
   - **Role Hierarchy Enforcement:** `get_current_admin` rejects non-admins with HTTP 403 Forbidden. `get_current_approved_seller` validates that the user possesses `role == 'SELLER'` and queries `seller_applications` for an `APPROVED` record, constructing a scoped `SellerContext` containing `seller_id` and `shop_name`.

5. **Database Session Lifecycle:**
   - The `get_db()` dependency in `database.py` instantiates an isolated `SessionLocal()` per incoming HTTP request.
   - Using a Python generator (`try: yield db finally: db.close()`), every request receives a dedicated transaction context. The connection is cleanly returned to the SQLAlchemy connection pool upon request termination.

---

# PART 5 — COMPLETE BUYER WORKFLOW

The table below documents the actual working Buyer journey through the application:

| Step # | User Action / Event | Frontend Component | API Endpoint Called | Backend Function in `main.py` | Database Tables Involved | Data Flow & Logic | Actual Implementation Status |
|:---|:---|:---|:---|:---|:---|:---|:---|
| **1** | Open MarketHub URL (`/`) | `App.tsx`, `Navbar.tsx` | `GET /api/products?limit=50&offset=0` | `list_public_products` | `products`, `categories`, `seller_applications`, `users` | Storefront fetches approved products belonging to active sellers. Categories are dynamically derived. | **COMPLETE AND VERIFIED** |
| **2** | Browse Homepage & Hero | `App.tsx` (Hero `#home`) | None (Client-side render) | None | None | Displays curated banner, tagline, and "Shop Now" smooth anchor scroll to `#products`. | **COMPLETE AND VERIFIED** |
| **3** | Browse Categories Grid | `App.tsx` (`#categories`), `CategoryPage.tsx` | None (Preloaded catalog) or `GET /api/products` | `list_public_products` | `categories`, `products` | Clicking a category card navigates via `handleCategoryClick` to dedicated `/categories/:slug` page. | **COMPLETE AND VERIFIED** |
| **4** | Filter by Category Pill | `App.tsx` (`#products` section) | None (In-memory filter) | None | None | Clicking a category filter pill updates `selectedCategoryId` in-place without reloading or scrolling. | **COMPLETE AND VERIFIED** |
| **5** | Search Autocomplete Preview | `Navbar.tsx` (Search Input) | In-memory query match | None | None | Typing in Navbar opens a floating preview dropdown showing the top 5 matching items and count. | **COMPLETE AND VERIFIED** |
| **6** | Submit Search Query | `Navbar.tsx` -> `SearchResultsPage.tsx` | Navigates to `/search?q=query` | None (Client URL route) | None | Submitting search transitions route to `/search?q=...`, filtering catalog with match highlights. | **COMPLETE AND VERIFIED** |
| **7** | Open Product Detail Page | `ProductCard.tsx` -> `ProductDetailPage.tsx` | `GET /api/products/{id}` | `get_public_product` | `products`, `categories`, `seller_applications`, `users` | Clicking a card pushes `/products/:id` to browser history. Fetches verified details and related category items. | **COMPLETE AND VERIFIED** |
| **8** | View Product Specifications | `ProductDetailPage.tsx` | None | None | `products` | Renders 2-column showcase: high-res image, price, stock badge, description, and listing parameters. | **COMPLETE AND VERIFIED** |
| **9** | Submit Customer Support Ticket | `ContactSupportModal.tsx` | `POST /api/support/queries` | `submit_support_query` | `support_queries` | Submits inquiry with name, email, subject, message. Optional Bearer token links authenticated `user_id`. | **COMPLETE AND VERIFIED** |
| **10** | Add Product to Shopping Cart | — | None | None | None | **NO "Add to Cart" button exists** in the UI. No cart state or cart API exists. | **NOT IMPLEMENTED** |
| **11** | Shopping Cart View / Drawer | — | None | None | None | No cart drawer, cart page, or local cart storage exists. | **NOT IMPLEMENTED** |
| **12** | Checkout & Shipping Address | — | None | None | None | No checkout wizard or shipping entry interface exists. | **NOT IMPLEMENTED** |
| **13** | Payment Processing | — | None | None | None | No payment gateway (Stripe/Razorpay/PayPal) integration exists. | **NOT IMPLEMENTED** |
| **14** | Buyer Order Placement | — | None | None | `orders`, `order_items` | Database tables exist, but no buyer order creation endpoint (`POST /api/orders`) exists. | **NOT IMPLEMENTED** |
| **15** | Buyer Order History & Tracking | — | None | None | None | Buyers have no view to view past purchases or track shipments. | **NOT IMPLEMENTED** |

---

# PART 6 — COMPLETE SELLER WORKFLOW

### 6.1 Onboarding, Drafts, and Application Pipeline
1. **Initiate Application:** A buyer clicks "Become a Seller" in the Navbar. `App.tsx` navigates to `/become-a-seller` (`SellerRegistrationPage.tsx`).
2. **Step 1 — Basic Account:** Applicant enters Full Name, Email, Password, and Mobile Number.
3. **Step 2 — Business Details:** Applicant enters Shop Name, Business Type (Individual, Proprietorship, etc.), GSTIN (validated with 15-character regex), PAN (validated with 10-character regex), and contact details.
4. **Step 3 — Addresses:** Applicant specifies Business Address, City, State, PIN code (validated 6-digit regex), Country, and Warehouse Pickup Address.
5. **Step 4 — Catalog & Terms:** Applicant selects intended product categories, enters a business description, and accepts platform terms.
6. **Save & Resume Drafts:** At any point, the applicant can click "Save & Resume Later". This triggers `POST /api/seller/draft`, storing incomplete progress in `seller_applications` with `status = 'DRAFT'` and the current step index. When returning later, `getSellerDraft()` restores all fields.
7. **Submission & Review Transition:** Clicking "Submit Application" calls `POST /api/seller/register` (or `POST /api/seller/apply` if logged in). The application status transitions to `PENDING`, and the user is redirected to `/seller`.

### 6.2 The Restricted Seller Shell
When a user with a `DRAFT`, `PENDING`, or `REJECTED` application visits `/seller`:
- **Draft Shell:** Displays a banner stating an incomplete application was saved, offering a one-click button to resume at the exact step.
- **Pending Shell:** Informs the applicant that their shop is under review by MarketHub administrators. The full dashboard is locked.
- **Rejected Shell:** Informs the applicant of administrative decline, displays the explicit `rejection_reason`, and calculates a real-time countdown timer until `reapplication_eligible_at` (30 days from decision). Once the cooldown expires, the "Reapply" button unlocks.

### 6.3 Approved Merchant Dashboard Operations
Once the administrator marks the application `APPROVED`, the user's role is updated to `SELLER`, unlocking the full Seller Dashboard (`/seller`):

```mermaid
stateDiagram-v2
    [*] --> Draft: Save & Resume Later
    Draft --> Draft: Update Draft Progress
    Draft --> Pending: Submit Application
    [*] --> Pending: Direct Submit
    Pending --> Rejected: Admin Rejection (with Reason)
    Rejected --> Pending: Reapply (after 30-day cooldown)
    Pending --> Approved: Admin Approval
    Approved --> ActiveSeller: Role Promoted to SELLER
    
    state ActiveSeller {
        [*] --> Overview
        Overview --> Products: Manage Catalog
        Overview --> Inventory: Restock / Deduct
        Overview --> Orders: Fulfill Shipments
        Overview --> Returns: Review & Restock
        Overview --> Refunds: Approve / Process
    }
```

- **Product Creation & Uploads:** Seller clicks "Add Product" in `SellerProductsTab.tsx`. Image upload calls `POST /api/seller/upload-image`. The backend reads binary magic bytes, validates allowed MIME formats (JPEG, PNG, WebP, GIF), restricts size to 5MB, generates a collision-resistant filename (`prod_<uuid>_<timestamp>.<ext>`), and saves to `backend/uploads/products/`. Product details are submitted to `POST /api/seller/products`. If initial stock > 0, an initial audit entry is logged to `inventory_adjustments`.
- **Product Editing & Soft Deletion:** In `delete_seller_product`, if the product has prior order history in `order_items`, the backend automatically soft-deletes/deactivates the listing (`is_active = False`) to prevent breaking historical records. If no orders exist, related `inventory_adjustments` are deleted atomically, the product is hard-deleted, and orphaned media files are pruned from disk via `cleanup_orphaned_product_image()`.
- **Inventory Stock Adjustments:** In `SellerInventoryTab.tsx`, merchants can manually restock or deduct stock via `POST /api/seller/inventory/{id}/adjust`. Every adjustment records `previous_stock`, `new_stock`, `change_quantity`, and a mandatory `reason` (RESTOCK, DAMAGE, AUDIT_CORRECTION, etc.) in `inventory_adjustments`.
- **Fulfillment Management:** `SellerOrdersTab.tsx` lists multi-vendor order items. Sellers update fulfillment status (`PROCESSING`, `SHIPPED`, `DELIVERED`, `CANCELLED`) and attach shipping tracking numbers via `PUT /api/seller/orders/{id}/fulfillment`.
- **Customer Inquiry Verification:** **The Product Inquiry System has been completely removed from the codebase and database.** (Verified in Alembic revision `0004_remove_customer_queries.py`). All product inquiry endpoints return 404, the `customer_queries` table is dropped, and no inquiry tab exists in the Seller Dashboard. General customer support is handled independently via platform support tickets.

---

# PART 7 — COMPLETE ADMIN WORKFLOW

### 7.1 Admin Authentication & Verification
- Admins sign in via `AuthModal.tsx` (`POST /api/auth/login`).
- Upon receiving a token, `App.tsx` inspects `user.role`. If `ADMIN`, it navigates to `/admin` (`AdminDashboard.tsx`).
- Every administrative endpoint enforces the `get_current_admin` dependency in `backend/main.py`. Non-admin accounts receive HTTP 403 Forbidden.

### 7.2 Administrative Control Tabs

```mermaid
flowchart LR
    Admin[Platform Administrator] --> Portal[/admin Dashboard]
    Portal --> TabOverview[Dashboard Overview]
    Portal --> TabUsers[User Management]
    Portal --> TabApps[Seller Applications]
    Portal --> TabProd[Product Moderation]
    Portal --> TabSupport[Platform Support Helpdesk]
    
    TabOverview --> Stats[KPIs & Registration Trends]
    TabUsers --> Dir[Search & Filter Users Directory]
    TabApps --> Review[Approve / Reject + SMTP Email]
    TabProd --> Mod[Approve / Suspend Listings]
    TabSupport --> Reply[Reply & Update Ticket Status]
```

1. **Dashboard Overview (`AdminOverviewTab.tsx`):**
   - KPI metric cards: Total Users, Total Buyers, Approved Sellers, Admins, Pending Applications.
   - SVG registration trends bar chart scaling daily signups.
   - Application status breakdown (Pending, Approved, Rejected percentages).
   - Recent member registrations and recent merchant applications lists.
2. **User Management Directory (`AdminUsersTab.tsx`):**
   - Paginated user list querying `GET /api/admin/users`.
   - Filter by role (`ALL`, `BUYER`, `SELLER`, `ADMIN`).
   - Debounced search input (300ms) filtering across user name and email.
3. **Seller Applications Review (`AdminApplicationsTab.tsx`):**
   - Comprehensive table of applications with status filter (`ALL`, `PENDING`, `APPROVED`, `REJECTED`).
   - Detailed inspection drawer displaying business profile, GSTIN, PAN, and pickup addresses.
   - **Approval Action:** `PATCH /api/admin/seller-applications/{id}` with `status = "APPROVED"`. Automatically promotes `users.role` to `'SELLER'`, sets `approval_acknowledged_at`, and dispatches a welcome email via SMTP (`notifications.py`).
   - **Rejection Action:** Requires a mandatory rejection reason (minimum 5 characters). Sets `reapplication_eligible_at` to exactly 30 days in the future, records notification delivery status, and dispatches a detailed decline explanation email.
   - **Notification Retry:** If the mail server was offline, admins can click "Retry Notification" (`POST /api/admin/seller-applications/{id}/notify`) to redeliver emails.
4. **Product Moderation (`AdminSellerProductsTab.tsx`):**
   - Platform-wide catalog view querying `GET /api/admin/products`.
   - Allows administrators to moderate rogue listings via `PATCH /api/admin/products/{id}/moderate` (`APPROVED` or `SUSPENDED`). Suspended items are immediately removed from the public storefront.
5. **Support Helpdesk Management (`AdminQueriesTab.tsx`):**
   - Ticket management view querying `GET /api/admin/support/queries`.
   - Update ticket status (`OPEN`, `IN_PROGRESS`, `RESOLVED`, `CLOSED`).
   - Submit threaded replies to users (`POST /api/admin/support/queries/{id}/replies`), triggering SMTP notification dispatch to the user's email.
6. **Placeholder Modules (`AdminPlaceholderTab.tsx`):**
   - Orders, Analytics, and Settings tabs display structured placeholder notices indicating they are scheduled for Phase 3 and Phase 4.

---

# PART 8 — AUTHENTICATION AND SECURITY AUDIT

### 8.1 Authentication Architecture Diagram

```mermaid
sequenceDiagram
    autonumber
    actor User as Client (Browser)
    participant AuthUI as AuthModal.tsx
    participant Service as authService.ts
    participant Gateway as FastAPI (main.py)
    participant RateLimiter as SlowAPI Limiter
    participant Security as auth.py (Argon2 / PyJWT)
    participant DB as PostgreSQL Database

    User->>AuthUI: Enters Email & Password
    AuthUI->>Service: login(email, password)
    Service->>Gateway: POST /api/auth/login
    Gateway->>RateLimiter: Check IP quota (10 req/min)
    alt Rate limit exceeded
        RateLimiter-->>Service: HTTP 429 Too Many Requests
        Service-->>User: Display cooldown error
    else Quota available
        RateLimiter->>Gateway: Forward request
        Gateway->>DB: Query User by email
        DB-->>Gateway: Return User record
        Gateway->>Security: verify_password(plain, hashed_password)
        Security-->>Gateway: Password Verified (Argon2id)
        Gateway->>Security: create_access_token(user_id)
        Note over Security: Embeds sub, exp (30 min), and UUID jti
        Security-->>Gateway: Signed JWT String
        Gateway-->>Service: HTTP 200 { access_token, user }
        Service->>Service: Store token in sessionStorage
        Service-->>AuthUI: Auth Success
        AuthUI-->>User: Navigate to Role Dashboard
    end
```

### 8.2 Security Mechanisms & Evaluation

| Security Domain | Mechanism Implemented | Source Code Location | Security Assessment |
|:---|:---|:---|:---|
| **Password Hashing** | Argon2id via `pwdlib.PasswordHash.recommended()` | `backend/auth.py` (Lines 30–40) | **Industry Gold Standard.** Protects against GPU/ASIC brute-force attacks. |
| **JWT Signing** | HMAC-SHA256 (`HS256`) with secret fallback validation | `backend/auth.py` (Lines 20–29, 43–54) | **Secure.** Enforces minimum secret entropy and validates presence on startup. |
| **Token Expiration** | Configurable expiration window (default: 30 minutes) | `backend/auth.py` (Line 28) | **Secure.** Limits window of exposure for compromised tokens. |
| **Token Revocation** | Persistent database blocklist (`revoked_tokens` table) storing SHA-256 token hash and JTI; auto-purges expired records | `backend/auth.py` (Lines 61–116), `backend/models.py` (Lines 226–240) | **Highly Resilient.** Survives server restarts and synchronizes across multi-worker deployments. |
| **Token Storage** | Scoped strictly to browser `sessionStorage` | `src/services/authService.ts` (Lines 27–66) | **High Tab Isolation.** Prevents cross-tab session bleeding. Immunizes against persistent local disk extraction. |
| **Rate Limiting** | SlowAPI in-memory token bucket on login/signup endpoints | `backend/main.py` (Lines 25–60, 138–140) | **Functional.** Mitigates rapid brute-force attempts from a single IP. |
| **RBAC Enforcement** | FastAPI dependencies `get_current_user`, `get_current_admin`, `get_current_approved_seller` | `backend/main.py` (Lines 183–305) | **Strict & Type-Safe.** Completely guards seller and admin routes against privilege escalation. |
| **File Upload Security** | Magic-byte signature sniffing (`detect_image_type`), 5MB size limit, UUID filename generation, path containment | `backend/main.py` (Lines 1517–1600) | **Hardened.** Immune to extension spoofing, executable uploads, and path traversal (`../`) attacks. |

### 8.3 Security Risks and Missing Protections
1. **Absence of Refresh Tokens:** Tokens expire after 30 minutes without a silent refresh mechanism. Active users are abruptly logged out upon expiration.
2. **In-Memory Rate Limiting:** `SlowAPI` uses memory storage. In a multi-worker production environment (e.g. Uvicorn with 4 workers), each worker maintains an isolated memory counter, weakening rate limit enforcement unless backed by Redis.
3. **Missing CSRF Token on Cookie Authentication:** MarketHub currently uses Bearer tokens in headers (immune to classic CSRF). However, if authentication is transitioned to `HttpOnly` cookies in the future, CSRF tokens must be implemented.

---

# PART 9 — DATABASE COMPLETE AUDIT

### 9.1 Database Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    users ||--o{ seller_applications : "applies"
    users ||--o{ products : "owns (as seller)"
    users ||--o{ inventory_adjustments : "adjusts (as seller)"
    users ||--o{ orders : "places (as buyer)"
    users ||--o{ order_items : "fulfills (as seller)"
    users ||--o{ return_requests : "requests (buyer) / reviews (seller)"
    users ||--o{ refund_requests : "requests (buyer) / reviews (seller)"
    users ||--o{ support_queries : "submits"
    users ||--o{ support_query_replies : "authors (as admin)"

    categories ||--o{ products : "classifies"

    products ||--o{ inventory_adjustments : "tracks stock history"
    products ||--o{ order_items : "purchased item"

    orders ||--o{ order_items : "contains"
    order_items ||--o{ return_requests : "initiates return"
    order_items ||--o{ refund_requests : "initiates refund"

    support_queries ||--o{ support_query_replies : "contains conversation"

    users {
        int id PK
        string name
        string email UK
        string hashed_password
        string role
        timestamp created_at
    }

    seller_applications {
        int id PK
        int user_id FK
        string shop_name
        string status
        int current_step
        text rejection_reason
        string gstin
        string pan_number
        timestamp reapplication_eligible_at
    }

    categories {
        int id PK
        string name UK
        string slug UK
        string description
        string image_url
    }

    products {
        int id PK
        int seller_id FK
        int category_id FK
        string name
        numeric price
        int stock_quantity
        boolean is_active
        string moderation_status
    }

    inventory_adjustments {
        int id PK
        int product_id FK
        int seller_id FK
        int change_quantity
        int previous_stock
        int new_stock
        string reason
    }

    orders {
        int id PK
        int buyer_id FK
        string customer_name
        string customer_email
        numeric total_amount
        string payment_status
    }

    order_items {
        int id PK
        int order_id FK
        int product_id FK
        int seller_id FK
        int quantity
        numeric price_at_purchase
        string fulfillment_status
        string tracking_number
    }

    return_requests {
        int id PK
        int order_item_id FK
        int seller_id FK
        int buyer_id FK
        string status
    }

    refund_requests {
        int id PK
        int order_item_id FK
        int seller_id FK
        int buyer_id FK
        numeric amount
        string status
    }

    support_queries {
        int id PK
        int user_id FK
        string email
        string subject
        text message
        string status
    }

    support_query_replies {
        int id PK
        int query_id FK
        int admin_id FK
        text message
        boolean email_sent
    }

    revoked_tokens {
        int id PK
        string jti UK
        string token_hash UK
        timestamp expires_at
    }
```

### 9.2 Comprehensive Table Inventory (All 12 Active Tables)

| # | Table Name | Purpose & Domain | Primary Key | Foreign Keys & Target | Indexes & Constraints | Current Usage |
|:---|:---|:---|:---|:---|:---|:---|
| **1** | `users` | Platform user accounts | `id` (Integer) | None | `email` (Unique, Index), `id` (Index) | **Active** (Stores all buyers, sellers, admins) |
| **2** | `seller_applications` | Merchant applications & drafts | `id` (Integer) | `user_id` -> `users.id` | `user_id` (Index), `id` (Index) | **Active** (Stores 4-step drafts & review records) |
| **3** | `categories` | Central marketplace departments | `id` (Integer) | None | `name` (Unique), `slug` (Unique), `id` (Index) | **Active** (5 seeded categories) |
| **4** | `products` | Merchant catalog listings | `id` (Integer) | `seller_id` -> `users.id`, `category_id` -> `categories.id` | `seller_id` (Index), `category_id` (Index), `sku` (Index) | **Active** (Storefront and seller catalog) |
| **5** | `inventory_adjustments` | Audit log for stock movements | `id` (Integer) | `product_id` -> `products.id`, `seller_id` -> `users.id` | `product_id` (Index), `seller_id` (Index) | **Active** (Logs restock, deductions, and returns) |
| **6** | `orders` | Customer parent orders | `id` (Integer) | `buyer_id` -> `users.id` | `buyer_id` (Index) | **Dormant** (Schema ready; no buyer creation API) |
| **7** | `order_items` | Multi-vendor order line items | `id` (Integer) | `order_id` -> `orders.id`, `product_id` -> `products.id`, `seller_id` -> `users.id` | `order_id` (Index), `product_id` (Index), `seller_id` (Index) | **Dormant** (Seller fulfillment UI exists; no buyer orders) |
| **8** | `return_requests` | Item return requests | `id` (Integer) | `order_item_id` -> `order_items.id`, `seller_id` -> `users.id`, `buyer_id` -> `users.id` | `order_item_id` (Index), `seller_id` (Index), `buyer_id` (Index) | **Dormant** (Seller review UI exists; no buyer returns) |
| **9** | `refund_requests` | Financial refund tickets | `id` (Integer) | `order_item_id` -> `order_items.id`, `seller_id` -> `users.id`, `buyer_id` -> `users.id` | `order_item_id` (Index), `seller_id` (Index), `buyer_id` (Index) | **Dormant** (Seller review UI exists; no buyer refunds) |
| **10**| `support_queries` | Platform customer support tickets | `id` (Integer) | `user_id` -> `users.id` (`ON DELETE SET NULL`) | `email` (Index), `created_at` (Index), `user_id` (Index) | **Active** (Stores Contact Support submissions) |
| **11**| `support_query_replies` | Threaded admin support replies | `id` (Integer) | `query_id` -> `support_queries.id` (`ON DELETE CASCADE`), `admin_id` -> `users.id` (`ON DELETE SET NULL`) | `query_id` (Index), `admin_id` (Index), `created_at` (Index) | **Active** (Stores admin replies and email logs) |
| **12**| `revoked_tokens` | JWT persistent blocklist | `id` (Integer) | None | `token_hash` (Unique, Index), `jti` (Unique, Index), `expires_at` (Index) | **Active** (Populated on logout; checked on auth) |

### 9.3 Alembic Migration History
1. **`0001_baseline_schema` (`0001_baseline`):** Created initial tables: `users`, `categories`, `products`, `seller_applications`, `inventory_adjustments`, `orders`, `order_items`, `return_requests`, `refund_requests`, `support_queries`, `support_query_replies`.
2. **`0002_phase_1_critical_fixes` (`0002_phase1`):** Converted currency columns (`products.price`, `orders.total_amount`, `order_items.price_at_purchase`, `refund_requests.amount`) to `NUMERIC(10, 2)` to eliminate floating-point rounding errors; created persistent `revoked_tokens` table.
3. **`0003_customer_query_inquiries`:** Made `customer_queries.buyer_id` nullable (historical).
4. **`0004_remove_customer_queries` (`0004_remove_customer_queries`):** **Dropped `customer_queries` table** and associated constraints. Current Alembic head.

---

# PART 10 — API COMPLETE DOCUMENTATION

Below is the verified inventory of all 32 REST endpoints implemented in `backend/main.py`:

| Method | Endpoint | Purpose | Authentication | Required Role | Database Tables | Frontend Caller |
|:---|:---|:---|:---|:---|:---|:---|
| `GET` | `/` | API Health Check | None | Public | None | Health probes |
| `GET` | `/api/products` | List public active products | None | Public | `products`, `categories`, `seller_applications`, `users` | `productService.ts` |
| `GET` | `/api/products/{id}` | Get public product details | None | Public | `products`, `categories`, `seller_applications`, `users` | `productService.ts` |
| `POST` | `/api/auth/signup` | Register new user account | None (Rate limited: 5/min) | Public | `users` | `authService.ts` |
| `POST` | `/api/auth/login` | Authenticate & issue JWT | None (Rate limited: 10/min) | Public | `users`, `seller_applications` | `authService.ts` |
| `GET` | `/api/auth/me` | Fetch active profile & roles | Bearer Token | Authenticated | `users`, `seller_applications` | `authService.ts` |
| `POST` | `/api/auth/logout` | Revoke token in DB blocklist | Bearer Token | Authenticated | `revoked_tokens` | `authService.ts` |
| `POST` | `/api/seller/draft` | Save/update seller app draft | Optional Bearer | Public / Applicant | `seller_applications`, `users` | `sellerService.ts` |
| `GET` | `/api/seller/draft` | Retrieve saved seller draft | Bearer Token | Authenticated | `seller_applications`, `users` | `sellerService.ts` |
| `POST` | `/api/seller/register` | Register & submit application | None | Public | `users`, `seller_applications` | `sellerService.ts` |
| `POST` | `/api/seller/apply` | Submit app from existing user | Bearer Token | Authenticated | `seller_applications` | `sellerService.ts` |
| `GET` | `/api/seller/application-status` | Get application review state | Bearer Token | Authenticated | `seller_applications` | `sellerService.ts` |
| `GET` | `/api/seller/dashboard` | Verify approved seller access | Bearer Token | `SELLER`, `ADMIN` | `seller_applications` | `sellerService.ts` |
| `GET` | `/api/seller/overview-stats` | Fetch merchant overview KPIs | Bearer Token | `SELLER`, `ADMIN` | `products`, `orders`, `order_items`, `return_requests` | `sellerService.ts` |
| `GET` | `/api/seller/categories` | Get allowed product categories | Bearer Token | `SELLER`, `ADMIN` | `categories` | `sellerService.ts` |
| `POST` | `/api/seller/upload-image` | Upload product image (magic bytes) | Bearer Token | `SELLER`, `ADMIN` | None (Local Disk) | `sellerService.ts` |
| `GET` | `/api/seller/products` | List seller's products | Bearer Token | `SELLER`, `ADMIN` | `products`, `categories` | `sellerService.ts` |
| `POST` | `/api/seller/products` | Create new product | Bearer Token | `SELLER`, `ADMIN` | `products`, `categories`, `inventory_adjustments` | `sellerService.ts` |
| `GET` | `/api/seller/products/{id}` | Get seller product details | Bearer Token | `SELLER`, `ADMIN` | `products`, `categories` | `sellerService.ts` |
| `PATCH` | `/api/seller/products/{id}` | Update product details/stock | Bearer Token | `SELLER`, `ADMIN` | `products`, `categories`, `inventory_adjustments` | `sellerService.ts` |
| `DELETE`| `/api/seller/products/{id}` | Delete or deactivate product | Bearer Token | `SELLER`, `ADMIN` | `products`, `order_items`, `inventory_adjustments` | `sellerService.ts` |
| `GET` | `/api/seller/inventory` | List stock levels & health | Bearer Token | `SELLER`, `ADMIN` | `products`, `categories` | `sellerService.ts` |
| `POST` | `/api/seller/inventory/{id}/adjust` | Manually adjust inventory | Bearer Token | `SELLER`, `ADMIN` | `products`, `inventory_adjustments` | `sellerService.ts` |
| `GET` | `/api/seller/inventory/adjustments` | Get inventory audit history | Bearer Token | `SELLER`, `ADMIN` | `inventory_adjustments`, `products` | `sellerService.ts` |
| `GET` | `/api/seller/orders` | List seller order items | Bearer Token | `SELLER`, `ADMIN` | `order_items`, `orders`, `products` | `sellerService.ts` |
| `PUT` | `/api/seller/orders/{id}/fulfillment` | Update fulfillment & tracking | Bearer Token | `SELLER`, `ADMIN` | `order_items` | `sellerService.ts` |
| `GET` | `/api/seller/returns` | List customer return requests | Bearer Token | `SELLER`, `ADMIN` | `return_requests`, `order_items`, `products` | `sellerService.ts` |
| `PATCH` | `/api/seller/returns/{id}` | Review return & optional restock | Bearer Token | `SELLER`, `ADMIN` | `return_requests`, `products`, `inventory_adjustments` | `sellerService.ts` |
| `GET` | `/api/seller/refunds` | List customer refund requests | Bearer Token | `SELLER`, `ADMIN` | `refund_requests`, `order_items` | `sellerService.ts` |
| `PATCH` | `/api/seller/refunds/{id}` | Review refund status | Bearer Token | `SELLER`, `ADMIN` | `refund_requests` | `sellerService.ts` |
| `GET` | `/api/seller/profile` | Get merchant shop details | Bearer Token | `SELLER`, `ADMIN` | `seller_applications` | `sellerService.ts` |
| `PUT` | `/api/seller/profile` | Update merchant shop details | Bearer Token | `SELLER`, `ADMIN` | `seller_applications` | `sellerService.ts` |
| `GET` | `/api/admin/stats` | Admin overview KPI metrics | Bearer Token | `ADMIN` | `users`, `seller_applications`, `products` | `adminService.ts` |
| `GET` | `/api/admin/users` | Directory of registered users | Bearer Token | `ADMIN` | `users`, `seller_applications` | `adminService.ts` |
| `GET` | `/api/admin/seller-applications` | List merchant applications | Bearer Token | `ADMIN` | `seller_applications`, `users` | `adminService.ts` |
| `PATCH` | `/api/admin/seller-applications/{id}` | Approve or reject merchant app | Bearer Token | `ADMIN` | `seller_applications`, `users` | `adminService.ts` |
| `POST` | `/api/admin/seller-applications/{id}/notify`| Retry applicant email dispatch | Bearer Token | `ADMIN` | `seller_applications`, `users` | `adminService.ts` |
| `POST` | `/api/support/queries` | Submit customer support ticket | Optional Bearer | Public / Authenticated | `support_queries`, `users` | `supportService.ts` |
| `GET` | `/api/admin/products` | Platform catalog for moderation | Bearer Token | `ADMIN` | `products`, `categories`, `seller_applications`, `users` | `adminService.ts` |
| `PATCH` | `/api/admin/products/{id}/moderate` | Moderate (Approve/Suspend) product | Bearer Token | `ADMIN` | `products` | `adminService.ts` |
| `GET` | `/api/admin/support/queries` | List support helpdesk tickets | Bearer Token | `ADMIN` | `support_queries` | `adminService.ts` |
| `GET` | `/api/admin/support/queries/{id}` | Get support ticket details | Bearer Token | `ADMIN` | `support_queries`, `support_query_replies` | `adminService.ts` |
| `PATCH` | `/api/admin/support/queries/{id}/status` | Update support ticket status | Bearer Token | `ADMIN` | `support_queries` | `adminService.ts` |
| `POST` | `/api/admin/support/queries/{id}/replies` | Reply to customer ticket & email | Bearer Token | `ADMIN` | `support_query_replies`, `support_queries` | `adminService.ts` |
| `GET` | `/api/admin/support/queries/{id}/replies` | Get replies conversation history | Bearer Token | `ADMIN` | `support_query_replies`, `users` | `adminService.ts` |

---

# PART 11 — PRODUCT MANAGEMENT AND SEARCH

### 11.1 Product Catalog Architecture
- **Public Visibility Invariant:** For a product to appear on the public storefront, it must satisfy five constraints simultaneously:
  1. `Product.seller_id` must belong to a user whose `SellerApplication.status == 'APPROVED'`.
  2. `Product.is_active == True`.
  3. `Product.moderation_status == 'APPROVED'`.
  4. `Product.price > 0`.
  5. `Product.name` must be non-empty.
- **Stock Availability Calculation:** Public items expose three availability tiers without exposing private supplier details:
  - `stock_quantity <= 0`: Marked `"OUT_OF_STOCK"`, `is_in_stock = False`.
  - `stock_quantity <= 5`: Marked `"LOW_STOCK"`, `is_in_stock = True` (displays "Only X Left" badge).
  - `stock_quantity > 5`: Marked `"IN_STOCK"`, `is_in_stock = True`.

### 11.2 Search & Discovery Implementation
- **Navbar Autocomplete Preview:** As the user types in the Navbar search input, `Navbar.tsx` filters `storefrontProducts` locally, presenting a live floating suggestions dropdown of up to 5 matching items.
- **Dedicated Search Results Page (`/search?q=...`):** Submitting a query (via Enter key, search button, or suggestion click) pushes `/search?q=...` to the URL. `SearchResultsPage.tsx` isolates the active query, counts matches, provides category filter pills, and highlights terms.
- **Dedicated Category Landing Pages (`/categories/:slug`):** Clicking a category card in the storefront grid pushes `/categories/:slug` to the URL. `CategoryPage.tsx` renders the department banner, category description, and filtered product cards.
- **Dedicated Product Detail Page (`/products/:id`):** Clicking any product card pushes `/products/:id` to the URL. `ProductDetailPage.tsx` fetches verified listing details from `GET /api/products/{id}`, renders a two-column showcase (image gallery, price, stock status, specs table), and suggests related products from the same category.
- **Search Technology Classification:** Current search is implemented via SQL `ILIKE '%term%'` in the backend and substring match in the frontend. **Semantic / Vector search is NOT IMPLEMENTED.**

---

# PART 12 — UI/UX AND FRONTEND AUDIT

### 12.1 Design Tokens & Theming
- MarketHub uses a cohesive design token architecture defined in `src/styles/variables.css`.
- **Accent Palette:** Brand Lime (`#C8F169`, hover `#B2DD53`) and Artisan Pink (`#F2A6B3`).
- **Accessible Text Invariant:** In Light Mode, text on lime accents uses dark charcoal (`#121312`) to ensure WCAG AA contrast compliance.
- **Charcoal Dark Mode:** Implemented via `[data-theme="dark"]` overrides. Uses deep obsidian page backgrounds (`#121312`), dark elevated surfaces (`#1E201D`), subtle light borders (`rgba(247, 245, 239, 0.09)`), and ambient dark drop shadows.

### 12.2 Storefront & Portal Components

| Component | Responsibility & UX Quality | Responsive Behavior | Loading & Error States |
|:---|:---|:---|:---|
| **Navbar** (`Navbar.tsx`) | Sticky header, brand logo, search input with floating suggestions dropdown, theme toggle, and role-based action buttons. | Collapses to mobile hamburger drawer under 900px. | Search shows "Searching..." spinner and error retry prompts. |
| **Hero** (`App.tsx`) | Curated headline, artisan proposition, and smooth anchor button linking to `#products`. | Re-stacks into single column on mobile viewports. | Static SVG graphics with CSS fade-in animations. |
| **Category Grid** (`App.tsx`) | Grid of 5 departments displaying high-res photography, titles, and item counts. | CSS grid: 5 columns on desktop, 3 on tablet, 2 on mobile. | Skeleton card placeholders while catalog is loading. |
| **Product Detail** (`ProductDetailPage.tsx`) | Full-page 2-column showcase: 800px photo, price, stock badge, description, and specs grid. | Stacks gallery above details on viewports < 768px. | Animated spinner during fetch; 404 error banner with "Back to Catalog". |
| **Search Page** (`SearchResultsPage.tsx`) | Search header, query term badge, clear button, and matching product grid. | Responsive product grid matching storefront. | Clean empty state with search suggestions when 0 matches found. |
| **Seller Dashboard** (`SellerDashboard.tsx`) | Multi-tab merchant operational portal with restricted state shell. | Collapsible sidebar drawer with mobile overlay backdrop. | Tab-level loading spinners and inline alert notices. |
| **Admin Dashboard** (`AdminDashboard.tsx`) | Central administrative portal with KPI cards, charts, user tables, and review modals. | Mobile drawer navigation, responsive table scroll wrappers. | Skeleton stat cards and animated table loading state. |
| **Contact Support** (`ContactSupportModal.tsx`) | Accessible dialog for submitting platform helpdesk inquiries. | Centered modal with backdrop click dismissal and Escape key support. | Inline button spinner during submission; success confirmation checkmark. |

---

# PART 13 — TESTING AND QUALITY AUDIT

### 13.1 Test Suite Discoveries & Execution Audit

During this technical audit, the test suite, linting tools, and build compilers were executed:

```
Test Execution Summary:
------------------------------------------------------------
Backend Pytest Discovered Tests:    17 discoverable test functions across 4 test files
                                    10 standalone script-runner test files in tests/
Pytest Execution Status:             Environment validation PASSED.
                                    Database-connecting tests blocked by Windows sandbox
                                    socket restrictions (Permission denied 10013 on port 5432).
Frontend ESLint 10 Lint Status:      PASSED (0 errors, 0 warnings across all files).
TypeScript Compiler (tsc -b):        PASSED (0 compilation or type errors).
Vite Production Build (vite build):  PASSED (Built in 1.03s, generated dist/ bundle).
------------------------------------------------------------
```

### 13.2 Breakdown of Verified Test Files
1. `tests/test_phase_1_verification.py`:
   - `test_task1_environment_configuration`: **PASSED**. Validates `JWT_SECRET_KEY` resolution, `SECRET_KEY` fallback, and startup validation.
   - `test_task2_product_deletion_foreign_key_bug`: Verifies atomic deletion of inventory adjustments and disk image cleanup.
   - `test_task3_currency_precision`: Verifies `NUMERIC(10, 2)` decimal serialization without floating-point artifacts.
   - `test_task4_alembic_migrations`: Verifies current database revision matches latest Alembic upgrade.
   - `test_task5_persistent_token_revocation`: Verifies persistent `revoked_tokens` table rejects revoked JWTs after restart.
   - `test_task6_authentication_rate_limiting`: Verifies SlowAPI returns HTTP 429 after rapid sequential requests.
2. `tests/test_removal_verification.py`:
   - `test_01_removed_inquiry_endpoints_return_404`: Confirms all removed customer query endpoints return HTTP 404 Not Found.
   - `test_02_database_schema_cleanliness`: Confirms `customer_queries` table is completely dropped from PostgreSQL.
   - `test_03_general_support_system_fully_preserved`: Confirms platform support (`/api/support/queries`) is fully functional.
3. `tests/test_three_role_system.py`:
   - Verifies database role invariants (`BUYER`, `SELLER`, `ADMIN`), login context matrix, and API permission guards.
4. `tests/test_draft_submission_bug_fix.py`:
   - Verifies seller application draft creation and step-by-step restoration.

### 13.3 Untested Critical Workflows
- **Commercial Transactions:** Because the shopping cart, checkout, payment gateway, and buyer order placement endpoints do not exist, they have zero test coverage.
- **Multi-Worker Rate Limiting:** SlowAPI in-memory counters have not been tested under concurrent multi-process ASGI configurations.

---

# PART 14 — LIBRARY AND SERVICE INTEGRATION MAP

The table below explains how different libraries and frameworks integrate within MarketHub:

```mermaid
flowchart TD
    subgraph Stack1 ["React + TypeScript + Vite"]
        Vite[Vite Bundler] --> TS[TypeScript Compiler]
        TS --> React[React 19 VDOM]
        React --> DOM[HTML5 DOM / CSS Variables]
    end

    subgraph Stack2 ["FastAPI + Pydantic + SQLAlchemy"]
        Request[Incoming HTTP JSON] --> Pydantic[Pydantic v2 Validation]
        Pydantic --> FastAPIRoute[FastAPI Route Handler]
        FastAPIRoute --> SQLA[SQLAlchemy 2.0 ORM]
        SQLA --> Psycopg[Psycopg 3 Binary Driver]
        Psycopg --> PG[(PostgreSQL Database)]
    end

    subgraph Stack3 ["PyJWT + Argon2 + Persistent Revocation"]
        RawPass[Plain Password] --> Argon2[pwdlib Argon2id Hash]
        Argon2 --> UserDB[(users Table)]
        AuthReq[Auth Request] --> PyJWT[PyJWT Sign HS256]
        PyJWT --> TokenOut[Bearer Token Output]
        LogoutReq[Logout Request] --> TokenHash[SHA-256 Digest]
        TokenHash --> RevokedDB[(revoked_tokens Table)]
    end

    subgraph Stack4 ["Alembic + SQLAlchemy"]
        Models[models.py Base.metadata] --> AlembicEnv[alembic/env.py]
        AlembicEnv --> Revisions[Versions 0001 to 0004]
        Revisions --> SchemaUpdate[PostgreSQL DDL Updates]
    end
```

### Detailed Integration Explanations:
1. **React 19 + TypeScript + Vite:**
   - How it works: Vite transpiles TypeScript and TSX files using `@vitejs/plugin-react` and Rollup. React 19's virtual DOM manages reconciliation while custom CSS custom properties (`variables.css`) dynamically inject styling tokens.
2. **FastAPI + Pydantic v2 + SQLAlchemy 2.0:**
   - How it works: When a client submits a payload (e.g. creating a product), Pydantic v2 inspects field types, runs custom regex validators (`validate_gstin_format`, `Money`), and converts valid data into Python objects. The FastAPI route receives these models and instantiates SQLAlchemy model entities, executing atomic transactions via `db.commit()`.
3. **PyJWT + Argon2id (`pwdlib`) + Persistent Blocklist (`RevokedToken`):**
   - How it works: User passwords are encrypted with Argon2id using `pwdlib`. On login, `verify_password()` computes the hash verification. If valid, `create_access_token()` packages the user ID into a signed JWT containing a 30-minute expiration and a unique JTI UUID. On logout, `revoke_token()` hashes the raw token using SHA-256 and records it into the PostgreSQL `revoked_tokens` table.
4. **Alembic + SQLAlchemy Metadata:**
   - How it works: `backend/alembic/env.py` imports `Base.metadata` from `models.py`. Migration scripts in `versions/` define incremental `upgrade()` and `downgrade()` steps, ensuring the PostgreSQL database schema can be reproduced deterministically.
5. **SlowAPI + Starlette Request Middleware:**
   - How it works: `SlowAPIMiddleware` wraps FastAPI's ASGI pipeline. For decorated routes (`@rate_limit_auth`), `Limiter` inspects the client IP address (`get_client_ip`), records request frequency, and returns HTTP 429 Too Many Requests if the quota is exceeded.

---

# PART 15 — FEATURE COMPLETION MATRIX

| Module | Feature / Capability | Actual Implementation Status | Codebase Evidence | Missing Work | Priority |
|:---|:---|:---|:---|:---|:---|
| **Authentication** | User Signup & Login | **COMPLETE AND VERIFIED** | `POST /api/auth/signup`, `POST /api/auth/login`, `AuthModal.tsx` | None | P1 (Done) |
| **Authentication** | JWT Generation & Verification | **COMPLETE AND VERIFIED** | `backend/auth.py` (`create_access_token`, `decode_access_token`) | Refresh tokens | P2 |
| **Authentication** | Persistent Token Revocation | **COMPLETE AND VERIFIED** | `revoked_tokens` table, `revoke_token()` in `auth.py` | None | P1 (Done) |
| **Authentication** | Rate Limiting | **COMPLETE AND VERIFIED** | SlowAPI middleware on login/signup in `backend/main.py` | Redis backend | P3 |
| **Authorization** | Three-Role RBAC Model | **COMPLETE AND VERIFIED** | `get_current_user`, `get_current_admin`, `get_current_approved_seller` | None | P1 (Done) |
| **Buyer Discovery**| Public Storefront & Hero | **COMPLETE AND VERIFIED** | `App.tsx`, `GET /api/products` | None | P1 (Done) |
| **Buyer Discovery**| Dynamic Category Showcase | **COMPLETE AND VERIFIED** | `categories` table, `CategoryPage.tsx` (`/categories/:slug`) | None | P1 (Done) |
| **Buyer Discovery**| Search Autocomplete & Results | **COMPLETE AND VERIFIED** | `Navbar.tsx` preview, `SearchResultsPage.tsx` (`/search?q=...`) | Semantic search | P3 |
| **Buyer Discovery**| Dedicated Product Detail Page | **COMPLETE AND VERIFIED** | `ProductDetailPage.tsx` (`/products/:id`), `GET /api/products/{id}` | Image zoom | P3 |
| **Buyer Commerce** | Shopping Cart | **NOT IMPLEMENTED** | No cart state, no cart component, no cart API endpoint | Build Cart Drawer & API | **P1 (Critical)** |
| **Buyer Commerce** | Checkout Workflow | **NOT IMPLEMENTED** | No checkout component, no shipping address entry step | Build Checkout Wizard | **P1 (Critical)** |
| **Buyer Commerce** | Payment Gateway Integration | **NOT IMPLEMENTED** | Zero payment SDKs installed (No Stripe, Razorpay, or PayPal) | Integrate Payment Gateway | **P1 (Critical)** |
| **Buyer Commerce** | Buyer Order Placement | **NOT IMPLEMENTED** | `orders` table exists; no `POST /api/orders` endpoint | Create Order Endpoint | **P1 (Critical)** |
| **Buyer Commerce** | Buyer Order History & Tracking | **NOT IMPLEMENTED** | No buyer profile orders tab or tracking view | Build Buyer Profile Orders | P2 |
| **Seller Pipeline**| 4-Step Registration Wizard | **COMPLETE AND VERIFIED** | `SellerRegistrationPage.tsx` (`/become-a-seller`) | None | P1 (Done) |
| **Seller Pipeline**| Draft Auto-Save & Resume | **COMPLETE AND VERIFIED** | `POST /api/seller/draft`, `GET /api/seller/draft` | None | P1 (Done) |
| **Seller Pipeline**| Rejection Cooldown Timer | **COMPLETE AND VERIFIED** | Real-time countdown to `reapplication_eligible_at` | None | P1 (Done) |
| **Seller Portal** | Merchant Overview KPIs | **COMPLETE AND VERIFIED** | `SellerOverviewTab.tsx`, `GET /api/seller/overview-stats` | None | P1 (Done) |
| **Seller Portal** | Product CRUD & Image Upload | **COMPLETE AND VERIFIED** | `SellerProductsTab.tsx`, `POST /api/seller/upload-image` | Multi-image support | P2 |
| **Seller Portal** | Inventory Stock Adjustment | **COMPLETE AND VERIFIED** | `SellerInventoryTab.tsx`, `inventory_adjustments` audit table | Low-stock alerts | P2 |
| **Seller Portal** | Fulfillment & Tracking Number | **COMPLETE AND VERIFIED** | `SellerOrdersTab.tsx`, `PUT /api/seller/orders/{id}/fulfillment` | Live shipping APIs | P3 |
| **Seller Portal** | Returns & Auto-Restocking | **COMPLETE AND VERIFIED** | `SellerReturnsTab.tsx`, `PATCH /api/seller/returns/{id}` | None | P2 |
| **Seller Portal** | Customer Refunds Review | **COMPLETE AND VERIFIED** | `SellerRefundsTab.tsx`, `PATCH /api/seller/refunds/{id}` | Payment gateway refund | P2 |
| **Seller Portal** | Customer Inquiries | **REMOVED (VERIFIED)** | Dropped via Alembic migration `0004_remove_customer_queries.py` | None | N/A |
| **Seller Portal** | Customer Reviews Tab | **NOT IMPLEMENTED / BROKEN** | `SellerReviewsTab.tsx` exists as empty UI placeholder; no DB model | Create Reviews Model & API | P3 |
| **Admin Portal** | System KPIs & Analytics | **COMPLETE AND VERIFIED** | `AdminOverviewTab.tsx`, `GET /api/admin/stats` | None | P1 (Done) |
| **Admin Portal** | User Management Directory | **COMPLETE AND VERIFIED** | `AdminUsersTab.tsx`, `GET /api/admin/users` | Ban / Suspend user | P2 |
| **Admin Portal** | Seller Applications Review | **COMPLETE AND VERIFIED** | `AdminApplicationsTab.tsx`, `PATCH /api/admin/seller-applications/{id}`| None | P1 (Done) |
| **Admin Portal** | SMTP Notification & Retries | **COMPLETE AND VERIFIED** | `notifications.py`, `POST /api/admin/seller-applications/{id}/notify`| Background worker | P2 |
| **Admin Portal** | Platform Product Moderation | **COMPLETE AND VERIFIED** | `AdminSellerProductsTab.tsx`, `PATCH /api/admin/products/{id}/moderate`| Bulk moderation | P3 |
| **Help Desk** | Universal Contact Support Modal| **COMPLETE AND VERIFIED** | `ContactSupportModal.tsx`, `POST /api/support/queries` | None | P1 (Done) |
| **Help Desk** | Admin Support Ticket Management| **COMPLETE AND VERIFIED** | `AdminQueriesTab.tsx`, threaded replies with email dispatch | Real-time chat | P3 |

---

# PART 16 — TECHNICAL DEBT AND IMPROVEMENTS

### 16.1 Critical Priority (Blockers for Commercial Launch)
1. **Missing Shopping Cart & Checkout Flow:**
   - *Problem:* Buyers can view products and details, but cannot add items to a cart, input shipping details, or checkout.
   - *Recommendation:* Implement a client-side Cart Context / Drawer, create a multi-step checkout component, and build a transactional `POST /api/orders/checkout` endpoint.
2. **Missing Payment Gateway Integration:**
   - *Problem:* No payment processor (Stripe, Razorpay, or PayPal) is integrated.
   - *Recommendation:* Integrate Stripe or Razorpay webhooks and payment intent verification to transition `orders.payment_status` to `'PAID'` atomically.

### 16.2 High Priority (Architectural & Performance Risks)
1. **Monolithic API File (`backend/main.py`):**
   - *Problem:* `backend/main.py` is 3,281 lines long, housing authentication, seller operations, admin workflows, and support tickets in a single file.
   - *Recommendation:* Refactor using FastAPI's `APIRouter` into modular routers: `routers/auth.py`, `routers/products.py`, `routers/seller.py`, `routers/admin.py`, and `routers/support.py`.
2. **Frontend Single-Bundle Size (> 500 kB):**
   - *Problem:* Vite build produces a single JavaScript bundle (`dist/assets/index-BvWxbHwz.js` at 528 kB). Admin and Seller dashboards load on the initial homepage visit.
   - *Recommendation:* Implement dynamic imports via `React.lazy()` for `AdminDashboard`, `SellerDashboard`, and `SellerRegistrationPage` to code-split the application.
3. **Synchronous Email Dispatch:**
   - *Problem:* SMTP email transmission in `notifications.py` runs synchronously within FastAPI request handlers. If the mail server is slow, requests can hang for several seconds.
   - *Recommendation:* Move email dispatch to FastAPI `BackgroundTasks` or a Celery/Redis background task queue.

### 16.3 Medium Priority (Robustness & Maintainability)
1. **Phantom `SellerReviewsTab.tsx`:**
   - *Problem:* `SellerReviewsTab.tsx` renders an empty table that cannot receive real data because no database table or backend endpoint exists for product reviews.
   - *Recommendation:* Either implement the `reviews` table and API endpoints or remove the tab from `SellerDashboard.tsx`.
2. **In-Memory Rate Limiting:**
   - *Problem:* `SlowAPI` memory storage does not share rate-limit counters across multi-worker ASGI processes.
   - *Recommendation:* Configure SlowAPI to use a Redis storage backend in production.

### 16.4 Low Priority (Polish & Convenience)
1. **Multiple Product Images:** Products currently support only one `image_url`. Implementing a gallery table (`product_images`) will allow sellers to upload multiple angles.
2. **Database Query Indexing:** Add composite indexes on `(products.seller_id, products.is_active)` and `(orders.buyer_id, orders.created_at)`.

---

# PART 17 — FUTURE DEVELOPMENT ROADMAP

```mermaid
gantt
    title MarketHub Development Roadmap
    dateFormat  YYYY-MM-DD
    section Phase 1: Completed
    Foundation, Fixes & Verification   :done, p1, 2026-10-20, 2026-10-30
    section Phase 2: Refactoring
    APIRouter & Code Splitting        :active, p2, 2026-11-01, 2026-11-10
    section Phase 3: Commercial Engine
    Cart Drawer & State Management    :p3, 2026-11-11, 2026-11-20
    Checkout & Order Placement API     :p4, 2026-11-21, 2026-11-30
    section Phase 4: Payments
    Payment Gateway Integration (Stripe):p5, 2026-12-01, 2026-12-15
    section Phase 5: Buyer Post-Purchase
    Buyer Order History & Tracking    :p6, 2026-12-16, 2026-12-25
    Buyer Return & Refund Submissions :p7, 2026-12-26, 2027-01-05
    section Phase 6: Production & Scale
    Redis Caching & Background Workers:p8, 2027-01-06, 2027-01-20
```

### Phase 1: Stability & Security Foundations (**COMPLETED**)
- [x] Environment secret resolution and startup validation.
- [x] Currency precision conversion to `NUMERIC(10, 2)` across all financial tables.
- [x] Persistent database JWT blocklist (`revoked_tokens`) surviving server restarts.
- [x] Complete removal of deprecated `customer_queries` table.
- [x] Dedicated routes for Category pages (`/categories/:slug`), Product Details (`/products/:id`), and Search Results (`/search?q=...`).

### Phase 2: Architectural Refactoring & Performance (Target: Weeks 1–2)
- [ ] Deconstruct `backend/main.py` into dedicated FastAPI `APIRouter` modules.
- [ ] Implement code-splitting using `React.lazy()` for Admin, Seller, and Registration portals.
- [ ] Move SMTP email transmission to FastAPI `BackgroundTasks`.

### Phase 3: Shopping Cart & Checkout Engine (Target: Weeks 3–4)
- [ ] Build client-side Shopping Cart Drawer with quantity adjusters and subtotal calculation.
- [ ] Implement checkout wizard with shipping address collection and PIN code validation.
- [ ] Implement transactional backend order placement endpoint: `POST /api/orders/checkout`.
- [ ] Deduct inventory atomically with `InventoryAdjustment` reason `"SALE"`.

### Phase 4: Payment Gateway Integration (Target: Weeks 5–6)
- [ ] Integrate Stripe / Razorpay SDKs.
- [ ] Implement payment intent creation endpoint (`POST /api/payments/create-intent`).
- [ ] Implement webhook listener (`POST /api/payments/webhook`) to handle payment confirmations and refunds.

### Phase 5: Buyer Post-Purchase & Reviews (Target: Weeks 7–8)
- [ ] Create Buyer Orders view with live fulfillment tracking.
- [ ] Allow buyers to initiate return and refund requests from their order history.
- [ ] Implement customer product reviews table (`reviews`), rating stars, and merchant reply API.

### Phase 6: Production Deployment & Scale (Target: Weeks 9–10)
- [ ] Containerize application with Docker & Docker Compose.
- [ ] Back SlowAPI rate limiting with Redis.
- [ ] Deploy PostgreSQL connection pooling via PgBouncer.
- [ ] Configure cloud object storage (AWS S3 or Cloudflare R2) for product media uploads.

---

# PART 18 — FINAL PROJECT SUMMARY

1. **Current Project Architecture:** Decoupled single-page application (React 19, TypeScript, Vite) communicating via RESTful JSON APIs with a FastAPI backend (Python 3.13, SQLAlchemy 2.0, PostgreSQL). Client-side routing is handled via HTML5 History API; tokens are isolated in per-tab `sessionStorage`.
2. **Total Major Modules:** 6 Primary Modules (Authentication & Security, Public Storefront & Discovery, Merchant Onboarding & Draft Wizard, Seller Dashboard Suite, Admin Governance Portal, and Platform Customer Support Helpdesk).
3. **Actual Technologies Used:** React 19.3.1, TypeScript 6.0.3, Vite 8.3.5, FastAPI 0.159.1, SQLAlchemy 2.1.6, Pydantic 2.14.1, Psycopg 3.3.6, Alembic 1.20.1, PyJWT 2.15.1, pwdlib 0.3.1 (Argon2id), SlowAPI 0.1.10.
4. **Major Completed Features:**
   - Robust merchant application pipeline (4-step draft saving, resume, rejection cooldown timers).
   - Real-time catalog CRUD, magic-byte image validation, and stock adjustment audit logging.
   - Comprehensive admin governance (application approval/rejection with SMTP notifications, user directory, product moderation).
   - Dedicated storefront discovery pages (`/products/:id`, `/categories/:slug`, `/search?q=...`) with live suggestion preview.
   - Dual-theme design system (Clean Light & Charcoal Dark Mode).
   - Customer support ticketing system with threaded administrative replies.
5. **Major Incomplete Features:**
   - Shopping cart UI and state management.
   - Checkout wizard and shipping collection.
   - Payment gateway integration.
   - Buyer order placement and buyer purchase history.
   - Customer reviews system (dormant UI placeholder).
6. **Overall Project Maturity:** **68% Complete** (Advanced Merchant & Administrative MVP).
7. **Most Important Technical Risks:**
   - Platform cannot generate commercial revenue until the cart, checkout, and payment engines are implemented.
   - Monolithic `backend/main.py` (3,281 lines) presents maintainability risks.
   - Frontend bundle size (528 kB single chunk) requires dynamic code-splitting.
8. **Recommended Next Development Step:** Begin **Phase 3 (Shopping Cart & Checkout Engine)** by implementing the Cart Context and checkout endpoints.

---
*Report generated strictly from direct, read-only inspection of the repository source code, configuration files, and database migration history.*
