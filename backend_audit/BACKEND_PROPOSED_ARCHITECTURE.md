# MarketHub – Proposed Clean Backend Architecture Blueprint

**Target Architecture:** Modular, Scalable, Production-Grade FastAPI Backend  
**Design Standards:** Domain-Driven Design (DDD), Clean Architecture, Separation of Concerns, Standardized Pydantic v2 Settings, Type-Annotated Dependency Injection.

---

## 1. Proposed VS Code Explorer Directory Tree

```text
MarketHub/
├── backend/
│   ├── .env                                  # Environment variables
│   ├── .env.example                          # Environment template
│   ├── alembic.ini                           # Alembic configuration
│   ├── requirements.txt                      # Dependencies
│   ├── main.py                               # Lean ASGI entrypoint (< 200 lines)
│   │
│   ├── alembic/                              # Database schema migration history
│   │   ├── env.py                            # Alembic environment runner
│   │   ├── README                            # Alembic documentation
│   │   ├── script.py.mako                    # Migration template
│   │   └── versions/                         # 15 versions (0001 through 0014 + ada6ba64881e)
│   │
│   ├── app/                                  # Modular application package
│   │   ├── __init__.py
│   │   │
│   │   ├── core/                             # Cross-cutting core infrastructure
│   │   │   ├── __init__.py
│   │   │   ├── config.py                     # Pydantic BaseSettings (JWT, DB, SMTP, CORS)
│   │   │   ├── security.py                   # Argon2 hashing, JWT encode/decode, token revocation
│   │   │   └── dependencies.py               # get_current_user, get_current_admin, get_current_seller
│   │   │
│   │   ├── db/                               # Database engine & session management
│   │   │   ├── __init__.py
│   │   │   ├── base.py                       # Declarative Base & metadata
│   │   │   └── session.py                    # Engine, SessionLocal, get_db FastAPI dependency
│   │   │
│   │   ├── models/                           # Domain ORM models (28 models split by domain)
│   │   │   ├── __init__.py                   # Re-exports all models for Alembic discovery
│   │   │   ├── user.py                       # User, RevokedToken
│   │   │   ├── seller.py                     # SellerApplication
│   │   │   ├── product.py                    # Category, Product, ProductVariant, InventoryAdjustment
│   │   │   ├── review.py                     # ProductReview, ProductReviewVote
│   │   │   ├── order.py                      # Order, OrderItem, ReturnRequest, ReturnPickup, ReturnTrackingEvent, RefundRequest
│   │   │   ├── cart.py                       # Cart, CartItem
│   │   │   ├── wishlist.py                   # Wishlist, WishlistItem
│   │   │   ├── address.py                    # UserAddress
│   │   │   ├── support.py                    # SupportQuery, SupportQueryReply
│   │   │   ├── admin.py                      # AdminAuditLog, PlatformSetting
│   │   │   ├── homepage.py                   # HomepageSection, HomepageSectionItem
│   │   │   └── search.py                     # SearchSyncOutbox, ProductEmbedding
│   │   │
│   │   ├── schemas/                          # Pydantic validation schemas split by domain
│   │   │   ├── __init__.py                   # Re-exports domain schemas
│   │   │   ├── common.py                     # MessageResponse, PaginationParams
│   │   │   ├── auth.py                       # UserCreate, UserLogin, UserResponse, AuthResponse
│   │   │   ├── address.py                    # AddressCreate, AddressUpdate, AddressResponse
│   │   │   ├── product.py                    # ProductCreate, ProductUpdate, ProductResponse, Variant schemas
│   │   │   ├── review.py                     # ProductReviewCreate, ReviewItem, ReviewReply
│   │   │   ├── cart.py                       # CartItemAddRequest, CartSyncRequest, CartResponse
│   │   │   ├── wishlist.py                   # WishlistAddRequest, WishlistResponse
│   │   │   ├── checkout.py                   # CheckoutSummaryRequest, CheckoutSummaryResponse
│   │   │   ├── order.py                      # OrderCreateRequest, OrderResponse, ReturnRequestCreate
│   │   │   ├── seller.py                     # SellerRegisterRequest, SellerDraftSave, SellerOrderItemResponse
│   │   │   ├── support.py                    # SupportQueryCreate, SupportQueryResponse
│   │   │   ├── admin.py                      # AdminStatsResponse, AdminUserDetail, ModerationPayloads
│   │   │   └── homepage.py                   # HomepageSectionResponse, HomepageConfigResponse
│   │   │
│   │   ├── services/                         # Isolated domain business logic layer
│   │   │   ├── __init__.py
│   │   │   ├── auth_service.py               # Registration, credential verification, revocation
│   │   │   ├── product_service.py            # Product lifecycle, stock verification, visibility filters
│   │   │   ├── cart_service.py               # Cart calculations, merging local & remote carts
│   │   │   ├── order_service.py              # Order placement, price validation, stock decrementing
│   │   │   ├── return_service.py             # Return eligibility, pickup scheduling, refund processing
│   │   │   ├── seller_service.py             # Seller applications, metrics, store profile
│   │   │   ├── admin_service.py              # Platform statistics, user suspension, moderation
│   │   │   ├── search_service.py             # Hybrid search, BM25, embeddings, RRF, fallback
│   │   │   ├── notification_service.py       # Brevo SMTP dispatching, async task handling
│   │   │   └── homepage_service.py           # Homepage section seeding, curation, and serialization
│   │   │
│   │   └── api/                              # Versioned API routes
│   │       ├── __init__.py
│   │       ├── router.py                     # Central APIRouter mounting all sub-routers
│   │       └── routes/                       # 13 dedicated modular route controllers
│   │           ├── __init__.py
│   │           ├── auth.py                   # /api/auth (Login, Register, Logout, Me)
│   │           ├── products.py               # /api/products (Public catalog, details, reviews, delivery)
│   │           ├── categories.py             # /api/categories (Public category listing)
│   │           ├── search.py                 # /api/search (Hybrid search endpoint)
│   │           ├── addresses.py              # /api/addresses (Buyer address book)
│   │           ├── cart.py                   # /api/cart (Buyer cart management)
│   │           ├── wishlist.py               # /api/wishlist (Buyer wishlist items)
│   │           ├── checkout.py               # /api/checkout (Checkout summary & validation)
│   │           ├── orders.py                 # /api/orders (Order placement, history, returns)
│   │           ├── stores.py                 # /api/stores (Public seller storefronts)
│   │           ├── seller.py                 # /api/seller (Seller dashboard, inventory, orders, returns)
│   │           ├── admin.py                  # /api/admin (Admin portal, moderation, analytics)
│   │           ├── support.py                # /api/support (Contact inquiries & tickets)
│   │           ├── homepage.py               # /api/homepage (Dynamic storefront layout)
│   │           └── webhooks.py               # /api/webhooks (External integration callbacks)
│   │
│   ├── search/                               # Search & indexing subsystem
│   │   ├── meilisearch_client.py             # Meilisearch SDK client & configuration
│   │   ├── product_document.py               # Document serialization
│   │   ├── product_visibility.py             # Product availability SQL rules
│   │   ├── query_understanding.py            # Lemmatizer, stopwords, intent parser
│   │   ├── taxonomy.py                       # Category taxonomy & synonyms
│   │   ├── embeddings.py                     # Vector embedding providers
│   │   ├── search_sync.py                    # Transactional outbox enqueuer
│   │   └── search_sync_worker.py             # Background polling worker daemon
│   │
│   ├── notifications/                        # Notification subsystem
│   │   ├── notifications.py                  # SMTP delivery engine
│   │   └── email_templates.py                # HTML transactional email templates
│   │
│   ├── scripts/                              # Maintenance, seeding & CLI utilities
│   │   ├── operational/                      # Production operational scripts
│   │   │   ├── create_admin.py               # Bootstrap / reset administrator
│   │   │   ├── create_tables.py              # Run migrations & seed categories
│   │   │   ├── generate_embeddings.py        # Vector embedding batch generator
│   │   │   ├── reindex_meilisearch.py        # Meilisearch rebuild utility
│   │   │   └── reconcile_meilisearch.py      # Search drift detection utility
│   │   └── seed/                             # Development seed utilities
│   │       └── seed_1000_products.py         # Official 1,000 product catalog seeder
│   │
│   └── uploads/                              # Persistent media storage
│       ├── products/                         # Public uploaded product images
│       └── returns/                          # Private buyer return defect photos
│
├── tests/                                    # Consolidated unified test suite
│   ├── conftest.py                           # Central pytest fixtures (db_session, client, auth)
│   ├── test_*.py                             # 44 domain regression & functional test suites
│   └── search/                               # Search test suites, fixtures & benchmark data
│       ├── fixtures.py
│       ├── scenarios_data.py
│       ├── test_hybrid_search.py
│       ├── test_index_sync.py
│       └── test_search_compatibility.py
│
└── pytest.ini                                # testpaths = tests, pythonpath = backend
```

