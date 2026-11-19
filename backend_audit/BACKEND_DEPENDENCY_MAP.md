# MarketHub – Backend Dependency Map & Cross-Reference

**Audit Purpose:** Comprehensive mapping of runtime dependencies, inter-module imports, API routing registrations, service calls, database model usage, schema mappings, script dependencies, and test coverage across the backend.

---

## 1. Main Application Import Matrix (`backend/main.py`)

The table below shows every module directly imported and utilized by the central application:

| Imported Module | Import Mechanism | Primary Objects / Symbols Utilized | Criticality |
|---|---|---|:---:|
| [`database.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/database.py) | Direct `from database import ...` | `Base`, `SessionLocal`, `get_db` | **CRITICAL** |
| [`models.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/models.py) | Direct `from models import ...` | All 28 ORM Models (`User`, `Product`, `Order`, `OrderItem`, `ReturnRequest`, `HomepageSection`, etc.) | **CRITICAL** |
| [`schemas.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/schemas.py) | Direct `from schemas import ...` | 114 Pydantic request and response schemas | **CRITICAL** |
| [`auth.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/auth.py) | Direct `from auth import ...` | `hash_password`, `verify_password`, `create_access_token`, `decode_access_token`, `revoke_token` | **CRITICAL** |
| [`notifications.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/notifications.py) | Direct `from notifications import ...` | `send_welcome_notification`, `send_order_confirmation_notification`, `send_seller_notification`, etc. | **HIGH** |
| [`product_visibility.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/product_visibility.py) | Direct `from product_visibility import ...` | `public_product_filters`, `effective_product_stock`, `homepage_item_limit` | **HIGH** |
| [`search_service.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/search_service.py) | Direct `from search_service import ...` | `validate_search_parameters`, `build_meilisearch_filter`, `build_meilisearch_sort`, `MeilisearchRetriever` | **HIGH** |
| [`search_sync.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/search_sync.py) | Direct `from search_sync import ...` | `enqueue_product_sync`, `enqueue_product_removal`, `enqueue_seller_sync` | **HIGH** |

---

## 2. API Route Distribution & Handler Breakdown (146 Endpoints)

All 146 routes are registered directly on the `app` instance in `backend/main.py`. The table groups them by operational functional domain:

| Domain / Prefix | Endpoint Count | Line Range in `main.py` | Key Operations & Handlers | Dependencies |
|---|:---:|:---:|---|---|
| **Root & Health** (`/`) | 1 | 769–771 | Root health check `GET /` | None |
| **Authentication** (`/api/auth`) | 4 | 1599–1762 | Buyer registration, Buyer login, Seller login, User logout, Me profile | `auth.py`, `models.User`, `schemas.py` |
| **Public Catalog** (`/api/products`, `/api/categories`, `/api/stores`) | 12 | 775–1589, 8360–8501, 8924–8970 | Browse catalog, product detail by slug/id, category list, seller public storefront, reviews summary | `product_visibility.py`, `search_service.py`, `models.Product` |
| **Search Engine** (`/api/search`) | 1 | 930–961 | Hybrid keyword + vector semantic search with RRF | `search_service.py`, `query_understanding.py`, `meilisearch_client.py` |
| **Buyer Addresses** (`/api/addresses`) | 5 | 6734–6877 | Address CRUD, set default shipping address | `models.UserAddress`, `get_current_user` |
| **Buyer Cart** (`/api/cart`) | 7 | 6952–7176 | Get cart, add item, update quantity, remove item, sync local items, clear cart | `models.Cart`, `models.CartItem`, `get_current_user` |
| **Buyer Wishlist** (`/api/wishlist`) | 4 | 7194–7315 | Get wishlist, toggle item, remove item, clear wishlist | `models.Wishlist`, `models.WishlistItem`, `get_current_user` |
| **Checkout & Orders** (`/api/checkout`, `/api/orders`) | 11 | 7323–8352 | Checkout summary, create order, list buyer orders, order detail, cancel order, submit return, return tracking | `models.Order`, `models.OrderItem`, `models.ReturnRequest`, `notifications.py` |
| **Support & Inquiries** (`/api/support`, `/api/products/{id}/inquiries`) | 3 | 1525–1589, 5908–5997 | Submit contact query, product Q&A inquiries | `models.SupportQuery`, `notifications.py` |
| **Seller Portal** (`/api/seller`) | 40 | 1772–3994, 4093–4944, 8505–8813 | Seller onboarding draft & apply, storefront settings, product CRUD, inventory adjustments, order fulfillment, return review & inspection, refund processing, review replies | `get_current_approved_seller`, `search_sync.py`, `models.SellerApplication`, `models.Product` |
| **Webhooks** (`/api/webhooks`) | 1 | 3998–4089 | Shiprocket return tracking webhook | `models.ReturnPickup`, `models.ReturnTrackingEvent` |
| **Admin Management** (`/api/admin`) | 58 | 4951–6726, 8821–8915, 8974–10578, 11134–11669 | Dashboard stats, user management, seller approvals, category CRUD, product moderation, financial audit, review moderation, platform settings, support queries & replies, homepage section management | `get_current_admin`, `models.AdminAuditLog`, `models.PlatformSetting`, `models.HomepageSection` |
| **Homepage Layout** (`/api/homepage`) | 1 | 11103–11126 | Public dynamic homepage layout & curated sections | `models.HomepageSection`, `models.HomepageSectionItem` |

