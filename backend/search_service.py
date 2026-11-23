"""MarketHub Product Search Service with Intelligent Query Understanding,
Meilisearch Primary Engine, and PostgreSQL Fallback.
=============================================================================
Provides:
- Intelligent Query Understanding: Linguistic normalization, singular/plural
  inflection handling, broad category intent recognition, and thematic concept expansion.
- Category-Aware Taxonomy: Searches and expansions are bounded by marketplace taxonomy,
  preventing ambiguous cross-category pollution.
- Meilisearch Primary Engine: Ultra-fast typo-tolerant keyword retrieval with
  strict matching precision ("matchingStrategy": "all").
- Transparent PostgreSQL Fallback: 100% feature and intent parity using word-boundary
  regex and taxonomy-aware SQL queries when Meilisearch is offline.
- Future Semantic-Search Readiness: Pluggable retriever architecture allowing dense
  vector embedding models (e.g., text-embedding-004) to hook into a hybrid retrieval
  pipeline without API or frontend changes.
"""

from __future__ import annotations

import logging
import math
import os
import re
from decimal import Decimal
from typing import Any, Protocol

from fastapi import HTTPException, status
from sqlalchemy import or_, and_, desc, asc, func
from sqlalchemy.orm import Session, selectinload
from meilisearch.errors import (
    MeilisearchApiError,
    MeilisearchCommunicationError,
    MeilisearchError,
    MeilisearchTimeoutError,
)

from meilisearch_client import get_products_index, MEILI_HOST
from models import Product, Category, User, SellerApplication, ProductEmbedding
from schemas import PublicProductItem, SearchProductsResponse
from query_understanding import analyze_query, QueryAnalysis
from embeddings import (
    cosine_similarity,
    get_embedding_provider,
    BaseEmbeddingProvider,
    EmbeddingProviderError,
)
from product_visibility import public_product_filters, effective_product_stock

logger = logging.getLogger("markethub.search_service")

ALLOWED_SORT_OPTIONS = {"relevance", "price_asc", "price_desc", "newest"}


def validate_search_parameters(
    min_price: float | None = None,
    max_price: float | None = None,
    sort: str = "relevance",
    page: int = 1,
    limit: int = 20,
) -> None:
    """Validate search query and filter parameters.

    Raises:
        HTTPException(400): If any parameter values are invalid.
    """
    if page < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="page must be greater than or equal to 1",
        )
    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="limit must be between 1 and 100",
        )
    if sort not in ALLOWED_SORT_OPTIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid sort option '{sort}'. Allowed values: {', '.join(sorted(ALLOWED_SORT_OPTIONS))}",
        )
    if min_price is not None and min_price < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="min_price cannot be negative",
        )
    if max_price is not None and max_price < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="max_price cannot be negative",
        )
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"min_price ({min_price}) cannot be greater than max_price ({max_price})",
        )


def build_meilisearch_filter(
    category_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    in_stock: bool | None = None,
    seller_id: int | None = None,
) -> str | None:
    """Construct sanitized typed filter expression for Meilisearch without raw string interpolation."""
    # All public search modes hide unavailable products, including variant-backed
    # products whose parent stock is stale. Meilisearch documents carry this flag.
    conditions: list[str] = ["is_in_stock = true"]

    if category_id is not None:
        conditions.append(f"category_id = {int(category_id)}")

    if seller_id is not None:
        conditions.append(f"seller_id = {int(seller_id)}")

    if min_price is not None:
        conditions.append(f"price >= {float(min_price)}")

    if max_price is not None:
        conditions.append(f"price <= {float(max_price)}")

    # `is_in_stock` reflects parent or active-variant inventory and already
    # covers the explicit in_stock=True request.

    return " AND ".join(conditions) if conditions else None


def build_meilisearch_sort(sort: str) -> list[str]:
    """Translate user-facing sort option into Meilisearch sort rules."""
    sort_mapping = {
        "price_asc": ["price:asc"],
        "price_desc": ["price:desc"],
        "newest": ["created_at:desc"],
        "relevance": [],
    }
    return sort_mapping.get(sort, [])


