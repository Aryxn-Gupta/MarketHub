# MarketHub — Multi-Vendor Marketplace

MarketHub is a full-stack, multi-vendor e-commerce web platform built with **React**, **TypeScript**, **FastAPI**, and **PostgreSQL**. It connects conscious shoppers with independent artisans and boutique merchants, offering a curated storefront, merchant onboarding, and a dedicated, isolated **Admin Dashboard**.

---

## Table of Contents

1. [Project Overview & Folder Structure](#1-project-overview--folder-structure)
2. [Frontend & Backend Technologies](#2-frontend--backend-technologies)
3. [Environment Variables Configuration](#3-environment-variables-configuration)
4. [Starting the React Frontend](#4-starting-the-react-frontend)
5. [Starting the FastAPI Backend](#5-starting-the-fastapi-backend)
6. [How PostgreSQL Connects to the Backend](#6-how-postgresql-connects-to-the-backend)
7. [Authentication & Role-Based Access Control (RBAC)](#7-authentication--role-based-access-control-rbac)
8. [How the Admin Dashboard Fetches Real Statistics](#8-how-the-admin-dashboard-fetches-real-statistics)
9. [Testing & Troubleshooting Common Errors](#9-testing--troubleshooting-common-errors)
10. [Returns, Exchanges, Replacements & Pickups](#10-returns-exchanges-replacements--pickups)

---

## 1. Project Overview & Folder Structure

MarketHub is divided into two primary workspaces:
- **Root / Frontend (`src/`)**: A modern React application created with Vite.
- **Backend (`backend/`)**: A Python REST API built with FastAPI and SQLAlchemy ORM.

```text
MarketHub/
├── backend/                        # FastAPI REST API & Database
│   ├── .env.example                # Safe template for backend environment variables
│   ├── auth.py                     # Argon2 password hashing & PyJWT token utilities
│   ├── create_admin.py             # Script to initialize the default admin account
│   ├── create_tables.py            # Utility to create database tables
│   ├── database.py                 # SQLAlchemy engine, session maker & get_db dependency
│   ├── main.py                     # FastAPI application routes, dependencies & business logic
│   ├── models.py                   # SQLAlchemy ORM models (User, SellerApplication)
│   └── schemas.py                  # Pydantic v2 validation models for requests and responses
│
├── src/                            # React 19 Frontend
│   ├── components/                 # Reusable UI components
│   │   ├── admin/                  # Modular Admin Dashboard subcomponents
│   │   │   ├── AdminApplicationsTab.tsx # Seller applications review tab
│   │   │   ├── AdminDashboard.tsx       # Main orchestrator for admin view
│   │   │   ├── AdminOverviewTab.tsx     # KPI metrics, SVG trends chart, recent activity
│   │   │   ├── AdminPlaceholderTab.tsx  # Placeholder for upcoming modules
│   │   │   ├── AdminSidebar.tsx         # Sidebar navigation & profile card
│   │   │   └── AdminUsersTab.tsx        # User directory table, filters & search
│   │   ├── AuthModal.tsx           # Sign-in & Sign-up modal dialog
│   │   ├── Navbar.tsx              # Marketplace top navigation bar
│   │   ├── ProfileNotice.tsx       # Flash notification toast banner
│   │   └── SellerModal.tsx         # Merchant application submission & status tracking
│   │
│   ├── constants/                  # Configuration & API routes
│   │   └── auth.ts                 # Storage keys and backend endpoint URLs
│   ├── services/                   # Data fetching layer (Single Responsibility)
│   │   ├── adminService.ts         # Admin stats, users list, applications review API calls
│   │   ├── authService.ts          # Login, signup, me, and token storage functions
│   │   └── sellerService.ts        # Seller application submission & status API calls
│   ├── styles/                     # Vanilla CSS styling
│   ├── types/                      # TypeScript interfaces and contracts
│   │   ├── admin.ts                # Admin dashboard and metric types
│   │   ├── auth.ts                 # User authentication types
│   │   └── seller.ts               # Merchant application types
│   ├── App.tsx                     # Top-level application component & route dispatcher
│   ├── index.css                   # Global CSS styling & design system
│   └── main.tsx                    # React DOM entry point
│
├── index.html                      # Single Page Application HTML root
├── package.json                    # Frontend dependencies & npm scripts
├── tsconfig.json                   # TypeScript configuration
└── vite.config.ts                  # Vite build configuration
```

---

## 2. Frontend & Backend Technologies

### Frontend
- **React 19**: Modern component-based user interface.
- **TypeScript**: Static typing for props, state, API payloads, and interfaces.
- **Vite 6**: Fast development server with Hot Module Replacement (HMR) and optimized rollup production bundles.
- **Vanilla CSS**: Clean, modern styling using custom CSS variables, flexbox, grid, glassmorphism, and responsive media queries.

### Backend
- **Python 3.12+**: High-performance backend runtime.
- **FastAPI**: Modern, asynchronous Python web framework providing automatic OpenAPI (Swagger) documentation.
- **SQLAlchemy 2.0**: Object-Relational Mapper (ORM) for declarative database modeling and queries.
- **Pydantic v2**: High-speed request and response validation, serialization, and typing.
- **PostgreSQL**: Relational database with the modern `psycopg` (version 3) binary driver.
- **Argon2-cffi**: Password hashing using the state-of-the-art Argon2 algorithm.
- **PyJWT**: JSON Web Token generation and validation with HS256 digital signatures.

---

## 3. Environment Variables Configuration

### Backend Configuration (`backend/.env`)
Copy the provided `.env.example` file to create your local `.env`:

```bash
# On Windows PowerShell:
Copy-Item backend/.env.example backend/.env

# On macOS/Linux:
cp backend/.env.example backend/.env
```

Edit `backend/.env` with your actual local configuration:

```env
# PostgreSQL connection string
DATABASE_URL=postgresql+psycopg://<username>:<password>@localhost:5432/markethub

# Secret key for JWT signing (generate a random 32-byte hex string)
JWT_SECRET_KEY=your_generated_random_secret_here

# Initial Admin credentials (used when running create_admin.py)
ADMIN_NAME=MarketHub Admin
ADMIN_EMAIL=admin@markethub.com
ADMIN_PASSWORD=your_secure_password

# Optional return tracking / Shiprocket provider configuration
SHIPROCKET_EMAIL=
SHIPROCKET_PASSWORD=
SHIPROCKET_API_BASE_URL=https://apiv2.shiprocket.in/v1/external
SHIPROCKET_WEBHOOK_SECRET=
```

> **Security Note**: Never commit `.env` to Git. The `.gitignore` file is configured to exclude `backend/.env` automatically. If your PostgreSQL password contains special characters like `@` or `:`, use URL percent-encoding (e.g. `@` becomes `%40`).

Shiprocket credentials are server-side only. Outbound Shiprocket pickup creation is not enabled until its provider operations and credentials have been verified; manual pickup does not depend on these settings. The tracking webhook is available at `POST /api/webhooks/returns/tracking` and authenticates `X-API-Key` against `SHIPROCKET_WEBHOOK_SECRET`.

---

## 4. Starting the React Frontend

Open a terminal in the project root directory:

```bash
# 1. Install frontend dependencies
npm install

# 2. Start the development server
npm run dev
```

The frontend will start at:
```text
http://localhost:5173
```

### Useful Frontend Scripts
- `npm run dev`: Runs the development server with HMR.
- `npm run build`: Type-checks code with `tsc -b` and builds production bundle in `dist/`.
- `npm run lint`: Runs ESLint across all TypeScript and React files.

---

## 5. Starting the FastAPI Backend

Open a second terminal window in the `backend/` directory:

```bash
# 1. Navigate to the backend directory
cd backend

# 2. Activate Python virtual environment
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

# 3. Start the FastAPI development server with uvicorn
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

The backend API will start at:
- **API Base URL**: `http://127.0.0.1:8000`
- **Interactive Swagger Documentation**: `http://127.0.0.1:8000/docs`
- **Alternative ReDoc Documentation**: `http://127.0.0.1:8000/redoc`

---

## 6. How PostgreSQL Connects to the Backend

The database layer is configured in [`backend/database.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/database.py) and [`backend/models.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/models.py):

1. **Engine Creation (`create_engine`)**:
   Reads `DATABASE_URL` from `.env`. Uses connection pooling (`pool_pre_ping=True`) to automatically reconnect if PostgreSQL drops idle connections.
2. **Session Local (`SessionLocal`)**:
   A factory configured with `autocommit=False, autoflush=False` to produce thread-safe database sessions.
3. **Dependency Injection (`get_db`)**:
   FastAPI endpoints declare `db: Session = Depends(get_db)`. The `get_db` generator yields an active session for the lifetime of that single HTTP request and closes it in a `finally` block:
   ```python
   def get_db():
       db = SessionLocal()
       try:
           yield db
       finally:
           db.close()
   ```
4. **Relational Models**:
   - `User`: Stored in table `users`. Stores `name`, `email` (unique index), `password_hash` (Argon2), `role` (`BUYER`, `SELLER`, `ADMIN`), and `created_at`.
   - `SellerApplication`: Stored in table `seller_applications`. Stores `user_id` (foreign key to `users.id`), `shop_name`, `business_type`, `status` (`PENDING`, `APPROVED`, `REJECTED`), and `created_at`.

---

## 7. Authentication & Role-Based Access Control (RBAC)

### Registration (`POST /api/auth/signup`)
- Checks if the email is already registered (returns HTTP 409 Conflict if duplicate).
- Hashes password using Argon2 (`auth.hash_password`).
- Creates user with default role `BUYER`.
- Returns a signed JWT and user profile.

### Login (`POST /api/auth/login`)
- Finds user by email in PostgreSQL.
- Verifies password against stored Argon2 hash (`auth.verify_password`).
- Generates a JSON Web Token signed with `JWT_SECRET_KEY` using HMAC-SHA256 (`HS256`).
- The JWT payload contains:
  - `sub`: User ID as string.
  - `email`: User email address.
  - `role`: Role (`BUYER`, `SELLER`, or `ADMIN`).
  - `exp`: Expiration timestamp (default: 24 hours).
  - `jti`: Unique token identifier.

### Token Handling on Frontend
- Stored in browser `sessionStorage` under key `markethub_auth_token`.
- Automatically attached to API calls via the header:
  `Authorization: Bearer <token>`
- On page load, `App.tsx` calls `GET /api/auth/me` to restore the active user session.

### Role Redirection & Isolation
- When an `ADMIN` logs in, `App.tsx` automatically redirects them to `/admin`.
- The Admin Dashboard operates in complete isolation:
  - Admins cannot browse the marketplace storefront while logged in as admin.
  - Non-admin users who manually attempt to access `/admin` are immediately redirected to `/` with an "Access denied" notice.
  - Backend admin routes verify `user.role == 'ADMIN'` via `get_current_admin`. Non-admin requests receive HTTP 403 Forbidden.

---

## 8. How the Admin Dashboard Fetches Real Statistics

The Admin Dashboard displays **real, live database records** by querying [`backend/main.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/main.py):

### 1. Overview KPIs (`GET /api/admin/stats`)
- **Total Users & Role Counts**:
  `SELECT count(*) FROM users GROUP BY role`
  Counts actual database users, buyers, sellers, and administrators.
- **Seller Applications Metrics**:
  `SELECT count(*) FROM seller_applications GROUP BY status`
  Counts total, pending, approved, and rejected applications.
- **14-Day Registration Trends**:
  Groups user registrations by `DATE(created_at)` over the last 14 days and formats daily counts for the SVG bar chart.
- **Application Distribution**:
  Calculates percentages for pending, approved, and rejected applications for visual progress bars.
- **Unsupported Tables (Products, Orders, Revenue)**:
  Clearly returns `products_supported: False` and `orders_supported: False`. The frontend displays informative "Module Pending" indicators instead of fake mock numbers.

### 2. User Management Directory (`GET /api/admin/users`)
- Queries `User` joined with their latest `SellerApplication`.
- Supports role filtering (`ALL`, `BUYER`, `SELLER`, `ADMIN`).
- Supports debounced case-insensitive search across user name, user email, and merchant shop name.
- Supports pagination via `limit` and `offset`.

### 3. Seller Applications Review (`GET /api/admin/seller-applications`)
- Lists seller applications with status filters (`ALL`, `PENDING`, `APPROVED`, `REJECTED`).
- Admins can click **Approve** or **Reject** (`PATCH /api/admin/seller-applications/{id}`).
- Approving an application automatically updates the applicant's role from `BUYER` to `SELLER` in PostgreSQL.

---

## 9. Testing & Troubleshooting Common Errors

### Running Frontend Tests & Checks
```bash
# Run ESLint to catch linting issues:
npm run lint

# Run TypeScript compilation and production build:
npm run build
```

### Running Backend Syntax Checks
```bash
# Verify Python syntax across all backend modules:
python -m py_compile backend/main.py backend/auth.py backend/models.py backend/schemas.py backend/database.py
```

### Common Errors & Solutions

| Error | Root Cause | Solution |
| :--- | :--- | :--- |
| **`Cannot connect to backend server`** | FastAPI server is not running on port 8000. | Start backend using `python -m uvicorn main:app --port 8000 --reload`. |
| **`psycopg.OperationalError: connection to server failed`** | PostgreSQL service is stopped or credentials in `.env` are wrong. | Ensure PostgreSQL service is running and verify `DATABASE_URL` in `backend/.env`. |
| **`401 Unauthorized`** | Token is missing or has expired. | Sign in again through the authentication modal. |
| **`403 Forbidden`** | Current user does not have administrator privileges. | Sign in with an account having `role: 'ADMIN'`. |
| **`409 Conflict: Email already registered`** | Attempting to sign up with an existing email. | Sign in using the existing account or use a different email. |
| **CORS policy blocked request** | Request origin is not in FastAPI's allowed CORS origins list. | Verify `CORSMiddleware` in `backend/main.py` includes `http://localhost:5173`. |

---

## 10. Returns, Exchanges, Replacements & Pickups

Apply the return workflow schema migration from the `backend/` directory only after
verifying that the configured database is the intended development or deployment
target and taking a recoverable PostgreSQL backup. Do not run this command against
an unidentified or production database:

```powershell
alembic upgrade head
```

Buyers can request a return/refund, an exchange for another variant of the same product, or a replacement for an eligible delivered item. Sellers review requests, schedule manual pickups, record receipt and inspection, and dispatch replacement items. Returned inventory is restocked only after receipt and a passing inspection. Refund approval is recorded separately from transfer; a refund is not marked paid without payment-gateway confirmation.

Manual pickup is the supported operational path and works without Shiprocket credentials. Authorized sellers update pickup status and tracking details from the seller dashboard; buyers see the pickup timeline and seller decision notes in their order details. The Shiprocket webhook can append authenticated tracking updates, but outbound reverse-pickup operations remain disabled until live provider behavior has been verified. No payment gateway is integrated.