---

## 2. Router Decomposition Map (Deconstructing `backend/main.py`)

The 146 routes currently in `backend/main.py` will be extracted into 13 modular APIRouters under `backend/app/api/routes/`:

```mermaid
flowchart TD
    Monolith["backend/main.py<br/>(11,669 lines, 146 routes)"] --> Decompose{"Extract to Modular Routers"}

    Decompose --> R_Auth["routes/auth.py (4 routes)<br/>/api/auth/register, login, seller/login, logout, me"]
    Decompose --> R_Prod["routes/products.py (9 routes)<br/>/api/products/*, details, reviews, delivery check, inquiries"]
    Decompose --> R_Cat["routes/categories.py (1 route)<br/>/api/categories"]
    Decompose --> R_Search["routes/search.py (1 route)<br/>/api/search"]
    Decompose --> R_Addr["routes/addresses.py (5 routes)<br/>/api/addresses/*"]
    Decompose --> R_Cart["routes/cart.py (7 routes)<br/>/api/cart/*"]
    Decompose --> R_Wish["routes/wishlist.py (4 routes)<br/>/api/wishlist/*"]
    Decompose --> R_Check["routes/checkout.py (1 route)<br/>/api/checkout/summary"]
    Decompose --> R_Order["routes/orders.py (10 routes)<br/>/api/orders/*, cancel, returns, tracking"]
    Decompose --> R_Store["routes/stores.py (1 route)<br/>/api/stores/{store_slug}"]
    Decompose --> R_Seller["routes/seller.py (40 routes)<br/>/api/seller/*, products, inventory, orders, returns, replies"]
    Decompose --> R_Admin["routes/admin.py (58 routes)<br/>/api/admin/*, users, moderation, audit, settings, homepage"]
    Decompose --> R_Home["routes/homepage.py (1 route)<br/>/api/homepage (Public)"]
    Decompose --> R_Hook["routes/webhooks.py (1 route)<br/>/api/webhooks/shiprocket/tracking"]

    subgraph MountedOnApp ["backend/main.py (< 200 lines)"]
        CentralRouter["backend/app/api/router.py<br/>api_router = APIRouter()"]
        R_Auth --> CentralRouter
        R_Prod --> CentralRouter
        R_Cat --> CentralRouter
        R_Search --> CentralRouter
        R_Addr --> CentralRouter
        R_Cart --> CentralRouter
        R_Wish --> CentralRouter
        R_Check --> CentralRouter
        R_Order --> CentralRouter
        R_Store --> CentralRouter
        R_Seller --> CentralRouter
        R_Admin --> CentralRouter
        R_Home --> CentralRouter
        R_Hook --> CentralRouter
        CentralRouter --> App["app.include_router(api_router)"]
    end
```