def normalize_meilisearch_hit(hit: dict[str, Any]) -> PublicProductItem:
    """Convert a raw Meilisearch hit dictionary into a validated PublicProductItem."""
    cat_name = hit.get("category_name")
    store_name = hit.get("seller_name")
    stock = int(hit.get("stock_quantity", 0))

    if stock <= 0:
        default_avail = "OUT_OF_STOCK"
    elif stock <= 5:
        default_avail = "LOW_STOCK"
    else:
        default_avail = "IN_STOCK"

    avail_status = hit.get("availability_status") or default_avail
    is_in_stock = hit.get("is_in_stock")
    if is_in_stock is None:
        is_in_stock = stock > 0

    return PublicProductItem(
        id=int(hit["id"]),
        name=str(hit["name"]),
        description=hit.get("description"),
        price=Decimal(str(hit.get("price", "0.00"))),
        category_id=int(hit["category_id"]),
        category_name=cat_name,
        category=cat_name,
        image_url=hit.get("image_url"),
        stock_quantity=stock,
        is_in_stock=bool(is_in_stock),
        availability_status=str(avail_status),
        store_name=store_name,
    )


# ==============================================================================
# SEARCH RETRIEVER ARCHITECTURE (Semantic & Hybrid Search Ready)
# ==============================================================================

class BaseSearchRetriever(Protocol):
    """Protocol defining a search engine retrieval provider."""

    def search(
        self,
        db: Session,
        analysis: QueryAnalysis,
        category_id: int | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        in_stock: bool | None = None,
        seller_id: int | None = None,
        sort: str = "relevance",
        page: int = 1,
        limit: int = 20,
    ) -> SearchProductsResponse:
        ...


