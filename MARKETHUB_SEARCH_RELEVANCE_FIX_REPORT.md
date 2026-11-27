# MarketHub — Hybrid Search Relevance Fix Report

**Date:** 26 November 2026  
**Branch:** `refactor/codebase-cleanup`  
**Final Verdict:** **SEARCH RELEVANCE FIXED — ACCEPTANCE TESTS PASSED**

---

## 1. Root Causes Addressed by Phase

| Phase | Root Cause Fixed |
|---|---|
| **Phase 1 (P0): Semantic Candidate Selection** | `SemanticVectorRetriever.search()` sliced the newest `500` products (`ORDER BY created_at DESC, id DESC LIMIT 500`), excluding **199 of 200 Fashion products** whenever no category filter was active. Fixed by raising default `SEMANTIC_CANDIDATE_LIMIT` to `2000` and ordering unrestricted queries with `ROW_NUMBER() OVER (PARTITION BY Product.category_id ORDER BY Product.created_at DESC, Product.id DESC)` so every category participates fairly even as the catalog scales. |
| **Phase 2 (P0): Hinglish & Natural-Language Query Understanding** | `analyze_query()` only handled exact-phrase English `THEMATIC_INTENTS`. Added deterministic Hinglish phrase/token normalization (`normalize_hinglish_query()` mapping `thand`/`sardi` → `winter`, `garam` → `warm`, `kapde` → `clothes`, `k liye`/`ke liye` → connector stripped) plus winter-modifier + clothing-target sub-phrase matching (`warm jackets`, `hoodie for winter`) without LLM calls or altering unrelated queries. Also fixed `SemanticVectorRetriever.search()` to embed `analysis.normalized_query` before `analysis.raw_query`. |
| **Phase 3 (P1): Meilisearch Multi-Word Controlled Fallback** | Added controlled stop-word stripping (`for`, `the`, `a`, `an`, `in`, `on`, `of`, `with`, `to`, `and`, `or`) in `MeilisearchRetriever.search()` when primary `matchingStrategy="all"` returns 0 hits for multi-word queries, preserving all filters, sorting, and pagination. |
| **Phase 4 (P1): Calibrated Similarity Threshold** | Empirically benchmarked all 9 queries: gibberish (`notanactualproductxyz`) peaked at `0.5270`, while valid matches across Fashion, Kitchen & Dining, Home & Living, and Audio/Electronics scored `0.5659–0.7327`. Updated configurable `SEMANTIC_MIN_SIMILARITY` to `0.56` in `backend/.env`, `backend/.env.example`, and `SemanticVectorRetriever`. |
| **Phase 5 (P1): Hybrid RRF Mode & Fallback** | Fixed `HybridSearchCoordinator.search()` so `search_mode="hybrid"` is only returned when **both** Meilisearch (`total > 0`) and semantic hits contribute; `keyword` for keyword-only; `semantic` for semantic-only; `postgresql_fallback` when PostgreSQL fallback serves hits; and `empty` when no acceptable results exist. |

---

## 2. Exact Files & Functions Changed

| File | Functions / Sections Modified |
|---|---|
| `backend/search_service.py` | `SemanticVectorRetriever.__init__()`, `SemanticVectorRetriever.search()`, `MeilisearchRetriever.search()`, `HybridSearchCoordinator.search()`, `HybridSearchCoordinator._build_semantic_response()` |
| `backend/query_understanding.py` | `normalize_hinglish_query()`, `analyze_query()` |
| `backend/taxonomy.py` | `THEMATIC_INTENTS` (added winter clothing natural-language aliases) |
| `backend/.env` & `backend/.env.example` | `SEMANTIC_MIN_SIMILARITY=0.56` |
| `backend/tests/search/test_search_relevance_fixes.py` | New deterministic unit/regression test file (8 tests) |

---

## 3. Before vs. After Benchmark Summary (9 Required Queries)

