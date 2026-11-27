"""MarketHub Product Taxonomy & Category Knowledge Base.
=====================================================
Defines the authoritative catalog taxonomy structure for MarketHub's 5
legitimate product categories.

Provides:
- Strongly typed category definitions matching PostgreSQL category IDs.
- Subcategories and Product Types with canonical terms and related vocabulary.
- Broad category intent keywords (e.g. clothing, apparel -> Fashion).
- Thematic search intent mappings (e.g. winter wear -> warm outerwear & accessories).
- Automatic bidirectional synonym derivation for Meilisearch index configuration.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ProductType:
    """A granular product type / subcategory within a parent marketplace category."""
    name: str
    canonical_term: str
    equivalent_terms: tuple[str, ...] = field(default_factory=tuple)
    related_keywords: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class CategoryTaxonomy:
    """A top-level marketplace category with associated product types and broad terms."""
    category_id: int
    name: str
    slug: str
    description: str
    broad_intent_terms: tuple[str, ...] = field(default_factory=tuple)
    product_types: tuple[ProductType, ...] = field(default_factory=tuple)


# ==============================================================================
# TAXONOMY DEFINITION FOR MARKETHUB'S 5 LEGITIMATE CATEGORIES
# ==============================================================================

TAXONOMY_REGISTRY: dict[int, CategoryTaxonomy] = {
    # --------------------------------------------------------------------------
    # 1. ELECTRONICS (Category ID: 1)
    # --------------------------------------------------------------------------
    1: CategoryTaxonomy(
        category_id=1,
        name="Electronics",
        slug="electronics",
        description="Audio, gadgets, mobile accessories, and computing equipment.",
        broad_intent_terms=(
            "electronics",
            "gadgets",
            "tech",
            "technology",
            "devices",
            "electronic",
        ),
        product_types=(
            ProductType(
                name="laptops_computing",
                canonical_term="laptop",
                equivalent_terms=("notebook", "computer", "pc", "laptop computer", "notebook pc"),
                related_keywords=("ultrabook", "macbook", "workstation", "processor", "ram", "ssd"),
            ),
            ProductType(
                name="mobile_devices",
                canonical_term="smartphone",
                equivalent_terms=("mobile phone", "cellphone", "mobile", "phone", "cellular"),
                related_keywords=("iphone", "android", "5g", "dual-sim", "handset"),
            ),
            ProductType(
                name="audio_headphones",
                canonical_term="headphones",
                equivalent_terms=("earphones", "headset", "earbuds", "audio"),
                related_keywords=("noise cancelling", "anc", "wireless audio", "over-ear"),
            ),
            ProductType(
                name="gaming_peripherals",
                canonical_term="keyboard",
                equivalent_terms=("gaming keyboard", "keypad"),
                related_keywords=("mechanical keyboard", "backlit", "tactile switches", "rgb"),
            ),
            ProductType(
                name="wearables",
                canonical_term="smartwatch",
                equivalent_terms=("fitness tracker", "smart watch", "activity tracker"),
                related_keywords=("heart rate", "gps", "waterproof watch", "wristband"),
            ),
            ProductType(
                name="cameras",
                canonical_term="camera",
                equivalent_terms=("action camera", "camcorder", "video camera"),
                related_keywords=("4k camera", "waterproof camera", "stabilization", "lens"),
            ),
        ),
    ),

    # --------------------------------------------------------------------------
    # 2. FASHION (Category ID: 2)
    # --------------------------------------------------------------------------
    2: CategoryTaxonomy(
        category_id=2,
        name="Fashion",
        slug="fashion",
        description="Apparel, handcrafted jewelry, footwear, and accessories.",
        broad_intent_terms=(
            "clothes",
            "clothing",
            "apparel",
            "garment",
            "garments",
            "attire",
            "fashion",
            "wear",
            "outfit",
        ),
        product_types=(
            ProductType(
                name="outerwear",
                canonical_term="jacket",
                equivalent_terms=("coat", "outerwear", "overcoat"),
                related_keywords=("rain jacket", "trench coat", "hooded jacket", "windbreaker", "parka"),
            ),
            ProductType(
                name="accessories_scarves",
                canonical_term="scarf",
                equivalent_terms=("muffler", "shawl", "neck warmer"),
                related_keywords=("cashmere scarf", "wool scarf", "fleece muffler", "knit scarf"),
            ),
            ProductType(
                name="footwear",
                canonical_term="sneakers",
                equivalent_terms=("shoes", "trainers", "footwear", "running shoes"),
                related_keywords=("oxford shoes", "leather shoes", "athletic shoes", "dress shoes"),
            ),
        ),
    ),

    # --------------------------------------------------------------------------
    # 3. HOME & LIVING (Category ID: 3)
    # --------------------------------------------------------------------------
    3: CategoryTaxonomy(
        category_id=3,
        name="Home & Living",
        slug="home-living",
        description="Minimalist decor, handcrafted pottery, furniture, and kitchenware.",
        broad_intent_terms=(
            "home",
            "furniture",
            "living",
            "homeware",
            "home decor",
            "interior",
            "decor",
        ),
        product_types=(
            ProductType(
                name="beds",
                canonical_term="bed",
                equivalent_terms=("sleeping bed", "bunk bed", "king size bed", "queen bed", "platform bed"),
                related_keywords=("bed frame", "headboard", "wooden bed", "mattress"),
            ),
            ProductType(
                name="seating",
                canonical_term="sofa",
                equivalent_terms=("couch", "settee", "futon", "convertible couch"),
                related_keywords=("armchair", "lounge chair", "recliner", "3-seater"),
            ),
            ProductType(
                name="tables",
                canonical_term="table",
                equivalent_terms=("coffee table", "side table", "desk"),
                related_keywords=("oak table", "wood table", "dining table"),
            ),
            ProductType(
                name="lighting",
                canonical_term="lamp",
                equivalent_terms=("floor lamp", "arc lamp", "light"),
                related_keywords=("led lamp", "lighting", "dimmable lamp", "lampshade"),
            ),
        ),
    ),

    # --------------------------------------------------------------------------
    # 4. BOOKS & STATIONERY (Category ID: 4)
    # --------------------------------------------------------------------------
    4: CategoryTaxonomy(
        category_id=4,
        name="Books & Stationery",
        slug="books-stationery",
        description="Artisan notebooks, prints, fountain pens, and publications.",
        broad_intent_terms=(
            "books",
            "stationery",
            "reading",
            "writing",
            "stationery supplies",
        ),
        product_types=(
            ProductType(
                name="notebooks",
                canonical_term="notebook",
                equivalent_terms=("journal", "sketchbook", "diary", "notepad"),
                related_keywords=("leather journal", "ruled notebook", "artist sketchbook", "stationery"),
            ),
            ProductType(
                name="pens",
                canonical_term="pen",
                equivalent_terms=("fountain pen", "ink pen"),
                related_keywords=("brass pen", "archival ink", "nib", "writing set"),
            ),
            ProductType(
                name="books",
                canonical_term="book",
                equivalent_terms=("atlas", "hardcover", "novel", "publication"),
                related_keywords=("world history", "illustrated book", "cartography", "collector book"),
            ),
        ),
    ),

    # --------------------------------------------------------------------------
    # 5. ART & COLLECTIBLES (Category ID: 5)
    # --------------------------------------------------------------------------
    5: CategoryTaxonomy(
        category_id=5,
        name="Art & Collectibles",
        slug="art-collectibles",
        description="Original paintings, ceramics, sculptures, and vintage items.",
        broad_intent_terms=(
            "art",
            "collectibles",
            "artwork",
            "handcrafted",
            "antique",
            "antiques",
        ),
        product_types=(
            ProductType(
                name="paintings",
                canonical_term="painting",
                equivalent_terms=("canvas art", "wall art", "artwork"),
                related_keywords=("acrylic painting", "abstract painting", "canvas", "textured canvas"),
            ),
            ProductType(
                name="ceramics",
                canonical_term="vase",
                equivalent_terms=("pottery", "stoneware vase", "ceramic vase"),
                related_keywords=("handcrafted ceramic", "studio pottery", "fluted neck", "stoneware"),
            ),
            ProductType(
                name="sculptures",
                canonical_term="sculpture",
                equivalent_terms=("figurine", "statue", "bronze sculpture"),
                related_keywords=("cast bronze", "granite pedestal", "contemporary sculpture"),
            ),
            ProductType(
                name="vintage",
                canonical_term="vintage",
                equivalent_terms=("pocket watch", "antique watch", "collectible watch"),
                related_keywords=("brass pocket watch", "mechanical watch", "steampunk", "fob watch"),
            ),
        ),
    ),
}


# ==============================================================================
# THEMATIC SEARCH INTENTS (Cross-Cutting Concepts)
# ==============================================================================

@dataclass(frozen=True)
class ThematicIntent:
    """Represents a thematic shopper intent that spans specific categories and terms."""
    intent_key: str
    target_category_id: int | None
    expansion_terms: tuple[str, ...]
    filter_expression: str | None = None


_WINTER_EXPANSION = ("jacket", "coat", "trench coat", "hoodie", "sweater", "scarf", "muffler", "cashmere", "fleece", "wool")

THEMATIC_INTENTS: dict[str, ThematicIntent] = {
    "winter wear": ThematicIntent(
        intent_key="winter wear",
        target_category_id=2,  # Fashion
        expansion_terms=_WINTER_EXPANSION,
    ),
    "winter clothes": ThematicIntent(
        intent_key="winter clothes",
        target_category_id=2,
        expansion_terms=_WINTER_EXPANSION,
    ),
    "winter clothing": ThematicIntent(
        intent_key="winter clothing",
        target_category_id=2,
        expansion_terms=_WINTER_EXPANSION,
    ),
    "warm clothes": ThematicIntent(
        intent_key="warm clothes",
        target_category_id=2,
        expansion_terms=_WINTER_EXPANSION,
    ),
    "warm clothing": ThematicIntent(
        intent_key="warm clothing",
        target_category_id=2,
        expansion_terms=_WINTER_EXPANSION,
    ),
    "living room furniture": ThematicIntent(
        intent_key="living room furniture",
        target_category_id=3,  # Home & Living
        expansion_terms=("sofa", "couch", "armchair", "coffee table", "lamp"),
    ),
    "bedroom furniture": ThematicIntent(
        intent_key="bedroom furniture",
        target_category_id=3,
        expansion_terms=("bed", "sleeping bed", "bunk bed", "king size bed", "queen bed"),
    ),
}


# ==============================================================================
# TAXONOMY ACCESS UTILITIES
# ==============================================================================

def get_taxonomy_by_category_id(category_id: int) -> CategoryTaxonomy | None:
    """Retrieve category taxonomy node by PostgreSQL category ID."""
    return TAXONOMY_REGISTRY.get(category_id)


def get_taxonomy_by_slug(slug: str) -> CategoryTaxonomy | None:
    """Retrieve category taxonomy node by slug."""
    clean = slug.strip().lower()
    for cat in TAXONOMY_REGISTRY.values():
        if cat.slug == clean:
            return cat
    return None


def get_all_taxonomies() -> list[CategoryTaxonomy]:
    """Return all configured marketplace category taxonomies."""
    return list(TAXONOMY_REGISTRY.values())


def derive_meilisearch_synonyms() -> dict[str, list[str]]:
    """Derive bidirectional Meilisearch synonyms from the product taxonomy.

    Replaces flat ad-hoc dictionary editing with structured, taxonomy-backed derivation.
    Ensures that whenever taxonomy terms are updated, Meilisearch index settings
    can be configured idempotently and consistently.
    """
    synonyms: dict[str, set[str]] = {}

    for cat in TAXONOMY_REGISTRY.values():
        for ptype in cat.product_types:
            all_variants = [ptype.canonical_term] + list(ptype.equivalent_terms)
            for term in all_variants:
                term_clean = term.strip().lower()
                if term_clean not in synonyms:
                    synonyms[term_clean] = set()
                for other in all_variants:
                    other_clean = other.strip().lower()
                    if other_clean != term_clean:
                        synonyms[term_clean].add(other_clean)

    # Convert sets to sorted lists for deterministic comparison
    return {k: sorted(list(v)) for k, v in sorted(synonyms.items())}

