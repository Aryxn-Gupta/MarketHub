"""Admin-controlled dynamic homepage business logic."""

from datetime import datetime, timezone
from typing import Any
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.homepage import HomepageSection, HomepageSectionItem
from app.models.product import Product, Category
from app.models.user import SellerApplication
from app.schemas.homepage import HomepageItemResponse, HomepageSectionResponse
from app.schemas.product import PublicProductItem, CategoryResponse

try:
    from app.search.product_visibility import effective_product_stock, homepage_item_limit, public_product_filters
except ImportError:
    from product_visibility import effective_product_stock, homepage_item_limit, public_product_filters

DEFAULT_HOMEPAGE_SECTIONS_SPEC = [
    {
        "section_key": "categories",
        "title": "Shop by Category",
        "subtitle": "Explore our curated lifestyle collections",
        "display_order": 1,
        "mode": "MANUAL",
        "max_items": 8,
    },
    {
        "section_key": "trending",
        "title": "Trending Now",
        "subtitle": "Most popular styles and viral essentials this week",
        "display_order": 2,
        "mode": "MANUAL",
        "max_items": 8,
    },
    {
        "section_key": "deals",
        "title": "Deals of the Day",
        "subtitle": "Unbeatable flash discounts and limited-time savings",
        "display_order": 3,
        "mode": "MANUAL",
        "max_items": 8,
    },
    {
        "section_key": "featured",
        "title": "Featured Products",
        "subtitle": "Handpicked selections curated by our styling editors",
        "display_order": 4,
        "mode": "MANUAL",
        "max_items": 8,
    },
    {
        "section_key": "new_arrivals",
        "title": "New Arrivals",
        "subtitle": "Fresh drops and the latest arrivals added daily",
        "display_order": 5,
        "mode": "AUTOMATIC",
        "max_items": 8,
    },
]


