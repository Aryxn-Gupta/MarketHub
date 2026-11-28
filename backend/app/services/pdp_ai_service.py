"""Product Detail Page (PDP) AI Features Service.

Provides:
1. AI Compare Between Products (`get_ai_product_comparison`):
   Uses `similarity_service.get_similar_products(limit=2)` + Groq/Ollama to produce
   a side-by-side comparison table with 1-line winner tags and comparison summary.
2. Ask AI About This Product (`ask_product_ai`):
   Uses product catalog fields, specifications, variants, policy, and top buyer
   reviews to generate a strictly grounded answer via Groq/Ollama, returning
   "Seller hasn't specified this." when a requested detail is not present.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import desc, func
from sqlalchemy.orm import Session, selectinload

from app.models.product import Category, Product, ProductEmbedding, ProductReview
from app.models.user import SellerApplication
from app.schemas.base import (
    AICompareProductItem,
    AICompareResponse,
    ProductAskAIResponse,
)
from app.services.llm_provider import get_llm_manager
from app.services.offer_service import get_effective_pricing
from app.services.similarity_service import get_similar_products
from embeddings import cosine_similarity
from product_visibility import public_product_filters

logger = logging.getLogger("markethub.pdp_ai")

UNSPECIFIED_ANSWER = "Seller hasn't specified this."
COMPARE_EMBEDDING_MIN_SIMILARITY = 0.75
COMPARE_EMBEDDING_HIGH_CONFIDENCE = 0.85

_GENERIC_TITLE_TOKENS = {
    "the", "and", "for", "with", "set", "pro", "max", "air", "lite", "ultra", "plus",
    "mini", "studio", "prime", "elite", "classic", "modern", "vintage", "artisan",
    "handcrafted", "bespoke", "minimalist", "luxury", "premium", "organic", "natural",
    "heritage", "sovereign", "solstice", "atelier", "veritas", "savile", "nordic",
    "kashmir", "apex", "nova", "vanguard", "kromium", "hyperion", "quantum", "pulse",
    "zenith", "lumina", "monograph", "scribe", "chronicle", "folio", "vellum", "archival",
    "haven", "terracotta", "arbor", "earthy", "oasis", "hygge", "ceramica", "timeless",
    "serene", "rustic", "refined", "signature", "essential", "tailored", "slim",
    "steel", "wooden", "wood", "leather", "cotton", "ceramic", "glass", "brass",
    "black", "white", "blue", "red", "green", "brown", "grey", "silver", "gold",
    "pack", "piece", "inch", "insulated", "vacuum", "hot", "cold", "1l", "2l",
}

_NOUN_SYNONYMS = {
    "iphone": "phone",
    "smartphone": "phone",
    "mobile": "phone",
    "ultrabook": "laptop",
    "notebook": "laptop",
    "macbook": "laptop",
    "earbuds": "headphones",
    "headset": "headphones",
    "sneakers": "shoes",
    "boots": "shoes",
    "loafers": "shoes",
    "heels": "shoes",
    "flats": "shoes",
    "flask": "bottle",
}


def _core_title_nouns(name: str) -> set[str]:
    tokens = re.findall(r"[a-z]{3,}", (name or "").lower())
    nouns = set()
    for t in tokens:
        if t in _GENERIC_TITLE_TOKENS:
            continue
        mapped = _NOUN_SYNONYMS.get(t, t)
        # simple plural normalization
        if len(mapped) > 4 and mapped.endswith("s") and not mapped.endswith("ss"):
            mapped = mapped[:-1]
        nouns.add(mapped)
    return nouns


def _check_product_type_compatible(
    source: Product,
    target: Product,
    embeddings_map: dict[int, list[float]],
) -> tuple[bool, str | None]:
    """3-layer dynamic product-type check: subcategory -> embedding similarity -> title noun overlap."""
    if source.category_id != target.category_id:
        return False, "Only products from the same category can be compared."

    specs_a = source.specifications if isinstance(source.specifications, dict) else {}
    specs_b = target.specifications if isinstance(target.specifications, dict) else {}
    sub_a = str(specs_a.get("subcategory") or "").strip()
    sub_b = str(specs_b.get("subcategory") or "").strip()

    # Layer 1: Exact subcategory match when both products specify subcategory
    if sub_a and sub_b:
        if sub_a.lower() != sub_b.lower():
            return False, f"Cannot compare {sub_a} with {sub_b}. Please select a similar product type."
        return True, None

    # Layer 2: Vector embedding cosine similarity when both embeddings exist
    vec_a = embeddings_map.get(source.id)
    vec_b = embeddings_map.get(target.id)
    if vec_a and vec_b:
        sim = cosine_similarity(vec_a, vec_b)
        if sim < COMPARE_EMBEDDING_MIN_SIMILARITY:
            return False, f"'{target.name}' is a different product type from '{source.name}'."
        if sim >= COMPARE_EMBEDDING_HIGH_CONFIDENCE:
            return True, None

    # Layer 3: Dynamic title-noun overlap check (required when subcategory is missing and sim < 0.85)
    nouns_a = _core_title_nouns(source.name)
    nouns_b = _core_title_nouns(target.name)
    if nouns_a and nouns_b and not (nouns_a & nouns_b):
        return False, f"'{target.name}' is a different product type from '{source.name}'."
    return True, None


def _extract_deal_info(product: Product) -> tuple[float, float | None, int | None]:
    """Extract effective price, original price, and deal percentage if present."""
    price = float(product.price or 0)
    specs = product.specifications if isinstance(product.specifications, dict) else {}
    raw_orig = (
        specs.get("original_price")
        or specs.get("mrp")
        or specs.get("deal_original_price")
        or specs.get("regular_price")
    )
    orig_price: float | None = None
    deal_pct: int | None = None
    try:
        if raw_orig is not None:
            orig_val = float(raw_orig)
            if orig_val > price > 0:
                orig_price = orig_val
                deal_pct = round(((orig_val - price) / orig_val) * 100)
    except (TypeError, ValueError):
        pass
    return price, orig_price, deal_pct


def _get_rating_stats(db: Session, product_ids: list[int]) -> dict[int, tuple[float, int]]:
    """Fetch (average_rating, review_count) per product ID in a single query."""
    if not product_ids:
        return {}
    rows = (
        db.query(
            ProductReview.product_id,
            func.avg(ProductReview.rating),
            func.count(ProductReview.id),
        )
        .filter(ProductReview.product_id.in_(product_ids))
        .group_by(ProductReview.product_id)
        .all()
    )
    return {
        pid: (round(float(avg_r or 0.0), 1), int(cnt or 0))
        for pid, avg_r, cnt in rows
    }


def _get_store_names(db: Session, seller_ids: set[int]) -> dict[int, str]:
    if not seller_ids:
        return {}
    apps = (
        db.query(SellerApplication.user_id, SellerApplication.shop_name)
        .filter(
            SellerApplication.user_id.in_(seller_ids),
            SellerApplication.status == "APPROVED",
        )
        .all()
    )
    return {uid: name for uid, name in apps if uid and name}


def _collect_spec_keys(items: list[AICompareProductItem], max_keys: int = 8) -> list[str]:
    """Collect the most common specification keys across compared products."""
    counts: dict[str, int] = {}
    ignored = {"mrp", "original_price", "deal_original_price", "regular_price", "sku", "badge"}
    for item in items:
        for k, v in (item.specifications or {}).items():
            if k.lower() in ignored or v is None or str(v).strip() == "":
                continue
            counts[k] = counts.get(k, 0) + 1
    ranked = sorted(counts.keys(), key=lambda k: (-counts[k], k))
    return ranked[:max_keys]


def _deterministic_compare_tags(items: list[AICompareProductItem]) -> tuple[dict[int, str], str]:
    """Produce deterministic winner tags & summary when LLM is unavailable."""
    tags: dict[int, str] = {}
    if not items:
        return tags, "No comparable products available."

    cheapest = min(items, key=lambda x: float(x.price))
    priciest = max(items, key=lambda x: float(x.price))
    top_rated = max(items, key=lambda x: (x.average_rating, x.review_count))

    tags[cheapest.id] = "Best Value"
    if top_rated.id not in tags and top_rated.average_rating > 0:
        tags[top_rated.id] = "Top Rated"
    if priciest.id not in tags and len(items) > 1:
        tags[priciest.id] = "Premium Pick"
    for item in items:
        tags.setdefault(item.id, "Balanced Choice")

    summary = (
        f"{cheapest.name} offers the lowest price at ₹{float(cheapest.price):,.0f}, "
        f"while {top_rated.name} leads on customer ratings."
        if len(items) > 1
        else f"{items[0].name} is currently listed at ₹{float(items[0].price):,.0f}."
    )
    return tags, summary


def get_ai_product_comparison(
    db: Session,
    product_id: int,
    compare_ids: list[int] | None = None,
) -> AICompareResponse:
    """Compare the source product against user-selected IDs or top 2 semantically similar products."""
    source_product = (
        db.query(Product)
        .filter(Product.id == product_id, *public_product_filters())
        .first()
    )
    if not source_product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or unavailable.",
        )

    custom_ids = [cid for cid in (compare_ids or []) if cid != product_id][:2]
    if custom_ids:
        sim_ids = custom_ids
    else:
        similar_resp = get_similar_products(db, product_id, limit=2)
        raw_sim_items = (
            similar_resp.get("items", [])
            if isinstance(similar_resp, dict)
            else getattr(similar_resp, "items", []) or []
        )
        sim_ids = [
            item["id"] if isinstance(item, dict) else item.id
            for item in list(raw_sim_items)[:2]
        ]

    all_ids = [source_product.id] + [sid for sid in sim_ids if sid != source_product.id]
    products_by_id: dict[int, Product] = {source_product.id: source_product}
    embeddings_map: dict[int, list[float]] = {}
    if sim_ids:
        emb_rows = (
            db.query(ProductEmbedding.product_id, ProductEmbedding.embedding)
            .filter(ProductEmbedding.product_id.in_(all_ids))
            .all()
        )
        for row in emb_rows:
            pid_val = row[0] if isinstance(row, (tuple, list)) else getattr(row, "product_id", None)
            vec_val = row[1] if isinstance(row, (tuple, list)) else getattr(row, "embedding", None)
            if pid_val is not None and isinstance(vec_val, list):
                embeddings_map[pid_val] = vec_val

        sim_prods = db.query(Product).filter(Product.id.in_(sim_ids), *public_product_filters()).all()
        for sp in sim_prods:
            ok, reason = _check_product_type_compatible(source_product, sp, embeddings_map)
            if not ok:
                if custom_ids:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=reason or "Only similar product types can be compared.",
                    )
                continue
            products_by_id[sp.id] = sp

    cat_row = db.query(Category.name).filter(Category.id == source_product.category_id).first()
    if isinstance(cat_row, (tuple, list)):
        source_category_name = cat_row[0] if cat_row else None
    else:
        source_category_name = getattr(cat_row, "name", None) if cat_row else None

    rating_map = _get_rating_stats(db, all_ids)
    seller_ids = {products_by_id[pid].seller_id for pid in all_ids if pid in products_by_id}
    store_map = _get_store_names(db, seller_ids)

    compare_items: list[AICompareProductItem] = []
    for pid in all_ids:
        prod = products_by_id.get(pid)
        if not prod:
            continue
        base_p, eff_p, active_off, disc_pct = get_effective_pricing(db, prod)
        if active_off is not None and base_p > eff_p:
            price = float(round(eff_p, 2))
            orig_price = float(round(base_p, 2))
            deal_pct = int(round(disc_pct)) if disc_pct is not None else round(((orig_price - price) / orig_price) * 100)
        else:
            price, orig_price, deal_pct = _extract_deal_info(prod)
            if base_p > 0 and active_off is None:
                price = float(round(base_p, 2))
        avg_r, rev_cnt = rating_map.get(pid, (0.0, 0))
        specs = prod.specifications if isinstance(prod.specifications, dict) else {}
        compare_items.append(
            AICompareProductItem(
                id=prod.id,
                name=prod.name,
                image_url=prod.image_url,
                price=price,
                original_price=orig_price,
                deal_percentage=deal_pct,
                average_rating=avg_r,
                review_count=rev_cnt,
                stock_quantity=int(prod.stock_quantity or 0),
                is_in_stock=int(prod.stock_quantity or 0) > 0,
                warranty_duration=prod.warranty_duration,
                return_window_days=int(prod.return_window_days if prod.return_window_days is not None else 7),
                is_cod_eligible=bool(prod.is_cod_eligible),
                store_name=store_map.get(prod.seller_id),
                specifications=specs,
                is_current=(pid == source_product.id),
            )
        )

    spec_keys = _collect_spec_keys(compare_items)
    tags_map, summary = _deterministic_compare_tags(compare_items)
    provider_name = "deterministic"
    is_fallback = True

    if len(compare_items) > 1:
        compact_items = [
            {
                "id": it.id,
                "name": it.name,
                "is_current": it.is_current,
                "price_inr": float(it.price),
                "deal_pct": it.deal_percentage,
                "rating": it.average_rating,
                "reviews": it.review_count,
                "warranty": it.warranty_duration,
                "return_days": it.return_window_days,
                "key_specs": {k: it.specifications.get(k) for k in spec_keys[:5] if k in it.specifications},
            }
            for it in compare_items
        ]
        sys_prompt = (
            "You are a concise e-commerce product comparison assistant. "
            "Given up to 3 products in JSON, assign a short 2-word winner tag "
            "(e.g., 'Best Value', 'Premium Pick', 'Top Rated', 'Budget Choice') to each product ID "
            "and write a crisp 1-line comparison summary (max 25 words). "
            "Return ONLY valid JSON: {\"tags\": {\"<id>\": \"<tag>\"}, \"summary\": \"<1-line summary>\"}."
        )
        user_prompt = f"Products to compare:\n{json.dumps(compact_items, ensure_ascii=False)}"
        try:
            llm = get_llm_manager()
            parsed, prov, _model, fb = llm.complete_json_with_fallback(
                system_prompt=sys_prompt,
                user_prompt=user_prompt,
                max_tokens=300,
                primary_timeout_seconds=12.0,
                fallback_timeout_seconds=12.0,
            )
            raw_tags = parsed.get("tags") or {}
            raw_summary = str(parsed.get("summary") or "").strip()
            if isinstance(raw_tags, dict) and raw_summary:
                for it in compare_items:
                    t = raw_tags.get(str(it.id)) or raw_tags.get(it.id)
                    if t and isinstance(t, str):
                        tags_map[it.id] = t.strip()[:30]
                summary = raw_summary
                provider_name = prov
                is_fallback = fb
        except Exception as err:
            logger.warning("AI compare LLM fallback to deterministic for product %s: %s", product_id, err)

    for it in compare_items:
        it.winner_tag = tags_map.get(it.id)

    return AICompareResponse(
        source_product_id=source_product.id,
        source_category_id=source_product.category_id,
        source_category_name=source_category_name,
        items=compare_items,
        comparison_summary=summary,
        spec_keys=spec_keys,
        provider=provider_name,
        is_fallback=is_fallback,
    )


def _deterministic_qa_fallback(product: Product, question: str, reviews_count: int) -> tuple[str, list[str]]:
    """Provide strict policy/spec-backed fallback answer when LLM is unavailable."""
    q = question.lower()
    if any(w in q for w in ("return", "refund", "exchange")):
        if product.is_returnable:
            days = product.return_window_days if product.return_window_days is not None else 7
            return f"This product is eligible for return within {days} days of delivery.", ["policy"]
        return "This product is marked as non-returnable by the seller.", ["policy"]

    if "warranty" in q or "guarantee" in q:
        if product.warranty_duration:
            details = f" ({product.warranty_details})" if product.warranty_details else ""
            return f"Warranty: {product.warranty_duration}{details}.", ["policy"]
        return UNSPECIFIED_ANSWER, ["catalog"]

    if "cod" in q or "cash on delivery" in q:
        msg = "Cash on Delivery (COD) is available for this product." if product.is_cod_eligible else "Cash on Delivery is not available for this product."
        return msg, ["policy"]

    if any(w in q for w in ("stock", "available", "in stock")):
        qty = int(product.stock_quantity or 0)
        return (f"Currently in stock ({qty} units available)." if qty > 0 else "Currently out of stock."), ["catalog"]

    if reviews_count > 0 and any(w in q for w in ("review", "rating", "good", "quality", "daily")):
        return (
            f"Based on the product listing: {product.description or product.name}. "
            f"Check the {reviews_count} verified customer review(s) below for real buyer feedback."
        ), ["description", "reviews"]

    return UNSPECIFIED_ANSWER, ["catalog"]


def ask_product_ai(db: Session, product_id: int, question: str) -> ProductAskAIResponse:
    """Answer a customer's question strictly grounded in product catalog & reviews."""
    clean_q = (question or "").strip()
    if len(clean_q) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Question must be at least 2 characters long.",
        )

    product = (
        db.query(Product)
        .options(selectinload(Product.variants))
        .filter(Product.id == product_id, *public_product_filters())
        .first()
    )
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found or unavailable.",
        )

    top_reviews = (
        db.query(ProductReview)
        .filter(ProductReview.product_id == product_id)
        .order_by(desc(ProductReview.helpful_count), desc(ProductReview.created_at))
        .limit(5)
        .all()
    )

    variants_ctx = [
        {
            "sku": v.sku,
            "price": float(v.price),
            "stock_quantity": v.stock_quantity,
            "attributes": v.attributes or {},
        }
        for v in (product.variants or [])
        if v.is_active
    ][:10]

    reviews_ctx = [
        {
            "rating": r.rating,
            "title": r.title,
            "comment": (r.comment or "")[:300],
            "verified_purchase": bool(r.verified_purchase),
        }
        for r in top_reviews
    ]

    base_p, eff_p, active_off, disc_pct = get_effective_pricing(db, product)

    context_payload = {
        "name": product.name,
        "price_inr": float(round(eff_p, 2)),
        "original_price_inr": float(round(base_p, 2)),
        "has_active_deal": bool(active_off is not None and base_p > eff_p),
        "discount_percentage": int(round(disc_pct)) if disc_pct is not None else 0,
        "description": product.description or "",
        "specifications": product.specifications or {},
        "variants": variants_ctx,
        "policy": {
            "warranty_duration": product.warranty_duration,
            "warranty_details": product.warranty_details,
            "is_returnable": bool(product.is_returnable),
            "return_window_days": int(product.return_window_days if product.return_window_days is not None else 7),
            "is_cod_eligible": bool(product.is_cod_eligible),
            "stock_quantity": int(product.stock_quantity or 0),
        },
        "top_buyer_reviews": reviews_ctx,
    }

    sys_prompt = (
        "You are MarketHub's grounded Product Q&A assistant. "
        "Answer the customer's question using ONLY the provided product JSON (name, description, specifications, "
        "variants, policy, and top_buyer_reviews). "
        "STRICT GROUNDING RULE: Never invent, guess, or assume any specification, dimension, material, compatibility, "
        "or warranty not explicitly present in the provided JSON. If the answer cannot be found in the JSON, "
        "respond with exactly: \"Seller hasn't specified this.\" "
        "Keep answers concise (1-3 sentences) and helpful. "
        "Return ONLY valid JSON: {\"answer\": \"...\", \"sources\": [\"specifications\" | \"description\" | \"policy\" | \"variants\" | \"reviews\"]}."
    )
    user_prompt = (
        f"Product Context:\n{json.dumps(context_payload, ensure_ascii=False)}\n\n"
        f"Customer Question: {clean_q}"
    )

    answer_text = ""
    sources: list[str] = []
    provider_name = "deterministic"
    is_fallback = True

    try:
        llm = get_llm_manager()
        parsed, prov, _model, fb = llm.complete_json_with_fallback(
            system_prompt=sys_prompt,
            user_prompt=user_prompt,
            max_tokens=350,
            primary_timeout_seconds=12.0,
            fallback_timeout_seconds=12.0,
        )
        ans = str(parsed.get("answer") or "").strip()
        raw_sources = parsed.get("sources") or []
        if ans:
            answer_text = ans
            sources = [str(s) for s in raw_sources if isinstance(s, str)][:4]
            provider_name = prov
            is_fallback = fb
    except Exception as err:
        logger.warning("Ask AI LLM fallback to deterministic for product %s: %s", product_id, err)

    if not answer_text:
        answer_text, sources = _deterministic_qa_fallback(product, clean_q, len(top_reviews))

    return ProductAskAIResponse(
        product_id=product.id,
        question=clean_q,
        answer=answer_text,
        grounded_sources=sources,
        provider=provider_name,
        is_fallback=is_fallback,
    )