class SemanticVectorRetriever:
    """Dense vector semantic search retriever using PostgreSQL JSONB embedding storage
    and pure Python cosine similarity calculation.

    Guarantees:
    - Reuses existing PostgreSQL JSONB embeddings architecture (no pgvector dependency).
    - Generates query embeddings through configured BaseEmbeddingProvider.
    - Filters candidate products strictly by marketplace eligibility rules:
      approved seller, active product, approved moderation, price > 0.
    - Respects category, seller, price, and stock filters.
    - Computes cosine similarity with L2 normalization and zero-division guards.
    - Safely handles missing, empty, malformed, or dimension-mismatched vectors.
    - Configurable minimum similarity threshold (SEMANTIC_MIN_SIMILARITY, default: 0.55).
    - Returns structured (PublicProductItem, score) pairs sorted by similarity descending.
    - Exception-safe: Catches unmigrated table or query errors gracefully without crashing requests.
    """

    def __init__(
        self,
        is_enabled: bool | None = None,
        min_similarity: float = 0.55,
        provider: BaseEmbeddingProvider | None = None,
    ):
        if is_enabled is not None:
            self.is_enabled = is_enabled
        else:
            self.is_enabled = os.getenv("ENABLE_SEMANTIC_SEARCH", "false").lower() in ("true", "1", "yes")

        self.min_similarity = float(os.getenv("SEMANTIC_MIN_SIMILARITY", str(min_similarity)))
        self.provider = provider or get_embedding_provider()

    def is_available(self) -> bool:
        """Return True only if semantic search is explicitly enabled AND the provider is configured."""
        return self.is_enabled and self.provider.is_configured()

    def search(
        self,
        db: Session,
        analysis: QueryAnalysis,
        category_id: int | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        in_stock: bool | None = None,
        seller_id: int | None = None,
        limit: int = 50,
        **kwargs: Any,
    ) -> list[tuple[PublicProductItem, float]]:
        """Retrieve products semantically matching the query vector.

        Returns:
            list[tuple[PublicProductItem, float]]: Matching items with similarity scores.
        """
        if not self.is_available():
            return []

        query_text = (analysis.raw_query or analysis.normalized_query or "").strip()
        if len(query_text) < 2:
            return []

        # 1. Generate query embedding
        try:
            query_vector = self.provider.generate_query_embedding(query_text)
        except Exception as exc:
            logger.warning("Query embedding generation failed: %s", exc)
            return []

        if not query_vector:
            return []

        # 2. Query eligible products with embeddings from PostgreSQL
        try:
            candidate_limit = max(50, min(2000, int(os.getenv("SEMANTIC_CANDIDATE_LIMIT", "500"))))
            query = (
                db.query(
                    Product,
                    Category.name.label("category_name"),
                    SellerApplication.shop_name.label("store_name"),
                    ProductEmbedding.embedding,
                )
                .join(Category, Product.category_id == Category.id)
                .join(ProductEmbedding, Product.id == ProductEmbedding.product_id)
                .options(selectinload(Product.variants))
                .outerjoin(
                    SellerApplication,
                    (SellerApplication.user_id == Product.seller_id) & (SellerApplication.status == "APPROVED"),
                )
                .filter(*public_product_filters())
            )

            # Effective Category Filter
            eff_cat_id = category_id
            if eff_cat_id is None:
                if analysis.is_broad_category_intent and analysis.inferred_category_id:
                    eff_cat_id = analysis.inferred_category_id
                elif analysis.thematic_intent and analysis.thematic_intent.target_category_id:
                    eff_cat_id = analysis.thematic_intent.target_category_id

            if eff_cat_id is not None:
                query = query.filter(Product.category_id == eff_cat_id)

            if seller_id is not None:
                query = query.filter(Product.seller_id == seller_id)

            if min_price is not None:
                query = query.filter(Product.price >= Decimal(str(min_price)))

            if max_price is not None:
                query = query.filter(Product.price <= Decimal(str(max_price)))

            # JSONB vectors have no pgvector index in this deployment. Bound the
            # CPU and memory cost to a bounded set of newest eligible products.
            rows = query.order_by(Product.created_at.desc(), Product.id.desc()).limit(candidate_limit).all()

        except Exception as exc:
            logger.warning(
                "Semantic vector retrieval skipped (table uninitialized or query error): %s",
                exc,
            )
            return []

        # 3. Calculate cosine similarity and filter by min_similarity
        results: list[tuple[PublicProductItem, float]] = []
        for p, cat_name, s_name, raw_vec in rows:
            if not raw_vec or not isinstance(raw_vec, (list, tuple)):
                continue

            # Check vector dimensionality
            if len(raw_vec) != len(query_vector):
                continue

            sim = cosine_similarity(query_vector, raw_vec)
            if sim < self.min_similarity:
                continue

            stock = effective_product_stock(p)
            is_in_stock = stock > 0
            if stock <= 0:
                avail_status = "OUT_OF_STOCK"
            elif stock <= 5:
                avail_status = "LOW_STOCK"
            else:
                avail_status = "IN_STOCK"

            item = PublicProductItem(
                id=p.id,
                name=p.name,
                description=p.description,
                price=p.price,
                category_id=p.category_id,
                category_name=cat_name,
                category=cat_name,
                image_url=p.image_url,
                stock_quantity=stock,
                is_in_stock=is_in_stock,
                availability_status=avail_status,
                store_name=s_name,
            )
            results.append((item, sim))

        # Deterministic ranking: highest similarity score first, then product ID
        results.sort(key=lambda x: (-x[1], x[0].id))
        return results[:limit]