def init_homepage_sections(db: Session):
    """Seed initial default homepage sections and items if table is empty.
    Populates both draft (is_published=False) and published (is_published=True) records
    using genuine database catalog records.
    """
    if db.query(HomepageSection).count() > 0:
        return

    # Fetch genuine products and categories from database
    products = (
        db.query(Product)
        .filter(Product.moderation_status == "APPROVED", Product.is_active == True)
        .order_by(Product.id.asc())
        .limit(50)
        .all()
    )
    categories = db.query(Category).order_by(Category.id.asc()).all()

    # Create for both published and draft states
    for is_published in [True, False]:
        for spec in DEFAULT_HOMEPAGE_SECTIONS_SPEC:
            sec = HomepageSection(
                section_key=spec["section_key"],
                title=spec["title"],
                subtitle=spec["subtitle"],
                is_enabled=True,
                display_order=spec["display_order"],
                mode=spec["mode"],
                max_items=spec["max_items"],
                is_published=is_published,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            db.add(sec)
            db.flush()

            # Attach initial genuine catalog items
            if spec["section_key"] == "categories":
                for idx, cat in enumerate(categories[:8]):
                    item = HomepageSectionItem(
                        section_id=sec.id,
                        category_id=cat.id,
                        display_order=idx + 1,
                        is_active=True,
                    )
                    db.add(item)
            elif spec["section_key"] == "trending":
                for idx, p in enumerate(products[0:8]):
                    item = HomepageSectionItem(
                        section_id=sec.id,
                        product_id=p.id,
                        display_order=idx + 1,
                        badge_text="TRENDING",
                        is_active=True,
                    )
                    db.add(item)
            elif spec["section_key"] == "deals":
                for idx, p in enumerate(products[8:16]):
                    orig_p = round(float(p.price) * 1.25, 2)
                    deal_p = float(p.price)
                    item = HomepageSectionItem(
                        section_id=sec.id,
                        product_id=p.id,
                        display_order=idx + 1,
                        badge_text="FLASH DEAL",
                        original_price=orig_p,
                        deal_price=deal_p,
                        discount_percentage=20,
                        is_active=True,
                    )
                    db.add(item)
            elif spec["section_key"] == "featured":
                for idx, p in enumerate(products[16:24]):
                    item = HomepageSectionItem(
                        section_id=sec.id,
                        product_id=p.id,
                        display_order=idx + 1,
                        badge_text="FEATURED",
                        is_active=True,
                    )
                    db.add(item)
            elif spec["section_key"] == "new_arrivals":
                for idx, p in enumerate(products[24:32]):
                    item = HomepageSectionItem(
                        section_id=sec.id,
                        product_id=p.id,
                        display_order=idx + 1,
                        badge_text="NEW",
                        is_active=True,
                    )
                    db.add(item)

    db.commit()


def serialize_public_product_model(
    p: Product,
    deal_item: HomepageSectionItem | None = None,
    store_names: dict[int, str] | None = None,
) -> PublicProductItem:
    """Serializes a Product ORM model into PublicProductItem, enriched with deal data if applicable."""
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
    price_val = p.price
    if deal_item and deal_item.deal_price is not None:
        price_val = deal_item.deal_price
        if deal_item.original_price is not None:
            specs["original_price"] = deal_item.original_price
        if deal_item.discount_percentage is not None:
            specs["discount_percent"] = deal_item.discount_percentage
        if deal_item.badge_text:
            specs["badge"] = deal_item.badge_text
    elif deal_item and deal_item.badge_text:
        specs["badge"] = deal_item.badge_text

    return PublicProductItem(
        id=p.id,
        name=p.name,
        description=p.description,
        price=price_val,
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


def serialize_category_model(cat: Category, product_counts: dict[int, int]) -> CategoryResponse:
    """Serializes a Category ORM model into CategoryResponse."""
    return CategoryResponse(
        id=cat.id,
        name=cat.name,
        slug=cat.slug,
        description=cat.description,
        image_url=cat.image_url,
        product_count=product_counts.get(cat.id, 0),
    )


def serialize_homepage_section(
    db: Session,
    sec: HomepageSection,
    is_public: bool = True,
    *,
    raw_items: list[HomepageSectionItem] | None = None,
    cat_counts: dict[int, int] | None = None,
    store_names: dict[int, str] | None = None,
    eligible_product_ids: set[int] | None = None,
) -> HomepageSectionResponse:
    """Serializes a HomepageSection with populated products/categories according to mode and active items."""
    now = datetime.now(timezone.utc)

    # Query items for this section
    item_query = (
        db.query(HomepageSectionItem)
        .options(
            joinedload(HomepageSectionItem.product).joinedload(Product.category),
            joinedload(HomepageSectionItem.product).selectinload(Product.variants),
            joinedload(HomepageSectionItem.category),
        )
        .filter(HomepageSectionItem.section_id == sec.id)
    )
    if is_public:
        item_query = item_query.filter(HomepageSectionItem.is_active == True)
        item_query = item_query.filter(
            or_(HomepageSectionItem.start_date == None, HomepageSectionItem.start_date <= now)
        ).filter(
            or_(HomepageSectionItem.end_date == None, HomepageSectionItem.end_date >= now)
        )

    if raw_items is None:
        raw_items = item_query.order_by(HomepageSectionItem.display_order.asc(), HomepageSectionItem.id.asc()).all()

    # Pre-fetch category counts and store names for fast serialization
    if cat_counts is None:
        cat_counts = dict(
        db.query(Product.category_id, func.count(Product.id))
        .filter(*public_product_filters())
        .group_by(Product.category_id)
        .all()
        )
    if store_names is None:
        store_names = dict(
        db.query(SellerApplication.user_id, SellerApplication.shop_name)
        .filter(SellerApplication.status == "APPROVED")
        .all()
        )
    if is_public and eligible_product_ids is None:
        eligible_product_ids = set(row[0] for row in db.query(Product.id).filter(*public_product_filters()).all())

    items_resp: list[HomepageItemResponse] = []
    products_resp: list[PublicProductItem] = []
    categories_resp: list[CategoryResponse] = []

    if sec.mode == "MANUAL":
        for it in raw_items:
            if it.product:
                if is_public and it.product_id not in (eligible_product_ids or set()):
                    continue
                p_item = serialize_public_product_model(it.product, it, store_names=store_names)
                products_resp.append(p_item)
                items_resp.append(
                    HomepageItemResponse(
                        id=it.id,
                        section_id=it.section_id,
                        product_id=it.product_id,
                        category_id=it.category_id,
                        display_order=it.display_order,
                        badge_text=it.badge_text,
                        original_price=it.original_price,
                        deal_price=it.deal_price,
                        discount_percentage=it.discount_percentage,
                        start_date=it.start_date,
                        end_date=it.end_date,
                        is_active=it.is_active,
                        product=p_item,
                        category=None,
                    )
                )
            elif it.category:
                c_item = serialize_category_model(it.category, cat_counts)
                categories_resp.append(c_item)
                items_resp.append(
                    HomepageItemResponse(
                        id=it.id,
                        section_id=it.section_id,
                        product_id=it.product_id,
                        category_id=it.category_id,
                        display_order=it.display_order,
                        badge_text=it.badge_text,
                        original_price=it.original_price,
                        deal_price=it.deal_price,
                        discount_percentage=it.discount_percentage,
                        start_date=it.start_date,
                        end_date=it.end_date,
                        is_active=it.is_active,
                        product=None,
                        category=c_item,
                    )
                )

        manual_limit = homepage_item_limit(sec.max_items)
        if manual_limit > 0:
            products_resp = products_resp[:manual_limit]
            categories_resp = categories_resp[:manual_limit]
            if is_public:
                items_resp = items_resp[:manual_limit]

    else:
        # AUTOMATIC MODE
        limit = homepage_item_limit(sec.max_items)
        if sec.section_key == "new_arrivals":
            auto_prods = (
                db.query(Product)
                .options(joinedload(Product.category), selectinload(Product.variants))
                .filter(*public_product_filters())
                .order_by(Product.created_at.desc(), Product.id.desc())
                .limit(limit)
                .all()
            )
            products_resp = [serialize_public_product_model(p, store_names=store_names) for p in auto_prods]
        elif sec.section_key == "trending":
            auto_prods = (
                db.query(Product)
                .options(joinedload(Product.category), selectinload(Product.variants))
                .filter(*public_product_filters())
                .order_by(Product.stock_quantity.desc(), Product.id.desc())
                .limit(limit)
                .all()
            )
            products_resp = [serialize_public_product_model(p, store_names=store_names) for p in auto_prods]
        elif sec.section_key == "deals":
            auto_prods = (
                db.query(Product)
                .options(joinedload(Product.category), selectinload(Product.variants))
                .filter(*public_product_filters())
                .order_by(Product.price.asc())
                .limit(limit)
                .all()
            )
            products_resp = [serialize_public_product_model(p, store_names=store_names) for p in auto_prods]
        elif sec.section_key == "categories":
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
        elif sec.section_key == "featured":
            auto_prods = (
                db.query(Product)
                .options(joinedload(Product.category), selectinload(Product.variants))
                .filter(*public_product_filters())
                .order_by(Product.id.asc())
                .limit(limit)
                .all()
            )
            products_resp = [serialize_public_product_model(p, store_names=store_names) for p in auto_prods]

        # For admin view, include configured items for draft review
        if not is_public:
            for it in raw_items:
                p_item = serialize_public_product_model(it.product, it, store_names=store_names) if it.product else None
                c_item = serialize_category_model(it.category, cat_counts) if it.category else None
                items_resp.append(
                    HomepageItemResponse(
                        id=it.id,
                        section_id=it.section_id,
                        product_id=it.product_id,
                        category_id=it.category_id,
                        display_order=it.display_order,
                        badge_text=it.badge_text,
                        original_price=it.original_price,
                        deal_price=it.deal_price,
                        discount_percentage=it.discount_percentage,
                        start_date=it.start_date,
                        end_date=it.end_date,
                        is_active=it.is_active,
                        product=p_item,
                        category=c_item,
                    )
                )

    return HomepageSectionResponse(
        id=sec.id,
        section_key=sec.section_key,
        title=sec.title,
        subtitle=sec.subtitle,
        is_enabled=sec.is_enabled,
        display_order=sec.display_order,
        mode=sec.mode,
        max_items=sec.max_items,
        is_published=sec.is_published,
        updated_at=sec.updated_at,
        items=items_resp,
        products=products_resp,
        categories=categories_resp,
    )


def check_has_unpublished_changes(db: Session) -> bool:
    """Determines whether the admin draft configuration differs from the published live state."""
    draft_secs = (
        db.query(HomepageSection)
        .filter(HomepageSection.is_published == False)
        .order_by(HomepageSection.display_order.asc(), HomepageSection.id.asc())
        .all()
    )
    pub_secs = (
        db.query(HomepageSection)
        .filter(HomepageSection.is_published == True)
        .order_by(HomepageSection.display_order.asc(), HomepageSection.id.asc())
        .all()
    )

    if len(draft_secs) != len(pub_secs):
        return True

    pub_dict = {p.section_key: p for p in pub_secs}
    for ds in draft_secs:
        ps = pub_dict.get(ds.section_key)
        if not ps:
            return True
        if (
            ds.title != ps.title
            or ds.subtitle != ps.subtitle
            or ds.is_enabled != ps.is_enabled
            or ds.display_order != ps.display_order
            or ds.mode != ps.mode
            or ds.max_items != ps.max_items
        ):
            return True

        d_items = (
            db.query(HomepageSectionItem)
            .filter(HomepageSectionItem.section_id == ds.id)
            .order_by(HomepageSectionItem.display_order.asc(), HomepageSectionItem.id.asc())
            .all()
        )
        p_items = (
            db.query(HomepageSectionItem)
            .filter(HomepageSectionItem.section_id == ps.id)
            .order_by(HomepageSectionItem.display_order.asc(), HomepageSectionItem.id.asc())
            .all()
        )
        if len(d_items) != len(p_items):
            return True

        for di, pi in zip(d_items, p_items):
            if (
                di.product_id != pi.product_id
                or di.category_id != pi.category_id
                or di.display_order != pi.display_order
                or di.badge_text != pi.badge_text
                or di.original_price != pi.original_price
                or di.deal_price != pi.deal_price
                or di.discount_percentage != pi.discount_percentage
                or di.is_active != pi.is_active
            ):
                return True

    return False


def _homepage_serialization_batch(db: Session, sections: list[HomepageSection], *, is_public: bool) -> dict[int, dict[str, Any]]:
    """Load shared homepage data in batches so section count does not multiply queries."""
    section_ids = [section.id for section in sections]
    if not section_ids:
        return {}
    item_query = (
        db.query(HomepageSectionItem)
        .options(
            joinedload(HomepageSectionItem.product).joinedload(Product.category),
            joinedload(HomepageSectionItem.product).selectinload(Product.variants),
            joinedload(HomepageSectionItem.category),
        )
        .filter(HomepageSectionItem.section_id.in_(section_ids))
    )
    if is_public:
        now = datetime.now(timezone.utc)
        item_query = item_query.filter(
            HomepageSectionItem.is_active.is_(True),
            or_(HomepageSectionItem.start_date.is_(None), HomepageSectionItem.start_date <= now),
            or_(HomepageSectionItem.end_date.is_(None), HomepageSectionItem.end_date >= now),
        )
    grouped: dict[int, list[HomepageSectionItem]] = {sid: [] for sid in section_ids}
    for item in item_query.order_by(HomepageSectionItem.display_order.asc(), HomepageSectionItem.id.asc()).all():
        grouped[item.section_id].append(item)
    cat_counts = dict(
        db.query(Product.category_id, func.count(Product.id))
        .filter(*public_product_filters())
        .group_by(Product.category_id)
        .all()
    )
    store_names: dict[int, str] = {}
    for user_id, shop_name in db.query(SellerApplication.user_id, SellerApplication.shop_name).filter(
        SellerApplication.status == "APPROVED"
    ).order_by(SellerApplication.id.asc()).all():
        store_names.setdefault(user_id, shop_name)
    # The section item objects are already loaded; validate only curated IDs.
    manual_product_ids = sorted({item.product_id for items in grouped.values() for item in items if item.product_id is not None})
    eligible = (
        set(row[0] for row in db.query(Product.id).filter(Product.id.in_(manual_product_ids), *public_product_filters()).all())
        if is_public and manual_product_ids
        else set()
        if is_public
        else None
    )
    return {
        sid: {
            "raw_items": grouped[sid],
            "cat_counts": cat_counts,
            "store_names": store_names,
            "eligible_product_ids": eligible,
        }
        for sid in section_ids
    }


# ============================================================================
# PUBLIC HOMEPAGE ENDPOINT
# ============================================================================

