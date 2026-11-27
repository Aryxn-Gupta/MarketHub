# MarketHub AI-Powered Product Discovery Implementation Report

## 1. Previous vs. New Architecture

### Previous Architecture (Why Irrelevant Products Appeared)
1. **Frontend (`src/components/Navbar.tsx`, `src/pages/buyer/SearchResultsPage.tsx`)**:
   - Both Navbar live typeahead (280ms debounce) and submitted search called `GET /api/search/products` identically.
2. **Query Understanding (`backend/query_understanding.py`)**:
   - `analyze_query()` was **100% deterministic** (regex, hardcoded `_HINGLISH_TOKEN_MAP`, `_SPECIFIC_PRODUCT_TERMS`, and `THEMATIC_INTENTS`).
   - Groq (`GroqLLMProvider`) and Ollama (`OllamaLLMProvider`) in `backend/app/services/llm_provider.py` were **only** used in `trend_ai_service.py` (Trending Now), never in `/api/search/products`.
3. **Why `saree` Returned `Silk Screen Print`**:
   - `"saree"` was absent from `_SPECIFIC_PRODUCT_TERMS`, so `analyze_query("saree")` fell through to `intent_scope="direct"` with `required_product_terms=[]`.
   - Meilisearch's 1-typo tolerance on 5-letter words (`minWordSizeForTypos.oneTypo = 5`) matched `"saree"` against words like `"rare"` in `Art & Collectibles` (`Gallery Rare Signed Silk Screen Print`, etc.), returning 22 hits.
   - `validate_and_rank_search_items()` had no product-type or category constraint for `"saree"`, passing all 22 `Silk Screen Print` hits directly to the user.

### New Architecture (AI-Powered Query Understanding + Hybrid Retrieval + Hybrid Validation)
1. **Submitted Search vs. Typeahead (`suggest=true`)**:
   - `Navbar.tsx` passes `suggest=true` to `GET /api/search/products`, which reads the AI intent cache if warm and **never** triggers synchronous Groq/Ollama calls on keystrokes.
   - `SearchResultsPage.tsx` (submitted search) uses full AI-powered discovery (`suggest=false`).
2. **AI Query Understanding (`backend/ai_search_service.py` -> `understand_query_with_ai`)**:
   - Uses **Groq (`openai/gpt-oss-120b`)** as primary and **Ollama (`qwen3:4b`)** as automatic fallback via `LLMProviderManager.complete_json_with_fallback()`.
   - Extracts Pydantic-validated `AIQueryIntent` (product type, valid MarketHub category slugs across all 8 categories, brand/model, attributes, occasion/use, `intent_scope`, `canonical_english_query`, `search_terms`, `required_product_terms`, confidence, ambiguity).
   - Supports English, Hindi, and Hinglish naturally without giant keyword dictionaries, with thread-safe TTL+LRU caching (512 entries, 15m TTL).
3. **Real Catalog Retrieval & RRF (`backend/search_service.py`)**:
   - Uses `canonical_english_query` and `search_terms` to drive `MeilisearchRetriever`, `SemanticVectorRetriever` (existing 768-dim Ollama `nomic-embed-text:latest` embeddings in PostgreSQL JSONB), and `PostgresqlRetriever` fallback, fused with existing RRF (`k=60`, `weight_keyword=1.0`, `weight_semantic=0.8`).
4. **Hybrid Deterministic + Batch AI Relevance Validation (`validate_and_rank_search_items` + `evaluate_candidates_with_ai`)**:
   - Enforces hard product-type, brand/model, category compatibility (when AI confidence >= 0.85), and explicit attribute constraints.
   - Evaluates uncertain/direct/ambiguous/non-winter thematic candidates in **one batch LLM call** (max 20 candidates, never 1 call per product).
   - Never relaxes relevance constraints to pad empty results.

---

## 2. Exact Groq / Ollama Integration Points

- **`backend/app/services/llm_provider.py`**:
  - Added `GroqLLMProvider.complete_json()`, `OllamaLLMProvider.complete_json()`, and `LLMProviderManager.complete_json_with_fallback()` with secret masking (`sanitize_llm_error`) and automatic transient/validation failover.