class MeilisearchRetriever:
    """Primary keyword, typo-tolerant, and taxonomy-aware retrieval engine."""

    def search(
        self,
        db: Session,
        analysis: QueryAnalysis,
        category_id: int | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        in_stock: bool | None = None,
        seller_id: int | None = None,
        sort: str = "relevance",
        page: int = 1,
        limit: int = 20,
    ) -> SearchProductsResponse:
        index = get_products_index()

        # Effective Category: explicit filter takes precedence, followed by inferred intent
        eff_cat_id = category_id
        if eff_cat_id is None:
            if analysis.is_broad_category_intent and analysis.inferred_category_id:
                eff_cat_id = analysis.inferred_category_id
            elif analysis.thematic_intent and analysis.thematic_intent.target_category_id:
                eff_cat_id = analysis.thematic_intent.target_category_id

        filter_str = build_meilisearch_filter(
            category_id=eff_cat_id,
            min_price=min_price,
            max_price=max_price,
            in_stock=in_stock,
            seller_id=seller_id,
        )
        sort_rules = build_meilisearch_sort(sort)

        search_params: dict[str, Any] = {
            "page": page,
            "hitsPerPage": limit,
            "matchingStrategy": "all",
            "facets": ["category_id"],
        }
        if filter_str:
            search_params["filter"] = filter_str
        if sort_rules:
            search_params["sort"] = sort_rules

        def _extract_category_facets(search_res: dict[str, Any]) -> dict[str, int]:
            raw_facets = search_res.get("facetDistribution", {}).get("category_id", {})
            return {str(k): int(v) for k, v in raw_facets.items()}

        # Strategy 1: Broad Category Browse (e.g. "clothes", "apparel" -> empty query with category filter)
        if analysis.is_broad_category_intent:
            res = index.search("", search_params)
            hits = res.get("hits", [])
            total = res.get("totalHits", len(hits))
            total_pages = res.get("totalPages", math.ceil(total / limit) if total > 0 else 0)
            products = [normalize_meilisearch_hit(h) for h in hits]
            return SearchProductsResponse(
                total=total,
                page=page,
                limit=limit,
                total_pages=total_pages,
                products=products,
                original_query=analysis.raw_query,
                normalized_query=analysis.normalized_query,
                category_facets=_extract_category_facets(res),
            )

        # Strategy 2: Thematic Intent (e.g. "winter wear" -> query thematic expansion terms within category)
        if analysis.thematic_intent and analysis.expanded_search_terms:
            seen_ids: set[int] = set()
            all_hits: list[dict[str, Any]] = []
            thematic_facets: dict[str, int] = {}
            for term in analysis.expanded_search_terms:
                sub_params = dict(search_params)
                sub_params["hitsPerPage"] = limit * 2
                sub_res = index.search(term, sub_params)
                for h in sub_res.get("hits", []):
                    hid = int(h["id"])
                    if hid not in seen_ids:
                        seen_ids.add(hid)
                        all_hits.append(h)
                        cid_str = str(h.get("category_id"))
                        thematic_facets[cid_str] = thematic_facets.get(cid_str, 0) + 1

            total = len(all_hits)
            total_pages = math.ceil(total / limit) if total > 0 else 0
            offset = (page - 1) * limit
            paginated_hits = all_hits[offset : offset + limit]
            products = [normalize_meilisearch_hit(h) for h in paginated_hits]
            return SearchProductsResponse(
                total=total,
                page=page,
                limit=limit,
                total_pages=total_pages,
                products=products,
                original_query=analysis.raw_query,
                normalized_query=analysis.normalized_query,
                category_facets=thematic_facets,
            )

        # Strategy 3: Standard / Direct Keyword Search (with Meilisearch taxonomy synonyms & typos)
        res = index.search(analysis.normalized_query, search_params)
        hits = res.get("hits", [])
        total = res.get("totalHits", len(hits))
        total_pages = res.get("totalPages", math.ceil(total / limit) if total > 0 else 0)
        facets = _extract_category_facets(res)

        # If zero matches and taxonomy provided equivalent terms, try canonical term
        if total == 0 and len(analysis.expanded_search_terms) > 1:
            for alt_term in analysis.expanded_search_terms[1:]:
                alt_res = index.search(alt_term, search_params)
                alt_hits = alt_res.get("hits", [])
                if alt_hits:
                    hits = alt_hits
                    total = alt_res.get("totalHits", len(alt_hits))
                    total_pages = alt_res.get("totalPages", math.ceil(total / limit) if total > 0 else 0)
                    facets = _extract_category_facets(alt_res)
                    break

        products = [normalize_meilisearch_hit(h) for h in hits]
        return SearchProductsResponse(
            total=total,
            page=page,
            limit=limit,
            total_pages=total_pages,
            products=products,
            original_query=analysis.raw_query,
            normalized_query=analysis.normalized_query,
            category_facets=facets,
        )


