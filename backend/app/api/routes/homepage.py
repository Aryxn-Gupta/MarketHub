"""Storefront homepage and administrative homepage management router."""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session, joinedload, selectinload
from sqlalchemy import func, or_

from app.db.session import get_db
from app.models.homepage import HomepageSection, HomepageSectionItem
from app.models.product import Product, Category
from app.models.user import User
from app.core.dependencies import get_current_admin, record_admin_audit
from app.schemas.homepage import (
    HomepageConfigResponse,
    HomepageSectionResponse,
    HomepageItemResponse,
    HomepageSectionUpdatePayload,
    HomepageItemCreatePayload,
    HomepageItemUpdatePayload,
    HomepageReorderSectionsPayload,
    HomepageReorderItemsPayload,
)
from app.services.homepage_service import (
    init_homepage_sections,
    serialize_homepage_section,
    serialize_public_product_model,
    serialize_category_model,
    check_has_unpublished_changes,
    _homepage_serialization_batch,
)

router = APIRouter(tags=["Homepage"])


@router.get("/api/homepage", response_model=HomepageConfigResponse)
def get_public_homepage(db: Session = Depends(get_db)):
    """Public endpoint to get live published homepage layout and curated items."""
    init_homepage_sections(db)
    pub_sections = (
        db.query(HomepageSection)
        .filter(HomepageSection.is_published == True, HomepageSection.is_enabled == True)
        .order_by(HomepageSection.display_order.asc(), HomepageSection.id.asc())
        .all()
    )
    batch = _homepage_serialization_batch(db, pub_sections, is_public=True)
    serialized_sections = [serialize_homepage_section(db, s, is_public=True, **batch[s.id]) for s in pub_sections]

    latest_pub = (
        db.query(func.max(HomepageSection.updated_at))
        .filter(HomepageSection.is_published == True)
        .scalar()
    )
    return HomepageConfigResponse(
        sections=serialized_sections,
        is_published=True,
        has_unpublished_changes=False,
        published_at=latest_pub,
    )


