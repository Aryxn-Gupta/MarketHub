# MarketHub — Multi-Vendor Marketplace

MarketHub is an editorial, full-stack, multi-vendor e-commerce web platform built with **React 19**, **TypeScript**, **FastAPI**, **PostgreSQL**, and **Meilisearch**. It connects conscious shoppers with independent boutique merchants, featuring real-time inventory management, transactional outbox search synchronization, robust role-based access control (Buyer, Seller, Admin), Indian Rupee (₹) localized pricing, and full Light & Dark mode support.

---

## Table of Contents

1. [Project Overview & Directory Structure](#1-project-overview--directory-structure)
2. [Technology Stack](#2-technology-stack)
3. [Environment Configuration](#3-environment-configuration)
4. [Database & Migrations (PostgreSQL + Alembic)](#4-database--migrations-postgresql--alembic)
5. [Search Engine (Meilisearch + PostgreSQL Fallback)](#5-search-engine-meilisearch--postgresql-fallback)
6. [Starting the Application](#6-starting-the-application)
7. [Running Tests & Quality Assurance](#7-running-tests--quality-assurance)
8. [Role-Based Access Control (RBAC)](#8-role-based-access-control-rbac)
9. [Indian Rupee (₹ / INR) Localization](#9-indian-rupee--inr-localization)
10. [Light Mode & Dark Mode Theming](#10-light-mode--dark-mode-theming)

---

## 1. Project Overview & Directory Structure

MarketHub is architected with a decoupled frontend and backend:

```text
MarketHub/
├── backend/                        # FastAPI REST API, SQLAlchemy ORM & Alembic
│   ├── alembic/                    # Database migrations (versions 0001 - 0014)
│   ├── auth.py                     # Argon2id password hashing & PyJWT token utilities
│   ├── create_admin.py             # Script to provision the default administrator
│   ├── database.py                 # SQLAlchemy engine, session maker & get_db dependency
│   ├── main.py                     # FastAPI REST API endpoints, schemas & handlers
│   ├── meilisearch_client.py       # Meilisearch client singleton & index setup
│   ├── models.py                   # Declarative database models (23 relational tables)
│   ├── product_document.py         # Product serialization for search indexing
│   ├── query_understanding.py      # Search intent, synonyms & NLP lemmatization
│   ├── requirements.txt            # Python backend dependencies
│   ├── schemas.py                  # Pydantic v2 validation and serialization schemas
│   ├── search_service.py           # Multi-tiered hybrid search engine
│   ├── search_sync.py              # Transactional outbox sync producer
│   └── search_sync_worker.py       # Outbox sync consumer worker
│
├── src/                            # React 19 Frontend
│   ├── components/                 # Modular, reusable UI components
│   │   ├── admin/                  # Admin portal tabs, KPIs, moderation modals
│   │   ├── buyer/                  # Customer order & address management modals
│   │   ├── cart/                   # Slide-over cart drawer & state synchronization
│   │   ├── checkout/               # Multi-vendor checkout modal & address selection
│   │   ├── common/                 # Cross-cutting UI components (ThemeToggle)
│   │   ├── home/                   # Dynamic homepage sections (Hero, Featured, etc.)
│   │   ├── seller/                 # Seller portal tabs, inventory, orders, analytics
│   │   ├── store/                  # Public merchant boutique storefront components
│   │   ├── AuthModal.tsx           # Unified Customer Sign-in & Registration modal
│   │   ├── Navbar.tsx              # Global navigation bar with search & theme switch
│   │   └── ProductCard.tsx         # Standardized product card with INR ₹ formatting
│   │
│   ├── pages/                      # Dedicated route views (Lazy-loaded)
│   │   ├── buyer/                  # CategoryPage, ProductDetailPage, SearchResultsPage, WishlistPage
│   │   ├── seller/                 # SellerDashboardPage, SellerRegistrationPage
│   │   ├── store/                  # SellerStorePage
│   │   ├── admin/                  # AdminDashboardPage
│   │   └── index.ts                # Clean re-export index
│   │
│   ├── constants/                  # Route definitions, storage keys, and auth constants
│   ├── context/                    # ThemeContext (light/dark theme state & persistence)
│   ├── services/                   # Frontend API client layer (Single Responsibility)
│   ├── styles/                     # Design tokens (variables.css) and component CSS
│   ├── types/                      # TypeScript domain types and API contracts
│   ├── utils/                      # Currency formatting in INR (₹)
│   ├── App.tsx                     # Main application orchestrator & router
│   └── main.tsx                    # React DOM root entrypoint
│
├── tests/                          # Automated backend test suites
├── public/                         # Static assets (favicons, manifest)
├── ARCHITECTURE.md                 # Detailed architectural guide and data flow diagrams
├── package.json                    # Frontend npm dependencies and scripts
├── pytest.ini                      # Pytest discovery configuration
└── tsconfig.json                   # TypeScript project configuration
```

---

## 2. Technology Stack

### Frontend
- **React 19**: Modern component architecture with lazy loading.
- **TypeScript 5.8**: Strict static typing and interface contracts.
- **Vite 8**: High-speed build tool and hot module reloading (HMR).
- **Vanilla CSS Tokens**: Clean semantic CSS variables for responsive styling and instant Light/Dark mode switching without page reloads.

### Backend
- **Python 3.13 / FastAPI**: High-performance asynchronous REST API framework.
- **SQLAlchemy 2.0**: Relational ORM with connection pooling and atomic row locking (`with_for_update`).
- **Alembic**: Database schema migrations tracked in source control.
- **Pydantic v2**: High-speed schema validation and response serialization.
- **PostgreSQL**: ACID relational persistence via `psycopg` (psycopg 3 binary driver).
- **Meilisearch**: Fast, typo-tolerant full-text search with automatic fallback to PostgreSQL.
- **Argon2id & PyJWT**: Cryptographic password hashing and statefully revocable JWT tokens.

---

## 3. Environment Configuration

### Backend Setup (`backend/.env`)

Copy the template to create your local `.env`:

```bash
# Windows PowerShell:
Copy-Item backend/.env.example backend/.env

# macOS / Linux:
cp backend/.env.example backend/.env
```

Configure your local database credentials and JWT secret in `backend/.env`:

```env
# PostgreSQL connection string
DATABASE_URL=postgresql+psycopg://postgres:your_password@localhost:5432/markethub

# JWT Signing Secret (Minimum 32 characters)
JWT_SECRET_KEY=your_secure_random_secret_key_at_least_32_characters

# Default Admin Seed Credentials
ADMIN_NAME=Platform Administrator
ADMIN_EMAIL=admin@markethub.com
ADMIN_PASSWORD=your_secure_password_here

# Meilisearch
MEILI_HOST=http://localhost:7700
MEILI_MASTER_KEY=your_meilisearch_master_key
MEILI_INDEX=products
```

---

## 4. Database & Migrations (PostgreSQL + Alembic)

1. **Verify PostgreSQL is Running**:
   Ensure PostgreSQL server is running on `localhost:5432` with the `markethub` database created.

2. **Run Migrations**:
   ```bash
   cd backend
   .\.venv\Scripts\Activate.ps1
   alembic upgrade head
   ```

3. **Provision the Initial Administrator**:
   ```bash
   python create_admin.py
   ```

---

## 5. Search Engine (Meilisearch + PostgreSQL Fallback)

MarketHub implements high-availability search:
- **Primary Search**: Sub-50ms search via Meilisearch with word-level faceting and typo tolerance.
- **Transactional Outbox**: Catalog mutations enqueue tasks into `search_sync_outbox` for background ingestion (`python search_sync_worker.py`).
- **PostgreSQL Fallback**: If Meilisearch is offline or unreachable, MarketHub automatically degrades to native PostgreSQL ILIKE/regex search with 100% intent and feature parity.

To reindex products into Meilisearch:
```bash
cd backend
python reindex_meilisearch.py
```

---

## 6. Starting the Application

### 1. Starting the FastAPI Backend
```bash
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```
- API Base URL: `http://127.0.0.1:8000`
- Swagger Interactive Docs: `http://127.0.0.1:8000/docs`
- ReDoc Docs: `http://127.0.0.1:8000/redoc`

### 2. Starting the React Frontend
Open a second terminal in the project root:
```bash
npm install
npm run dev
```
- Storefront URL: `http://localhost:5173`

---

## 7. Running Tests & Quality Assurance

### Frontend Verification
```bash
# Run ESLint (enforces zero warnings)
npm run lint

# Run TypeScript type-checking and production bundle build
npm run build
```

### Backend Automated Test Suite
```bash
# Run the complete test suite
pytest

# Run tests with verbose output
pytest -v
```

---

## 8. Role-Based Access Control (RBAC)

MarketHub supports three isolated user roles:
1. **BUYER**: Standard consumers with shopping cart, address book, wishlist, order history, cancellation, and returns/exchanges.
2. **SELLER**: Independent boutique merchants. Access is governed by application status:
   - `DRAFT`: Saved partial application.
   - `PENDING`: Awaiting admin review inside a restricted preview shell.
   - `APPROVED`: Full merchant dashboard access (inventory, products, orders, returns, refunds, analytics).
   - `REJECTED`: Declined application with reapplication cooldown.
3. **ADMIN**: Platform administrators with complete management rights over categories, merchant moderation, homepage layout curation, platform settings, and audit logs.

---

## 9. Indian Rupee (₹ / INR) Localization

All storefront prices, cart totals, invoices, seller earnings, refunds, and analytics display Indian Rupee (`₹`) with Indian number formatting (e.g. `₹1,25,000.00`).
Utility: `src/utils/currency.ts` (`formatPrice`).

---

## 10. Light Mode & Dark Mode Theming

MarketHub features comprehensive light and dark theme compatibility:
- Warm editorial cream (`#FAF9F5`) in Light Mode.
- Deep charcoal (`#121312`) with high-contrast text in Dark Mode.
- Centralized CSS variables in `src/styles/variables.css`.
- Instant switching without page reload via `ThemeToggle.tsx`.
- Preference persisted in `localStorage['markethub_theme']`.
