# MarketHub – Final Validated Backend Architecture Specification

**Design Goal:** A lean, robust, maintainable backend architecture built with FastAPI, SQLAlchemy 2.0, and Pydantic v2.  
**Guiding Principle:** Maximum modularity and separation of concerns **without** over-engineering or unnecessary abstractions.

---

## 1. Architectural Philosophy & Layering

To avoid unnecessary layers (such as generic repository interfaces or redundant wrapper objects), the architecture follows a clean 3-tier structure:

```mermaid
flowchart TD
    Client["Client / Frontend (React SPA)"] --> Routers["API Route Controllers (app/api/routes/*)<br/>HTTP routing, validation, auth dependencies, status codes"]
    Routers --> Services["Domain Service Layer (app/services/*)<br/>Business invariants, stock logic, email triggers, orchestration"]
    Services --> Models["Data Models & Session (app/models/* & app/db/session.py)<br/>SQLAlchemy 2.0 declarative models, pooling, transactions"]
    
    subgraph Subsystems ["Dedicated Subsystems"]
        SearchSubsystem["search/<br/>Meilisearch, Outbox, Embeddings, Taxonomy"]
        NotificationSubsystem["notifications/<br/>Brevo SMTP, HTML Templates"]
    end

    Services --> SearchSubsystem
    Services --> NotificationSubsystem
    Routers --> Core["app/core/<br/>Settings, Argon2, JWT, Rate Limiting"]
```

### Why a Separate Repository Layer is Rejected
SQLAlchemy 2.0's `Session` is already a battle-tested Unit of Work, and SQLAlchemy ORM models already act as repositories. Wrapping every `db.query(Product)` in a `ProductRepository` interface would introduce ~2,000 lines of boilerplate with zero architectural gain. Domain queries and transactions belong cleanly inside **Domain Services**.

---

## 2. API Router Boundaries (13 Modular Routers)

All 146 routes are divided into 13 logical routers mounted through `backend/app/api/router.py`:

| Router File | URL Prefix | Route Count | Responsibility & Domain Scope |
|---|---|:---:|---|
| `routes/auth.py` | `/api/auth` | 4 | Buyer registration, Buyer login, Seller login, User logout, Current user profile (`/me`). |
| `routes/products.py` | `/api/products` | 9 | Catalog browsing, PDP details by slug/ID, pincode delivery checker, reviews, inquiries. |
| `routes/categories.py` | `/api/categories` | 2 | Public active category listing (`/api/categories` and compatibility alias `/api/public/categories`). |
| `routes/search.py` | `/api/search` | 1 | Hybrid search (Meilisearch BM25 + Semantic Vector Embeddings + RRF). |
| `routes/addresses.py` | `/api/addresses` | 5 | Buyer shipping address book CRUD, set default address. |
| `routes/cart.py` | `/api/cart` | 7 | Cart query, add item, update quantity, remove, guest cart synchronization, clear. |
| `routes/wishlist.py` | `/api/wishlist` | 4 | Wishlist query, toggle item, remove, move to cart. |
| `routes/checkout.py` | `/api/checkout` | 1 | Multi-vendor checkout summary, shipping fee breakdown, COD validation. |
| `routes/orders.py` | `/api/orders` | 10 | Order creation, buyer order history, order details, cancellation, return submission, tracking. |
| `routes/stores.py` | `/api/stores` | 1 | Public seller storefronts by seller slug. |
| `routes/seller.py` | `/api/seller` | 40 | Seller onboarding, draft saving, storefront settings, product CRUD, variants, inventory adjustments, orders fulfillment, return reviews, inspections, refunds, review replies. |
| `routes/admin.py` | `/api/admin` | 58 | Platform stats, user management, seller approvals, category CRUD, product moderation, inventory controls, order oversight, financial reconciliation, review moderation, platform settings, support replies, failed notification retries, homepage layout CRUD. |
| `routes/homepage.py` | `/api/homepage` | 1 | Public dynamic homepage layout & published curated sections. |
| `routes/support.py` | `/api/support` | 1 | Public contact query submission. |
| `routes/webhooks.py` | `/api/webhooks` | 1 | Shiprocket reverse-tracking callback. |
| `routes/system.py` | `/` | 1 | Health check root endpoint. |

---

## 3. Core Infrastructure & Configuration

### 3.1 Unified Settings (`backend/app/core/config.py`)
Replaces multiple independent `load_dotenv()` invocations with a single, typed Pydantic `BaseSettings` singleton:
- Database connectivity (`DATABASE_URL`, pool settings)
- JWT security (`JWT_SECRET_KEY`, algorithm, token expiration)
- Brevo SMTP credentials (`BREVO_SMTP_HOST`, port, login, key, sender)
- Rate limiting rules (`RATE_LIMIT_LOGIN`, `RATE_LIMIT_SIGNUP`, default limits)
- Meilisearch configuration (`MEILI_HOST`, `MEILI_MASTER_KEY`, auto-init flag)
- Vector embedding configuration (`ENABLE_SEMANTIC_SEARCH`, API keys)
- Storage paths (`UPLOAD_DIR`, `PRIVATE_UPLOAD_DIR`)