---

## 3. Database Model Usage Matrix (28 Models)

This matrix maps each of the 28 SQLAlchemy ORM models in `backend/models.py` to the endpoints and backend subsystems that read or write them:

| Model Class | Database Table | Primary Operations | Used In Endpoints | Used In Subsystems |
|---|---|:---:|---|---|
| `User` | `users` | CRUD, Auth, Status | `/api/auth/*`, `/api/admin/users/*` | `auth.py`, `create_admin.py` |
| `SellerApplication` | `seller_applications` | Create, Review, Cooldown | `/api/seller/apply`, `/api/admin/applications/*` | `product_visibility.py` |
| `Category` | `categories` | CRUD, Slug check | `/api/categories`, `/api/admin/categories/*` | `create_tables.py`, `taxonomy.py` |
| `Product` | `products` | CRUD, Stock, Moderation | `/api/products/*`, `/api/seller/products/*`, `/api/admin/products/*` | `search_service.py`, `product_document.py` |
| `InventoryAdjustment` | `inventory_adjustments` | Insert, Audit | `/api/seller/inventory/adjust`, `/api/admin/inventory/adjust` | None |
| `Order` | `orders` | Insert, Status Update | `/api/orders/*`, `/api/seller/orders/*`, `/api/admin/orders/*` | `notifications.py` |
| `OrderItem` | `order_items` | Insert, Fulfillment | `/api/orders/*`, `/api/seller/orders/*` | `notifications.py` |
| `ReturnRequest` | `return_requests` | Create, Review, Status | `/api/orders/{id}/returns`, `/api/seller/returns/*`, `/api/admin/returns/*` | `notifications.py` |
| `ReturnPickup` | `return_pickups` | Schedule, Status | `/api/seller/returns/{id}/pickup`, `/api/webhooks/shiprocket/tracking` | `notifications.py` |
| `ReturnTrackingEvent` | `return_tracking_events` | Insert, Query | `/api/orders/{id}/returns/{rid}/tracking`, `/api/webhooks/*` | None |
| `RefundRequest` | `refund_requests` | Create, Process | `/api/seller/returns/{id}/refund`, `/api/admin/returns/{id}/refund` | `notifications.py` |
| `SupportQuery` | `support_queries` | Create, Status, Close | `/api/support/contact`, `/api/admin/support/queries/*` | `notifications.py` |
| `SupportQueryReply` | `support_query_replies` | Insert, Query | `/api/admin/support/queries/{id}/reply` | `notifications.py` |
| `RevokedToken` | `revoked_tokens` | Insert, Expiry Purge | `/api/auth/logout`, Token validation | `auth.py` (`decode_access_token`) |
| `AdminAuditLog` | `admin_audit_logs` | Insert, Query | All `/api/admin/*` mutating actions | None |
| `SearchSyncOutbox` | `search_sync_outbox` | Insert, Poll, Update | Mutating product endpoints | `search_sync.py`, `search_sync_worker.py` |
| `ProductEmbedding` | `product_embeddings` | Upsert, Vector search | `/api/search` (when semantic enabled) | `generate_embeddings.py`, `search_service.py` |
| `ProductVariant` | `product_variants` | CRUD, Stock | `/api/seller/products/{id}/variants/*` | `product_visibility.py`, `product_document.py` |
| `ProductReview` | `product_reviews` | Create, Moderate, Reply | `/api/products/{id}/reviews`, `/api/seller/reviews/*`, `/api/admin/reviews/*` | None |
| `ProductReviewVote` | `product_review_votes` | Vote, Count | `/api/products/{id}/reviews/{rid}/vote` | None |
| `UserAddress` | `user_addresses` | CRUD, Default toggle | `/api/addresses/*` | None |
| `Cart` | `carts` | Query, Clear | `/api/cart/*`, `/api/checkout/summary` | None |
| `CartItem` | `cart_items` | Insert, Update, Delete | `/api/cart/*` | None |
| `Wishlist` | `wishlists` | Query, Clear | `/api/wishlist/*` | None |
| `WishlistItem` | `wishlist_items` | Insert, Delete | `/api/wishlist/*` | None |
| `PlatformSetting` | `platform_settings` | Get, Set | `/api/admin/settings/*` | None |
| `HomepageSection` | `homepage_sections` | CRUD, Reorder | `/api/homepage`, `/api/admin/homepage/sections/*` | `main.py` (`init_homepage_sections`) |
| `HomepageSectionItem` | `homepage_section_items` | CRUD, Reorder | `/api/homepage`, `/api/admin/homepage/sections/{id}/items/*` | `main.py` |