- **`backend/ai_search_service.py`**:
  - `understand_query_with_ai()`: Primary Groq (`SEARCH_GROQ_TIMEOUT_SECONDS=8.0`), fallback Ollama `qwen3:4b` (`SEARCH_OLLAMA_TIMEOUT_SECONDS=25.0`), validated via `AIQueryIntent`.
  - `evaluate_candidates_with_ai()`: Single batch relevance judge validated via `AIBatchRelevanceResult` and cached via `_TTLLRUCache`.
- **`backend/query_understanding.py`**:
  - `analyze_query(..., use_ai=True, allow_llm=True)` enriches `QueryAnalysis` via `_build_analysis_from_ai_intent()` and falls back cleanly to deterministic analysis if both providers fail.
- **`backend/search_service.py` & `backend/app/api/routes/search.py`**:
  - `/api/search/products` accepts `suggest: bool = False`, passes `allow_llm=not suggest`, and attaches safe `search_diagnostics` to `SearchProductsResponse` (`backend/app/schemas/base.py`).
- **`src/components/Navbar.tsx`, `src/constants/auth.ts`, `src/types/product.ts`**:
  - `Navbar.tsx` passes `suggest: true` for debounced typeahead; `SearchResultsPage.tsx` runs full AI search.

---

## 3. Query Understanding Examples (Observed Live)

| Raw Query | Provider | Canonical English Query | Intent Scope | Required Terms / Categories |
|---|---|---|---|---|
| `saree` | `groq` (`openai/gpt-oss-120b`) | `saree` | `specific_product` | `["saree", ...]`, `fashion` (2) |
| `hoodie` | `groq` | `hoodie` | `specific_product` | `["hoodie", ...]`, `fashion` (2) |
| `chashma` | `groq` | `sunglasses` | `specific_product` | `["sunglasses", ...]`, `fashion` (2) |
| `sardi me pehenne ke garam kapde` | `ollama` (`qwen3:4b` fallback) | `warm winter clothes` | `broad_thematic` | `fashion` (2) |
| `headphnes` | `ollama` (`qwen3:4b` fallback) | `headphones` | `specific_product` | `["headphones", ...]`, `high-end-audio` (52) |
| `submarine` | `groq` | `submarine` | `ambiguous` | `[]` |

---

## 4. Product Retrieval & Relevance Validation

- **Retrieval**:
  - `MeilisearchRetriever` filters by high-confidence AI categories (`category_id` / `category_id IN [...]`) and expands `broad_thematic` queries across `expanded_search_terms`.
  - `SemanticVectorRetriever` embeds `canonical_english_query` using existing `nomic-embed-text:latest` (768-dim) without regenerating catalog embeddings.
  - `HybridSearchCoordinator` fuses keyword + semantic hits via RRF (`k=60`).
- **Validation**:
  - Specific product and brand/model queries enforce title whole-word match for `required_product_terms`, all tokens of `brand_or_model`, category compatibility (`confidence >= 0.85`), and explicit requested attributes.
  - Uncertain/direct/ambiguous queries are evaluated in a single batch LLM call (`evaluate_candidates_with_ai`, max 20 candidates), keeping only `relevant=True` with `confidence >= 0.60`.
  - Empty/non-matching queries return `total=0`, `products=[]`, `search_mode="empty"`, and accurate `category_facets={}`.

---

## 5. Groq Failure & Ollama Fallback Evidence

Simulated Groq transient failure (`LLMTransientError("Simulated Groq 429 rate limit")` on `GroqLLMProvider.complete_json`) against live PostgreSQL + Meilisearch + Ollama (`qwen3:4b`):

- `'saree'` -> `total=0`, `mode=empty`, `provider='ollama'`, `model='qwen3:4b'`, `fallback_used=True`, `latency_ms=12095.91` (end-to-end `14587.2ms`)
- `'chashma'` -> `total=10`, `mode=hybrid`, `provider='ollama'`, `model='qwen3:4b'`, `fallback_used=True`, `canonical_query='sunglasses'`, `top3=['Sovereign Modern Titanium Aviator Sunglasses', 'Atelier Signature Titanium Aviator Sunglasses', 'Kashmir Heritage Titanium Aviator Sunglasses']`
- `'thand ke liye garam kapde'` -> `total=57`, `mode=semantic`, `provider='ollama'`, `model='qwen3:4b'`, `fallback_used=True`, `canonical_query='warm winter clothes'`, `top3=['Warm Fleece Neck Muffler', 'Knitted Winter Cashmere Scarf', 'Classic Wool Trench Coat']`

