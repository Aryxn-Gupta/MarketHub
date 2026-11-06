# MarketHub - Complete Technical & Architectural Guide to Meilisearch, Semantic & Hybrid Search

**Author:** Senior Backend & Search Architecture Team  
**Audience:** Junior to Senior Engineers, Technical Mentors, Product Engineers  
**Project:** MarketHub Multi-Vendor E-Commerce Platform  
**Target Codebase Location:** `c:\Users\Asus\Desktop\MarketHub`  
**Primary Index:** `products` (Primary Key: `id`)  
**Core Technologies:** Meilisearch v1.30.1, Docker, PostgreSQL 17, FastAPI, Python 3.13, React 19, TypeScript, NVIDIA NIM (Nemotron 3.5-embed-1b)  
**Document Purpose:** Complete end-to-end reference, educational textbook, and architectural blueprint covering keyword search, transactional outbox synchronization, dense vector semantic search, Reciprocal Rank Fusion (RRF), and storefront frontend integration.

---

## Table of Contents

1. [Section 1: Introduction & The Fundamental Search Problem](#section-1-introduction--the-fundamental-search-problem)
2. [Section 2: Complete Technology Stack](#section-2-complete-technology-stack)
3. [Section 3: Comprehensive File-by-File Breakdown](#section-3-comprehensive-file-by-file-breakdown)
4. [Section 4: Meilisearch Indexing & Document Modeling](#section-4-meilisearch-indexing--document-modeling)
5. [Section 5: Complete Product Synchronization Workflow (Transactional Outbox Pattern)](#section-5-complete-product-synchronization-workflow)
6. [Section 6: Complete Search Request Workflow (End-to-End Request Trace)](#section-6-complete-search-request-workflow)
7. [Section 7: Keyword Search Architecture & Algorithmic Mechanics](#section-7-keyword-search-architecture--algorithmic-mechanics)
8. [Section 8: Semantic Search, Vector Spaces & Embeddings](#section-8-semantic-search-vector-spaces--embeddings)
9. [Section 9: Hybrid Search & Reciprocal Rank Fusion (RRF)](#section-9-hybrid-search--reciprocal-rank-fusion-rrf)
10. [Section 10: Storefront Frontend Integration (React & TypeScript)](#section-10-storefront-frontend-integration)
11. [Section 11: Catalog Maintenance, Reconciliation & Disaster Recovery](#section-11-catalog-maintenance-reconciliation--disaster-recovery)
12. [Section 12: Complete Architectural Mermaid Diagrams](#section-12-complete-architectural-mermaid-diagrams)
13. [Section 13: Current Implementation Status & Verification Audit](#section-13-current-implementation-status--verification-audit)
14. [Section 14: Operational Blueprint & Production Recommendations](#section-14-operational-blueprint--production-recommendations)
15. [Section 15: Beginner Learning Guide, FAQs, Error Handbook & Study Roadmap](#section-15-beginner-learning-guide-faqs-error-handbook--study-roadmap)

---

## Section 1: Introduction & The Fundamental Search Problem

### 1.1 What is Meilisearch?
**Meilisearch** is an open-source, high-performance, typo-tolerant search engine written in Rust. Unlike general-purpose relational databases or complex distributed log-analytics clusters (such as Elasticsearch), Meilisearch is engineered specifically for **instant, user-facing "search-as-you-type" storefront experiences**. 

It operates by building an optimized **inverted index** stored using an embedded memory-mapped database (LMDB). This enables Meilisearch to evaluate queries, compute Damerau-Levenshtein typo distances, calculate word proximity, and return relevance-ranked search results in **under 50 milliseconds**, even across large catalogs.

### 1.2 Why Meilisearch Was Introduced in MarketHub
MarketHub is a multi-vendor marketplace featuring five core product categories:
1. `Electronics` (Category ID: 1)
2. `Fashion` (Category ID: 2)
3. `Home & Living` (Category ID: 3)
4. `Books & Stationery` (Category ID: 4)
5. `Art & Collectibles` (Category ID: 5)

With a catalog exceeding 1,000 products created by numerous independent merchants, the storefront requires a search engine that:
- Instantly suggests matching products in an autocomplete dropdown as the customer types in the navigation bar.
- Gracefully handles accidental typos, transposed letters, and misspellings (e.g. matching `hedphones` to `Headphones`).
- Searches seamlessly across multiple product attributes simultaneously: product titles, categories, merchant/storefront names, technical SKUs, and detailed markdown descriptions.
- Provides dynamic category facet counts to filter search results.

### 1.3 The Problem Before Meilisearch: PostgreSQL Full-Table Scans
In earlier iterations of MarketHub, product searches relied directly on PostgreSQL queries utilizing SQL pattern matching:

```sql
-- The legacy search approach in PostgreSQL:
SELECT * FROM products 
WHERE is_active = TRUE 
  AND (name ILIKE '%phone%' OR description ILIKE '%phone%')
ORDER BY created_at DESC 
LIMIT 20;
```

This pattern suffered from severe architectural deficiencies:
1. **Unindexed Full Table Scans**: Standard B-Tree database indexes cannot index a substring with a leading wildcard (`%query%`). PostgreSQL was forced to perform sequential scans on disk across every product row and text column.
2. **Zero Typo Tolerance**: If a buyer entered `iphome` instead of `iphone`, or `sneekers` instead of `sneakers`, the `ILIKE` pattern returned zero results. In e-commerce, zero search results directly causes abandoned shopping carts and lost revenue.
3. **Absence of Relevancy Ranking**: Every product matching the `ILIKE` pattern was treated identically. A product with "phone" buried in a disclaimer at the bottom of its description was ranked identically to a flagship product whose title was "Smart Phone".
4. **Database Resource Contention**: Every keystroke from thousands of browsing shoppers dispatched expensive SQL queries to PostgreSQL. These queries consumed database worker processes, exhausted connection pools, and competed for CPU and memory with mission-critical checkout, payment, and inventory write transactions.

### 1.4 Why PostgreSQL Alone Is Not Sufficient for Storefront Search
A common engineering question is: *"Why not simply enable PostgreSQL Full-Text Search (FTS) using `tsvector` and `tsquery` with GIN indexes?"*

While PostgreSQL FTS is adequate for backend administrative filtering or document retrieval, it fails to deliver the expected modern consumer e-commerce experience:
- **Prefix Autocomplete Overhead**: To match incomplete keystrokes (such as `head` for `headphones`), PostgreSQL requires trigram indexing (`pg_trgm`). Trigram GIN indexes incur massive index storage bloat and substantial write penalties whenever products are added or updated.
- **Complex Typo Handling**: PostgreSQL does not natively support fuzzy typo matching within `tsquery`. Implementing Levenshtein distance queries requires evaluating string distance functions row-by-row, which causes unacceptable query latencies under concurrency.
- **Attribute Priority Tuning**: Meilisearch provides a declarative ranking pipeline (`words -> typo -> proximity -> attribute -> sort -> exactness`). Replicating this ranking intelligence in raw SQL requires writing brittle, multi-clause mathematical ranking formulas.
- **Compute Isolation**: Decoupling search reads into Meilisearch ensures that a massive surge in storefront browsing traffic cannot degrade database throughput or lock tables during peak sales events.

### 1.5 Division of Responsibilities: PostgreSQL vs. Meilisearch
MarketHub adopts a **Command-Query Responsibility Segregation (CQRS)** inspired architecture:

| Responsibility | PostgreSQL 17 (System of Record - SoR) | Meilisearch v1.30.1 (Search Projection) |
| :--- | :--- | :--- |
| **Data Role** | Authoritative Master Database | Read-Optimized Denormalized Search Index |
| **Guarantees** | ACID Transactions, Foreign Key Constraints | Fast Inverted Index Lookups, Typo Tolerance |
| **Write Operations** | User registration, seller applications, product creation, orders, payments, reviews, inventory adjustments | Read-only search queries from buyers; index updates received asynchronously via background worker |
| **Data Scope** | Entire business domain (active, inactive, suspended, draft, sensitive pricing, internal ledger) | **Only publicly visible, approved products** belonging to approved merchants |
| **Read Latency** | 5ms to 80ms depending on JOIN complexity and table locks | Sub-15ms for complex multi-attribute queries |
| **Fallback Strategy** | Master fallback retriever (`PostgresqlRetriever`) if Meilisearch becomes unreachable | High-availability primary query engine for all buyer-facing search queries |

---

## Section 2: Complete Technology Stack

MarketHub integrates a modern, decoupled micro-service and backend architecture:

```
+---------------------------------------------------------------------------------------+
|                                    BROWSER CLIENT                                     |
|  React 19 + TypeScript + Vite                                                        |
|  - Navbar.tsx (280ms debounced live autocomplete dropdown with <mark> highlighting)   |
|  - SearchResultsPage.tsx (Facet sidebar, price sliders, sorting, URL synchronization) |
+------------------------------------------+--------------------------------------------+
                                           | HTTP REST API (/api/search/products)
                                           v
+---------------------------------------------------------------------------------------+
|                                 FASTAPI APPLICATION                                   |
|  Python 3.13 + FastAPI + SQLAlchemy 2.0 + Pydantic v2                                 |
|  - main.py (FastAPI route controller & lifecycle startup events)                      |
|  - search_service.py (HybridSearchCoordinator, QueryAnalysis, RRF fusion)             |
|  - meilisearch_client.py (Meilisearch Python SDK 0.43.0 client singleton)            |
|  - embeddings.py (NVIDIA NIM / Gemini / OpenAI dense vector providers)               |
+---------------------+-------------------------------------------+---------------------+
                      |                                           |
     Search Queries   |                          Transactional    | Outbox Events
     & Fallback Sync  v                          Outbox Queue     v (Atomic Commits)
+----------------------------------+        +-------------------------------------------+
|        MEILISEARCH ENGINE        |        |           POSTGRESQL 17 DATABASE          |
|  Docker Container:               |        |  Port 5432                                |
|  markethub-meilisearch (v1.30.1) |        |  - products, categories, users, orders    |
|  - Inverted Index: products      |        |  - search_sync_outbox (SKIP LOCKED worker)|
|  - Primary Key: id               |        |  - product_embeddings (2048-dim JSONB)   |
+----------------------------------+        +-------------------------------------------+
```

### 2.1 Meilisearch (v1.30.1)
- **What it is**: A standalone search daemon compiled in Rust.
- **Why it is used**: Provides instant full-text search, Damerau-Levenshtein typo tolerance, custom ranking rules, and category facet distribution for the buyer storefront.
- **Where it is used**: Runs locally on `http://localhost:7700` in isolated Docker container `markethub-meilisearch`.
- **Integration module**: `backend/meilisearch_client.py`.

### 2.2 Docker
- **What it is**: An open-source container virtualization platform.
- **Why it is used**: Encapsulates Meilisearch binaries, persistent LMDB storage volumes, and port forwardings without requiring native Windows C++ compilation or manual system dependencies.
- **Where it is used**: Defined in `docker-compose.yml` or executed via Docker CLI, binding port `7700:7700`.

### 2.3 PostgreSQL (v17)
- **What it is**: Advanced open-source object-relational database management system.
- **Why it is used**: Acts as MarketHub's primary System of Record (SoR). Also hosts the `search_sync_outbox` table for transactional worker reliability and the `product_embeddings` table for semantic dense vector storage.
- **Where it is used**: Runs on `localhost:5432` connecting via `postgresql+psycopg://postgres:***@localhost:5432/markethub`.
- **Integration module**: `backend/database.py`, `backend/models.py`.

### 2.4 FastAPI & Python 3.13
- **What it is**: High-performance, asynchronous Python web framework built on Starlette and Pydantic.
- **Why it is used**: Exposes clean, OpenAPI-documented REST endpoints with automatic parameter validation, typing, and dependency-injected database sessions.
- **Where it is used**: Powers the entire MarketHub backend API located in `backend/`.
- **Integration module**: `backend/main.py`.

### 2.5 React 19 & TypeScript
- **What it is**: Modern component-based frontend framework combined with compile-time static type safety.
- **Why it is used**: Enables dynamic, reactive UI updates, debounced search requests, client-side URL parameter synchronization, and query abort signals.
- **Where it is used**: Powers the buyer storefront, seller dashboard, and admin management portals in `src/`.
- **Integration module**: `src/components/Navbar.tsx`, `src/components/SearchResultsPage.tsx`, `src/services/productService.ts`.

### 2.6 Meilisearch Python SDK (v0.43.0)
- **What it is**: Official Python client library for Meilisearch HTTP REST APIs.
- **Why it is used**: Handles HTTP connection pooling, document batch serialization, asynchronous task polling (`wait_for_task`), and index settings management.
- **Where it is used**: Used across `backend/meilisearch_client.py`, `backend/search_service.py`, `backend/search_sync_worker.py`, and `backend/reindex_meilisearch.py`.

### 2.7 Embedding Providers (NVIDIA NIM, Google Gemini, OpenAI)
- **What it is**: Remote dense vector embedding models that convert human language into high-dimensional semantic vectors.
- **Why it is used**: Powers MarketHub's **Semantic Search** and **Hybrid Search**, enabling queries like *"warm winter clothes"* to find winter jackets and wool sweaters even when the keyword "warm" is missing from the title.
- **Active Model in Code**: **NVIDIA Nemotron 3.5-embed-1b** (`nvidia/nemotron-3.5-embed-1b`, 2048 dimensions). Also includes ready-to-use providers for Google Gemini (`text-embedding-004`, 768 dimensions) and OpenAI (`text-embedding-3-small`, 1536 dimensions).
- **Where it is used**: `backend/embeddings.py`, `backend/generate_embeddings.py`.

### 2.8 SQLAlchemy 2.0 & Alembic
- **What it is**: Python Object Relational Mapper (ORM) and database schema migration framework.
- **Why it is used**: Translates Python classes (`Product`, `ProductEmbedding`, `SearchSyncOutbox`) into SQL schemas, manages database connection pools, executes `FOR UPDATE SKIP LOCKED` transactions, and applies schema versioning.
- **Where it is used**: `backend/models.py`, `backend/database.py`, `backend/alembic/versions/`.

---

## Section 3: Comprehensive File-by-File Breakdown

This section details every backend and frontend file involved in the MarketHub search pipeline. Each file is analyzed with respect to its responsibilities, function signatures, caller relationships, inputs/outputs, and role in the global workflow.

---

### 3.1 `backend/meilisearch_client.py`
- **Why it exists**: Serves as the centralized, thread-safe gateway to the Meilisearch cluster. Eliminates connection leaks, encapsulates index configuration, enforces schema integrity, and normalizes SDK compatibility quirks.
- **Key Responsibilities**:
  1. Validates required environment variables (`MEILI_HOST`, `MEILI_MASTER_KEY`, `MEILI_INDEX`).
  2. Implements a thread-safe singleton pattern (`_client_instance`, `_client_lock`) for `meilisearch.Client`.
  3. Declares canonical index settings: searchable, filterable, and sortable attributes, ranking rules, typo tolerance, and taxonomy synonyms.
  4. Provides safe index health check and non-destructive index provisioning (`ensure_products_index_initialized`).
  5. Fixes the known Pydantic v2 `TypoTolerance` `.get()` attribute error in Meilisearch Python SDK 0.43.0 (`_normalize_typo_tolerance`).
- **Important Functions**:
  - `validate_config() -> None`: Checks presence of host, key, and index name; raises `RuntimeError` if missing.
  - `get_meilisearch_client() -> meilisearch.Client`: Returns singleton client; instantiates lazily on first access.
  - `get_products_index(index_uid: str | None = None) -> Index`: Returns Meilisearch `Index` handle for the catalog.
  - `check_meilisearch_health(index_uid: str | None = None) -> dict[str, Any]`: Verifies connectivity, index existence, primary key match (`id`), and retrieves active settings.
  - `_normalize_typo_tolerance(val: Any) -> dict[str, Any]`: Bridges SDK 0.43.0 model vs dictionary discrepancy, converting Pydantic `TypoTolerance` models into standardized dictionaries.
  - `_normalize_synonyms(syn_dict: dict[str, list[str]] | None) -> dict[str, list[str]]`: Sorts and lowercases synonyms for deterministic drift detection.
  - `configure_products_index(index: Index | None = None) -> dict[str, Any]`: Audits and idempotently applies search attributes, filter attributes, sort attributes, ranking rules, typo tolerance, and synonyms.
  - `ensure_products_index_initialized(client: meilisearch.Client | None = None) -> Index`: Called on FastAPI startup. Verifies or creates the `products` index with primary key `id` and applies initial configuration.
- **Inputs & Outputs**:
  - Inputs: Environment variables (`MEILI_HOST`, `MEILI_MASTER_KEY`), index UID strings.
  - Outputs: `meilisearch.Client` instances, `meilisearch.index.Index` objects, health dictionaries.
- **Callers**: Called by `main.py` (lifespan startup), `search_service.py` (query execution), `search_sync_worker.py` (document additions/deletions), `reconcile_meilisearch.py` (integrity checks), and `reindex_meilisearch.py` (bulk imports).
- **Callees**: Calls `meilisearch.Client`, `meilisearch.index.Index`, `taxonomy.derive_meilisearch_synonyms()`.

---

### 3.2 `backend/search_service.py`
- **Why it exists**: Contains the core domain logic for querying products. Orchestrates multi-stage retrieval, semantic embedding generation, keyword matching, fallback mechanisms, and Reciprocal Rank Fusion (RRF).
- **Key Responsibilities**:
  1. Validates and sanitizes incoming user search parameters (`q`, `category_id`, `min_price`, `max_price`, `in_stock`, `seller_id`, `sort`, `page`, `limit`).
  2. Analyzes query strings (`QueryAnalysis`) for category intent, brand terms, and normalized tokens.
  3. Formulates Meilisearch filter expressions (`category_id = 1 AND price >= 100`) and sort parameters.
  4. Manages 4 modular retrievers implementing `BaseSearchRetriever`:
     - `MeilisearchRetriever`: Executes fast keyword search with typo tolerance and category faceting.
     - `SemanticVectorRetriever`: Executes dense vector semantic search against PostgreSQL `product_embeddings`.
     - `PostgresqlRetriever`: Executes safe SQL regex fallback search if Meilisearch is offline.
     - `HybridSearchCoordinator`: Combines Meilisearch and Semantic retrievers using Reciprocal Rank Fusion (RRF).
- **Important Classes & Functions**:
  - `class QueryAnalysis`: Dataclass holding `raw_query`, `normalized_query`, `detected_category_id`, `intent_keywords`, `is_empty`.
  - `validate_search_parameters(...) -> tuple[str | None, int | None, float | None, float | None, bool | None, int | None, str, int, int]`: Clamps page numbers, enforces limit bounds (1-100), and validates sort keys.
  - `build_meilisearch_filter(...) -> str | None`: Translates relational filters into Meilisearch filter string expressions.
  - `build_meilisearch_sort(sort: str) -> list[str]`: Maps `price_asc` -> `["price:asc"]`, `price_desc` -> `["price:desc"]`, `newest` -> `["created_at:desc"]`, `relevance` -> `[]`.
  - `normalize_meilisearch_hit(hit: dict[str, Any], query_str: str | None = None) -> PublicProductItem`: Maps raw JSON documents to validated storefront Pydantic models.
  - `execute_postgresql_fallback_search(...) -> SearchProductsResponse`: Master fallback using PostgreSQL word-boundary regex patterns (`\yterm\y`).
  - `class HybridSearchCoordinator`: Manages hybrid multi-stage retrieval, RRF scoring, fallback decision matrix, and pagination.
  - `search_products(db: Session, ...) -> SearchProductsResponse`: Public facade called directly by the FastAPI router.
- **Callers**: Invoked by `backend/main.py` (`@app.get("/api/search/products")`).
- **Callees**: Calls `meilisearch_client.get_products_index()`, `embeddings.get_embedding_provider()`, `models.ProductEmbedding`, `product_document.resolve_seller_name()`.

---

### 3.3 `backend/search_sync_worker.py`
- **Why it exists**: Standalone background worker process that guarantees eventual consistency between PostgreSQL and Meilisearch using the **Transactional Outbox Pattern**.
- **Key Responsibilities**:
  1. Polls the `search_sync_outbox` table in a resilient background thread or daemon loop.
  2. Claims pending jobs using non-blocking row-level database locks (`SELECT ... FOR UPDATE SKIP LOCKED`).
  3. Executes outbox actions:
     - `SYNC_PRODUCT`: Re-serializes product from PostgreSQL; if eligible, upserts into Meilisearch and syncs vector embedding; if ineligible, deletes from Meilisearch and purges vector embedding.
     - `REMOVE_PRODUCT`: Deletes document from Meilisearch and purges embedding from `product_embeddings`.
     - `SYNC_SELLER`: Bulk-syncs all products belonging to a merchant (e.g. upon seller approval) and purges any ineligible products.
     - `RECONCILE_PRODUCTS`: Triggers bulk catalog reindexing.
  4. Enforces exponential backoff (`min(300, 2 ** retry_count)`) and routes perpetually failing jobs to `DEAD_LETTER` after 5 attempts.
  5. Recovers abandoned jobs from crashed worker instances (`recover_abandoned_jobs`).
- **Important Functions**:
  - `SearchSyncWorker.recover_abandoned_jobs(db: Session) -> int`: Identifies jobs stuck in `PROCESSING` status with stale timestamps (>5 minutes) and resets them to `PENDING`.
  - `SearchSyncWorker.claim_jobs(db: Session) -> list[int]`: Claims up to `batch_size` jobs atomically using `SKIP LOCKED`.
  - `SearchSyncWorker.process_job(db: Session, job_id: int) -> bool`: Executes document transformation and Meilisearch/embedding API calls.
  - `SearchSyncWorker._sync_product_embedding(db: Session, product_id: int, doc: dict)`: Generates and upserts vector embeddings into PostgreSQL `product_embeddings`.
  - `SearchSyncWorker._purge_product_embedding(db: Session, product_id: int)`: Deletes vector embedding row from PostgreSQL.
  - `SearchSyncWorker.run() -> None`: Main worker loop with configurable sleep interval (`poll_interval=1.5s`).
- **Callers**: Executed as a background daemon process (`python backend/search_sync_worker.py`) or imported in tests.
- **Callees**: Calls `models.SearchSyncOutbox`, `models.ProductEmbedding`, `meilisearch_client.get_products_index()`, `product_document.build_product_document()`, `embeddings.get_embedding_provider()`.

---

### 3.4 `backend/search_sync.py`
- **Why it exists**: High-level transactional outbox helper module used by FastAPI routes to enqueue synchronization tasks atomically within existing database transactions.
- **Key Responsibilities**:
  1. Creates `SearchSyncOutbox` records within the caller's active database transaction.
  2. Provides convenience helper functions for all product and seller lifecycle events.
  3. Includes an in-memory queue fallback (`InMemorySearchSyncOutbox`) for environments or tests where the outbox table is bypassed.
- **Important Functions**:
  - `enqueue_outbox_job(db: Session, action: str, entity_type: str, entity_id: int | None = None, payload: dict | None = None) -> SearchSyncOutbox`: Inserts outbox record with UUID job tracking.
  - `enqueue_product_sync(db: Session, product_id: int) -> SearchSyncOutbox`: Enqueues `SYNC_PRODUCT` event.
  - `enqueue_product_removal(db: Session, product_id: int) -> SearchSyncOutbox`: Enqueues `REMOVE_PRODUCT` event.
  - `enqueue_seller_sync(db: Session, seller_id: int) -> SearchSyncOutbox`: Enqueues `SYNC_SELLER` event.
  - `enqueue_reconciliation(db: Session) -> SearchSyncOutbox`: Enqueues `RECONCILE_PRODUCTS` event.
- **Callers**: Called by `backend/main.py` whenever a seller creates, edits, or deletes a product, or when an admin approves a seller.
- **Callees**: Calls `models.SearchSyncOutbox`.

---

### 3.5 `backend/product_document.py`
- **Why it exists**: Canonical document serialization engine. Translates relational PostgreSQL `Product` entities, foreign keys, and merchant records into clean, denormalized Meilisearch document dictionaries.
- **Key Responsibilities**:
  1. Enforces **MarketHub Storefront Eligibility Business Rules** in a single reusable query (`get_eligible_products_query`).
  2. Resolves merchant storefront names with prioritized fallbacks (`store_name` -> `business_name` -> `company_name` -> User `full_name`).
  3. Formats prices as floats rounded to 2 decimal places.
  4. Formats timestamps as ISO-8601 UTC strings.
  5. Eliminates N+1 database queries through eager outer joins.
- **Important Functions**:
  - `get_eligible_products_query(db: Session)`: Returns an optimized SQLAlchemy query filtering strictly for:
    - `Product.is_active == True`
    - `Product.moderation_status == "APPROVED"`
    - `SellerApplication.status == "APPROVED"`
    - `Product.price > 0`
  - `resolve_seller_name(user: User | None, app: SellerApplication | None) -> str`: Extracts merchant store name.
  - `build_product_document(db: Session, product_id: int) -> dict[str, Any] | None`: Returns indexed document dict for an eligible product, or `None` if the product is ineligible.
  - `build_product_documents(db: Session, product_ids: list[int] | None = None) -> list[dict[str, Any]]`: Bulk serializes eligible products in a single database pass.
- **Callers**: Called by `search_sync_worker.py`, `reindex_meilisearch.py`, `reconcile_meilisearch.py`, `generate_embeddings.py`.
- **Callees**: Queries `models.Product`, `models.Category`, `models.User`, `models.SellerApplication`.

---

### 3.6 `backend/reconcile_meilisearch.py`
- **Why it exists**: Production audit and reconciliation CLI tool. Compares PostgreSQL's eligible products against Meilisearch's indexed documents to detect and repair index drift.
- **Key Responsibilities**:
  1. **Read-Only by Default**: Audits the search index and generates a detailed discrepancy report without writing changes.
  2. **Surgical Repair Mode (`--repair`)**: Only modifies drifted, missing, or stale documents. Never wipes or recreates the index.
  3. Detects:
     - Missing documents (present and eligible in PostgreSQL, missing in Meilisearch).
     - Stale documents (indexed in Meilisearch, but deleted or ineligible in PostgreSQL).
     - Field-level discrepancies (`name`, `price`, `stock_quantity`, `category_id`, `category_name`, `seller_name`, `is_available`).
- **Important Functions**:
  - `reconcile_index(repair: bool = False, db: Session | None = None) -> dict[str, Any]`: Executes reconciliation audit and optional repair.
  - `main()`: Command-line entrypoint supporting flags `--repair`, `--format {json,text}`, `--output FILE`.
- **Callers**: Executed by DevOps engineers, system cron jobs, or administrator CLI.
- **Callees**: Calls `product_document.get_eligible_products_query()`, `meilisearch_client.get_products_index()`.

---

### 3.7 `backend/reindex_meilisearch.py`
- **Why it exists**: Full bulk reindexing CLI utility. Imports the entire eligible PostgreSQL product catalog into Meilisearch.
- **Key Responsibilities**:
  1. Initializes or verifies the `products` index settings prior to ingestion.
  2. Reads all eligible products in memory-efficient batches (default: 500 records).
  3. Upserts documents idempotently using primary key `id`.
  4. Waits for asynchronous task completion (`client.wait_for_task`) and validates task status.
- **Important Functions**:
  - `reindex_all_products(batch_size: int = 500, wait: bool = True, db: Session | None = None) -> dict[str, Any]`: Executes bulk import and returns execution metrics.
  - `main()`: CLI interface accepting `--batch-size` and `--no-wait`.
- **Callers**: Invoked during initial platform deployment, major schema migrations, or disaster recovery.
- **Callees**: Calls `product_document.build_product_documents()`, `meilisearch_client.ensure_products_index_initialized()`.

---

### 3.8 `backend/embeddings.py`
- **Why it exists**: Core vector mathematics and remote embedding model integration module.
- **Key Responsibilities**:
  1. Implements **pure Python Cosine Similarity** with L2 Euclidean normalization, zero-division guards, dimension mismatch handling, and floating-point clamping.
  2. Defines the abstract `BaseEmbeddingProvider` interface.
  3. Integrates concrete REST providers:
     - `NvidiaEmbeddingProvider`: Connects to NVIDIA NIM (`nvidia/nemotron-3.5-embed-1b`, 2048 dimensions).
     - `GeminiEmbeddingProvider`: Connects to Google Gemini API (`text-embedding-004`, 768 dimensions).
     - `OpenAIEmbeddingProvider`: Connects to OpenAI API (`text-embedding-3-small`, 1536 dimensions).
     - `UnavailableEmbeddingProvider`: Safe fallback when API credentials are absent.
  4. Exposes singleton factory `get_embedding_provider()`.
- **Important Functions**:
  - `cosine_similarity(vec1: Sequence[float] | None, vec2: Sequence[float] | None) -> float`: Computes $(u \cdot v) / (\|u\|_2 \cdot \|v\|_2)$ with epsilon guard `1e-9` and clamping $[-1.0, 1.0]$.
  - `get_embedding_provider() -> BaseEmbeddingProvider`: Factory resolving provider from `EMBEDDING_PROVIDER` env variable.
- **Callers**: Called by `search_service.py` (query embedding), `generate_embeddings.py` (bulk vectors), `search_sync_worker.py` (lifecycle vector sync).
- **Callees**: Uses standard `httpx` / `requests` libraries to communicate with AI provider endpoints.

---

### 3.9 `backend/generate_embeddings.py`
- **Why it exists**: Administrative CLI script to batch-generate and persist dense vector embeddings for all eligible marketplace products into PostgreSQL `product_embeddings`.
- **Key Responsibilities**:
  1. Constructs standardized structured text representations for each product:
     `Product: {name}. Category: {category}. Store: {store}. SKU: {sku}. Description: {description}`
  2. Computes SHA-256 fingerprints to skip unchanged products (idempotent & resumable).
  3. Batches remote API calls to maximize throughput and respect rate limits.
  4. Stores 2048-dimensional float vectors as JSONB arrays in PostgreSQL.
- **Important Functions**:
  - `build_product_text_representation(...) -> str`: Standardizes product metadata string for the embedding model.
  - `compute_text_hash(text: str) -> str`: Returns SHA-256 hexadecimal hash.
  - `generate_all_embeddings(...) -> dict[str, Any]`: Orchestrates batch embedding generation with transaction checkpoints.
- **Callers**: Invoked via CLI (`python backend/generate_embeddings.py`).
- **Callees**: Calls `product_document.get_eligible_products_query()`, `embeddings.get_embedding_provider()`, `models.ProductEmbedding`.

---

### 3.10 `backend/taxonomy.py`
- **Why it exists**: Authoritative catalog knowledge base and taxonomy registry for MarketHub's 5 core categories.
- **Key Responsibilities**:
  1. Defines strongly-typed category hierarchies, subcategories, and canonical vocabulary.
  2. Maps broad search intents (e.g. `clothing`, `apparel` -> Category 2 `Fashion`).
  3. Maps thematic intents (e.g. `winter wear` -> coats, jackets, thermal wear).
  4. **Automatically derives bidirectional synonyms** for Meilisearch index configuration (`derive_meilisearch_synonyms`), eliminating brittle manual synonym dictionaries.
- **Important Functions**:
  - `derive_meilisearch_synonyms() -> dict[str, list[str]]`: Generates bidirectional synonym mappings from the taxonomy registry.
  - `get_taxonomy_by_category_id(category_id: int) -> CategoryTaxonomy | None`: Retrieves taxonomy metadata.
- **Callers**: Called by `meilisearch_client.py` (index synonyms), `search_service.py` (intent detection).

---

### 3.11 `backend/main.py`
- **Why it exists**: Main entrypoint for the FastAPI application. Declares HTTP routes, middleware, CORS, database session dependencies, and application lifecycle events.
- **Key Responsibilities**:
  1. Implements `@app.on_event("startup")` lifecycle hook: verifies Meilisearch connectivity and auto-initializes the `products` index.
  2. Exposes `@app.get("/api/search/products", response_model=SearchProductsResponse)`: the dedicated marketplace search endpoint.
  3. Enqueues outbox events across product and seller CRUD endpoints (`enqueue_product_sync`, `enqueue_product_removal`, `enqueue_seller_sync`).
- **Callers**: Invoked by ASGI servers (Uvicorn / Gunicorn).
- **Callees**: Calls `search_service.search_products()`, `meilisearch_client.ensure_products_index_initialized()`, `search_sync.py`.

---

### 3.12 `backend/models.py`
- **Why it exists**: Centralized SQLAlchemy ORM declarative model definitions for PostgreSQL tables.
- **Search-Relevant Models**:
  - `Product`: Core product entity (`id`, `name`, `sku`, `price`, `stock_quantity`, `category_id`, `seller_id`, `moderation_status`, `is_active`, `description`).
  - `SearchSyncOutbox`: Persistent outbox table (`id`, `job_id`, `action`, `entity_type`, `entity_id`, `status`, `retry_count`, `next_retry_at`, `locked_at`).
  - `ProductEmbedding`: Dense vector storage table (`id`, `product_id`, `embedding` [JSONB], `dimensions`, `model_name`, `content_hash`).

---

### 3.13 `backend/schemas.py`
- **Why it exists**: Pydantic v2 schemas defining request validation, serialization, and OpenAPI contract definitions.
- **Search-Relevant Schemas**:
  - `PublicProductItem`: Individual storefront product card serialization schema.
  - `SearchProductsResponse`: Comprehensive search API response payload containing:
    - `products: list[PublicProductItem]`
    - `total: int`
    - `page: int`
    - `limit: int`
    - `total_pages: int`
    - `category_facets: dict[str, int]`
    - `search_mode: str` (`hybrid`, `keyword`, `semantic_fallback`, `postgresql_fallback`)
    - `query: str | None`

---

### 3.14 `src/services/productService.ts`
- **Why it exists**: Frontend TypeScript API client abstraction. Encapsulates network calls to backend search endpoints.
- **Key Responsibilities**:
  1. Serializes frontend filter parameters into URL search query parameters.
  2. Implements `AbortSignal` support to enable canceling inflight requests during fast typing.
  3. Formulates structured error handling and JSON parsing.
- **Important Functions**:
  - `searchProducts(params?: SearchProductsParams, signal?: AbortSignal): Promise<SearchProductsResponse>`: Performs `GET /api/search/products`.
- **Callers**: Called by `Navbar.tsx` (live autocomplete) and `SearchResultsPage.tsx` (catalog search).

---

### 3.15 `src/components/Navbar.tsx`
- **Why it exists**: Global navigation header for the storefront.
- **Search Features**:
  1. Live search input with **280ms debounce** timer.
  2. Automatically instantiates `AbortController` to cancel stale suggestions when a user keeps typing.
  3. Renders live autocomplete dropdown displaying up to 6 top matching products.
  4. Features **`<mark className="navbar-search-highlight">`** substring highlighting on matching terms.
  5. Implements outside-click and `Escape` key dismissal.
  6. Submits full query to `/search?q=...` upon pressing `Enter` or clicking "View all results".

---

### 3.16 `src/components/SearchResultsPage.tsx`
- **Why it exists**: Full-page dedicated marketplace search and discovery interface.
- **Search Features**:
  1. Sidebar filters: Category selection, minimum and maximum price inputs, in-stock availability checkbox.
  2. Sorting options: `relevance`, `price_asc`, `price_desc`, `newest`.
  3. Numbered pagination (12 products per page).
  4. URL Synchronization: Uses `window.history.replaceState` to reflect active filters in the browser address bar (`/search?q=phone&category_id=1&sort=price_asc`).
  5. Displays dynamic category facet counts (`Electronics (42)`, `Fashion (18)`).
  6. Displays transparent search mode badge (`hybrid`, `keyword`, etc.).

---

## Section 4: Meilisearch Indexing & Document Modeling

### 4.1 What Does "Indexing" Mean?
In computer science and search engineering, **indexing** is the process of converting unstructured or semi-structured data (such as product rows in a SQL database) into an optimized, highly searchable data structure known as an **inverted index**.

#### Relational Table vs. Inverted Index Analogy
- In a **PostgreSQL relational table**, data is stored row-by-row:
  - *Row 101*: "Wireless Noise-Canceling Headphones"
  - *Row 102*: "Mechanical Gaming Keyboard"
  - *Row 103*: "Wireless Ergonomic Mouse"
  To find which rows contain the word "Wireless", PostgreSQL must scan through Row 101, Row 102, and Row 103 sequentially.

- In a **Meilisearch Inverted Index**, the relationship is inverted—storing tokens mapped to document IDs, like the index at the back of a textbook:
  - `"wireless"` -> `[Doc 101, Doc 103]`
  - `"noise-canceling"` -> `[Doc 101]`
  - `"headphones"` -> `[Doc 101]`
  - `"mechanical"` -> `[Doc 102]`
  - `"gaming"` -> `[Doc 102]`
  - `"keyboard"` -> `[Doc 102]`
  - `"ergonomic"` -> `[Doc 103]`
  - `"mouse"` -> `[Doc 103]`

When a buyer types `"wireless"`, Meilisearch immediately looks up the key `"wireless"` in memory and instantly returns `Doc 101` and `Doc 103` in less than 2 milliseconds, without reading any other documents.

---

### 4.2 Product Document Schema & Serialization
Meilisearch indexes flat or nested JSON documents. In MarketHub, relational data from `products`, `categories`, `users`, and `seller_applications` is denormalized into a structured JSON document via `backend/product_document.py`.

#### Canonical Document JSON Structure:
```json
{
  "id": 101,
  "name": "Sony WH-1000XM5 Wireless Headphones",
  "sku": "ELEC-1001",
  "description": "Industry-leading noise cancellation with two processors and eight microphones for unprecedented sound purity.",
  "price": 399.99,
  "stock_quantity": 45,
  "category_id": 1,
  "category_name": "Electronics",
  "seller_id": 4,
  "seller_name": "Apex Sound & Vision",
  "is_available": true,
  "created_at": "2026-03-15T10:30:00Z"
}
```

#### Serialization Implementation (`backend/product_document.py`):
```python
def _format_row_to_document(row: Any) -> dict[str, Any]:
    prod = row[0]
    cat_name = row[1]
    user_obj = row[2]
    app_obj = row[3]

    price_float = format_price(prod.price)
    resolved_seller = resolve_seller_name(user_obj, app_obj)
    is_avail = compute_availability_status(prod.stock_quantity)

    return {
        "id": int(prod.id),
        "name": str(prod.name).strip(),
        "sku": str(prod.sku).strip() if prod.sku else None,
        "description": str(prod.description).strip() if prod.description else "",
        "price": price_float,
        "stock_quantity": int(prod.stock_quantity or 0),
        "category_id": int(prod.category_id),
        "category_name": str(cat_name).strip() if cat_name else "Uncategorized",
        "seller_id": int(prod.seller_id),
        "seller_name": resolved_seller,
        "is_available": is_avail,
        "created_at": datetime_to_timestamp(prod.created_at),
    }
```

---

### 4.3 Index Settings & Configuration
All Meilisearch settings are configured programmatically in `backend/meilisearch_client.py` and applied during startup via `configure_products_index()`.

#### 1. Primary Key:
```python
EXPECTED_PRIMARY_KEY: str = "id"
```
Every document must have a unique identifier. In MarketHub, the document `id` directly matches the integer primary key `products.id` from PostgreSQL.

#### 2. Searchable Attributes (Priority Ordered):
```python
SEARCHABLE_ATTRIBUTES: list[str] = [
    "name",
    "sku",
    "category_name",
    "description",
    "seller_name",
]
```
The order of attributes defines their **relevance ranking weight**. If a search term matches a product's `name`, it is ranked higher than a product where that same word only appears in the `description` or `seller_name`.

#### 3. Filterable Attributes:
```python
FILTERABLE_ATTRIBUTES: list[str] = [
    "category_id",
    "price",
    "stock_quantity",
    "seller_id",
]
```
Attributes that can be used in boolean and comparison filter expressions (e.g. `category_id = 1 AND price >= 100 AND price <= 500`).

#### 4. Sortable Attributes:
```python
SORTABLE_ATTRIBUTES: list[str] = [
    "price",
    "created_at",
]
```
Allows buyers to sort search results by `price:asc`, `price:desc`, or `created_at:desc` (newest arrivals).

#### 5. Ranking Rules (Tie-Breaking Pipeline):
Meilisearch processes search matches through a sequential multi-stage ranking pipeline:
```python
RANKING_RULES: list[str] = [
    "words",
    "typo",
    "proximity",
    "attribute",
    "sort",
    "exactness",
]
```
- **`words`**: Documents containing *more* of the query words rank higher than documents containing fewer.
- **`typo`**: Documents with *fewer* typos rank higher than documents with more typos.
- **`proximity`**: Documents where the search words appear *closer together* rank higher.
- **`attribute`**: Documents matching higher-priority searchable attributes (`name` > `sku` > `category_name` > `description`) rank higher.
- **`sort`**: Applies user-specified sorting rules (if requested).
- **`exactness`**: Documents containing the *exact* query string rank higher than those matching via prefixes or synonyms.

#### 6. Typo Tolerance Configuration:
```python
TYPO_TOLERANCE_SETTINGS: dict[str, Any] = {
    "enabled": True,
    "minWordSizeForTypos": {
        "oneTypo": 5,   # Words with < 5 characters allow 0 typos (e.g. 'sony')
        "twoTypos": 9,  # Words with 5-8 chars allow 1 typo; words >= 9 chars allow 2 typos
    },
    "disableOnAttributes": [
        "sku",          # Typo tolerance is strictly disabled on SKUs!
    ],
}
```
> [!IMPORTANT]
> **Why disable typo tolerance on `sku`?**  
> In e-commerce, SKUs are exact technical codes (e.g. `ELEC-1001` vs `ELEC-1002`). Allowing typos on SKUs would cause an exact search for item 1001 to return item 1002, resulting in wrong shipments and seller confusion.

#### 7. Taxonomy-Backed Synonyms:
Derived dynamically from `backend/taxonomy.py`:
- `headphones` <-> `earphones`, `headset`, `earbuds`
- `jacket` <-> `coat`, `outerwear`, `parka`
- `laptop` <-> `notebook`, `chromebook`, `macbook`

---

### 4.4 MarketHub Product Eligibility Business Rules
Not all products in the database should be exposed to public buyers. MarketHub strictly enforces **4 Eligibility Business Rules**:

```
                               PostgreSQL Product Row
                                         |
                                         v
                     +---------------------------------------+
                     | 1. Is Product Active?                 | ---> NO: Exclude from Meilisearch
                     |    (product.is_active == True)        |
                     +-------------------+-------------------+
                                         | YES
                                         v
                     +---------------------------------------+
                     | 2. Is Moderation Status Approved?     | ---> NO: Exclude from Meilisearch
                     |    (moderation_status == 'APPROVED')  |
                     +-------------------+-------------------+
                                         | YES
                                         v
                     +---------------------------------------+
                     | 3. Is Seller Application Approved?    | ---> NO: Exclude from Meilisearch
                     |    (seller_application == 'APPROVED') |
                     +-------------------+-------------------+
                                         | YES
                                         v
                     +---------------------------------------+
                     | 4. Is Price Strictly Positive?        | ---> NO: Exclude from Meilisearch
                     |    (product.price > 0.00)             |
                     +-------------------+-------------------+
                                         | YES
                                         v
                           ELIGIBLE PRODUCT FOR SEARCH
                       (Serialized & Indexed in Meilisearch)
```

These rules are encapsulated in `get_eligible_products_query()` in `backend/product_document.py`. Any product failing even one criterion is excluded from Meilisearch and has its vector embedding purged from PostgreSQL.

---

## Section 5: Complete Product Synchronization Workflow

### 5.1 The Dual-Write Problem & The Transactional Outbox Pattern
In distributed systems, updating both a primary database (PostgreSQL) and a search index (Meilisearch) within the same HTTP request is known as the **Dual-Write Anti-Pattern**:

```
[Storefront HTTP Request]
           |
           +---> 1. Write to PostgreSQL (DB Commit)
           |
           +---> 2. Write to Meilisearch (HTTP POST) ❌ NETWORK FAILURE / TIMEOUT!
```

If the Meilisearch HTTP call fails, times out, or the worker process crashes between step 1 and step 2:
- The product exists in PostgreSQL, but will **never appear in search results**.
- Conversely, if Meilisearch succeeds but the PostgreSQL transaction subsequently rolls back, **"ghost" products** appear in search results that do not exist in the database.

#### The MarketHub Solution: Transactional Outbox Pattern
MarketHub solves this by writing an outbox event into the `search_sync_outbox` table **inside the exact same ACID database transaction** as the product modification. Either both the product change and the outbox event commit together, or neither does:

```
[Seller Updates Product]
           |
     BEGIN TRANSACTION
           |---> UPDATE products SET price = 299.99 WHERE id = 101;
           |---> INSERT INTO search_sync_outbox (action, entity_id, status) 
           |     VALUES ('SYNC_PRODUCT', 101, 'PENDING');
     COMMIT TRANSACTION  <--- ATOMIC GUARANTEE!
           |
     (HTTP Request Returns Immediately with 200 OK)
           |
     [Background Outbox Worker]
           |---> Polls 'search_sync_outbox' with SKIP LOCKED
           |---> Re-serializes product from DB
           |---> Upserts into Meilisearch
           |---> Updates PostgreSQL vector embedding
           |---> Marks Outbox Job 'SUCCEEDED'
```

---

### 5.2 The Outbox Table Schema (`search_sync_outbox`)
Defined in `backend/models.py`:

```python
class SearchSyncOutbox(Base):
    __tablename__ = "search_sync_outbox"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(String(36), unique=True, nullable=False, index=True) # UUIDv4
    action = Column(String(50), nullable=False) # SYNC_PRODUCT, REMOVE_PRODUCT, SYNC_SELLER
    entity_type = Column(String(50), nullable=False, default="product")
    entity_id = Column(Integer, nullable=True, index=True)
    payload = Column(JSON, nullable=True)
    status = Column(String(20), nullable=False, default="PENDING", index=True)
    retry_count = Column(Integer, nullable=False, default=0)
    max_retries = Column(Integer, nullable=False, default=5)
    last_error = Column(Text, nullable=True)
    next_retry_at = Column(DateTime(timezone=True), nullable=True, index=True)
    locked_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)
```

#### Job Status Lifecycle:
1. `PENDING`: Initial state upon creation. Ready to be claimed by an outbox worker.
2. `PROCESSING`: Claimed by a worker; locked with a timestamp (`locked_at`).
3. `SUCCEEDED`: Verified successful synchronization with Meilisearch and vector embeddings.
4. `DEAD_LETTER`: Permanently failed after exceeding `max_retries` (default: 5). Preserved for operational auditing.

---

### 5.3 Detailed Trace of the 7 Lifecycle Events

#### 1. Seller Creates a Product:
- Route: `POST /api/seller/products` (`backend/main.py`)
- Action: Inserts row into `products` with `moderation_status='PENDING'`.
- Outbox Call: `enqueue_product_sync(db, new_product.id)`.
- Worker Behavior: Reads product from PostgreSQL. Because `moderation_status` is `PENDING`, `build_product_document()` returns `None`. Worker ensures the product is not in Meilisearch.

#### 2. Seller Updates a Product:
- Route: `PUT /api/seller/products/{id}` (`backend/main.py`)
- Action: Updates title, price, or description in `products`.
- Outbox Call: `enqueue_product_sync(db, product.id)`.
- Worker Behavior: Reads product. If eligible, upserts document to Meilisearch with primary key `id`. Re-generates embedding in `product_embeddings` if content has changed.

#### 3. Seller Deletes a Product:
- Route: `DELETE /api/seller/products/{id}` (`backend/main.py`)
- Action: Deletes row from `products` or sets `is_active=False`.
- Outbox Call: `enqueue_product_removal(db, product.id)`.
- Worker Behavior: Calls `index.delete_documents([product_id])`. Purges embedding row from `product_embeddings`.

#### 4. Seller Changes Product Stock:
- Route: `POST /api/seller/inventory/adjustments` (`backend/main.py`)
- Action: Adjusts `stock_quantity`.
- Outbox Call: `enqueue_product_sync(db, product_id)`.
- Worker Behavior: Upserts updated `stock_quantity` and re-computed `is_available` boolean into Meilisearch.

#### 5. Admin Approves or Rejects a Product:
- Route: `PUT /api/admin/products/{id}/moderation` (`backend/main.py`)
- Action: Updates `moderation_status` to `'APPROVED'` or `'REJECTED'`.
- Outbox Call: `enqueue_product_sync(db, product.id)`.
- Worker Behavior:
  - If `APPROVED`: Serializes product, pushes to Meilisearch, generates semantic embedding.
  - If `REJECTED`: Product becomes ineligible; worker removes it from Meilisearch and deletes its vector embedding.

#### 6. Seller Application Gets Approved:
- Route: `PUT /api/admin/sellers/{application_id}/review` (`backend/main.py`)
- Action: Updates `seller_applications.status = 'APPROVED'`.
- Outbox Call: `enqueue_seller_sync(db, seller_user_id)`.
- Worker Behavior: Queries all products owned by that seller. Serializes all eligible products in a bulk batch to Meilisearch and generates their dense vector embeddings.

#### 7. Product Becomes Inactive:
- Route: Admin or Seller sets `is_active = False`.
- Outbox Call: `enqueue_product_sync(db, product.id)`.
- Worker Behavior: Fails eligibility check #1. Worker deletes document from Meilisearch and purges vector embedding from `product_embeddings`.

---

### 5.4 Concurrency Control: `SELECT ... FOR UPDATE SKIP LOCKED`
To allow multiple background workers to run concurrently without race conditions or duplicate task executions, the worker claims jobs using PostgreSQL's row-level locking with `SKIP LOCKED`:

```python
jobs = (
    db.query(SearchSyncOutbox)
    .filter(
        SearchSyncOutbox.status == "PENDING",
        or_(
            SearchSyncOutbox.next_retry_at <= now_utc,
            SearchSyncOutbox.next_retry_at.is_(None),
        ),
    )
    .order_by(SearchSyncOutbox.next_retry_at.asc().nullsfirst(), SearchSyncOutbox.id.asc())
    .limit(self.batch_size)
    .with_for_update(skip_locked=True)  # <--- CRITICAL FOR MULTI-WORKER SAFETY
    .all()
)
```

- When **Worker A** executes this query, PostgreSQL locks the returned rows for Worker A's transaction.
- If **Worker B** executes the same query at the exact same millisecond, PostgreSQL does not wait; it **skips the locked rows** and immediately claims the next batch of unassigned jobs.

---

### 5.5 Retries, Exponential Backoff & Dead-Letter Handling
If Meilisearch is temporarily unreachable during job execution:
1. The worker catches the exception and rolls back the transaction.
2. The worker increments `job.retry_count += 1`.
3. If `retry_count < max_retries`:
   - Calculates exponential backoff:
     $$	ext{backoff\_sec} = \min(300, 2^{	ext{retry\_count}})$$
     *(Attempt 1: 2s, Attempt 2: 4s, Attempt 3: 8s, Attempt 4: 16s, Attempt 5: 32s)*
   - Updates `job.next_retry_at = now() + backoff_sec`.
   - Resets status to `PENDING`.
4. If `retry_count >= max_retries`:
   - Transitions `job.status = 'DEAD_LETTER'`.
   - Records the sanitized error message in `job.last_error`.
   - Logs an alert for operations.

---

### 5.6 Abandoned Lock Recovery
If a worker container crashes, runs out of memory, or is abruptly terminated while executing jobs:
- Those jobs remain stuck in `status='PROCESSING'` with a populated `locked_at` timestamp.
- On every poll loop, `recover_abandoned_jobs()` checks for jobs where:
  `status == 'PROCESSING' AND (locked_at < now() - 5 minutes OR locked_at IS NULL)`
- These stale jobs are automatically reclaimed, their retry count is incremented, and they are safely rescheduled as `PENDING`.

---

## Section 6: Complete Search Request Workflow

This section traces a live search request step-by-step from the moment a buyer types into the browser search bar until the matching products are rendered on the screen.

```
[Storefront User Types: 'wireles headphone']
                    |
                    v
[Navbar.tsx: 280ms Debounce + AbortController]
                    |
                    v
[productService.ts: searchProducts()]
                    |
                    v  HTTP GET /api/search/products?q=wireles+headphone&limit=6
+-----------------------------------------------------------------------------------+
| FASTAPI BACKEND (main.py: search_marketplace_products)                            |
|                   |                                                               |
|                   v                                                               |
|   [search_service.py: search_products()]                                          |
|   1. validate_search_parameters()                                                 |
|   2. QueryAnalysis (normalizes query to 'wireless headphone')                     |
|                   |                                                               |
|                   v                                                               |
|   [HybridSearchCoordinator.search()]                                              |
|   +---------------------------------------+-----------------------------------+   |
|   | 1. MeilisearchRetriever               | 2. SemanticVectorRetriever        |   |
|   |    - Typo tolerance catches 'wireles' |    - NVIDIA Nemotron 3.5-embed-1b |   |
|   |    - Filter: category/price/stock     |    - Cosine similarity in Python  |   |
|   |    - Returns top keyword hits         |    - Returns top vector hits      |   |
|   +---------------------------------------+-----------------------------------+   |
|                   |                                   |                           |
|                   +-----------------+-----------------+                           |
|                                     |                                             |
|                                     v                                             |
|                   [Reciprocal Rank Fusion (RRF)]                                  |
|                   Combines ranks: RRF(d) = sum(w / (k + rank))                    |
|                   search_mode = 'hybrid'                                          |
|                                     |                                             |
|                                     v                                             |
|                   [SearchProductsResponse Schema Serialization]                   |
+-------------------------------------+---------------------------------------------+
                                      | HTTP 200 OK (JSON)
                                      v
[SearchResultsPage.tsx / Navbar.tsx Dropdown]
- Renders product cards with images, prices, stock badges
- Highlights matching keywords using <mark>
- Updates browser URL: /search?q=wireless+headphones
```

---

### 6.1 Step 1: User Types in Storefront (`src/components/Navbar.tsx`)
When a shopper clicks the search bar in the global navigation header and types `"wireles headphone"`:
1. `handleInputChange` fires on every keystroke, updating the internal React state `searchQuery`.
2. A **280ms debounce timer** prevents firing network requests on every individual character.
3. If the user continues typing before 280ms elapses, the previous timer is canceled via `clearTimeout(timer)` and an `AbortController.abort()` cancels any in-flight HTTP request.

```typescript
// From src/components/Navbar.tsx:
useEffect(() => {
  const trimmed = searchQuery.trim()
  if (!trimmed) return

  const controller = new AbortController()
  const timer = setTimeout(() => {
    setIsLoadingSuggestions(true)

    // Dispatches request with AbortSignal
    searchProducts({ q: trimmed, limit: 6 }, controller.signal)
      .then((res) => {
        setSuggestions(res.products || [])
        setTotalMatchesCount(res.total || 0)
        setIsLoadingSuggestions(false)
      })
      .catch((err: unknown) => {
        if (err instanceof Error && err.name === 'AbortError') return
        setIsLoadingSuggestions(false)
      })
  }, 280)

  return () => {
    clearTimeout(timer)
    controller.abort() // <--- Cancels stale network request
  }
}, [searchQuery])
```

---

### 6.2 Step 2: Frontend Service Request (`src/services/productService.ts`)
The `searchProducts` function constructs the query string and initiates a `fetch()` call:

```typescript
// From src/services/productService.ts:
export async function searchProducts(
  params?: SearchProductsParams,
  signal?: AbortSignal
): Promise<SearchProductsResponse> {
  const url = PUBLIC_ENDPOINTS.SEARCH_PRODUCTS(params)
  const response = await fetch(url, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  })

  if (!response.ok) {
    throw new Error(`Search request failed (HTTP ${response.status})`)
  }

  return await response.json()
}
```

The resulting HTTP request:
```http
GET /api/search/products?q=wireles+headphone&page=1&limit=20&sort=relevance HTTP/1.1
Host: localhost:8000
Accept: application/json
```

---

### 6.3 Step 3: FastAPI Route Handler (`backend/main.py`)
FastAPI receives the request at line 538 of `backend/main.py`:

```python
@app.get("/api/search/products", response_model=SearchProductsResponse)
def search_marketplace_products(
    q: str | None = Query(None, description="Search query string"),
    category_id: int | None = Query(None, description="Filter by category ID"),
    min_price: float | None = Query(None, ge=0, description="Minimum price filter"),
    max_price: float | None = Query(None, ge=0, description="Maximum price filter"),
    in_stock: bool | None = Query(None, description="Filter only in-stock products"),
    seller_id: int | None = Query(None, description="Filter by seller ID"),
    sort: str = Query("relevance", description="Sort option: relevance, price_asc, price_desc, newest"),
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    limit: int = Query(20, ge=1, le=100, description="Results per page (max 100)"),
    db: Session = Depends(get_db),
):
    return search_service.search_products(
        db=db,
        q=q,
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
        in_stock=in_stock,
        seller_id=seller_id,
        sort=sort,
        page=page,
        limit=limit,
    )
```

FastAPI automatically validates that `min_price >= 0`, `page >= 1`, and `limit <= 100`. It injects a clean database session `db` via `Depends(get_db)`.

---

### 6.4 Step 4: Parameter Validation & Query Analysis (`backend/search_service.py`)
In `backend/search_service.py`:
1. `validate_search_parameters()` sanitizes inputs and validates that `min_price <= max_price`.
2. `QueryAnalysis` inspects the query string:
   - Strips excess whitespace and normalizes punctuation.
   - Detects category intent keywords (e.g. if the user typed "fashion shoes", it detects category 2 `Fashion`).
   - Identifies whether the query contains exact SKUs or model numbers.

---

### 6.5 Step 5: Multi-Stage Hybrid Retrieval (`HybridSearchCoordinator`)
The coordinator executes two parallel retrieval strategies:

#### 1. Keyword Retrieval (`MeilisearchRetriever`):
- Connects to Meilisearch via `meilisearch_client.get_products_index()`.
- Formulates filter expression (e.g. `category_id = 1 AND stock_quantity > 0`).
- Executes `index.search("wireles headphone", { "limit": 60, "facets": ["category_name"] })`.
- Meilisearch's typo tolerance immediately matches `"wireles"` -> `"wireless"` with 1 typo.
- Returns top relevance-ranked keyword hits.

#### 2. Semantic Retrieval (`SemanticVectorRetriever`):
- Generates a 2048-dimensional dense vector for `"wireles headphone"` using `NvidiaEmbeddingProvider.generate_query_embedding()`.
- Queries PostgreSQL `product_embeddings` table for eligible products.
- Computes `cosine_similarity(query_vector, doc_vector)` in Python.
- Filters out hits below the similarity threshold (`0.55`).
- Returns top semantic hits sorted by similarity score.

---

### 6.6 Step 6: Reciprocal Rank Fusion (RRF)
The coordinator fuses both candidate result lists into a unified ranking:
$$RRF(d) = rac{1.0}{60 + 	ext{rank}_{	ext{keyword}}(d)} + rac{0.8}{60 + 	ext{rank}_{	ext{semantic}}(d)}$$

- Products appearing near the top of **both** lists receive the highest fused scores.
- The fused list is sliced for the requested page (`offset = (page - 1) * limit`).
- Sets `search_mode = "hybrid"`.

---

### 6.7 Step 7: Response Serialization & Storefront Rendering
The backend serializes the result into `SearchProductsResponse`:

```json
{
  "products": [
    {
      "id": 101,
      "name": "Sony WH-1000XM5 Wireless Headphones",
      "price": 399.99,
      "stock_quantity": 45,
      "category_id": 1,
      "category_name": "Electronics",
      "store_name": "Apex Sound & Vision",
      "is_available": true
    }
  ],
  "total": 14,
  "page": 1,
  "limit": 20,
  "total_pages": 1,
  "category_facets": {
    "Electronics": 14
  },
  "search_mode": "hybrid",
  "query": "wireles headphone"
}
```

The React storefront receives the payload:
- `Navbar.tsx` displays the top 6 items in the autocomplete dropdown with highlighted matches (`Sony WH-1000XM5 <mark>Wireless Headphones</mark>`).
- If on `SearchResultsPage.tsx`, the catalog renders product cards, updates category facets in the sidebar, and synchronizes the browser address bar to `/search?q=wireles+headphone`.

---

## Section 7: Keyword Search Architecture & Algorithmic Mechanics

### 7.1 How Keyword Search Works in Meilisearch
At the core of Meilisearch's keyword engine is a highly optimized pipeline written in Rust that processes text through five phases:
1. **Normalization**: Accented characters are decomposed, punctuation is separated, and all characters are lowercased (e.g. `Café` -> `cafe`).
2. **Tokenization**: Text is split into discrete word tokens based on whitespace and script boundaries.
3. **Prefix Matching**: By default, the last token in a query is treated as a prefix. For example, typing `"smar pho"` matches documents containing `"smart phone"` or `"smart phonograph"`.
4. **Typo Tolerance Evaluation**: Evaluates whether unmatched tokens can be resolved using Damerau-Levenshtein distance within the configured thresholds.
5. **Synonym Graph Expansion**: Replaces or supplements tokens with their taxonomy-defined synonyms.

---

### 7.2 Typo Tolerance Mechanics (Damerau-Levenshtein Distance)
The **Damerau-Levenshtein distance** measures the minimum number of single-character operations required to transform one string into another. The supported operations are:
1. **Insertion**: `ipone` -> `iphone` (distance: 1)
2. **Deletion**: `headpphones` -> `headphones` (distance: 1)
3. **Substitution**: `iphome` -> `iphone` (distance: 1)
4. **Transposition**: `snekaers` -> `sneakers` (distance: 1 - swapping two adjacent letters)

#### MarketHub's Configured Word-Size Bounds:
```python
TYPO_TOLERANCE_SETTINGS = {
    "enabled": True,
    "minWordSizeForTypos": {
        "oneTypo": 5,   # Minimum word length to permit 1 typo
        "twoTypos": 9,  # Minimum word length to permit 2 typos
    },
    "disableOnAttributes": ["sku"],
}
```

- Words with **1 to 4 characters** (e.g. `sony`, `nike`, `book`): **0 typos allowed**. This prevents short words from colliding with unrelated terms (e.g. `sony` colliding with `sony` vs `son` or `tony`).
- Words with **5 to 8 characters** (e.g. `laptop`, `jacket`, `iphone`): **Up to 1 typo allowed**.
- Words with **9 or more characters** (e.g. `headphones`, `smartphone`): **Up to 2 typos allowed** (e.g. `headphnes` -> `headphones`).

---

### 7.3 Bidirectional Taxonomy Synonym Expansion
Instead of hardcoding flat synonym dictionaries, MarketHub derives synonyms directly from `backend/taxonomy.py`:

```python
def derive_meilisearch_synonyms() -> dict[str, list[str]]:
    synonyms = {}
    for cat in TAXONOMY_REGISTRY.values():
        for ptype in cat.product_types:
            all_variants = [ptype.canonical_term] + list(ptype.equivalent_terms)
            for term in all_variants:
                synonyms[term] = [other for other in all_variants if other != term]
    return synonyms
```

#### Derived Mappings Example:
- `"earphones"` -> `["earbuds", "headphones", "headset"]`
- `"headset"` -> `["earbuds", "earphones", "headphones"]`
- `"notebook"` -> `["chromebook", "laptop", "macbook"]`

When a buyer searches for `"headset"`, Meilisearch automatically indexes and queries all equivalent terms symmetrically, ensuring 100% catalog recall.

---

### 7.4 Filter & Sort Expression Builders
To prevent query injection and ensure strict Meilisearch syntax compliance, filter strings are constructed through `build_meilisearch_filter()`:

```python
def build_meilisearch_filter(
    category_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    in_stock: bool | None = None,
    seller_id: int | None = None,
) -> str | None:
    clauses = []
    if category_id is not None:
        clauses.append(f"category_id = {category_id}")
    if min_price is not None:
        clauses.append(f"price >= {min_price}")
    if max_price is not None:
        clauses.append(f"price <= {max_price}")
    if in_stock is True:
        clauses.append("stock_quantity > 0")
    if seller_id is not None:
        clauses.append(f"seller_id = {seller_id}")

    return " AND ".join(clauses) if clauses else None
```

#### Sorting Mapping (`build_meilisearch_sort`):
| Frontend Sort Key | Meilisearch Parameter | Behavior |
| :--- | :--- | :--- |
| `relevance` | `[]` (empty list) | Pure relevance ranking via ranking rules |
| `price_asc` | `["price:asc"]` | Lowest price first |
| `price_desc` | `["price:desc"]` | Highest price first |
| `newest` | `["created_at:desc"]` | Most recently added products first |

---

### 7.5 Master Fallback: PostgreSQL Regex Search (`PostgresqlRetriever`)
If the Docker container running Meilisearch crashes, runs out of memory, or experiences a network partition, the search pipeline **never displays an error page to buyers**. Instead, `PostgresqlRetriever` automatically catches the communication failure and executes a fallback SQL query.

#### Regex Word-Boundary Pattern:
```python
# From backend/search_service.py:
def execute_postgresql_fallback_search(...):
    # Construct word-boundary regex patterns (\y in PostgreSQL regex)
    clean_words = [w for w in re.split(r"\s+", q_clean) if len(w) >= 2]
    patterns = [f"\\y{re.escape(w)}" for w in clean_words]
    
    # Query with ILIKE and regex operators (~*)
    conditions = []
    for pattern in patterns:
        conditions.append(
            or_(
                Product.name.op("~*")(pattern),
                Product.description.op("~*")(pattern),
                Product.sku.ilike(f"%{q_clean}%"),
                Category.name.ilike(f"%{q_clean}%"),
            )
        )
```

The fallback retriever executes the query, computes dynamic category facets in pure SQL using `GROUP BY`, and returns a `SearchProductsResponse` with:
```json
"search_mode": "postgresql_fallback"
```
This guarantees 99.99% storefront uptime even during complete search infrastructure outages.

---
