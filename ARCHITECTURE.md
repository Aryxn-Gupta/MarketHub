# MarketHub — System Architecture & Codebase Guide

This document defines the architectural patterns, component structure, backend service boundaries, and data flow of MarketHub.

---

## 1. High-Level Architecture Overview

MarketHub is an editorial, multi-vendor e-commerce platform built on a clean decoupling of the React client, FastAPI REST service, PostgreSQL relational store, and Meilisearch search engine.

```mermaid
flowchart TD
    subgraph Client["Frontend Client (React 19 + TypeScript + Vite)"]
        UI["Storefront UI & Pages\n(Buyer, Seller, Admin)"]
        SVC["Frontend Services Layer\n(api, auth, cart, wishlist, products, orders, seller, admin)"]
        THEME["Theme Context\n(Light / Dark Mode tokens)"]
        UI --> SVC
        UI --> THEME
    end

    subgraph API["FastAPI REST Backend (Python 3.13)"]
        ROUTER["API Router & Endpoints\n(/api/auth, /api/products, /api/orders, /api/seller, /api/admin)"]
        AUTH_DEP["Security & RBAC\n(JWT Bearer, Argon2id, JTI Token Revocation)"]
        SEARCH_SVC["Search Service\n(Hybrid Vector + Keyword Search)"]
        OUTBOX["Search Sync Outbox Engine\n(Reliable Async Task Queue)"]
        ROUTER --> AUTH_DEP
        ROUTER --> SEARCH_SVC
        SEARCH_SVC --> OUTBOX
    end

    subgraph Storage["Persistence & Indexing Layer"]
        PG[("PostgreSQL Database\n(ACID Relational Engine)")]
        MEILI[("Meilisearch\n(Typo-Tolerant Search & Facets)")]
        EMBED[("Semantic Embeddings\n(Vector Representations)")]
    end

    SVC -->|REST over HTTP/JSON| ROUTER
    AUTH_DEP -->|SessionLocal Query| PG
    ROUTER -->|SQLAlchemy 2.0 ORM| PG
    SEARCH_SVC -->|Search Query & Filtering| MEILI
    SEARCH_SVC -->|Fallback & Intent Retrieval| PG
    OUTBOX -->|Idempotent Bulk Ingestion| MEILI
    OUTBOX -->|Vector Indexing| EMBED
```

---

## 2. Directory Structure & File Responsibilities

### Root Directory
```text
MarketHub/
├── backend/                  # FastAPI Python backend, models, and migrations
├── src/                      # React 19 + TypeScript client source code
├── tests/                    # Backend automated test suites & regression tests
├── public/                   # Static assets (favicons, manifest)
├── eslint.config.js          # ESLint flat configuration (Zero-warning standard)
├── index.html                # Single-page application root entrypoint
├── package.json              # Frontend npm dependencies and scripts
├── pytest.ini                # Pytest configuration and discovery paths
├── tsconfig.json             # TypeScript root project references
├── vite.config.ts            # Vite bundler configuration & React plugin
├── ARCHITECTURE.md           # This document
└── README.md                 # Project setup and running instructions
```

### Frontend Architecture (`src/`)

```text
src/
├── assets/                   # Static image and branding assets
├── components/               # Modular UI building blocks
│   ├── admin/                # Admin portal tabs, modals, tables, metrics
│   ├── buyer/                # Customer address management & order modals
│   ├── cart/                 # Slide-over cart drawer & real-time badge
│   ├── checkout/             # Multi-vendor checkout modal & COD validation
│   ├── common/               # Shared cross-cutting components (ThemeToggle)
│   ├── home/                 # Dynamic homepage sections (Hero, Featured, Trending, etc.)
│   ├── seller/               # Seller dashboard tabs, inventory, products, analytics
│   ├── store/                # Public boutique storefront components
│   ├── AuthModal.tsx         # Unified Buyer Sign-in & Registration modal
│   ├── Navbar.tsx            # Global sticky navbar with search autocomplete & theme switch
│   ├── ProductCard.tsx       # Standardized product display card (INR pricing, badges)
│   └── ProfileNotice.tsx     # Session notice banner
│
├── pages/                    # Dedicated full-page route views
│   ├── buyer/                # Buyer pages: CategoryPage, ProductDetailPage, SearchResultsPage, WishlistPage
│   ├── seller/               # Seller pages: SellerDashboardPage, SellerRegistrationPage
│   ├── store/                # Merchant public store: SellerStorePage
│   ├── admin/                # Platform administration: AdminDashboardPage
│   └── index.ts              # Clean page re-export index
│
├── constants/                # Global static configuration, routes, and auth keys
├── context/                  # React contexts (ThemeContext for light/dark switching)
├── services/                 # API service layer (pure async functions & single responsibilities)
│   ├── authService.ts        # Login, registration, token persistence, and profile verification
│   ├── cartService.ts        # Cart CRUD, quantity management, and 409-resilient sync
│   ├── wishlistService.ts    # Client & server wishlist synchronization
│   ├── productService.ts     # Public catalogue fetching, categories, and delivery serviceability
│   ├── orderService.ts       # Customer order retrieval, cancellation, returns & pickups
│   ├── sellerService.ts      # Merchant dashboard statistics, inventory, and order fulfillment
│   ├── adminService.ts       # Platform analytics, seller applications, moderation & settings
│   ├── homepageService.ts    # Database-driven homepage sections configuration
│   └── storeService.ts       # Public seller storefront catalog and boutique details
│
├── styles/                   # Centralized CSS design tokens and component stylesheets
│   ├── variables.css         # Semantic CSS variables for Light Mode and Dark Mode
│   ├── global.css            # Global resets, typography, and utility classes
│   └── components/           # Component-specific scoped styling sheets
│
├── types/                    # Strict TypeScript interfaces and domain schemas
│   ├── auth.ts               # User roles, tokens, and registration payloads
│   ├── product.ts            # Public products, categories, specifications, and inquiries
│   ├── order.ts              # Orders, multi-vendor line items, returns, pickups & refunds
│   ├── seller.ts             # Seller applications, drafts, metrics, and inventories
│   ├── admin.ts              # Admin KPIs, application reviews, and audit logs
│   └── homepage.ts           # Dynamic homepage sections, layouts, and product assignments
│
├── utils/                    # Shared utility functions (currency formatting in INR ₹)
├── App.tsx                   # Main SPA router, modal manager, and session orchestrator
└── main.tsx                  # React DOM createRoot entrypoint wrapped in ThemeProvider
```