---

## 6. Before / After Real Catalog Search Results

| Query | Before | After |
|---|---|---|
| `saree` | `total=22`, `mode=keyword`, top 3 `Silk Screen Print` (`Art & Collectibles`) | `total=0`, `mode=empty`, `products=[]` |
| `hoodie` | `total=0`, `mode=empty` | `total=0`, `mode=empty` (no jackets/mufflers) |
| `headphones` | `total=24`, `mode=hybrid` | `total=14`, `mode=hybrid` (strictly headphones) |
| `winter clothing` | `total=77`, `mode=hybrid` | `total=58`, `mode=hybrid` (`Warm Fleece Neck Muffler`, `Knitted Winter Cashmere Scarf`, `Classic Wool Trench Coat`) |
| `sardi me pehenne ke garam kapde` (unseen Hinglish) | Untranslated / fallback | `total=57`, `mode=semantic`, `canonical_query='warm winter clothes'` |
| `chashma` (Hinglish) | `total=10`, `Titanium Aviator Sunglasses` | `total=10`, `mode=hybrid`, `canonical_query='sunglasses'` |
| `nova studio headphones` | Mixed brand results | `total=1`, `mode=hybrid`, `['Nova Studio Wireless ANC Headphones']` |
| `iphone 17` | Mixed `16 Pro` / `18 Pro` | `total=1`, `mode=hybrid`, `['Iphone 17 Pro']` |
| `headphnes` (misspelling) | Dependent on Meili typo | `total=14`, `mode=hybrid`, `canonical_query='headphones'` |
| `submarine` | `total=0`, `mode=empty` | `total=0`, `mode=empty` |

---

## 7. Precision, Recall, False Positives & Latency (18-Query Live Catalog Benchmark)

- **Mean Precision@10 (non-empty queries)**: `1.000` (100.0%)
- **Mean False-Positive Rate (all 18 queries)**: `0.000` (0.0%)
- **Empty-Result Accuracy (absent / adversarial / ambiguous)**: `1.000` (100.0%)
- **Mean End-to-End Latency**: `7051.5 ms` across uncached queries (Groq-only queries averaged `~4.1s` including DB + 768d embedding + Meilisearch; cached queries return in `<50ms` for query understanding).
- **Typeahead Keystroke Check (`GET /api/search/products?q=headphones&suggest=true`)**: `200 OK`, `total=24`, `provider='deterministic'`, `latency_ms=0.0` (0 Groq calls).

---

## 8. Backend & Frontend Test Results

- **Backend Unit & Integration Tests**:
  - `pytest backend/tests/search/ backend/tests/test_groq_llm_integration.py -q` -> **40 passed, 17 skipped** in `3.14s` (including new `backend/tests/search/test_ai_product_discovery.py` and existing `test_groq_llm_integration.py`).
- **FastAPI Endpoint & Homepage Smoke Check**:
  - `GET /api/search/products?q=saree` -> `200`, `total=0`, `mode='empty'`, `provider='groq'`
  - `GET /api/search/products?q=headphones&suggest=true` -> `200`, `total=24`, `provider='deterministic'`
  - `GET /api/homepage` -> `200`, sections `['categories', 'trending', 'deals', 'featured', 'new_arrivals', 'popular']` intact.
- **Frontend TypeScript & Production Build**:
  - `npm run build` (`tsc -b && vite build`) -> **succeeded** (`160 modules transformed`, `built in 902ms`).

---

## 9. Remaining Limitations

1. **Free-Tier Groq Rate Limits (HTTP 429)**: Rapid-fire uncached queries can trigger Groq HTTP 429 TPM limits, automatically falling back to local Ollama `qwen3:4b` (~10–14s latency). Production deployments should use a paid Groq tier or warm cache.
2. **Cold-Start Ollama Latency**: On the first local `qwen3:4b` invocation after idle, model loading can take ~12–20s; subsequent calls are faster.
3. **Batch Judge Candidate Cap**: `evaluate_candidates_with_ai()` evaluates up to 20 uncertain candidates per query to keep latency and token cost bounded.
4. **Catalog Gaps**: Queries for items absent from the catalog (e.g. `saree`, `hoodie`) accurately return `0` results with `search_mode="empty"` until sellers list those products.