---

## 4. Subsystem & Service Call Graph

```mermaid
flowchart TD
    subgraph Handlers ["FastAPI Route Handlers (main.py)"]
        H_Auth["Auth Routes"]
        H_Order["Order & Checkout Routes"]
        H_Return["Return & Refund Routes"]
        H_Search["Search Route"]
        H_Seller["Seller Product Routes"]
        H_Admin["Admin Moderation Routes"]
    end

    subgraph ServiceLayer ["Subsystems & Service Modules"]
        S_Notif["notifications.py<br/>(Transactional Email Engine)"]
        S_EmailTmpl["email_templates.py<br/>(HTML Layout & Builders)"]
        S_Search["search_service.py<br/>(Hybrid Search & RRF)"]
        S_MeiliClient["meilisearch_client.py<br/>(Meilisearch REST SDK)"]
        S_Outbox["search_sync.py<br/>(Transactional Outbox)"]
        S_Worker["search_sync_worker.py<br/>(Async Sync Worker)"]
        S_Doc["product_document.py<br/>(Document Transformer)"]
        S_Vis["product_visibility.py<br/>(Visibility SQL Helpers)"]
        S_Tax["taxonomy.py<br/>(Categories & Synonyms)"]
        S_Query["query_understanding.py<br/>(Text Lemmatizer)"]
        S_Embed["embeddings.py<br/>(Vector Embeddings)"]
    end

    H_Auth --> S_Notif
    H_Order --> S_Notif
    H_Return --> S_Notif
    S_Notif --> S_EmailTmpl

    H_Search --> S_Search
    S_Search --> S_Query
    S_Query --> S_Tax
    S_Search --> S_Embed
    S_Search --> S_MeiliClient
    S_Search --> S_Vis

    H_Seller --> S_Outbox
    H_Admin --> S_Outbox
    S_Worker --> S_Outbox
    S_Worker --> S_Doc
    S_Doc --> S_Vis
    S_Doc --> S_MeiliClient
```

---

## 5. Operational Script Dependencies

The standalone CLI scripts located in `backend/` have the following module requirements:

| Script File | Purpose | Modules Imported | Executed By |
|---|---|---|---|
| [`create_admin.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/create_admin.py) | Bootstrap admin account | `database.py`, `models.py`, `auth.py` | Manual CLI: `python create_admin.py` |
| [`create_tables.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/create_tables.py) | Run migrations & seed categories | `database.py`, `models.py`, `alembic` | Manual CLI: `python create_tables.py` |
| [`generate_embeddings.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/generate_embeddings.py) | Generate product vector embeddings | `database.py`, `models.py`, `embeddings.py`, `product_document.py` | Manual CLI / Cron |
| [`reindex_meilisearch.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/reindex_meilisearch.py) | Full search index rebuild | `database.py`, `models.py`, `meilisearch_client.py`, `product_document.py` | Manual CLI / Maintenance |
| [`reconcile_meilisearch.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/reconcile_meilisearch.py) | Audit and fix search drift | `database.py`, `meilisearch_client.py`, `product_document.py` | Periodic / Maintenance CLI |
| [`seed_1000_products.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/seed_1000_products.py) | Seed 1,000 marketplace products | `database.py`, `models.py` | Development seeding CLI |
| [`seed_marketplace_products.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/seed_marketplace_products.py) | Seed 30 marketplace products | `database.py`, `models.py`, `auth.py`, `main.py`, `search_service.py` | **LEGACY SEEDER** |
| [`search_sync_worker.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/search_sync_worker.py) | Background outbox daemon | `database.py`, `models.py`, `meilisearch_client.py`, `product_document.py` | Daemon / Standalone Worker |
| [`test_brevo.py`](file:///c:/Users/Asus/Desktop/MarketHub/backend/test_brevo.py) | Manual SMTP check | `aiosmtplib`, `dotenv` | **AD-HOC SCRIPT** |

---

## 6. Test Suite Coverage Matrix

The 49 test files provide test coverage across the backend subsystems as mapped below:

| Backend Subsystem / Domain | Direct Test Suites | Test Types |
|---|---|---|
| **Authentication & RBAC** | `test_role_login_matrix.py`, `test_three_role_system.py`, `test_forced_logout_and_session_expiration.py`, `test_tab_navigation_and_logout_isolation.py` | Regression, Security |
| **Seller Onboarding & Approval** | `test_seller_approval_system.py`, `test_complete_rejected_seller_flow.py`, `test_draft_submission_bug_fix.py`, `test_admin_seller_management.py` | State machine, Regression |
| **Multi-Vendor & Seller Dashboard** | `test_multi_vendor_marketplace.py`, `test_seller_dashboard_audit.py`, `test_seller_improvements.py`, `test_seller_analytics_endpoints.py`, `test_seller_storefront_navigation.py` | Isolation, Analytics |
| **Product & Inventory Management** | `test_product_and_inventory_system.py`, `test_category_deletion.py`, `test_category_homepage_sync.py`, `test_public_homepage_products.py` | CRUD, Constraints |
| **Product Detail Page (PDP) & Reviews** | `test_pdp_full_functional.py`, `test_pdp_review_endpoints.py` | Functional, Aggregation |
| **Cart, Wishlist & Checkout** | `test_cart_sync_409_fix.py`, `test_wishlist_system.py`, `test_phase1_pagination.py` | State synchronization |
| **Orders, Returns & Refunds** | `test_return_workflow.py`, `test_admin_returns_regression.py` | Workflow, Transitions |
| **Transactional Email & SMTP** | `test_email_infrastructure.py`, `test_email_integration.py` | Unit (templates), Integration |
| **Search, Meilisearch & Outbox** | `test_search_service.py`, `test_search_sync.py`, `test_persistent_outbox.py`, `test_meilisearch_client.py`, `test_reindex.py`, `test_reconciliation.py`, `test_search_relevance.py`, `test_intelligent_discovery.py`, `test_search_optimization_phase_1.py`, `backend/tests/search/*` | Integration, Benchmark |
| **Homepage Layout & Sections** | `backend/tests/test_homepage_management.py` | Admin CRUD, Curation |
| **Support & Inquiries** | `test_support_system.py`, `test_removal_verification.py` | Regression, E2E |
| **System E2E & Regressions** | `test_stage_7_e2e_audit.py`, `test_stabilization_regressions.py`, `test_phase_1_verification.py` | End-to-end integration |

