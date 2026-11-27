# MarketHub — Hybrid Search Relevance Investigation Audit

**Date:** 26 November 2026  
**Mode:** Strict Read-Only Investigation (Zero code, DB, embedding, or index modifications)  
**Investigated Query:** `"thand k liye kapde"` (Hinglish: *clothes for winter/cold*)  

---

## 1. Executive Summary & Root Causes

Searching `"thand k liye kapde"` returns unrelated items (**Teak Wood Cutting Boards, Limited Edition Linocut/Silk Screen Prints, Linen Blackout Curtains, and Stoneware Vases**) due to **five compounding issues** across Query Understanding, Meilisearch matching, Semantic candidate windowing, Similarity thresholding, and RRF mode selection:

1. **No Hindi/Hinglish Preprocessing or Transliteration/Translation (`backend/query_understanding.py:176-289`, `backend/taxonomy.py:282-320`):**
   - `analyze_query()` only normalizes English text and checks English-only `THEMATIC_INTENTS` / `TAXONOMY_REGISTRY`. `"thand k liye kapde"` and `"sardi ke kapde"` fall through to `search_strategy="direct"` with zero category inference or term expansion.
2. **Meilisearch Strict `matchingStrategy: "all"` + Exact-Phrase Thematic Matching (`backend/search_service.py:398`, `backend/query_understanding.py:198`):**
   - `MeilisearchRetriever.search()` sets `"matchingStrategy": "all"`, requiring every query token to appear in the product document. For `"thand k liye kapde"`, `"sardi ke kapde"`, `"warm jackets"`, and `"hoodie for winter"`, Meilisearch returns **0 hits** (even English `"warm jackets"` and `"hoodie for winter"` fail because `"warm"` / `"for"` / `"hoodie"` aren't all present, and `analyze_query` only matches `THEMATIC_INTENTS` on exact full-phrase equality `norm == intent_key`).
3. **500-Product `created_at DESC` Semantic Candidate Window Excludes 99.5% of Fashion (`backend/search_service.py:267, 307`):**
   - `SemanticVectorRetriever.search()` limits PostgreSQL candidates to `SEMANTIC_CANDIDATE_LIMIT=500` ordered by `Product.created_at.desc(), Product.id.desc()`.
   - Because `Books & Stationery` (200), `Art & Collectibles` (156), `Home & Living` (54), `Artisan Crafts` (41), and `Kitchen & Dining` (32) were seeded with newer timestamps/IDs than `Fashion` (IDs `1..1200`), **only 1 out of 200 embedded Fashion products** (`id=5392`) appears in the 500-product window when `category_id` is `None`.
   - Consequently, **all** winter jackets, coats, blazers, and scarves are excluded from semantic search unless a category filter narrows the query to `Fashion` (as happened for `"winter clothes"` via `THEMATIC_INTENTS`).
4. **Overly Permissive `SEMANTIC_MIN_SIMILARITY=0.20` (`backend/.env` vs `backend/search_service.py:216, 327`):**
   - `nomic-embed-text:latest` (768d) is English-centric. Out-of-distribution Hinglish queries (`"thand k liye kapde"`, `"sardi ke kapde"`) produce noisy cosine similarities of `0.45–0.48` against unrelated Cutting Boards, Prints, and Vases—passing the `0.20` cutoff in `.env` (whereas true `Fashion` matches for `"winter clothes"` score `0.57–0.62`).
5. **Hybrid RRF Runs When Keyword Results Are Empty (`backend/search_service.py:742-750`):**
   - `HybridSearchCoordinator.search()` enters Case A (`if meili_response is not None and semantic_hits:`) even when `meili_response.total == 0`, fusing an empty keyword list with 60 noisy semantic hits and reporting `search_mode="hybrid"`.

---

## 2. Pipeline Trace (Frontend → Backend → Retrieval)

1. **Frontend (`src/pages/buyer/SearchResultsPage.tsx`, `src/services/productService.ts:328-380`):**
   - Submits `GET /api/search/products?q=thand+k+liye+kapde&sort=relevance&page=1&limit=12`.
2. **Backend API (`backend/app/api/routes/search.py:75-108` → `backend/search_service.py:950-985`):**
   - Calls `analyze_query(q)` (`query_understanding.py:176`), then `HybridSearchCoordinator.search(...)` (`search_service.py:683`).
3. **Meilisearch Configuration (`backend/meilisearch_client.py:43-86`):**
   - Live index `products`: `1,048` documents, `is_indexing=False`.
   - `searchableAttributes`: `['name', 'sku', 'category_name', 'description', 'seller_name']`.
   - `rankingRules`: `['words', 'typo', 'proximity', 'attribute', 'sort', 'exactness']`.
   - `typoTolerance`: `enabled=True`, `oneTypo=5`, `twoTypos=9`.
4. **Product Embeddings (`backend/app/services/embedding_service.py:95-130`, `backend/generate_embeddings.py:49-66`):**
   - DB `product_embeddings`: `1,050` rows, `model_name='nomic-embed-text:latest'`, `dimensions=768`, `status='COMPLETED'`.
   - **Embeddings are NOT stale or missing metadata:** `prepare_product_text()` includes Product title, Brand, Category name, Specifications, Variants, and Description. Fashion winter products (`id=6 Jacket`, `540 Waterproof Hooded Rain Jacket`, `541 Classic Wool Trench Coat`, `542 Knitted Winter Cashmere Scarf`, `1038–1043`, `1185`, `998–1002`) all have `COMPLETED` 768d embeddings.

### Semantic Window Category Skew (PostgreSQL Evidence)
| Category | In Full Embedded DB (1,050) | In Top-500 Semantic Window |
|---|---:|---:|
| Books & Stationery | 204 | 200 |
| Art & Collectibles | 167 | 156 |
| Home & Living | 138 | 54 |
| Artisan Crafts | 42 | 41 |
| Kitchen & Dining | 62 | 32 |
| Electronics | 223 | 13 |
| High-End Audio | 14 | 3 |
| **Fashion** | **200** | **1** (`id=5392` only) |

---

## 3. Diagnostic Search Results (Live Read-Only Execution)

RRF Formula (`search_service.py:827-835`): $\text{RRF}(d) = \frac{1.0}{60 + \text{rank}_{kw}} + \frac{0.8}{60 + \text{rank}_{sem}}$.

### Query 1: `"thand k liye kapde"`
- **QueryAnalysis:** `strategy='direct'`, `inferred_category_id=None`, `expanded_search_terms=['thand k liye kapde']`
- **Keyword total:** `0` | **Semantic hits ($\ge 0.20$):** `60` | **Final mode:** `hybrid`

| Final Rank | ID | KW Rank | Sem Rank | Similarity | RRF Score | Category | Title |
|---:|---:|---:|---:|---:|---:|---|---|
| 1 | 1385 | - | 1 | 0.4817 | 0.013115 | Kitchen & Dining | Hygge Rustic Teak Wood Cutting Board |
| 2 | 1383 | - | 2 | 0.4813 | 0.012903 | Kitchen & Dining | Earthy Modern Teak Wood Cutting Board |
| 3 | 1382 | - | 3 | 0.4789 | 0.012698 | Kitchen & Dining | Loom & Timber Organic Teak Wood Cutting Board |
| 4 | 1736 | - | 4 | 0.4769 | 0.012500 | Art & Collectibles | Epoch Limited Edition Signed Silk Screen Print |
| 5 | 1365 | - | 5 | 0.4729 | 0.012308 | Home & Living | Hygge Modern Linen Blackout Curtains |
| 6 | 1378 | - | 6 | 0.4729 | 0.012121 | Kitchen & Dining | Nordic Natural Teak Wood Cutting Board |
| 7 | 1609 | - | 7 | 0.4717 | 0.011940 | Art & Collectibles | Studio Hand-Crafted Limited Edition Linocut Print |
| 8 | 1345 | - | 8 | 0.4713 | 0.011765 | Artisan Crafts | Hygge Minimalist Hand-Thrown Stoneware Vase |
| 9 | 1613 | - | 9 | 0.4697 | 0.011594 | Art & Collectibles | Sculpt Curated Limited Edition Linocut Print |
| 10 | 1616 | - | 10 | 0.4697 | 0.011429 | Art & Collectibles | Epoch Masterpiece Limited Edition Linocut Print |

### Query 2: `"winter clothes"`
- **QueryAnalysis:** `strategy='thematic_intent'`, `inferred_category_id=2 (Fashion)`, `expanded=['jacket', 'coat', 'scarf', 'muffler', 'cashmere', 'wool']`
- **Keyword total:** `75` | **Semantic hits ($\ge 0.20$):** `60` | **Final mode:** `hybrid`

| Final Rank | ID | KW Rank | Sem Rank | Similarity | RRF Score | Category | Title |
|---:|---:|---:|---:|---:|---:|---|---|
| 1 | 541 | 2 | 5 | 0.6157 | 0.028437 | Fashion | Classic Wool Trench Coat |
| 2 | 1191 | 7 | 18 | 0.5965 | 0.025182 | Fashion | Solstice Refined Waxed Field Jacket |
| 3 | 1193 | 9 | 31 | 0.5851 | 0.023284 | Fashion | Kashmir Signature Waxed Field Jacket |
| 4 | 1188 | 4 | 52 | 0.5713 | 0.022768 | Fashion | Atelier Heritage Waxed Field Jacket |
| 5 | 1192 | 8 | 41 | 0.5760 | 0.022627 | Fashion | Veritas Essential Waxed Field Jacket |
| 6 | 1190 | 6 | 53 | 0.5710 | 0.022231 | Fashion | Sovereign Classic Waxed Field Jacket |
| 7 | 1189 | 5 | 59 | 0.5659 | 0.022107 | Fashion | Heritage Bespoke Waxed Field Jacket |
| 8 | 1194 | 10 | 58 | 0.5675 | 0.021065 | Fashion | Savile Artisan Waxed Field Jacket |
| 9 | 6 | 1 | - | - | 0.016393 | Fashion | Jacket |
| 10 | 540 | 3 | - | - | 0.015873 | Fashion | Waterproof Hooded Rain Jacket |

*(Note: `"winter clothes"` succeeds ONLY because `THEMATIC_INTENTS` sets `eff_cat_id=2`, forcing the 500-product semantic window to query within `Fashion`!)*

### Query 3: `"warm jackets"`
- **QueryAnalysis:** `strategy='direct'`, `inferred_category_id=None`, `expanded=['warm jackets']`
- **Keyword total:** `0` | **Semantic hits ($\ge 0.20$):** `60` | **Final mode:** `hybrid`

| Final Rank | ID | KW Rank | Sem Rank | Similarity | RRF Score | Category | Title |
|---:|---:|---:|---:|---:|---:|---|---|
| 1 | 1328 | - | 1 | 0.5321 | 0.013115 | Home & Living | Nordic Modern Wool Throw Blanket |
| 2 | 1332 | - | 2 | 0.5139 | 0.012903 | Home & Living | Loom & Timber Timeless Wool Throw Blanket |
| 3 | 1333 | - | 3 | 0.5118 | 0.012698 | Home & Living | Earthy Natural Wool Throw Blanket |
| 4 | 1335 | - | 4 | 0.5108 | 0.012500 | Home & Living | Hygge Handcrafted Wool Throw Blanket |
| 5 | 1331 | - | 5 | 0.5100 | 0.012308 | Home & Living | Arbor Serene Wool Throw Blanket |
| 6 | 1358 | - | 6 | 0.5056 | 0.012121 | Home & Living | Nordic Serene Linen Blackout Curtains |
| 7 | 1334 | - | 7 | 0.4948 | 0.011940 | Home & Living | Oasis Zen Wool Throw Blanket |
| 8 | 1363 | - | 8 | 0.4909 | 0.011765 | Home & Living | Earthy Minimalist Linen Blackout Curtains |
| 9 | 1365 | - | 9 | 0.4908 | 0.011594 | Home & Living | Hygge Modern Linen Blackout Curtains |
| 10 | 1329 | - | 10 | 0.4893 | 0.011429 | Home & Living | Haven Artisanal Wool Throw Blanket |

### Query 4: `"hoodie for winter"`
- **QueryAnalysis:** `strategy='direct'`, `inferred_category_id=None`, `expanded=['hoodie for winter']`
- **Keyword total:** `0` | **Semantic hits ($\ge 0.20$):** `60` | **Final mode:** `hybrid`

| Final Rank | ID | KW Rank | Sem Rank | Similarity | RRF Score | Category | Title |
|---:|---:|---:|---:|---:|---:|---|---|
| 1 | 1331 | - | 1 | 0.4943 | 0.013115 | Home & Living | Arbor Serene Wool Throw Blanket |
| 2 | 1328 | - | 2 | 0.4926 | 0.012903 | Home & Living | Nordic Modern Wool Throw Blanket |
| 3 | 1335 | - | 3 | 0.4868 | 0.012698 | Home & Living | Hygge Handcrafted Wool Throw Blanket |
| 4 | 1358 | - | 4 | 0.4807 | 0.012500 | Home & Living | Nordic Serene Linen Blackout Curtains |
| 5 | 1332 | - | 5 | 0.4759 | 0.012308 | Home & Living | Loom & Timber Timeless Wool Throw Blanket |
| 6 | 1361 | - | 6 | 0.4754 | 0.012121 | Home & Living | Arbor Zen Linen Blackout Curtains |
| 7 | 1329 | - | 7 | 0.4753 | 0.011940 | Home & Living | Haven Artisanal Wool Throw Blanket |
| 8 | 1367 | - | 8 | 0.4740 | 0.011765 | Home & Living | Ceramica Rustic Linen Blackout Curtains |
| 9 | 1334 | - | 9 | 0.4739 | 0.011594 | Home & Living | Oasis Zen Wool Throw Blanket |
| 10 | 1337 | - | 10 | 0.4731 | 0.011429 | Home & Living | Ceramica Organic Wool Throw Blanket |

### Query 5: `"sardi ke kapde"`
- **QueryAnalysis:** `strategy='direct'`, `inferred_category_id=None`, `expanded=['sardi ke kapde']`
- **Keyword total:** `0` | **Semantic hits ($\ge 0.20$):** `60` | **Final mode:** `hybrid`

| Final Rank | ID | KW Rank | Sem Rank | Similarity | RRF Score | Category | Title |
|---:|---:|---:|---:|---:|---:|---|---|
| 1 | 1635 | - | 1 | 0.4647 | 0.013115 | Artisan Crafts | Artisan Original Hand-Thrown Raku Studio Vase |
| 2 | 1385 | - | 2 | 0.4625 | 0.012903 | Kitchen & Dining | Hygge Rustic Teak Wood Cutting Board |
| 3 | 1629 | - | 3 | 0.4612 | 0.012698 | Artisan Crafts | Studio Signed Hand-Thrown Raku Studio Vase |
| 4 | 1632 | - | 4 | 0.4611 | 0.012500 | Artisan Crafts | Heritage Bespoke Hand-Thrown Raku Studio Vase |
| 5 | 1383 | - | 5 | 0.4592 | 0.012308 | Kitchen & Dining | Earthy Modern Teak Wood Cutting Board |
| 6 | 1633 | - | 6 | 0.4588 | 0.012121 | Artisan Crafts | Sculpt Vintage Hand-Thrown Raku Studio Vase |
| 7 | 1636 | - | 7 | 0.4586 | 0.011940 | Artisan Crafts | Epoch Limited Edition Hand-Thrown Raku Studio Vase |
| 8 | 1628 | - | 8 | 0.4571 | 0.011765 | Artisan Crafts | Gallery Rare Hand-Thrown Raku Studio Vase |
| 9 | 1382 | - | 9 | 0.4528 | 0.011594 | Kitchen & Dining | Loom & Timber Organic Teak Wood Cutting Board |
| 10 | 1378 | - | 10 | 0.4518 | 0.011429 | Kitchen & Dining | Nordic Natural Teak Wood Cutting Board |

---

## 4. Recommended Fixes (Priority Order)

1. **P0 — Fix Semantic Candidate Window Starvation (`backend/search_service.py:267, 307`):**
   - Increase `SEMANTIC_CANDIDATE_LIMIT` to cover the full catalog (`>= 1200` / `2000`) or stratify candidates across all 8 categories instead of `ORDER BY created_at DESC LIMIT 500`, so `Fashion` (and `Electronics`) are never starved out of semantic search.
2. **P0 — Add Hinglish / Multilingual & Natural-Language Query Translation/Normalization (`backend/query_understanding.py` + `backend/taxonomy.py`):**
   - Map common Hinglish shopping terms (`thand`, `sardi`, `garam`, `kapde`, `joota`, `ghadi`, `chashma`, `k liye`, `ke liye`) and stop-words (`for`, `in`, `with`) to canonical English intents/tokens before Meilisearch and semantic embedding generation (e.g., `"thand k liye kapde"` / `"sardi ke kapde"` → `"winter clothes"` / `Fashion`).
   - Also allow token/sub-phrase matching for `THEMATIC_INTENTS` and `ProductType` so `"warm jackets"` and `"hoodie for winter"` trigger Fashion expansion instead of `strategy="direct"`.
3. **P1 — Raise `SEMANTIC_MIN_SIMILARITY` (`backend/.env` & `backend/search_service.py:216`):**
   - Raise `SEMANTIC_MIN_SIMILARITY` from `0.20` to `0.52–0.55` (matching `search_service.py` docstring). Empirical data shows unrelated Hinglish noise scores `0.45–0.48`, while true `Fashion` matches score `0.56–0.62`.
4. **P1 — Guard Hybrid RRF Mode & Meilisearch Fallback (`backend/search_service.py:462, 742`):**
   - Do not label results `"hybrid"` when `meili_response.total == 0`.
   - When `matchingStrategy="all"` returns 0 hits on multi-word queries (`"warm jackets"`, `"hoodie for winter"`), retry Meilisearch with stop-words stripped or `"matchingStrategy": "last"` before falling back purely to semantic vectors.