### Backend Architecture (`backend/`)

```text
backend/
├── alembic/                  # Database migration system
│   ├── versions/             # Reversible migration scripts (0001 through 0014)
│   └── env.py                # Alembic runtime environment and database discovery
├── auth.py                   # Argon2id password hashing, JWT signing/decoding, and token revocation
├── database.py               # SQLAlchemy engine configuration, connection pooling, and get_db session
├── main.py                   # FastAPI application initialization, middleware, routes, and validation
├── meilisearch_client.py     # Meilisearch client singleton, index initialization, and settings
├── models.py                 # SQLAlchemy declarative models for all 23 database tables
├── notifications.py          # Notification tracking service
├── product_document.py       # Serializer transforming relational products into search documents
├── query_understanding.py    # Text normalization, lemmatization, and synonym resolution
├── requirements.txt          # Python dependency requirements
├── schemas.py                # Pydantic v2 validation models for requests and responses
├── search_service.py         # Multi-tiered search engine (Meilisearch + Semantic + PostgreSQL fallback)
├── search_sync.py            # Transactional outbox pattern for search index synchronization
├── search_sync_worker.py     # Background worker consuming outbox sync tasks
├── shipping_providers.py     # Logistics and courier provider abstractions
└── taxonomy.py               # E-commerce categorization hierarchies and synonym rules
```

---

## 3. Core Architectural Patterns

### 1. Multi-Vendor Order Fulfillment & Separation
- Each customer checkout creates a parent `Order` record and one or more `OrderItem` records.
- Each `OrderItem` is strictly isolated to its respective `seller_id`.
- Sellers only access order items belonging to their vendor account via `/api/seller/orders`.
- Inventory is deducted atomically upon order creation via `with_for_update()` row locking.
- If a product uses variants, inventory is deducted from `ProductVariant.stock_quantity` and the parent product's cumulative stock is synchronized.

### 2. Search Architecture & Fault Tolerance
1. **Tier 1 (Meilisearch)**: Sub-50ms typo-tolerant full-text search with live faceting by category, price, and availability.
2. **Tier 2 (Dense Semantic Search)**: Vector similarity using cosine distance over text embeddings.
3. **Tier 3 (PostgreSQL Fallback)**: Full relational SQL search with word-boundary matching and intent expansion, activated automatically when Meilisearch is offline or unreachable.

### 3. Transactional Outbox Pattern for Search Sync
- When products or inventory are modified, database transactions enqueue a `SearchSyncOutbox` task in the same ACID transaction.
- The `search_sync_worker` picks up pending outbox tasks, pushes updates to Meilisearch, and stamps completion.
- Guarantees zero data loss even during Meilisearch restarts or network partitions.

### 4. Role-Based Access Control (RBAC) & Session Isolation
- Three user roles: `BUYER`, `SELLER`, `ADMIN`.
- Tokens are statefully revocable via `revoked_tokens` table.
- Seller registration flows through a 4-state lifecycle (`DRAFT` → `PENDING` → `APPROVED` / `REJECTED`).
- Unapproved sellers operate inside a restricted shell and cannot sell products or bypass verification.

### 5. Centralized Theming (Light Mode / Dark Mode)
- Managed via `ThemeContext` storing selection in `localStorage['markethub_theme']`.
- Toggles `data-theme="dark"` or `data-theme="light"` on the root `<html>` element.
- 100% of surface, text, border, modal, table, and chart colors resolve through semantic CSS custom properties defined in `src/styles/variables.css`.
- High contrast, WCAG 2.1 AA compliant in both themes.