---

## 3. Configuration Management: Pydantic `BaseSettings`

Replace scattered `os.getenv()` and `load_dotenv()` calls across `database.py`, `auth.py`, `notifications.py`, and `search_service.py` with a single, validated settings object in `backend/app/core/config.py`:

```python
# backend/app/core/config.py
from pydantic_settings import BaseSettings
from pydantic import Field

class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = Field(..., description="PostgreSQL connection string")

    # JWT Security
    JWT_SECRET_KEY: str = Field(..., description="HMAC SHA-256 secret key")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # Rate Limiting
    RATE_LIMIT_LOGIN: str = "10/minute"
    RATE_LIMIT_SIGNUP: str = "5/minute"
    RATE_LIMIT_DEFAULT: str = "100/minute"

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Brevo SMTP
    BREVO_SMTP_HOST: str = "smtp-relay.brevo.com"
    BREVO_SMTP_PORT: int = 587
    BREVO_SMTP_LOGIN: str = ""
    BREVO_SMTP_KEY: str = ""
    BREVO_SENDER_EMAIL: str = "noreply@markethub.com"
    BREVO_SENDER_NAME: str = "MarketHub"

    # Meilisearch
    MEILI_HOST: str = "http://localhost:7700"
    MEILI_MASTER_KEY: str = ""
    MEILI_INDEX: str = "products"
    ENABLE_MEILISEARCH_AUTO_INIT: bool = True

    # Semantic Search
    ENABLE_SEMANTIC_SEARCH: bool = False
    EMBEDDING_PROVIDER: str = "gemini"
    GEMINI_API_KEY: str = ""

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
```