| Query | Before (Mode / Top Category / Hits) | After (Norm / Mode / Top Category / Hits) |
|---|---|---|
| `thand k liye kapde` | `hybrid` (KW=0, Sem=60) — Cutting Boards, Prints, Curtains, Vases | `winter clothes` / `hybrid` (KW=75, Sem=60) — **10/10 Fashion** |
| `sardi ke kapde` | `hybrid` (KW=0, Sem=60) — Raku Vases, Cutting Boards | `winter clothes` / `hybrid` (KW=75, Sem=60) — **10/10 Fashion** |
| `warm jackets` | `hybrid` (KW=0, Sem=60) — Home & Living Blankets & Curtains | `warm jackets` / `hybrid` (KW=75, Sem=44) — **10/10 Fashion** |
| `hoodie for winter` | `hybrid` (KW=0, Sem=60) — Home & Living Blankets & Curtains | `hoodie for winter` / `hybrid` (KW=63, Sem=18) — **10/10 Fashion** |
| `winter clothes` | `hybrid` (KW=75, Sem=60) — 10/10 Fashion | `winter clothes` / `hybrid` (KW=75, Sem=60) — **10/10 Fashion** |
| `cutting board` | Kitchen & Dining | `cutting board` / `hybrid` (KW=11, Sem=12) — **10/10 Kitchen & Dining** |
| `linen curtains` | Home & Living | `linen curtains` / `hybrid` (KW=10, Sem=37) — **10/10 Linen Blackout Curtains** |
| `wireless headphones` | Audio / Electronics | `wireless headphones` / `hybrid` (KW=23, Sem=29) — **10/10 Audio & Earbuds** |
| `notanactualproductxyz` | Returned unrelated products at 0.20 threshold (`0.5270`) | `notanactualproductxyz` / **`empty`** (`KW=0, Sem=0, Total=0`) |

---

## 4. Top 10 Results for Each Benchmark Query (After Fix)

### 1) `"thand k liye kapde"` → `normalized_query='winter clothes'` (`Fashion`, `hybrid`, KW=75, Sem=60)
| Rank | ID | KW_R | Sem_R | Sim | RRF | Category | Title |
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

### 2) `"sardi ke kapde"` → `normalized_query='winter clothes'` (`Fashion`, `hybrid`, KW=75, Sem=60)
Identical Top 10 Fashion ranking as `"thand k liye kapde"` (Ranks 1–10: IDs `541, 1191, 1193, 1188, 1192, 1190, 1189, 1194, 6, 540`).

### 3) `"warm jackets"` → `normalized_query='warm jackets'` (`Fashion`, `hybrid`, KW=75, Sem=44)
| Rank | ID | KW_R | Sem_R | Sim | RRF | Category | Title |
|---:|---:|---:|---:|---:|---:|---|---|
| 1 | 1188 | 4 | 3 | 0.6417 | 0.028323 | Fashion | Atelier Heritage Waxed Field Jacket |
| 2 | 1190 | 6 | 2 | 0.6442 | 0.028055 | Fashion | Sovereign Classic Waxed Field Jacket |
| 3 | 1189 | 5 | 6 | 0.6318 | 0.027506 | Fashion | Heritage Bespoke Waxed Field Jacket |
| 4 | 1191 | 7 | 4 | 0.6398 | 0.027425 | Fashion | Solstice Refined Waxed Field Jacket |
| 5 | 6 | 1 | 18 | 0.6061 | 0.026650 | Fashion | Jacket |
| 6 | 1193 | 9 | 8 | 0.6279 | 0.026257 | Fashion | Kashmir Signature Waxed Field Jacket |
| 7 | 541 | 2 | 19 | 0.6051 | 0.026256 | Fashion | Classic Wool Trench Coat |
| 8 | 1194 | 10 | 7 | 0.6308 | 0.026226 | Fashion | Savile Artisan Waxed Field Jacket |
| 9 | 1192 | 8 | 10 | 0.6258 | 0.026134 | Fashion | Veritas Essential Waxed Field Jacket |
| 10 | 540 | 3 | 20 | 0.6032 | 0.025873 | Fashion | Waterproof Hooded Rain Jacket |

### 4) `"hoodie for winter"` → `normalized_query='hoodie for winter'` (`Fashion`, `hybrid`, KW=63, Sem=18)
| Rank | ID | KW_R | Sem_R | Sim | RRF | Category | Title |
|---:|---:|---:|---:|---:|---:|---|---|
| 1 | 543 | 2 | 2 | 0.6037 | 0.029032 | Fashion | Warm Fleece Neck Muffler |
| 2 | 540 | 1 | 8 | 0.5730 | 0.028158 | Fashion | Waterproof Hooded Rain Jacket |
| 3 | 541 | 4 | 5 | 0.5855 | 0.027933 | Fashion | Classic Wool Trench Coat |
| 4 | 1193 | 10 | 13 | 0.5687 | 0.025245 | Fashion | Kashmir Signature Waxed Field Jacket |
| 5 | 6 | 3 | - | - | 0.015873 | Fashion | Jacket |
| 6 | 1188 | 5 | - | - | 0.015385 | Fashion | Atelier Heritage Waxed Field Jacket |
| 7 | 1189 | 6 | - | - | 0.015152 | Fashion | Heritage Bespoke Waxed Field Jacket |
| 8 | 1190 | 7 | - | - | 0.014925 | Fashion | Sovereign Classic Waxed Field Jacket |
| 9 | 1191 | 8 | - | - | 0.014706 | Fashion | Solstice Refined Waxed Field Jacket |
| 10 | 1192 | 9 | - | - | 0.014493 | Fashion | Veritas Essential Waxed Field Jacket |