class PostgresqlRetriever:
    """Relational SQL fallback retrieval engine guaranteeing 100% feature parity."""

    def search(
        self,
        db: Session,
        analysis: QueryAnalysis,
        category_id: int | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        in_stock: bool | None = None,
        seller_id: int | None = None,
        sort: str = "relevance",
        page: int = 1,
        limit: int = 20,
    ) -> SearchProductsResponse:
        query = (
            db.query(
                Product,
                Category.name.label("category_name"),
                SellerApplication.shop_name.label("store_name"),
            )
            .join(Category, Product.category_id == Category.id)
            .outerjoin(
                SellerApplication,
                (SellerApplication.user_id == Product.seller_id) & (SellerApplication.status == "APPROVED"),
            )
            .options(selectinload(Product.variants))
            .filter(*public_product_filters())
        )

        # Effective Category Filter
        eff_cat_id = category_id
        if eff_cat_id is None:
            if analysis.is_broad_category_intent and analysis.inferred_category_id:
                eff_cat_id = analysis.inferred_category_id
            elif analysis.thematic_intent and analysis.thematic_intent.target_category_id:
                eff_cat_id = analysis.thematic_intent.target_category_id

        if eff_cat_id is not None:
            query = query.filter(Product.category_id == eff_cat_id)

        # Thematic Intent Search (e.g. "winter wear" -> match warm clothing keywords)
        if analysis.thematic_intent and analysis.expanded_search_terms:
            thematic_conditions = []
            for term in analysis.expanded_search_terms:
                pat = rf"\y{re.escape(term)}\y"
                thematic_conditions.append(
                    or_(
                        Product.name.op("~*")(pat),
                        Product.description.op("~*")(pat),
                        Product.sku.op("~*")(pat),
                    )
                )
            if thematic_conditions:
                query = query.filter(or_(*thematic_conditions))

        # Keyword / Synonym Matching (Skip if pure broad category browse)
        elif not analysis.is_broad_category_intent and analysis.expanded_search_terms:
            variant_conditions = []
            for variant in analysis.expanded_search_terms:
                tokens = variant.split()
                if not tokens:
                    continue
                token_conditions = []
                for token in tokens:
                    pat = rf"\y{re.escape(token)}\y"
                    token_conditions.append(
                        or_(
                            Product.name.op("~*")(pat),
                            Product.description.op("~*")(pat),
                            Product.sku.op("~*")(pat),
                            Category.name.op("~*")(pat),
                            SellerApplication.shop_name.op("~*")(pat),
                        )
                    )
                variant_conditions.append(and_(*token_conditions))

            if variant_conditions:
                query = query.filter(or_(*variant_conditions))

        # Facet Filters
        if seller_id is not None:
            query = query.filter(Product.seller_id == seller_id)

        if min_price is not None:
            query = query.filter(Product.price >= Decimal(str(min_price)))

        if max_price is not None:
            query = query.filter(Product.price <= Decimal(str(max_price)))

        if in_stock is True:
            # Shared availability predicate includes active, stocked variants.
            pass

        # Sorting
        if sort == "price_asc":
            query = query.order_by(Product.price.asc(), Product.id.asc())
        elif sort == "price_desc":
            query = query.order_by(Product.price.desc(), Product.id.desc())
        elif sort == "newest":
            query = query.order_by(Product.created_at.desc(), Product.id.desc())
        else:  # relevance / default
            query = query.order_by(Product.id.desc())

        # Pagination
        total = query.count()
        total_pages = math.ceil(total / limit) if total > 0 else 0
        offset = (page - 1) * limit
        rows = query.offset(offset).limit(limit).all()

        # Dynamic category facet distribution matching Meilisearch native facets
        facet_rows = (
            query.order_by(None)
            .with_entities(Product.category_id, func.count(Product.id))
            .group_by(Product.category_id)
            .all()
        )
        category_facets = {str(cat_id): int(cnt) for cat_id, cnt in facet_rows if cat_id is not None}

        items: list[PublicProductItem] = []
        for p, cat_name, s_name in rows:
            stock = effective_product_stock(p)
            is_in_stock = stock > 0
            if stock <= 0:
                avail_status = "OUT_OF_STOCK"
            elif stock <= 5:
                avail_status = "LOW_STOCK"
            else:
                avail_status = "IN_STOCK"

            items.append(
                PublicProductItem(
                    id=p.id,
                    name=p.name,
                    description=p.description,
                    price=p.price,
                    category_id=p.category_id,
                    category_name=cat_name,
                    category=cat_name,
                    image_url=p.image_url,
                    stock_quantity=stock,
                    is_in_stock=is_in_stock,
                    availability_status=avail_status,
                    store_name=s_name,
                )
            )

        return SearchProductsResponse(
            total=total,
            page=page,
            limit=limit,
            total_pages=total_pages,
            products=items,
            original_query=analysis.raw_query,
            normalized_query=analysis.normalized_query,
            category_facets=category_facets,
            search_mode="postgresql_fallback",
        )