### 3.2 Security Infrastructure (`backend/app/core/security.py`)
- Argon2 password hashing and verification using `pwdlib`.
- PyJWT token encoding/decoding with unique `jti`.
- SHA-256 token hashing and persistent database revocation (`RevokedToken` table) with automatic expiry purging.

### 3.3 Authorization Guards (`backend/app/core/dependencies.py`)
- `get_current_user`: Validates token, verifies user is active and unsuspended, returns `UserContext`.
- `get_current_admin`: Validates token, enforces `user.role == 'ADMIN'`, returns `AdminContext`.
- `get_current_approved_seller`: Validates token, verifies `user.role in ('SELLER', 'ADMIN')` and `SellerApplication.status == 'APPROVED'`, returns `SellerContext`.

---

## 4. Database & ORM Organization (`backend/app/models/`)

The 28 models currently in `backend/models.py` are grouped into clean, domain-specific modules. `backend/app/models/__init__.py` re-exports all 28 classes, ensuring **100% backward compatibility with Alembic migrations**:

```text
backend/app/models/
├── __init__.py           # Re-exports all 28 models so Base.metadata is complete
├── user.py               # User, RevokedToken
├── seller.py             # SellerApplication
├── product.py            # Category, Product, ProductVariant, InventoryAdjustment
├── review.py             # ProductReview, ProductReviewVote
├── order.py              # Order, OrderItem, ReturnRequest, ReturnPickup, ReturnTrackingEvent, RefundRequest
├── cart.py               # Cart, CartItem
├── wishlist.py           # Wishlist, WishlistItem
├── address.py            # UserAddress
├── support.py            # SupportQuery, SupportQueryReply
├── admin.py              # AdminAuditLog, PlatformSetting
├── homepage.py           # HomepageSection, HomepageSectionItem
└── search.py             # SearchSyncOutbox, ProductEmbedding
```

---

## 5. Domain Service Layer (`backend/app/services/`)

The business logic currently embedded inside `main.py` route handlers will reside in focused domain service classes:

1. `auth_service.py`: User registration, credential verification, token revocation on logout.
2. `product_service.py`: Product lifecycle, category validation, stock calculations using `product_visibility.py`.
3. `cart_service.py`: Cart arithmetic, guest cart merging, stock availability checks.
4. `order_service.py`: Order placement, multi-vendor line item splitting, price/stock atomic locking, order cancellation.
5. `return_service.py`: Return request eligibility, pickup scheduling, inspection recording, refund processing.
6. `seller_service.py`: Application state machine (draft, apply, cooldown), storefront customization, seller sales analytics.
7. `admin_service.py`: Platform-wide aggregation metrics, seller onboarding decisions, user account suspension, moderation.
8. `homepage_service.py`: Homepage section layout, dynamic curation algorithms, batch serialization (`_homepage_serialization_batch`).

---

## 6. Subsystem Consolidation (Search & Notifications)

### 6.1 Search Subsystem (`backend/search/`)
All search-related components remain together in a cohesive subsystem:
- `meilisearch_client.py`: Client connection, index lifecycle, settings, and health check.
- `search_service.py`: Hybrid search coordinator (BM25 + Dense Vectors + RRF + PostgreSQL fallback).
- `search_sync.py`: Transactional outbox enqueuer.
- `search_sync_worker.py`: Background polling worker daemon.
- `product_document.py`: Document denormalization transformer.
- `product_visibility.py`: SQL visibility and stock verification rules.
- `query_understanding.py`: Query normalization, tokenization, lemmatizer, and intent extraction.
- `taxonomy.py`: Hierarchical categories, thematic intents, and synonym rules.
- `embeddings.py`: Multi-provider vector embedding generator.

### 6.2 Notification Subsystem (`backend/notifications/`)
- `notifications.py`: Asynchronous dispatching engine via Brevo SMTP / `aiosmtplib` with error sanitization.
- `email_templates.py`: Centralized HTML template builder for all 12 transactional emails.

---

## 7. Operational Scripts Organization (`backend/scripts/`)

All standalone CLI and maintenance scripts are organized into two dedicated folders:

```text
backend/scripts/
├── operational/
│   ├── create_admin.py             # Admin bootstrap & password reset
│   ├── create_tables.py            # Alembic upgrade head & default category seed
│   ├── generate_embeddings.py      # Batch product vector embedding generation
│   ├── reindex_meilisearch.py      # Full Meilisearch rebuild
│   └── reconcile_meilisearch.py    # Search drift detection & sync
└── seed/
    └── seed_1000_products.py       # Production-scale 1,000 product marketplace seeder
```
*Note: All operational scripts will be protected with standard `if __name__ == "__main__":` entrypoint guards.*

---

## 8. Test Infrastructure Standardization (`tests/`)

- All tests consolidated under the root `tests/` directory.
- `tests/conftest.py` upgraded to provide shared fixtures:
  - `db_session`: Isolated database session rolling back transactions automatically.
  - `client`: Configured `TestClient(app)`.
  - `admin_headers`, `seller_headers`, `buyer_headers`: Pre-authenticated JWT auth headers.
- Convert `tests/test_product_and_inventory_system.py` into a proper pytest suite (`tests/test_seller_image_upload.py`) to preserve image upload security test coverage.

