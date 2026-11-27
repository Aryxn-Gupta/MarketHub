# MarketHub — Strict Product-Relevant Search Acceptance Report

**Final Verdict:** `STRICT SEARCH ACCEPTANCE PASSED`

---

## 1. Executive Summary

Strict, product-intent-based search has been implemented across MarketHub on top of the existing hybrid retrieval pipeline (`MeilisearchRetriever` + `SemanticVectorRetriever` + `PostgresqlRetriever` + `HybridSearchCoordinator`).

- **Specific product queries** (e.g. `hoodie`, `hoodie for winter`, `winter jacket`, `sweater`, `wireless headphones`, `gaming mouse`, `red shoes`, `iPhone 17`, `iPhone 99 Ultra Max`) now enforce strict product-type and requested-attribute validation so unrelated products are never returned just to fill the results page.
- **Broad category/thematic queries** (e.g. `winter clothes`, `thand k liye kapde`, `sardi ke kapde`) continue to return relevant winter clothing in Fashion while filtering out non-winter items.
- **Absent or unmatched items** return `total=0`, `search_mode="empty"`, and render `"No matching products found"` in the buyer search UI (`src/pages/buyer/SearchResultsPage.tsx`).

---

## 2. Files & Functions Changed

1. **`backend/taxonomy.py`**
   - Updated `THEMATIC_INTENTS` (`winter_wear`): removed specific product phrases (`warm jacket`, `warm jackets`, `hoodie for winter`, `winter hoodie`, `winter jacket`, `winter jackets`) so only broad winter apparel phrases (`winter wear`, `winter clothes`, `winter clothing`, `warm clothes`, `warm clothing`) trigger broad Fashion expansion.
2. **`backend/query_understanding.py`**
   - Extended `QueryAnalysis` with `intent_scope`, `required_product_terms`, and `requested_attributes`.
   - Added `_SPECIFIC_PRODUCT_TERMS`, `_ATTRIBUTE_LEXICON` (`color`, `connectivity`, `use_case`, `material`, `season`, plus `model_number`), and `extract_requested_attributes()`.
   - Updated `analyze_query()` so broad thematic expansion runs only when no specific product noun is present, and Step `2b` populates `intent_scope="specific_product"` with `required_product_terms` and `requested_attributes`.
3. **`backend/search_service.py`**
   - Added `_WINTER_RELEVANCE_TERMS`, `_contains_whole_word()`, and `validate_and_rank_search_items()`.
   - Updated `HybridSearchCoordinator.search()`, `_fuse_rrf()`, and `_build_semantic_response()` to fetch a wider keyword candidate pool (`kw_limit=max(limit * 5, 50)`) when `intent_scope in ("specific_product", "broad_thematic")` and `sort == "relevance"`, apply strict product-intent & attribute validation, and return `search_mode="empty"` (`total=0`) when zero validated items remain.
4. **`backend/tests/search/test_search_relevance_fixes.py`**
   - Updated `TestQueryUnderstandingHinglishAndNLP.test_garam_jacket` and `test_english_natural_winter_queries` to reflect `intent_scope="specific_product"` for specific nouns (`garam jacket`, `warm jackets`, `hoodie for winter`) and `intent_scope="broad_thematic"` for `winter clothes`.
   - Added `TestStrictProductIntentAndAttributes` (5 unit tests covering `hoodie`, `hoodie for winter`, `red shoes`, `gaming mouse`, `wireless headphones`, `iPhone 17`, `iPhone 99 Ultra Max`).
5. **Frontend (`src/pages/buyer/SearchResultsPage.tsx`)**
   - Inspected and verified unchanged: renders `'No matching products found'` when `total === 0` without substituting popular or unrelated products.

---

## 3. Product-Intent & Attribute Validation Rules

- **Specific Product Intent (`intent_scope="specific_product"`):**
  - Requires whole-word matching against `required_product_terms` (for example, `hoodie`/`hoodies`, `jacket`/`jackets`, `headphone`/`headphones`/`headset`, `mouse`/`mice`, `shoe`/`shoes`/`sneaker`/`sneakers`, `cutting board`/`cutting boards`, `curtain`/`curtains`, `iphone`).
  - Enforces non-season requested attributes (`color`, `connectivity`, `use_case`, `material`, `model_number`) with whole-word checks so `wireless headphones` excludes `Earbuds` and wired headphones, `iPhone 17` matches only `Iphone 17 Pro`, and `red shoes` or `gaming mouse` return `0` when no catalog product matches the attribute.
- **Broad Thematic Intent (`intent_scope="broad_thematic"`):**
  - Triggered by broad queries (`winter clothes`, `thand k liye kapde`, `sardi ke kapde`), restricted to Fashion winter-relevant apparel (`_WINTER_RELEVANCE_TERMS`).
- **Empty State:**
  - When strict filtering eliminates all candidates, `HybridSearchCoordinator.search()` returns `total=0`, `products=[]`, `search_mode="empty"`.

---

## 4. Live Acceptance Benchmark (16 Queries)