---

## 4. Test Infrastructure Modernization (`tests/conftest.py`)

Eliminate the 10+ duplicate `create_engine` calls and 30+ manual user creation blocks in tests by enhancing `tests/conftest.py` with reusable fixtures:

```python
# tests/conftest.py
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.session import get_db
from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.models.user import User
from main import app

@pytest.fixture(scope="session")
def db_engine():
    engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)
    yield engine
    engine.dispose()

@pytest.fixture
def db_session(db_engine):
    connection = db_engine.connect()
    transaction = connection.begin()
    Session = sessionmaker(bind=connection)
    session = Session()

    yield session

    session.close()
    transaction.rollback()
    connection.close()

@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()

@pytest.fixture
def admin_headers(db_session):
    admin = User(name="Test Admin", email="admin_test@markethub.com", hashed_password=hash_password("admin123"), role="ADMIN")
    db_session.add(admin)
    db_session.commit()
    token = create_access_token(admin.id)
    return {"Authorization": f"Bearer {token}"}
```

---

## 5. Step-by-Step Restructuring Execution Plan

To execute the restructuring safely without breaking functionality or losing data, follow this phased plan:

```mermaid
flowchart TD
    P0["Phase 0: Pre-Flight Safety<br/>- Clean ghost .pyc files<br/>- Commit untracked files (email_templates, product_visibility)<br/>- Run baseline pytest verification"]
    
    P1["Phase 1: Shared Core & Config Extraction<br/>- Create app/core/config.py (Settings)<br/>- Move auth utilities to app/core/security.py<br/>- Move session factory to app/db/session.py<br/>- Maintain backward-compatible shims at backend/root<br/>- Run pytest suite"]
    
    P2["Phase 2: Models & Schemas Domain Partitioning<br/>- Split models.py into app/models/*.py<br/>- Split schemas.py into app/schemas/*.py<br/>- Keep re-export shims at backend/models.py & backend/schemas.py<br/>- Verify Alembic autogenerate produces 0 diff<br/>- Run pytest suite"]
    
    P3["Phase 3: Service Layer Extraction<br/>- Group notifications & email_templates under backend/notifications/<br/>- Group Meilisearch & outbox under backend/search/<br/>- Extract domain services (cart, order, return, seller, admin)<br/>- Run pytest suite"]
    
    P4["Phase 4: Router Decomposition (main.py Extraction)<br/>- Extract 13 APIRouters from main.py into app/api/routes/<br/>- Wire routers into app/api/router.py<br/>- Reduce main.py to lean ASGI setup (< 200 lines)<br/>- Run all 49 pytest test suites"]
    
    P5["Phase 5: Scripts & Tests Consolidation<br/>- Move operational scripts to backend/scripts/operational/<br/>- Move seed scripts to backend/scripts/seed/<br/>- Consolidate backend/tests/ into tests/<br/>- Update pytest.ini and conftest.py<br/>- Run full pytest test run"]

    P0 --> P1 --> P2 --> P3 --> P4 --> P5
```

### Safety & Rollback Guarantees
1. **Zero Database Modifications:** The restructuring will not touch database tables, schemas, or migrations.
2. **Backward-Compatible Root Shims:** During the transition, `backend/models.py`, `backend/schemas.py`, `backend/database.py`, and `backend/auth.py` will re-export symbols from `app/` so external scripts or unmigrated imports continue functioning seamlessly.
3. **Continuous Test Gate:** Every single phase must conclude with a passing test run across all 49 test suites before moving to the next phase.

