# MarketHub — Meilisearch & Hybrid Search Architecture Setup Guide

This document describes the operational architecture, setup procedures, and operational maintenance for MarketHub's enterprise search pipeline, combining Meilisearch keyword search, PostgreSQL dense vector semantic search, and Reciprocal Rank Fusion (RRF).

---

## 1. System Architecture

```
                                      +---------------------------------------------+
                                      |            Vite + React 19 Frontend         |
                                      |  (Navbar Dropdown, Search Results Page, UI) |
                                      +----------------------+----------------------+
                                                             |
                                                             | GET /api/search/products
                                                             v
+-----------------------------------------------------------------------------------------------------------------+
|                                              FastAPI Search Service                                             |
|                                                                                                                 |
|    +-----------------------------+                                                                              |
|    | Query Understanding Engine  | (Normalization, Singularity/Plurality, Thematic Concept Expansion)           |
|    +--------------+--------------+                                                                              |
|                   |                                                                                             |
|                   v                                                                                             |
|    +-----------------------------+                                                                              |
|    |   HybridSearchCoordinator   |                                                                              |
|    +-------+--------------+------+                                                                              |
|            |              |                                                                                     |
|   Keyword  |              | Semantic Vector                                                                     |
|   Channel  |              | Channel                                                                             |
|            v              v                                                                                     |
|  +------------------+   +------------------------+                                                              |
|  |   Meilisearch    |   |  SemanticVector        |                                                              |
|  |    Retriever     |   |      Retriever         |                                                              |
|  +--------+---------+   +-----------+------------+                                                              |
|           |                         |                                                                           |
|           |                         v                                                                           |
|           |             +------------------------+                                                              |
|           |             | BaseEmbeddingProvider  | (Gemini / OpenAI REST API via httpx/requests)                |
|           |             +-----------+------------+                                                              |
|           |                         | Query Vector                                                              |
|           |                         v                                                                           |
|           |             +------------------------+                                                              |
|           |             | Cosine Similarity (Py) | (Pre-filtered eligible candidate items)                      |
|           |             +-----------+------------+                                                              |
|           |                         |                                                                           |
|           +------------+------------+                                                                           |
|                        |                                                                                        |
|                        v                                                                                        |
|         +------------------------------+                                                                        |
|         | Reciprocal Rank Fusion (RRF) | RRF(d) = sum( w_m / (k + rank_m(d)) )                                  |
|         |    & Facet Distribution      | Deterministic tie-breaking on RRF score & Product ID                   |
|         +------------------------------+                                                                        |
|                        |                                                                                        |
|                        v                                                                                        |
|         +------------------------------+                                                                        |
|         | Transparent Multi-Tier       | 1. hybrid -> 2. keyword -> 3. semantic_fallback -> 4. postgres_fallback|
|         | Fallback Pipeline            |                                                                        |
|         +------------------------------+                                                                        |
+-----------------------------------------------------------------------------------------------------------------+
```

### Data Synchronization Flow (Transactional Outbox Pattern)

```
[Product Mutation in FastAPI]
        │
        ▼ (Single Atomic Transaction)
┌──────────────────────────────────────────────┐
│  PostgreSQL Database                         │
│  - Commit product/seller changes             │
│  - Insert event into search_sync_outbox      │
└──────────────────────┬───────────────────────┘
                       │
                       ▼ (SELECT ... FOR UPDATE SKIP LOCKED)
┌──────────────────────────────────────────────┐
│  SearchSyncWorker (Embedded or Standalone)   │
│  - Builds authoritative product document     │
│  - Upserts / Deletes in Meilisearch          │
│  - Updates vector in product_embeddings      │
│  - Exponential backoff & dead-letter queue   │
└──────────────────────────────────────────────┘
```

---

## 2. Environment Variables

Configure the following variables in `backend/.env` (see `backend/.env.example`):

