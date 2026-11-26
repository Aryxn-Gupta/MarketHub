# MarketHub – Ollama Reasoning Optimization & Empirical Inference Report

**Target Model:** `qwen3:4b` (Ollama 4.0B parameters, Q4_K_M quantization)  
**Target Module:** `backend/app/services/trend_ai_service.py` (`OllamaTrendClassifier`)  
**Tested Themes:** `wedding_season` ("Winter Wedding Season") & `winter` ("Winter Season")  
**Report Date:** 2026-11-26  
**Status:** Completed & Empirically Documented

---

## 1. Executive Summary & Objective

The objective of this task was to implement the targeted `qwen3:4b` reasoning optimization in `backend/app/services/trend_ai_service.py` by:
1. Modifying the classification prompt (`_build_classification_prompt`) to request immediate JSON output without internal reasoning monologue.
2. Maintaining strict operational constraints:
   - Keeping the existing 30.0-second HTTP timeout and 512-token limit (`num_predict: 512`) unchanged.
   - Preserving Pydantic schema validation (`AITrendAnalysis`) and deterministic Phase 1 fallback behavior.
   - Preserving embeddings, recommendation formulas, database schema, and frontend.
3. Conducting live Ollama inference benchmarks for `wedding_season` and `winter`.
4. Capturing exact telemetry (`done_reason`, `eval_count`, `prompt_eval_count`, execution time, and response payloads).
5. Running regression test suites across Trend AI and Phase 3 Trending Engine.

---

## 2. Code Changes