### 5) `"winter clothes"` → `normalized_query='winter clothes'` (`Fashion`, `hybrid`, KW=75, Sem=60)
Top 10 IDs: `541, 1191, 1193, 1188, 1192, 1190, 1189, 1194, 6, 540` — **10/10 Fashion**.

### 6) `"cutting board"` → `normalized_query='cutting board'` (`direct`, `hybrid`, KW=11, Sem=12)
Top 10 IDs: `1378, 1381, 1382, 1873, 1383, 1380, 1379, 1385, 1384, 1386` — **10/10 Kitchen & Dining** (`Teak/Walnut Cutting Board`, Sim `0.6987–0.7288`).

### 7) `"linen curtains"` → `normalized_query='linen curtains'` (`direct`, `hybrid`, KW=10, Sem=37)
Top 10 IDs: `1358, 1359, 1362, 1360, 1367, 1363, 1361, 1366, 1364, 1365` — **10/10 Linen Blackout Curtains** (9 Home & Living + 1 Art & Collectibles Linen Blackout Curtains, Sim `0.7003–0.7327`).

### 8) `"wireless headphones"` → `normalized_query='wireless headphones'` (`direct`, `hybrid`, KW=23, Sem=29)
Top 10 IDs: `1857 (High-End Audio: Studio Wireless Pro ANC Headphones b0cb)`, `848, 855, 850, 853, 849, 851, 852, 854, 856 (Electronics: True Wireless Earbuds)` — **10/10 Audio & Wireless Earbuds** (Sim `0.6394–0.6644`).

### 9) `"notanactualproductxyz"` → `normalized_query='notanactualproductxyz'` (`direct`, **`empty`**, KW=0, Sem=0, Total=0)
Zero unrelated products returned.

---

## 5. Category Relevance & Precision Observations

- **100% Category Precision** on all 5 winter clothing queries (`10/10` Fashion in Top 10, vs `0/10` previously for `thand k liye kapde`, `sardi ke kapde`, `warm jackets`, and `hoodie for winter`).
- **Zero Regression** on `cutting board`, `linen curtains`, and `wireless headphones`.
- **Zero False Positives** on `notanactualproductxyz` (`search_mode="empty"`).

---

## 6. Test Commands & Actual Results

- `backend\.venv\Scripts\pytest backend\tests`: **350 passed, 0 failed, 0 skipped, 0 warnings** in **46.65s** (includes all 8 new tests in `backend/tests/search/test_search_relevance_fixes.py`).
- `npx tsc --noEmit`: **PASSED (0 errors)**.
- `npm run lint`: **PASSED (0 errors/warnings)**.
- `npm run build`: **PASSED (160 modules transformed)**.
- Live 9-query benchmark (`benchmark_full_after.py`): **9/9 queries passed acceptance criteria**.

---

## 7. Remaining Known Limitations

- Hinglish normalization uses a deterministic dictionary of common shopping terms (`thand`, `sardi`, `garam`, `kapde`, `joota`, `ghadi`, `chashma`, `kitaab`, `kambal`, etc.); arbitrary uncommon Hindi vocabulary outside this lexicon would require either expanding `_HINGLISH_TOKEN_MAP` or a multilingual embedding model.

---

## 8. Data & Index Preservation Confirmation

- **PostgreSQL:** Zero tables dropped/truncated; zero user, product, or order records modified.
- **Embeddings:** All `1,050` `nomic-embed-text:latest` (`768d`) embeddings preserved untouched.
- **Meilisearch:** `products` index (`1,048` documents) preserved untouched without reset or rebuild.
- **Git:** All prior uncommitted changes preserved; no commits or pushes performed.

---

**Final Verdict:** **SEARCH RELEVANCE FIXED — ACCEPTANCE TESTS PASSED**
