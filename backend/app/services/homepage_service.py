"""Automatic, database-driven homepage service.

All content is dynamically and autonomously generated from genuine catalog data,
the ranking engine (Phase 2 & Phase 4), seller deals (Phase 3), and categories.
Manual curation has been completely deprecated and removed.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.product import Product, Category
from app.models.user import SellerApplication
from app.schemas.homepage import HomepageSectionResponse, HomepageItemResponse
from app.schemas.product import PublicProductItem, CategoryResponse

try:
    from app.search.product_visibility import effective_product_stock, homepage_item_limit, public_product_filters
except ImportError:
    from product_visibility import effective_product_stock, homepage_item_limit, public_product_filters

AUTOMATIC_HOMEPAGE_SECTIONS_SPEC = [
    {
        "section_key": "categories",
        "title": "Shop by Category",
        "subtitle": "Explore products across our curated departments",
        "display_order": 1,
        "max_items": 8,
    },
    {
        "section_key": "trending",
        "title": "Trending Now",
        "subtitle": "Most popular styles and viral essentials this week",
        "display_order": 2,
        "max_items": 8,
    },
    {
        "section_key": "deals",
        "title": "Deals of the Day",
        "subtitle": "Unbeatable flash discounts and limited-time savings",
        "display_order": 3,
        "max_items": 8,
    },
    {
        "section_key": "featured",
        "title": "Featured Products",
        "subtitle": "Handpicked selections curated by our styling editors",
        "display_order": 4,
        "max_items": 8,
    },
    {
        "section_key": "new_arrivals",
        "title": "New Arrivals",
        "subtitle": "Fresh drops and the latest arrivals added daily",
        "display_order": 5,
        "max_items": 8,
    },
    {
        "section_key": "popular",
        "title": "Popular Picks",
        "subtitle": "Customer favorites with proven track records",
        "display_order": 6,
        "max_items": 8,
    },
]


def serialize_public_product_model(
    p: Product,
    store_names: Optional[Dict[int, str]] = None,
) -> PublicProductItem:
    """Serializes a Product ORM model into PublicProductItem."""
    cat_name = p.category.name if p.category else ""
    s_name = (store_names.get(p.seller_id) if store_names else None) or "MarketHub Official"

    available_stock = effective_product_stock(p)
    if available_stock <= 0:
        is_in_stock = False
        avail_status = "OUT_OF_STOCK"
    elif available_stock <= 5:
        is_in_stock = True
        avail_status = "LOW_STOCK"
    else:
        is_in_stock = True
        avail_status = "IN_STOCK"

    specs = dict(p.specifications or {})

    return PublicProductItem(
        id=p.id,
        name=p.name,
        description=p.description,
        price=p.price,
        category_id=p.category_id,
        category_name=cat_name,
        category=cat_name,
        image_url=p.image_url,
        images=p.images or ([] if not p.image_url else [p.image_url]),
        stock_quantity=available_stock,
        is_in_stock=is_in_stock,
        availability_status=avail_status,
        store_name=s_name,
        seller_id=p.seller_id,
        specifications=specs,
        is_cod_eligible=p.is_cod_eligible,
        is_returnable=p.is_returnable,
        return_window_days=p.return_window_days,
        warranty_duration=p.warranty_duration,
        warranty_details=p.warranty_details,
    )


def serialize_category_model(cat: Category, product_counts: Dict[int, int]) -> CategoryResponse:
    """Serializes a Category ORM model into CategoryResponse."""
    return CategoryResponse(
        id=cat.id,
        name=cat.name,
        slug=cat.slug,
        description=cat.description,
        image_url=cat.image_url,
        product_count=product_counts.get(cat.id, 0),
    )


def serialize_deal_to_public_product(
    db: Optional[Session],
    deal_dict: Dict[str, Any],
    store_names: Optional[Dict[int, str]] = None,
    p: Optional[Product] = None,
) -> Optional[PublicProductItem]:
    """Serializes an eligible published seller deal into a PublicProductItem for the storefront homepage."""
    if p is None:
        if db is None:
            return None
        prod_id = deal_dict["product_id"]
        p = (
            db.query(Product)
            .options(joinedload(Product.category), selectinload(Product.variants))
            .filter(Product.id == prod_id)
            .first()
        )
    if not p:
        return None

    cat_name = p.category.name if p.category else ""
    s_name = (store_names.get(p.seller_id) if store_names else None) or deal_dict.get("seller_shop_name") or "MarketHub Merchant"

    stock_val = deal_dict.get("available_stock") or 0
    is_in_stock = stock_val > 0
    avail_status = "OUT_OF_STOCK" if stock_val <= 0 else ("LOW_STOCK" if stock_val <= 5 else "IN_STOCK")

    specs = dict(p.specifications or {})
    specs["original_price"] = deal_dict["original_price"]
    specs["mrp"] = deal_dict["original_price"]
    specs["deal_price"] = deal_dict["offer_price"]
    specs["discount_percent"] = deal_dict["discount_percentage"]
    specs["discount_percentage"] = deal_dict["discount_percentage"]
    specs["badge"] = f"{int(deal_dict['discount_percentage'])}% OFF" if deal_dict.get('discount_percentage') else "FLASH DEAL"
    specs["deal_offer_id"] = deal_dict["id"]
    if deal_dict.get("variant_id"):
        specs["deal_variant_id"] = deal_dict["variant_id"]
        specs["deal_variant_title"] = deal_dict.get("variant_title")

    return PublicProductItem(
        id=p.id,
        name=p.name,
        description=p.description,
        price=deal_dict["offer_price"],
        category_id=p.category_id,
        category_name=cat_name,
        category=cat_name,
        image_url=p.image_url,
        images=p.images or ([] if not p.image_url else [p.image_url]),
        stock_quantity=stock_val,
        is_in_stock=is_in_stock,
        availability_status=avail_status,
        store_name=s_name,
        seller_id=p.seller_id,
        specifications=specs,
        is_cod_eligible=p.is_cod_eligible,
        is_returnable=p.is_returnable,
        return_window_days=p.return_window_days,
        warranty_duration=p.warranty_duration,
        warranty_details=p.warranty_details,
    )


def get_automatic_homepage_sections(db: Session) -> List[HomepageSectionResponse]:
    """Generates all 6 autonomous homepage sections dynamically from database and ranking cache."""
    now = datetime.now(timezone.utc)

    # Pre-fetch category counts and store names for optimal query performance
    cat_counts = dict(
        db.query(Product.category_id, func.count(Product.id))
        .filter(*public_product_filters())
        .group_by(Product.category_id)
        .all()
    )
    store_names = dict(
        db.query(SellerApplication.user_id, SellerApplication.shop_name)
        .filter(SellerApplication.status == "APPROVED")
        .all()
    )

    sections_response: List[HomepageSectionResponse] = []

    for idx, spec in enumerate(AUTOMATIC_HOMEPAGE_SECTIONS_SPEC, start=1):
        sec_key = spec["section_key"]
        limit = spec["max_items"]

        products_resp: List[PublicProductItem] = []
        categories_resp: List[CategoryResponse] = []

        if sec_key == "categories":
            all_cats = (
                db.query(Category)
                .filter(
                    ~Category.name.ilike("%test%"),
                    ~Category.slug.ilike("%test%"),
                    ~Category.name.ilike("%audit%"),
                    ~Category.slug.ilike("%audit%"),
                )
                .order_by(Category.name.asc())
                .limit(limit)
                .all()
            )
            categories_resp = [serialize_category_model(c, cat_counts) for c in all_cats]

        elif sec_key == "trending":
            from app.services.ranking_service import get_cached_ranking_products
            auto_prods = get_cached_ranking_products(db, "trending", limit=limit)
            products_resp = [serialize_public_product_model(p, store_names=store_names) for p in auto_prods]

        elif sec_key == "deals":
            from app.services.offer_service import get_eligible_deals
            eligible_deals_data = get_eligible_deals(db, limit=limit, enforce_diversity=True)
            deal_items = eligible_deals_data.get("items", [])
            deal_pids = [d["product_id"] for d in deal_items if "product_id" in d]
            deal_prods_map: Dict[int, Product] = {}
            if deal_pids:
                found_deal_prods = (
                    db.query(Product)
                    .options(joinedload(Product.category), selectinload(Product.variants))
                    .filter(Product.id.in_(deal_pids))
                    .all()
                )
                deal_prods_map = {p.id: p for p in found_deal_prods}

            for d in deal_items:
                serialized_p = serialize_deal_to_public_product(
                    db,
                    d,
                    store_names=store_names,
                    p=deal_prods_map.get(d["product_id"]),
                )
                if serialized_p:
                    products_resp.append(serialized_p)

        elif sec_key == "featured":
            from app.services.ranking_service import get_cached_ranking_products
            auto_prods = get_cached_ranking_products(db, "featured", limit=limit)
            products_resp = [serialize_public_product_model(p, store_names=store_names) for p in auto_prods]

        elif sec_key == "new_arrivals":
            auto_prods = (
                db.query(Product)
                .options(joinedload(Product.category), selectinload(Product.variants))
                .filter(*public_product_filters())
                .order_by(Product.created_at.desc(), Product.id.desc())
                .limit(limit)
                .all()
            )
            products_resp = [serialize_public_product_model(p, store_names=store_names) for p in auto_prods]

        elif sec_key == "popular":
            from app.services.ranking_service import get_cached_ranking_products
            auto_prods = get_cached_ranking_products(db, "popular", limit=limit)
            products_resp = [serialize_public_product_model(p, store_names=store_names) for p in auto_prods]

        sections_response.append(
            HomepageSectionResponse(
                id=idx,
                section_key=sec_key,
                title=spec["title"],
                subtitle=spec["subtitle"],
                is_enabled=True,
                display_order=spec["display_order"],
                mode="AUTOMATIC",
                max_items=limit,
                is_published=True,
                updated_at=now,
                items=[],
                products=products_resp,
                categories=categories_resp,
            )
        )

    return sections_response


def init_homepage_sections(db: Optional[Session] = None):
    """Backwards-compatible no-op: homepage sections are now fully automatic."""
    pass


def serialize_homepage_section(*args, **kwargs):
    """Backwards-compatible stub."""
    return {}


def check_has_unpublished_changes(*args, **kwargs):
    """Backwards-compatible stub."""
    return False


def _homepage_serialization_batch(*args, **kwargs):
    """Backwards-compatible stub."""
    return {}


__all__ = [
    "AUTOMATIC_HOMEPAGE_SECTIONS_SPEC",
    "serialize_public_product_model",
    "serialize_category_model",
    "serialize_deal_to_public_product",
    "get_automatic_homepage_sections",
    "init_homepage_sections",
    "serialize_homepage_section",
    "check_has_unpublished_changes",
    "_homepage_serialization_batch",
]