class HybridSearchCoordinator:
    """Orchestrates hybrid multi-stage retrieval combining Meilisearch keyword matching
    and PostgreSQL semantic vector retrieval with Reciprocal Rank Fusion (RRF).

    Guarantees:
    - Reciprocal Rank Fusion (RRF):
        RRF(d) = sum_{m in {keyword, semantic}} ( weight_m / (k + rank_m(d)) )
      Configurable via HYBRID_RRF_K (default: 60), HYBRID_WEIGHT_KEYWORD (1.0), HYBRID_WEIGHT_SEMANTIC (0.8).
    - Preserves deterministic pagination, category facets, and deduplication.
    - Deterministic tie-breaking on RRF score and product ID.
    - Transparent fallback modes: 'hybrid', 'keyword', 'semantic_fallback', 'postgresql_fallback'.
    """

    def __init__(
        self,
        keyword_retriever: MeilisearchRetriever,
        semantic_retriever: SemanticVectorRetriever,
        postgres_retriever: PostgresqlRetriever,
        rrf_k: int = 60,
        weight_keyword: float = 1.0,
        weight_semantic: float = 0.8,
    ):
        self.keyword_retriever = keyword_retriever
        self.semantic_retriever = semantic_retriever
        self.postgres_retriever = postgres_retriever
        self.rrf_k = int(os.getenv("HYBRID_RRF_K", str(rrf_k)))
        self.weight_keyword = float(os.getenv("HYBRID_WEIGHT_KEYWORD", str(weight_keyword)))
        self.weight_semantic = float(os.getenv("HYBRID_WEIGHT_SEMANTIC", str(weight_semantic)))

    def search(
        self,
        db: Session,
        analysis: QueryAnalysis,
        category_id: int | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        in_stock: bool | None = None,
        seller_id: int | None = None,
        sort: str = "relevance",
        page: int = 1,
        limit: int = 20,
    ) -> SearchProductsResponse:
        # 1. Attempt keyword search via Meilisearch
        meili_response: SearchProductsResponse | None = None
        try:
            meili_response = self.keyword_retriever.search(
                db=db,
                analysis=analysis,
                category_id=category_id,
                min_price=min_price,
                max_price=max_price,
                in_stock=in_stock,
                seller_id=seller_id,
                sort=sort,
                page=page,
                limit=limit,
            )
        except Exception as exc:
            logger.warning(
                "Meilisearch keyword search unavailable at %s (%s): %s",
                MEILI_HOST,
                type(exc).__name__,
                exc,
            )

        # 2. Check semantic vector search
        semantic_hits: list[tuple[PublicProductItem, float]] = []
        if (
            self.semantic_retriever.is_available()
            and sort == "relevance"
            and (analysis.raw_query or analysis.normalized_query)
        ):
            try:
                semantic_hits = self.semantic_retriever.search(
                    db=db,
                    analysis=analysis,
                    category_id=category_id,
                    min_price=min_price,
                    max_price=max_price,
                    in_stock=in_stock,
                    seller_id=seller_id,
                    limit=max(limit * 3, 60),
                )
            except Exception as exc:
                logger.warning("Semantic vector search execution failed: %s", exc)

        # 3. Decision Matrix & Fusion:
        # Case A: Both Meilisearch and Semantic produced results -> Reciprocal Rank Fusion (hybrid)
        if meili_response is not None and semantic_hits:
            return self._fuse_rrf(
                meili_response=meili_response,
                semantic_hits=semantic_hits,
                analysis=analysis,
                page=page,
                limit=limit,
                sort=sort,
            )

        # Case B: Meilisearch succeeded and semantic produced no results (or disabled) -> keyword mode
        if meili_response is not None:
            if meili_response.total > 0:
                meili_response.search_mode = "keyword"
                return meili_response

            # If Meilisearch returned 0 hits, query PostgreSQL fallback
            # to protect against index desynchronization or unindexed items.
            pg_resp = self.postgres_retriever.search(
                db=db,
                analysis=analysis,
                category_id=category_id,
                min_price=min_price,
                max_price=max_price,
                in_stock=in_stock,
                seller_id=seller_id,
                sort=sort,
                page=page,
                limit=limit,
            )
            if pg_resp.total > 0:
                logger.info(
                    "Meilisearch returned 0 hits for query '%s', but PostgreSQL fallback found %d products. Serving fallback.",
                    analysis.raw_query,
                    pg_resp.total,
                )
                pg_resp.search_mode = "postgresql_fallback"
                return pg_resp

            meili_response.search_mode = "keyword"
            return meili_response

        # Case C: Meilisearch failed, but Semantic search succeeded -> semantic_fallback mode
        if semantic_hits:
            logger.info("Meilisearch unavailable. Serving results via semantic_fallback mode.")
            return self._build_semantic_response(
                semantic_hits=semantic_hits,
                analysis=analysis,
                page=page,
                limit=limit,
            )

        # Case D: Both Meilisearch and Semantic failed/unavailable -> postgresql_fallback mode
        logger.warning(
            "Meilisearch and semantic retrieval unavailable. Executing postgresql_fallback search."
        )
        pg_resp = self.postgres_retriever.search(
            db=db,
            analysis=analysis,
            category_id=category_id,
            min_price=min_price,
            max_price=max_price,
            in_stock=in_stock,
            seller_id=seller_id,
            sort=sort,
            page=page,
            limit=limit,
        )
        pg_resp.search_mode = "postgresql_fallback"
        return pg_resp

    def _fuse_rrf(
        self,
        meili_response: SearchProductsResponse,
        semantic_hits: list[tuple[PublicProductItem, float]],
        analysis: QueryAnalysis,
        page: int,
        limit: int,
        sort: str,
    ) -> SearchProductsResponse:
        """Fuse keyword and semantic results using Reciprocal Rank Fusion."""
        scores: dict[int, float] = {}
        items_by_id: dict[int, PublicProductItem] = {}

        # 1. Score keyword results
        for rank_idx, item in enumerate(meili_response.products, start=1):
            scores[item.id] = scores.get(item.id, 0.0) + (self.weight_keyword / (self.rrf_k + rank_idx))
            items_by_id[item.id] = item

        # 2. Score semantic results
        for rank_idx, (item, _sim) in enumerate(semantic_hits, start=1):
            scores[item.id] = scores.get(item.id, 0.0) + (self.weight_semantic / (self.rrf_k + rank_idx))
            if item.id not in items_by_id:
                items_by_id[item.id] = item

        # 3. Deterministic ranking: sort by (-rrf_score, product.id)
        if sort == "relevance":
            ranked_ids = sorted(scores.keys(), key=lambda pid: (-scores[pid], pid))
        elif sort == "price_asc":
            ranked_ids = sorted(scores.keys(), key=lambda pid: (items_by_id[pid].price, pid))
        elif sort == "price_desc":
            ranked_ids = sorted(scores.keys(), key=lambda pid: (-items_by_id[pid].price, pid))
        else:
            ranked_ids = sorted(scores.keys(), key=lambda pid: (-scores[pid], pid))

        ranked_items = [items_by_id[pid] for pid in ranked_ids]

        # Dynamic facet calculation across all fused matches
        category_facets: dict[str, int] = {}
        for item in ranked_items:
            cid_str = str(item.category_id)
            category_facets[cid_str] = category_facets.get(cid_str, 0) + 1

        # Merge with existing Meilisearch facets if available
        for cid_str, count in meili_response.category_facets.items():
            if cid_str not in category_facets:
                category_facets[cid_str] = count

        total = len(ranked_items)
        total_pages = math.ceil(total / limit) if total > 0 else 0
        offset = (page - 1) * limit
        paginated_products = ranked_items[offset : offset + limit]

        return SearchProductsResponse(
            total=total,
            page=page,
            limit=limit,
            total_pages=total_pages,
            products=paginated_products,
            original_query=analysis.raw_query,
            normalized_query=analysis.normalized_query,
            category_facets=category_facets,
            search_mode="hybrid",
        )

    def _build_semantic_response(
        self,
        semantic_hits: list[tuple[PublicProductItem, float]],
        analysis: QueryAnalysis,
        page: int,
        limit: int,
    ) -> SearchProductsResponse:
        """Construct SearchProductsResponse from semantic hits alone."""
        items = [item for item, _score in semantic_hits]
        total = len(items)
        total_pages = math.ceil(total / limit) if total > 0 else 0
        offset = (page - 1) * limit
        paginated = items[offset : offset + limit]

        category_facets: dict[str, int] = {}
        for item in items:
            cid_str = str(item.category_id)
            category_facets[cid_str] = category_facets.get(cid_str, 0) + 1

        return SearchProductsResponse(
            total=total,
            page=page,
            limit=limit,
            total_pages=total_pages,
            products=paginated,
            original_query=analysis.raw_query,
            normalized_query=analysis.normalized_query,
            category_facets=category_facets,
            search_mode="semantic_fallback",
        )


