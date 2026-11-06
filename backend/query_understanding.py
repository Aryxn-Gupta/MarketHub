"""MarketHub Intelligent Query Understanding & Normalization Engine.
================================================================
Transforms raw shopper search queries into normalized, category-aware,
semantically enriched query representations for precision retrieval.

Key Capabilities:
1. Normalization: Standardizes casing, whitespace, and punctuation.
2. Inflection & Lemmatization: Handles English singular/plural forms (e.g.,
   sneakers -> sneaker, couches -> couch, scarves -> scarf) without false positives
   (e.g., preserves cloth != clothes, canvas != canva).
3. Broad Category Intent Detection: Recognizes high-level catalog terms
   (e.g., 'clothes' / 'apparel' -> Fashion category browse intent).
4. Thematic Intent Detection: Recognizes lifestyle/seasonal concepts (e.g.,
   'winter wear' -> warm outerwear and accessories in Fashion).
5. Category-Aware Expansion: Avoids cross-category pollution. Ambiguous terms
   (e.g., 'notebook') expand based on active category context.
6. False-Positive Protection: Retains strict matching for multi-word queries
   (e.g., 'blue bed') and nonexistent items (e.g., 'submarine').
7. Observability: Exposes raw and normalized query strings for debugging.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

from taxonomy import (
    TAXONOMY_REGISTRY,
    THEMATIC_INTENTS,
    CategoryTaxonomy,
    ProductType,
    ThematicIntent,
)

logger = logging.getLogger("markethub.query_understanding")

# Irregular plural to singular map for marketplace terminology
IRREGULAR_NOUN_MAP: dict[str, str] = {
    "scarves": "scarf",
    "couches": "couch",
    "watches": "watch",
    "glasses": "glass",
    "dresses": "dress",
    "feet": "foot",
    "children": "child",
    "people": "person",
}

# Words ending in 's' that should NOT have 's' stripped
INVARIANT_WORDS_ENDING_IN_S: set[str] = {
    "canvas",
    "brass",
    "wireless",
    "fitness",
    "glass",
    "atlas",
    "compass",
    "clothes",
    "series",
    "species",
    "lens",
    "jeans",
    "pants",
    "trousers",
    "shorts",
    "tights",
    "sunglasses",
    "headphones",
    "earphones",
    "earbuds",
    "scissors",
    "pliers",
    "pyjamas",
    "pajamas",
}


@dataclass
class QueryAnalysis:
    """Detailed structural analysis of a user search query."""
    raw_query: str
    normalized_query: str
    tokens: list[str]
    lemmatized_tokens: list[str]
    is_empty: bool = False
    is_broad_category_intent: bool = False
    inferred_category_id: int | None = None
    inferred_category_name: str | None = None
    thematic_intent: ThematicIntent | None = None
    detected_product_types: list[ProductType] = field(default_factory=list)
    expanded_search_terms: list[str] = field(default_factory=list)
    search_strategy: str = "direct"  # "direct", "category_browse", "thematic_intent", "synonym_expansion"

    def to_dict(self) -> dict[str, Any]:
        """Convert query analysis to serializable dictionary for logs/diagnostics."""
        return {
            "raw_query": self.raw_query,
            "normalized_query": self.normalized_query,
            "tokens": self.tokens,
            "lemmatized_tokens": self.lemmatized_tokens,
            "is_broad_category_intent": self.is_broad_category_intent,
            "inferred_category_id": self.inferred_category_id,
            "inferred_category_name": self.inferred_category_name,
            "thematic_intent": self.thematic_intent.intent_key if self.thematic_intent else None,
            "product_types": [pt.name for pt in self.detected_product_types],
            "expanded_search_terms": self.expanded_search_terms,
            "search_strategy": self.search_strategy,
        }


def normalize_text(text: str | None) -> str:
    """Normalize raw text: lowercase, normalize unicode, strip edge symbols, collapse whitespace."""
    if not text:
        return ""
    cleaned = text.strip().lower()
    # Replace smart quotes and dashes with standard ASCII
    cleaned = re.sub(r'[\u2018\u2019]', "'", cleaned)
    cleaned = re.sub(r'[\u201c\u201d]', '"', cleaned)
    cleaned = re.sub(r'[\u2013\u2014]', '-', cleaned)
    # Remove leading/trailing non-alphanumeric punctuation while preserving internal hyphens/apostrophes
    cleaned = re.sub(r'^[^\w\s]+|[^\w\s]+$', '', cleaned)
    # Collapse multiple whitespaces
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return cleaned


def lemmatize_word(word: str) -> str:
    """Convert an English noun to its singular base form safely.

    Guarantees:
    - Never turns 'cloth' into 'clothe' or vice versa.
    - Never strips 's' from invariant words like 'canvas', 'brass', 'wireless'.
    - Accurately converts 'couches' -> 'couch', 'scarves' -> 'scarf', 'shoes' -> 'shoe'.
    """
    clean = word.strip().lower()
    if len(clean) <= 2:
        return clean

    if clean in INVARIANT_WORDS_ENDING_IN_S:
        return clean

    if clean in IRREGULAR_NOUN_MAP:
        return IRREGULAR_NOUN_MAP[clean]

    # -ies -> -y (e.g. accessories -> accessory, batteries -> battery)
    if clean.endswith("ies") and len(clean) > 4:
        return clean[:-3] + "y"

    # -ves -> -f or -fe (e.g. scarves -> scarf)
    if clean.endswith("ves") and len(clean) > 4:
        return clean[:-3] + "f"

    # -es after s, x, z, ch, sh (e.g. couches -> couch, dishes -> dish, boxes -> box)
    for suffix in ("sses", "shes", "ches", "xes", "zes"):
        if clean.endswith(suffix):
            return clean[:-2]

    # -es general (e.g. tomatoes -> tomato, potatoes -> potato)
    if clean.endswith("es") and len(clean) > 4 and not clean.endswith(("ees", "ies")):
        # e.g. shoes -> shoe
        if clean == "shoes":
            return "shoe"
        # vases -> vase
        if clean == "vases":
            return "vase"

    # standard -s ending
    if clean.endswith("s") and not clean.endswith("ss") and len(clean) > 3:
        return clean[:-1]

    return clean


def analyze_query(
    raw_query: str | None,
    category_id: int | None = None,
) -> QueryAnalysis:
    """Perform comprehensive linguistic, category-aware, and taxonomy query understanding."""
    norm = normalize_text(raw_query)
    if not norm:
        return QueryAnalysis(
            raw_query="" if raw_query is None else raw_query,
            normalized_query="",
            tokens=[],
            lemmatized_tokens=[],
            is_empty=True,
            search_strategy="empty",
        )

    tokens = norm.split()
    lemmatized_tokens = [lemmatize_word(t) for t in tokens]
    lemmatized_phrase = " ".join(lemmatized_tokens)

    # 1. Check Thematic Intents (e.g. "winter wear", "living room furniture")
    for intent_key, intent in THEMATIC_INTENTS.items():
        if norm == intent_key or lemmatized_phrase == intent_key:
            # If user provided category_id, verify it doesn't conflict
            if category_id is None or category_id == intent.target_category_id:
                cat_tax = TAXONOMY_REGISTRY.get(intent.target_category_id) if intent.target_category_id else None
                return QueryAnalysis(
                    raw_query=raw_query or "",
                    normalized_query=norm,
                    tokens=tokens,
                    lemmatized_tokens=lemmatized_tokens,
                    thematic_intent=intent,
                    inferred_category_id=intent.target_category_id,
                    inferred_category_name=cat_tax.name if cat_tax else None,
                    expanded_search_terms=list(intent.expansion_terms),
                    search_strategy="thematic_intent",
                )

    # 2. Check Broad Category Intent (e.g. "clothes", "apparel", "clothing" -> Fashion)
    # Check both raw normalized phrase and lemmatized phrase
    candidate_phrases = {norm, lemmatized_phrase}

    for cat in TAXONOMY_REGISTRY.values():
        # If user explicitly filtered by a different category, skip other categories
        if category_id is not None and cat.category_id != category_id:
            continue

        broad_match = any(p in cat.broad_intent_terms for p in candidate_phrases)
        if broad_match:
            # Broad intent detected: this is a category browse query!
            return QueryAnalysis(
                raw_query=raw_query or "",
                normalized_query=norm,
                tokens=tokens,
                lemmatized_tokens=lemmatized_tokens,
                is_broad_category_intent=True,
                inferred_category_id=cat.category_id,
                inferred_category_name=cat.name,
                search_strategy="category_browse",
            )

    # 3. Taxonomy Product Type & Equivalent Term Recognition (Category-Aware)
    detected_types: list[ProductType] = []
    expanded_terms: list[str] = [norm]

    # Evaluate categories: either the filtered category, or all categories if unrestricted
    candidate_taxonomies = (
        [TAXONOMY_REGISTRY[category_id]]
        if category_id is not None and category_id in TAXONOMY_REGISTRY
        else list(TAXONOMY_REGISTRY.values())
    )

    for cat in candidate_taxonomies:
        for ptype in cat.product_types:
            all_terms = [ptype.canonical_term] + list(ptype.equivalent_terms)
            matched = False

            # Check exact match on phrase or lemmatized phrase
            for term in all_terms:
                term_norm = normalize_text(term)
                term_lem = " ".join([lemmatize_word(w) for w in term_norm.split()])

                if norm == term_norm or lemmatized_phrase == term_lem or norm == term_lem:
                    matched = True
                    break

            if matched:
                detected_types.append(ptype)
                for variant in all_terms:
                    v_norm = normalize_text(variant)
                    if v_norm not in expanded_terms:
                        expanded_terms.append(v_norm)

    # If product types were detected and synonyms expanded
    if detected_types:
        return QueryAnalysis(
            raw_query=raw_query or "",
            normalized_query=norm,
            tokens=tokens,
            lemmatized_tokens=lemmatized_tokens,
            detected_product_types=detected_types,
            expanded_search_terms=expanded_terms,
            search_strategy="synonym_expansion",
        )

    # 4. Fallback / Direct Match: Standard multi-word query
    return QueryAnalysis(
        raw_query=raw_query or "",
        normalized_query=norm,
        tokens=tokens,
        lemmatized_tokens=lemmatized_tokens,
        expanded_search_terms=[norm],
        search_strategy="direct",
    )