@router.get("/api/admin/homepage", response_model=HomepageConfigResponse)
def get_admin_homepage_draft(
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Admin endpoint to retrieve the working draft of homepage sections and items."""
    init_homepage_sections(db)
    draft_sections = (
        db.query(HomepageSection)
        .filter(HomepageSection.is_published == False)
        .order_by(HomepageSection.display_order.asc(), HomepageSection.id.asc())
        .all()
    )
    batch = _homepage_serialization_batch(db, draft_sections, is_public=False)
    serialized_sections = [serialize_homepage_section(db, s, is_public=False, **batch[s.id]) for s in draft_sections]
    has_changes = check_has_unpublished_changes(db)
    latest_pub = (
        db.query(func.max(HomepageSection.updated_at))
        .filter(HomepageSection.is_published == True)
        .scalar()
    )
    return HomepageConfigResponse(
        sections=serialized_sections,
        is_published=False,
        has_unpublished_changes=has_changes,
        published_at=latest_pub,
    )


@router.get("/api/admin/homepage/catalog/products")
def admin_homepage_catalog_products(
    search: str | None = Query(None),
    category_id: int | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Search genuine catalog products for homepage curation."""
    query = (
        db.query(Product)
        .options(joinedload(Product.category), selectinload(Product.variants))
        .filter(Product.moderation_status == "APPROVED", Product.is_active == True)
    )
    if isinstance(category_id, int):
        query = query.filter(Product.category_id == category_id)
    if isinstance(search, str) and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(or_(Product.name.ilike(term), Product.description.ilike(term)))
    total = query.count()
    limit_val = limit if isinstance(limit, int) else 20
    offset_val = offset if isinstance(offset, int) else 0
    items = query.order_by(Product.id.desc()).offset(offset_val).limit(limit_val).all()
    serialized = [serialize_public_product_model(p) for p in items]
    return {"total": total, "items": serialized}


@router.get("/api/admin/homepage/catalog/categories")
def admin_homepage_catalog_categories(
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """List genuine catalog categories with real product counts for homepage curation."""
    categories = db.query(Category).order_by(Category.name.asc()).all()
    cat_counts = dict(
        db.query(Product.category_id, func.count(Product.id))
        .filter(Product.moderation_status == "APPROVED", Product.is_active == True)
        .group_by(Product.category_id)
        .all()
    )
    return [serialize_category_model(c, cat_counts) for c in categories]


@router.put("/api/admin/homepage/sections/{section_key}", response_model=HomepageSectionResponse)
def update_admin_homepage_section(
    section_key: str,
    payload: HomepageSectionUpdatePayload,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Update section settings (title, subtitle, is_enabled, display_order, mode, max_items)."""
    init_homepage_sections(db)
    sec = (
        db.query(HomepageSection)
        .filter(HomepageSection.section_key == section_key, HomepageSection.is_published == False)
        .first()
    )
    if not sec:
        raise HTTPException(status_code=404, detail=f"Homepage section '{section_key}' not found.")

    if payload.title is not None:
        sec.title = payload.title.strip()
    if payload.subtitle is not None:
        sec.subtitle = payload.subtitle.strip()
    if payload.is_enabled is not None:
        sec.is_enabled = payload.is_enabled
    if payload.display_order is not None:
        sec.display_order = payload.display_order
    if payload.mode is not None:
        sec.mode = payload.mode
    if payload.max_items is not None:
        sec.max_items = payload.max_items

    sec.updated_at = datetime.now(timezone.utc)
    sec.updated_by_admin_id = current_user.id
    db.commit()
    db.refresh(sec)
    return serialize_homepage_section(db, sec, is_public=False)


@router.put("/api/admin/homepage/reorder")
def reorder_admin_homepage_sections(
    payload: HomepageReorderSectionsPayload,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Reorder multiple draft homepage sections at once."""
    init_homepage_sections(db)
    for item in payload.section_orders:
        s_key = item.get("section_key")
        order = item.get("display_order")
        if s_key and order is not None:
            sec = (
                db.query(HomepageSection)
                .filter(HomepageSection.section_key == s_key, HomepageSection.is_published == False)
                .first()
            )
            if sec:
                sec.display_order = int(order)
                sec.updated_at = datetime.now(timezone.utc)
                sec.updated_by_admin_id = current_user.id
    db.commit()
    return {"message": "Sections reordered successfully."}


@router.post("/api/admin/homepage/sections/{section_key}/items", response_model=HomepageItemResponse)
def add_admin_homepage_section_item(
    section_key: str,
    payload: HomepageItemCreatePayload,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Add a product or category item to a draft section."""
    init_homepage_sections(db)
    sec = (
        db.query(HomepageSection)
        .filter(HomepageSection.section_key == section_key, HomepageSection.is_published == False)
        .first()
    )
    if not sec:
        raise HTTPException(status_code=404, detail=f"Homepage section '{section_key}' not found.")

    max_order = (
        db.query(func.coalesce(func.max(HomepageSectionItem.display_order), 0))
        .filter(HomepageSectionItem.section_id == sec.id)
        .scalar()
    )
    order = payload.display_order if payload.display_order is not None else max_order + 1

    item = HomepageSectionItem(
        section_id=sec.id,
        product_id=payload.product_id,
        category_id=payload.category_id,
        display_order=order,
        badge_text=payload.badge_text.strip() if payload.badge_text else None,
        original_price=payload.original_price,
        deal_price=payload.deal_price,
        discount_percentage=payload.discount_percentage,
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_active=True,
    )
    db.add(item)
    sec.updated_at = datetime.now(timezone.utc)
    sec.updated_by_admin_id = current_user.id
    db.commit()
    db.refresh(item)

    cat_counts = dict(
        db.query(Product.category_id, func.count(Product.id))
        .filter(Product.moderation_status == "APPROVED", Product.is_active == True)
        .group_by(Product.category_id)
        .all()
    )
    prod_resp = serialize_public_product_model(item.product, item) if item.product else None
    cat_resp = serialize_category_model(item.category, cat_counts) if item.category else None
    return HomepageItemResponse(
        id=item.id,
        section_id=item.section_id,
        product_id=item.product_id,
        category_id=item.category_id,
        display_order=item.display_order,
        badge_text=item.badge_text,
        original_price=item.original_price,
        deal_price=item.deal_price,
        discount_percentage=item.discount_percentage,
        start_date=item.start_date,
        end_date=item.end_date,
        is_active=item.is_active,
        product=prod_resp,
        category=cat_resp,
    )


@router.put("/api/admin/homepage/sections/{section_key}/items/{item_id}", response_model=HomepageItemResponse)
def update_admin_homepage_section_item(
    section_key: str,
    item_id: int,
    payload: HomepageItemUpdatePayload,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Update a specific item in a draft section."""
    sec = (
        db.query(HomepageSection)
        .filter(HomepageSection.section_key == section_key, HomepageSection.is_published == False)
        .first()
    )
    if not sec:
        raise HTTPException(status_code=404, detail=f"Homepage section '{section_key}' not found.")

    item = (
        db.query(HomepageSectionItem)
        .filter(HomepageSectionItem.id == item_id, HomepageSectionItem.section_id == sec.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail=f"Item #{item_id} not found in section '{section_key}'.")

    if payload.display_order is not None:
        item.display_order = payload.display_order
    if payload.badge_text is not None:
        item.badge_text = payload.badge_text.strip() if payload.badge_text else None
    if payload.original_price is not None:
        item.original_price = payload.original_price
    if payload.deal_price is not None:
        item.deal_price = payload.deal_price
    if payload.discount_percentage is not None:
        item.discount_percentage = payload.discount_percentage
    if payload.start_date is not None:
        item.start_date = payload.start_date
    if payload.end_date is not None:
        item.end_date = payload.end_date
    if payload.is_active is not None:
        item.is_active = payload.is_active

    sec.updated_at = datetime.now(timezone.utc)
    sec.updated_by_admin_id = current_user.id
    db.commit()
    db.refresh(item)

    cat_counts = dict(
        db.query(Product.category_id, func.count(Product.id))
        .filter(Product.moderation_status == "APPROVED", Product.is_active == True)
        .group_by(Product.category_id)
        .all()
    )
    prod_resp = serialize_public_product_model(item.product, item) if item.product else None
    cat_resp = serialize_category_model(item.category, cat_counts) if item.category else None
    return HomepageItemResponse(
        id=item.id,
        section_id=item.section_id,
        product_id=item.product_id,
        category_id=item.category_id,
        display_order=item.display_order,
        badge_text=item.badge_text,
        original_price=item.original_price,
        deal_price=item.deal_price,
        discount_percentage=item.discount_percentage,
        start_date=item.start_date,
        end_date=item.end_date,
        is_active=item.is_active,
        product=prod_resp,
        category=cat_resp,
    )


@router.delete("/api/admin/homepage/sections/{section_key}/items/{item_id}")
def delete_admin_homepage_section_item(
    section_key: str,
    item_id: int,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Delete an item from a draft section."""
    sec = (
        db.query(HomepageSection)
        .filter(HomepageSection.section_key == section_key, HomepageSection.is_published == False)
        .first()
    )
    if not sec:
        raise HTTPException(status_code=404, detail=f"Homepage section '{section_key}' not found.")

    item = (
        db.query(HomepageSectionItem)
        .filter(HomepageSectionItem.id == item_id, HomepageSectionItem.section_id == sec.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail=f"Item #{item_id} not found in section '{section_key}'.")

    db.delete(item)
    sec.updated_at = datetime.now(timezone.utc)
    sec.updated_by_admin_id = current_user.id
    db.commit()
    return {"message": "Item deleted from homepage section successfully."}


@router.put("/api/admin/homepage/sections/{section_key}/items/reorder")
def reorder_admin_homepage_section_items(
    section_key: str,
    payload: HomepageReorderItemsPayload,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Reorder items within a draft section."""
    sec = (
        db.query(HomepageSection)
        .filter(HomepageSection.section_key == section_key, HomepageSection.is_published == False)
        .first()
    )
    if not sec:
        raise HTTPException(status_code=404, detail=f"Homepage section '{section_key}' not found.")

    for it_order in payload.item_orders:
        it_id = it_order.get("id")
        order = it_order.get("display_order")
        if it_id and order is not None:
            it = (
                db.query(HomepageSectionItem)
                .filter(HomepageSectionItem.id == int(it_id), HomepageSectionItem.section_id == sec.id)
                .first()
            )
            if it:
                it.display_order = int(order)
    sec.updated_at = datetime.now(timezone.utc)
    sec.updated_by_admin_id = current_user.id
    db.commit()
    return {"message": "Items reordered successfully."}


@router.post("/api/admin/homepage/publish", response_model=HomepageConfigResponse)
def publish_admin_homepage(
    request: Request,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Atomically publish draft homepage configuration to the live buyer storefront."""
    init_homepage_sections(db)
    draft_sections = db.query(HomepageSection).filter(HomepageSection.is_published == False).all()
    now = datetime.now(timezone.utc)

    for draft_sec in draft_sections:
        pub_sec = (
            db.query(HomepageSection)
            .filter(HomepageSection.section_key == draft_sec.section_key, HomepageSection.is_published == True)
            .first()
        )
        if not pub_sec:
            pub_sec = HomepageSection(
                section_key=draft_sec.section_key,
                is_published=True,
            )
            db.add(pub_sec)
            db.flush()

        pub_sec.title = draft_sec.title
        pub_sec.subtitle = draft_sec.subtitle
        pub_sec.is_enabled = draft_sec.is_enabled
        pub_sec.display_order = draft_sec.display_order
        pub_sec.mode = draft_sec.mode
        pub_sec.max_items = draft_sec.max_items
        pub_sec.updated_at = now
        pub_sec.updated_by_admin_id = current_user.id

        # Delete existing published items and copy draft items
        db.query(HomepageSectionItem).filter(HomepageSectionItem.section_id == pub_sec.id).delete()
        db.flush()

        draft_items = (
            db.query(HomepageSectionItem)
            .filter(HomepageSectionItem.section_id == draft_sec.id)
            .order_by(HomepageSectionItem.display_order.asc(), HomepageSectionItem.id.asc())
            .all()
        )
        for di in draft_items:
            pi = HomepageSectionItem(
                section_id=pub_sec.id,
                product_id=di.product_id,
                category_id=di.category_id,
                display_order=di.display_order,
                badge_text=di.badge_text,
                original_price=di.original_price,
                deal_price=di.deal_price,
                discount_percentage=di.discount_percentage,
                start_date=di.start_date,
                end_date=di.end_date,
                is_active=di.is_active,
            )
            db.add(pi)

    record_admin_audit(
        db=db,
        admin_user=current_user,
        action="PUBLISH_HOMEPAGE",
        entity_type="HOMEPAGE",
        entity_id=None,
        previous_value={"is_published": True},
        new_value={"published_at": now.isoformat()},
        reason="Published draft homepage layout and curated sections to live buyer storefront",
        request=request,
    )
    db.commit()

    pub_sections = (
        db.query(HomepageSection)
        .filter(HomepageSection.is_published == True)
        .order_by(HomepageSection.display_order.asc(), HomepageSection.id.asc())
        .all()
    )
    batch = _homepage_serialization_batch(db, pub_sections, is_public=False)
    serialized = [serialize_homepage_section(db, s, is_public=False, **batch[s.id]) for s in pub_sections]
    return HomepageConfigResponse(
        sections=serialized,
        is_published=True,
        has_unpublished_changes=False,
        published_at=now,
    )


@router.post("/api/admin/homepage/discard-draft", response_model=HomepageConfigResponse)
def discard_admin_homepage_draft(
    request: Request,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Atomically discard unpublished draft changes and revert to live published configuration."""
    init_homepage_sections(db)
    pub_sections = db.query(HomepageSection).filter(HomepageSection.is_published == True).all()
    draft_sections = db.query(HomepageSection).filter(HomepageSection.is_published == False).all()
    now = datetime.now(timezone.utc)

    # Delete all draft items and draft sections
    for ds in draft_sections:
        db.query(HomepageSectionItem).filter(HomepageSectionItem.section_id == ds.id).delete()
        db.delete(ds)
    db.flush()

    # Re-clone published sections to draft
    for ps in pub_sections:
        ds = HomepageSection(
            section_key=ps.section_key,
            title=ps.title,
            subtitle=ps.subtitle,
            is_enabled=ps.is_enabled,
            display_order=ps.display_order,
            mode=ps.mode,
            max_items=ps.max_items,
            is_published=False,
            updated_at=now,
            updated_by_admin_id=current_user.id,
        )
        db.add(ds)
        db.flush()

        pub_items = (
            db.query(HomepageSectionItem)
            .filter(HomepageSectionItem.section_id == ps.id)
            .order_by(HomepageSectionItem.display_order.asc(), HomepageSectionItem.id.asc())
            .all()
        )
        for pi in pub_items:
            di = HomepageSectionItem(
                section_id=ds.id,
                product_id=pi.product_id,
                category_id=pi.category_id,
                display_order=pi.display_order,
                badge_text=pi.badge_text,
                original_price=pi.original_price,
                deal_price=pi.deal_price,
                discount_percentage=pi.discount_percentage,
                start_date=pi.start_date,
                end_date=pi.end_date,
                is_active=pi.is_active,
            )
            db.add(di)

    record_admin_audit(
        db=db,
        admin_user=current_user,
        action="DISCARD_HOMEPAGE_DRAFT",
        entity_type="HOMEPAGE",
        entity_id=None,
        previous_value={"has_unpublished_changes": True},
        new_value={"has_unpublished_changes": False},
        reason="Discarded draft homepage changes and restored from live published configuration",
        request=request,
    )
    db.commit()

    draft_secs = (
        db.query(HomepageSection)
        .filter(HomepageSection.is_published == False)
        .order_by(HomepageSection.display_order.asc(), HomepageSection.id.asc())
        .all()
    )
    batch = _homepage_serialization_batch(db, draft_secs, is_public=False)
    serialized = [serialize_homepage_section(db, s, is_public=False, **batch[s.id]) for s in draft_secs]
    latest_pub = (
        db.query(func.max(HomepageSection.updated_at))
        .filter(HomepageSection.is_published == True)
        .scalar()
    )
    return HomepageConfigResponse(
        sections=serialized,
        is_published=False,
        has_unpublished_changes=False,
        published_at=latest_pub,
    )