Executed read-only against live PostgreSQL, Meilisearch, and Ollama semantic embeddings (`search_products(db, q=..., page=1, limit=20)`):

| # | Query | `intent_scope` | `search_mode` | `total` | Actual Returned Products (Sample / Exact) | Verdict |
|---|---|---|---|---:|---|---|
| 1 | `hoodie` | `specific_product` | `empty` | 0 | None (0 hoodies in catalog) | PASS |
| 2 | `hoodie for winter` | `specific_product` | `empty` | 0 | None (0 hoodies in catalog) | PASS |
| 3 | `winter jacket` | `specific_product` | `hybrid` | 12 | `Waterproof Hooded Rain Jacket`, `Nordic/Solstice/Atelier/Elysian/... Waxed Field Jacket`, `Jacket` (all Fashion jackets) | PASS |
| 4 | `winter clothes` | `broad_thematic` | `hybrid` | 77 | `Warm Fleece Neck Muffler`, `Classic Wool Trench Coat`, `Knitted Winter Cashmere Scarf`, `Cashmere Fringe Scarf`, `Cashmere Wool Blazer` (Fashion winter wear) | PASS |
| 5 | `sweater` | `specific_product` | `hybrid` | 20 | `Atelier/Heritage/Kashmir/... Merino Turtleneck Sweater`, `Chunky Cable-Knit Cardigan` (all Fashion sweaters/cardigans) | PASS |
| 6 | `wireless headphones` | `specific_product` | `hybrid` | 13 | `Apex Prime Wireless ANC Headphones`, `Wireless Noise Cancelling Over-Ear Headphones`, etc. (High-End Audio headphones only; 0 earbuds) | PASS |
| 7 | `gaming mouse` | `specific_product` | `empty` | 0 | None (catalog has only `Ergonomic Wireless Mouse`, no gaming mouse) | PASS |
| 8 | `red shoes` | `specific_product` | `empty` | 0 | None (no red shoes in catalog; excludes `Oak Wood Storage Bench`) | PASS |
| 9 | `cutting board` | `specific_product` | `hybrid` | 11 | `Nordic/Arbor/Loom & Timber/... Teak Wood Cutting Board`, `Walnut Cutting Board` (all Kitchen & Dining cutting boards) | PASS |
| 10 | `linen curtains` | `specific_product` | `hybrid` | 10 | `Nordic/Haven/Loom & Timber/... Linen Blackout Curtains` (all Linen Blackout Curtains) | PASS |
| 11 | `iPhone 17` | `specific_product` | `hybrid` | 1 | `[47] 'Iphone 17 Pro'` (`Electronics`) | PASS |
| 12 | `iPhone 99 Ultra Max` | `specific_product` | `empty` | 0 | None | PASS |
| 13 | `notanactualproductxyz` | `direct` | `empty` | 0 | None | PASS |
| 14 | `thand k liye kapde` | `broad_thematic` | `hybrid` | 77 | Exact parity with `winter clothes` (`Warm Fleece Neck Muffler`, `Classic Wool Trench Coat`, `Cashmere` scarves & blazers) | PASS |
| 15 | `sardi ke kapde` | `broad_thematic` | `hybrid` | 77 | Exact parity with `winter clothes` | PASS |
| 16 | `garam jacket` | `specific_product` | `semantic` | 12 | `Waterproof Hooded Rain Jacket`, `Waxed Field Jacket` variants, `Jacket` (all Fashion jackets) | PASS |

---

## 5. Automated Verification & Browser Checks

- **Backend Pytest Suite (`backend\.venv\Scripts\pytest backend\tests -q`):**
  - **355 passed** in `48.52s` (0 failed, 0 skipped).
- **Playwright Browser Verification (Headless Chrome, `1280x800`, fresh Uvicorn on `:18000` + Vite on `:15173`):**
  - `/search?q=hoodie` → rendered `'No matching products found'`.
  - `/search?q=notanactualproductxyz` → rendered `'No matching products found'`.
  - `/search?q=thand+k+liye+kapde` → rendered Fashion winter items (`Trench Coat`, `Neck Muffler`, `Cashmere`) with zero kitchenware.
  - **0 console errors, 0 uncaught page errors, 0 failed `/api/` requests.**

---

## 6. Operational Note & Limitations

- During browser testing, a pre-existing Uvicorn process (`PID 7820`) was observed listening on `0.0.0.0:8000` with older code in memory; if you test via `http://localhost:5173` against port `8000`, restart that backend process so it loads the updated `taxonomy.py`, `query_understanding.py`, and `search_service.py`.
- Queries containing product nouns not yet listed in `_SPECIFIC_PRODUCT_TERMS` still use standard hybrid retrieval (`intent_scope="direct"`). New specific product classes can be added directly to `_SPECIFIC_PRODUCT_TERMS` in `backend/query_understanding.py`.
- No database records, product embeddings (`1,050` 768d vectors), or Meilisearch indexes (`1,048` documents) were reset or altered, and no Git commits or pushes were performed.