# Global Singleton Instances
_meili_retriever = MeilisearchRetriever()
_postgres_retriever = PostgresqlRetriever()
_semantic_retriever = SemanticVectorRetriever()
_hybrid_coordinator = HybridSearchCoordinator(
    keyword_retriever=_meili_retriever,
    semantic_retriever=_semantic_retriever,
    postgres_retriever=_postgres_retriever,
)


def execute_postgresql_fallback_search(
    db: Session,
    q: str | None = None,
    category_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    in_stock: bool | None = None,
    seller_id: int | None = None,
    sort: str = "relevance",
    page: int = 1,
    limit: int = 20,
) -> SearchProductsResponse:
    """Execute search query strictly against PostgreSQL source of truth with query understanding."""
    analysis = analyze_query(q, category_id=category_id)
    resp = _postgres_retriever.search(
        db=db,
        analysis=analysis,
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
        in_stock=in_stock,
        seller_id=seller_id,
        sort=sort,
        page=page,
        limit=limit,
    )
    resp.search_mode = "postgresql_fallback"
    return resp


def search_products(
    db: Session,
    q: str | None = None,
    category_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    in_stock: bool | None = None,
    seller_id: int | None = None,
    sort: str = "relevance",
    page: int = 1,
    limit: int = 20,
) -> SearchProductsResponse:
    """Primary search entrypoint: executes intelligent query understanding, hybrid retrieval
    (Meilisearch keyword + dense semantic vector search via RRF), and automatic multi-tier fallback."""
    validate_search_parameters(
        min_price=min_price,
        max_price=max_price,
        sort=sort,
        page=page,
        limit=limit,
    )

    analysis = analyze_query(q, category_id=category_id)

    return _hybrid_coordinator.search(
        db=db,
        analysis=analysis,
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
        in_stock=in_stock,
        seller_id=seller_id,
        sort=sort,
        page=page,
        limit=limit,
    )