| Variable | Default Value | Required? | Description |
| :--- | :--- | :---: | :--- |
| `MEILI_HOST` | `http://localhost:7700` | **Yes** | URL of the running Meilisearch server. |
| `MEILI_MASTER_KEY` | *(Required)* | **Yes** | Master authentication key for Meilisearch API. |
| `MEILI_INDEX` | `products` | **Yes** | Name of the primary products search index. |
| `ENABLE_MEILISEARCH_AUTO_INIT` | `true` | No | Auto-provisions and synchronizes index settings at FastAPI startup. |
| `ENABLE_EMBEDDED_SEARCH_WORKER` | `true` | No | Runs the Outbox worker in a background thread inside FastAPI. Set `false` when running dedicated worker processes. |
| `ENABLE_SEMANTIC_SEARCH` | `false` | No | Activates semantic vector retrieval and hybrid RRF search. Set `true` once embedding keys are added. |
| `EMBEDDING_PROVIDER` | `gemini` | No | Embedding provider service: `gemini` or `openai`. |
| `EMBEDDING_MODEL` | `text-embedding-004` | No | Name of embedding model (`text-embedding-004` for Gemini, `text-embedding-3-small` for OpenAI). |
| `GEMINI_API_KEY` | *(Empty)* | If Gemini | Google AI API key for Gemini embeddings. |
| `OPENAI_API_KEY` | *(Empty)* | If OpenAI | OpenAI API key for text embeddings. |
| `SEMANTIC_MIN_SIMILARITY` | `0.55` | No | Minimum cosine similarity threshold (range 0.0 to 1.0) for semantic candidate qualification. |
| `HYBRID_SEARCH_STRATEGY` | `rrf` | No | Ranking fusion algorithm: Reciprocal Rank Fusion (`rrf`). |
| `HYBRID_RRF_K` | `60` | No | Smoothing constant $k$ in RRF formula ($RRF = \sum \frac{w}{k + rank}$). |
| `HYBRID_WEIGHT_KEYWORD` | `1.0` | No | Weight multiplier for keyword search results in RRF. |
| `HYBRID_WEIGHT_SEMANTIC` | `0.8` | No | Weight multiplier for dense semantic vector results in RRF. |

---

## 3. Provider Configuration

MarketHub uses native REST API integrations (via pre-installed `httpx`/`requests` libraries) without requiring heavy proprietary SDKs.

### Option A: Google Gemini (Recommended)
1. Generate an API key in Google AI Studio.
2. In `backend/.env`:
   ```env
   ENABLE_SEMANTIC_SEARCH=true
   EMBEDDING_PROVIDER=gemini
   EMBEDDING_MODEL=text-embedding-004
   GEMINI_API_KEY=your_gemini_api_key_here
   SEMANTIC_MIN_SIMILARITY=0.55
   ```

### Option B: OpenAI
1. Generate an API key in the OpenAI Developer Platform.
2. In `backend/.env`:
   ```env
   ENABLE_SEMANTIC_SEARCH=true
   EMBEDDING_PROVIDER=openai
   EMBEDDING_MODEL=text-embedding-3-small
   OPENAI_API_KEY=your_openai_api_key_here
   SEMANTIC_MIN_SIMILARITY=0.55
   ```

### Diagnostic Fallback
If `ENABLE_SEMANTIC_SEARCH=true` is set but the API key is missing, `get_embedding_provider()` activates `UnavailableEmbeddingProvider`. The search service detects `is_available() == False` and automatically falls back to Meilisearch keyword matching or PostgreSQL direct queries without throwing exceptions or logging keys.

---

## 4. Migration Instructions

To provision the `product_embeddings` table and foreign key cascade indexes in PostgreSQL:

```powershell
# Open terminal in backend directory
cd C:\Users\Asus\Desktop\MarketHub\backend

# Execute Alembic migration
.\.venv\Scripts\alembic.exe upgrade head
```

### Rollback (if needed):
```powershell
.\.venv\Scripts\alembic.exe downgrade -1
```

---

## 5. Meilisearch Index Auto-Configuration

The index settings are managed idempotently by `ensure_products_index_initialized()` in `backend/meilisearch_client.py`. When FastAPI starts, it verifies or creates the index automatically:

- **Primary Key**: `id`
- **Searchable Attributes (Tuned for SKU Relevance)**:
  `["name", "sku", "category_name", "description", "seller_name"]`
- **Filterable Attributes**:
  `["category_id", "price", "stock_quantity", "seller_id"]`
- **Sortable Attributes**:
  `["price", "created_at"]`