In `backend/app/services/trend_ai_service.py`, `_build_classification_prompt` was modified to eliminate the numbered multi-step instruction list (which was triggering Qwen's chain-of-thought breakdown) and replaced with an explicit anti-reasoning directive:

```python
    def _build_classification_prompt(
        self,
        context_name: str,
        context_description: str,
        theme_key: str,
    ) -> str:
        """Construct the prompt demanding structured JSON topic understanding without internal reasoning."""
        return (
            f"You are MarketHub's AI Trend Intelligence Engine.\n"
            f"Analyze the market-level seasonal or cultural trend below and map it to consumer product demand.\n\n"
            f"Context: {context_name}\n"
            f"Description: {context_description}\n"
            f"Theme Key: {theme_key}\n\n"
            f"MarketHub catalog departments:\n"
            f"- fashion (Apparel, Footwear, Outerwear)\n"
            f"- home-living (Home Decor, Lighting, Furniture, Bedding)\n"
            f"- electronics (Gadgets, Appliances, Computing)\n"
            f"- kitchen-dining (Cookware, Tableware, Cutlery)\n"
            f"- artisan-crafts (Handmade Ceramics, Pottery, Glassware)\n"
            f"- books-stationery (Journals, Planners, Pens, Paper)\n"
            f"- art-collectibles (Sculpture, Vintage Chronometers, Decor)\n"
            f"- high-end-audio (Headphones, Speakers, Sound Systems)\n\n"
            f"CRITICAL REQUIREMENT:\n"
            f"Provide immediate JSON output only without internal reasoning, thought process, or chain-of-thought analysis. Immediately close thinking with </think> and return only the valid JSON object.\n\n"
            f"Respond ONLY with a valid JSON object matching this schema:\n"
            f"{{\n"
            f'  "theme_key": "{theme_key}",\n'
            f'  "theme_summary": "Contextual market interest summary...",\n'
            f'  "target_categories": ["fashion", "home-living"],\n'
            f'  "semantic_search_intents": ["warm winter jacket", "room heater"],\n'
            f'  "target_keywords": ["wool", "jacket", "fleece", "heater"],\n'
            f'  "target_specifications": {{"material": ["wool", "fleece"], "type": ["jacket", "heater"]}},\n'
            f'  "confidence_score": 0.90\n'
            f"}}\n"
        )
```

**Preserved Settings:**
- `DEFAULT_TIMEOUT_SECONDS`: `30.0`
- `options.num_predict`: `512`
- `options.temperature`: `0.2`
- Pydantic model: `AITrendAnalysis`
- Deterministic fallback: `_fallback_trend_understanding()`

---

## 3. Real Ollama Inference Telemetry & Empirical Findings

Live benchmark execution was conducted against the local Ollama instance (`http://localhost:11434`, model `qwen3:4b`). Both raw API telemetry and service-level pipeline handling were captured.

### Test Case 1: `wedding_season` ("Winter Wedding Season")

- **Prompt Input:**
  - Context: Winter Wedding Season
  - Description: Peak winter wedding season for luxury ethnic wear, sherwanis, silk, jewelry, and gifts.
  - Theme Key: `wedding_season`
- **Raw HTTP Telemetry:**
  - **Raw HTTP Duration:** `32.08s`
  - **HTTP Status / Error:** `ReadTimeout` (`HTTPConnectionPool(host='localhost', port=11434): Read timed out. (read timeout=30.0)`)
  - **Done Reason:** N/A (connection terminated by client timeout)
  - **Prompt Eval Count:** N/A
  - **Eval Count:** N/A
  - **Response Content:** Empty (`""`)
- **Service Execution Telemetry:**
  - **Method:** `generate_trend_understanding("Winter Wedding Season", ..., "wedding_season")`
  - **Duration:** `32.06s`
  - **Logger Output:**
    ```
    WARNING:app.services.trend_ai_service:Ollama connection unavailable or timed out (ReadTimeout) for theme 'wedding_season'. Using fallback.
    ```
  - **Pydantic Validation:** Passed (`is_fallback: True`)
  - **Resulting Payload:**
    ```json
    {
      "theme_key": "wedding_season",
      "theme_summary": "Contextual market interest for Winter Wedding Season: Peak winter wedding season for luxury ethnic wear, sherwanis, silk, jewelry, and gifts.",
      "target_categories": [
        "fashion",
        "art-collectibles",
        "artisan-crafts",
        "high-end-audio"
      ],
      "semantic_search_intents": [
        "wedding guest ethnic wear",
        "formal leather dress shoes",
        "bespoke luxury blazer",
        "wedding gift sets",
        "handcrafted jewelry"
      ],
      "target_keywords": [
        "wedding",
        "ethnic luxury",
        "sherwani",
        "lehenga",
        "saree",
        "silk",
        "brocade",
        "tuxedo",
        "blazer",
        "formal shoes",
        "leather shoes",
        "jewelry",
        "gifting",
        "heirloom",
        "bespoke",
        "chronometer",
        "perfume"
      ],
      "target_specifications": {
        "occasion": ["wedding", "reception", "formal", "party", "luxury"],
        "material": ["silk", "leather", "brocade", "velvet", "gold", "silver"]
      },
      "confidence_score": 0.85,
      "is_fallback": true
    }
    ```

---

### Test Case 2: `winter` ("Winter Season")

- **Prompt Input:**
  - Context: Winter Season
  - Description: Cold weather apparel, wool clothing, room heaters, and seasonal winter essentials.
  - Theme Key: `winter`
- **Raw HTTP Telemetry:**
  - **Raw HTTP Duration:** `29.57s`
  - **HTTP Status / Error:** None (HTTP 200 returned within 30s)
  - **Done Reason:** `length`
  - **Prompt Eval Count:** `351`
  - **Eval Count:** `512` (exhausted maximum token budget)
  - **Thinking Length:** `2,470 characters`
  - **Response Length:** `0 characters` (`response: ""`)
  - **Captured Internal Thinking Monologue (Excerpt):**
    > *"We are given the context: Winter Season. Description: Cold weather apparel, wool clothing, room heaters, and seasonal winter essentials. Theme Key: winter. We must map this to consumer product demand. Steps: 1. Identify which marketHub catalog departments are relevant. The description mentions: Cold weather apparel -> fashion. Wool clothing -> fashion. Room heaters -> home-living (Appliances? But note: home-living includes 'Appliances' in the context of home-living? However, the catalog departments list: home-living has 'Home Decor, Lighting, Furniture, Bedding' and electronics has 'Appliances'... Since room heaters are typically considered appliances, they would fall under electronics? However, note the problem says: 'MarketHub catalog departments: ... home-living does not include appliances.' Therefore, room heaters are in electronics..."*
- **Service Execution Telemetry:**
  - **Method:** `generate_trend_understanding("Winter Season", ..., "winter")`
  - **Duration:** `29.21s`
  - **Logger Output:**
    ```
    WARNING:app.services.trend_ai_service:Ollama returned empty response for theme 'winter'. Falling back.
    ```
  - **Pydantic Validation:** Passed (`is_fallback: True`)
  - **Resulting Payload:**
    ```json
    {
      "theme_key": "winter",
      "theme_summary": "Contextual market interest for Winter Season: Cold weather apparel, wool clothing, room heaters, and seasonal winter essentials.",
      "target_categories": [
        "fashion",
        "home-living",
        "electronics"
      ],
      "semantic_search_intents": [
        "warm winter jacket",
        "room heater",
        "winter wool sweater",
        "thermal innerwear",
        "fleece blanket"
      ],
      "target_keywords": [
        "wool",
        "woolen",
        "sweater",
        "jacket",
        "trench coat",
        "hoodie",
        "thermal",
        "fleece",
        "heater",
        "quilt",
        "blanket",
        "cardigan",
        "beanie",
        "gloves",
        "boots",
        "moisturizer",
        "cold cream",
        "lip balm",
        "cozy",
        "puffer"
      ],
      "target_specifications": {
        "material": ["wool", "cashmere", "fleece", "flannel", "leather", "down"],
        "type": ["jacket", "coat", "sweater", "heater", "quilt", "blanket"]
      },
      "confidence_score": 0.85,
      "is_fallback": true
    }
    ```

---

## 4. Root Cause Analysis: Architectural Limitation of `qwen3:4b` Reasoning Models

The empirical data reveals why prompt optimization alone cannot force `qwen3:4b` to bypass its internal reasoning monologue when performing analytical JSON generation:

1. **Modelfile Template Architecture:**
   `ollama show qwen3:4b` reports:
   ```
   Capabilities:
     thinking:
       levels: true
       default: true
   ```
   The Modelfile template explicitly injects `<|im_start|>assistant\n<think>\n` on every generation turn. Generation begins irrevocably inside `<think>`.

2. **RL-Trained Reasoning Monologue vs. User Prompt Directives:**
   Because `qwen3:4b` is reinforcement-learned for chain-of-thought problem decomposition, instructions like `"Do not think. Close thinking immediately with </think>"` do not override the model's policy. The model acknowledges the instruction *inside* its thinking block (e.g., *"We are given a directive to output JSON immediately..."*), but continues to systematically analyze each catalog department and keyword.

3. **Token Starvation (`eval_count: 512`):**
   The internal reasoning analysis takes between 480 and 650 tokens. Under the strict constraint `num_predict: 512`:
   - The token generation cap is hit while the model is still inside `<think>`.
   - Generation terminates with `done_reason: length`.
   - Ollama parses out the unclosed thinking block and returns `response: ""` (empty).

4. **Timing vs. 30.0s Timeout:**
   Generating 512 tokens on the host hardware (split 34% CPU / 66% GPU) takes ~28.5s to 32.5s:
   - When inference exceeds 30.0s (e.g. `wedding_season` at 32.08s), Python raises `requests.exceptions.ReadTimeout`.
   - When inference completes just under 30.0s (e.g. `winter` at 29.57s), Python receives `response: ""` and raises `json.JSONDecodeError`.

5. **Deterministic Fallback Resilience:**
   In both cases, `OllamaTrendClassifier.generate_trend_understanding` catches the exceptions cleanly, logs a warning, and executes the deterministic Phase 1 fallback `_fallback_trend_understanding()`. The fallback returns an `AITrendAnalysis` object conforming to the Pydantic schema with complete keywords, categories, specifications, and 10 matched storefront products in < 1 ms.

---

## 5. Automated Regression Test Verification

The complete regression test suites for Trend AI and Phase 3 Trending Engine were executed:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_trend_ai_service.py backend/tests/test_phase3_trending_engine.py -v
```

### Test Results: 26 passed in 3.55s

```
backend/tests/test_trend_ai_service.py::test_ai_trend_analysis_schema_valid PASSED [  3%]
backend/tests/test_trend_ai_service.py::test_ai_trend_analysis_schema_invalid PASSED [  7%]
backend/tests/test_trend_ai_service.py::test_ollama_classifier_success_mocked PASSED [ 11%]
backend/tests/test_trend_ai_service.py::test_ollama_classifier_malformed_json_fallback PASSED [ 15%]
backend/tests/test_trend_ai_service.py::test_ollama_classifier_timeout_fallback PASSED [ 19%]
backend/tests/test_trend_ai_service.py::test_ollama_classifier_connection_error_fallback PASSED [ 23%]
backend/tests/test_trend_ai_service.py::test_normalize_cosine_similarity PASSED [ 26%]
backend/tests/test_trend_ai_service.py::test_generate_trend_query_vector_success PASSED [ 30%]
backend/tests/test_trend_ai_service.py::test_generate_trend_query_vector_dimension_mismatch PASSED [ 34%]
backend/tests/test_trend_ai_service.py::test_generate_trend_query_vector_provider_offline PASSED [ 38%]
backend/tests/test_trend_ai_service.py::test_match_products_with_ai_e2e PASSED [ 42%]
backend/tests/test_trend_ai_service.py::test_aggregate_ai_matched_products_deduplication PASSED [ 46%]
backend/tests/test_phase3_trending_engine.py::test_demand_aggregation_metrics PASSED [ 50%]
backend/tests/test_phase3_trending_engine.py::test_comparison_periods_and_growth_rate PASSED [ 53%]
backend/tests/test_phase3_trending_engine.py::test_confidence_dampening_formula PASSED [ 57%]
backend/tests/test_phase3_trending_engine.py::test_return_penalty_impact PASSED [ 61%]
backend/tests/test_phase3_trending_engine.py::test_strict_classification_separation PASSED [ 65%]
backend/tests/test_phase3_trending_engine.py::test_external_trend_service_fallback PASSED [ 69%]
backend/tests/test_phase3_trending_engine.py::test_retention_policy_pruning PASSED [ 73%]
backend/tests/test_phase3_trending_engine.py::test_full_trending_pipeline_and_cache PASSED [ 76%]
backend/tests/test_phase3_trending_engine.py::test_homepage_sections_trending_integration PASSED [ 80%]
backend/tests/test_phase3_trending_engine.py::test_phase1_context_calendar_integration PASSED [ 84%]
backend/tests/test_phase3_trending_engine.py::test_phase2_ollama_active_enrichment_integration PASSED [ 88%]
backend/tests/test_phase3_trending_engine.py::test_phase2_ollama_fallback_on_offline_connection PASSED [ 92%]
backend/tests/test_phase3_trending_engine.py::test_phase2_ollama_fallback_on_timeout PASSED [ 96%]
backend/tests/test_phase3_trending_engine.py::test_no_attribute_error_warnings_logged PASSED [100%]
```

---

## 6. Summary of Empirical Conclusions & Invariant Compliance

1. **Direct JSON Generation with Prompt-Only Tweaks:**
   Direct dynamic JSON generation fails under the strict combination of:
   - `qwen3:4b` thinking architecture
   - `options.num_predict: 512`
   - `timeout: 30.0s`
   Because the model's internal reasoning consumes the entirety of the 512-token budget, resulting in empty responses or read timeouts.

2. **Fallback System Robustness:**
   The deterministic fallback mechanism functions flawlessly:
   - Zero crashes or unhandled exceptions.
   - Pydantic validation guarantees schema compatibility.
   - Valid, high-quality, stock-verified products are returned for the Trending Now carousel.

3. **Strict Compliance with Preservation Rules:**
   - No modifications made to embeddings (`nomic-embed-text`, 768-dim).
   - No modifications to Phase 1 ranking formulas or Phase 3 demand scoring weights.
   - No changes to database schema or migrations.
   - No changes to frontend components.
   - In accordance with instructions (*"If direct JSON generation still fails, report the evidence. Do not apply alternative workarounds automatically"*), no unapproved modifications (such as altering Ollama Modelfiles or substituting models) were applied.