- **Ranking Rules**:
  `["words", "typo", "proximity", "attribute", "sort", "exactness"]`
- **Typo Tolerance**:
  - `disableOnAttributes`: `["sku"]` (prevents false positive fuzzy matches on SKU identifiers)
  - `minWordSizeForTypos`: `{"oneTypo": 5, "twoTypos": 9}`
- **Synonyms**:
  Authoritative marketplace taxonomy synonyms automatically derived from `backend/taxonomy.py`.

---

## 6. Initial Ingestion & Embedding Generation

### Step 1: Bulk Indexing into Meilisearch
Populate the Meilisearch index with all eligible products from PostgreSQL:

```powershell
cd C:\Users\Asus\Desktop\MarketHub\backend
.\.venv\Scripts\python.exe reindex_meilisearch.py --batch-size 500
```

### Step 2: Batch Vector Embedding Generation
Generate dense vector embeddings for eligible products:

```powershell
cd C:\Users\Asus\Desktop\MarketHub\backend

# Dry-run audit to preview products needing embeddings:
.\.venv\Scripts\python.exe generate_embeddings.py --dry-run

# Run batch generation (resumable; skips unchanged items):
.\.venv\Scripts\python.exe generate_embeddings.py --batch-size 20 --delay 0.2

# Force regeneration for all items (e.g., after changing models):
.\.venv\Scripts\python.exe generate_embeddings.py --force --batch-size 20
```

---

## 7. Outbox Worker Lifecycle

The transactional outbox guarantees that whenever a product is created, updated, approved, or deleted, both Meilisearch documents and semantic embeddings stay synchronized.

### Embedded Mode (Default for Development)
FastAPI launches the worker in a background daemon thread (`EmbeddedSearchSyncWorkerThread`) upon startup. No extra terminal is required.

### Standalone Worker Mode (Production)
For high-traffic production environments, set `ENABLE_EMBEDDED_SEARCH_WORKER=false` in `backend/.env` and run dedicated worker processes:

```powershell
cd C:\Users\Asus\Desktop\MarketHub\backend
.\.venv\Scripts\python.exe search_sync_worker.py --poll-interval 1.0 --batch-size 20
```

### Concurrency & Fault Tolerance:
- **SKIP LOCKED**: Multiple worker instances can run concurrently across containers without lock contention.
- **Abandoned Job Recovery**: If a worker process crashes while holding jobs in `PROCESSING`, other workers reclaim them after 5 minutes.
- **Exponential Backoff**: Transient failures retry after 2s, 4s, 8s, 16s... up to 5 retries.
- **Dead-Letter Handling**: Jobs exceeding 5 retries move to `DEAD_LETTER` with sanitized error messages.

---

## 8. Integrity Audit & Drift Reconciliation

To inspect parity between PostgreSQL, Meilisearch, and `product_embeddings`:

```powershell
cd C:\Users\Asus\Desktop\MarketHub\backend

# 1. Read-only audit (reports missing, stale, or drifted records):
.\.venv\Scripts\python.exe reconcile_meilisearch.py

# 2. Detailed discrepancy reporting:
.\.venv\Scripts\python.exe reconcile_meilisearch.py --verbose

# 3. Surgical repair mode (upserts missing docs, purges stale docs, cleans orphan vectors):
.\.venv\Scripts\python.exe reconcile_meilisearch.py --repair
```

---

## 9. Operational Startup Guide (Windows)

To start the complete MarketHub search stack on Windows:

### Terminal 1: Meilisearch (Docker)
```powershell
docker start markethub-meilisearch
# Verify running:
docker ps --filter "name=markethub-meilisearch"
```

### Terminal 2: FastAPI Backend
```powershell
cd C:\Users\Asus\Desktop\MarketHub\backend
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
```

### Terminal 3: React Frontend
```powershell
cd C:\Users\Asus\Desktop\MarketHub
npm run dev
```

### Verification Endpoints:
- Frontend: `http://localhost:5173`
- Backend API Docs: `http://localhost:8000/docs`
- Search API: `GET http://localhost:8000/api/search/products?q=iphone`
- Outbox Status: `GET http://localhost:8000/api/search/outbox/status`
- Meilisearch Health: `GET http://localhost:7700/health`

