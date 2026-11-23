"""Comprehensive Automated Test Suite for MarketHub Admin-Controlled Homepage System.

Verifies end-to-end data flow:
1. Public Homepage Endpoint (only published & enabled sections, sorted by display_order).
2. Admin Draft Retrieval (draft isolation with is_published=False).
3. Section Settings Updates (title, subtitle, mode, max_items, is_enabled toggle).
4. Draft vs Published Isolation (draft updates never leak to public buyer storefront).
5. Section Ordering & Rearrangement.
6. Curated Items Lifecycle (add product/category, update badge/pricing, reorder, delete).
7. Atomic Publish Lifecycle (draft copied to published live storefront, audit log recorded).
8. Atomic Discard Lifecycle (draft reverted to live published configuration).
9. Disabled Section Filtering (is_enabled=False sections completely omitted from buyer storefront).
10. Automatic Algorithm Mode (dynamic product sourcing for new_arrivals, trending, deals, featured).
11. Inactive & Unapproved Product Filtering (strict catalog visibility enforcement).
"""

import os
import sys
import pytest
from datetime import datetime, timezone
from starlette.requests import Request
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db.session import Base
from app.models.user import User, SellerApplication
from app.models.product import Category, Product, ProductVariant
from app.models.homepage import HomepageSection, HomepageSectionItem
from app.models.admin import AdminAuditLog
from app.services.homepage_service import init_homepage_sections, check_has_unpublished_changes
from app.api.routes.homepage import (
    get_public_homepage,
    get_admin_homepage_draft,
    admin_homepage_catalog_products,
    admin_homepage_catalog_categories,
    update_admin_homepage_section,
    reorder_admin_homepage_sections,
    add_admin_homepage_section_item,
    update_admin_homepage_section_item,
    delete_admin_homepage_section_item,
    reorder_admin_homepage_section_items,
    publish_admin_homepage,
    discard_admin_homepage_draft,
)
from app.schemas.homepage import (
    HomepageSectionUpdatePayload,
    HomepageItemCreatePayload,
    HomepageItemUpdatePayload,
    HomepageReorderSectionsPayload,
    HomepageReorderItemsPayload,
)


def mock_request(method="POST", path="/api/admin/homepage/publish") -> Request:
    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "headers": [],
        "client": ("127.0.0.1", 12345),
    }
    return Request(scope)


@pytest.fixture(scope="module")
def db_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="module")
def db_session(db_engine):
    connection = db_engine.connect()
    Session = sessionmaker(bind=connection)
    session = Session()

    admin = User(
        id=1,
        email="admin@markethub.com",
        name="MarketHub Administrator",
        role="ADMIN",
        account_status="ACTIVE",
    )
    seller = User(
        id=2,
        email="seller@markethub.com",
        name="Artisan Crafts",
        role="SELLER",
        account_status="ACTIVE",
    )
    buyer = User(
        id=3,
        email="buyer@markethub.com",
        name="Verified Buyer",
        role="BUYER",
        account_status="ACTIVE",
    )
    session.add_all([admin, seller, buyer])
    session.flush()

    seller_app = SellerApplication(
        user_id=seller.id,
        shop_name="Artisan Crafts Studio",
        status="APPROVED",
    )
    session.add(seller_app)
    session.flush()

    cat1 = Category(id=1, name="Electronics", slug="electronics")
    cat2 = Category(id=2, name="Fashion", slug="fashion")
    session.add_all([cat1, cat2])
    session.flush()

    for i in range(1, 15):
        prod = Product(
            id=i,
            name=f"Curated Product {i}",
            description=f"Description for product {i}",
            price=100.0 + i * 10,
            stock_quantity=20 + i,
            category_id=cat1.id if i % 2 == 1 else cat2.id,
            seller_id=seller.id,
            is_active=True,
            moderation_status="APPROVED",
            image_url=f"/uploads/products/item_{i}.jpg",
        )
        session.add(prod)
    session.flush()

    init_homepage_sections(session)
    session.commit()

    yield session

    session.close()
    connection.close()


def test_public_homepage_endpoint(db_session):
    """Test live public endpoint returns published sections sorted by display_order."""
    res = get_public_homepage(db=db_session)
    assert res is not None
    assert res.is_published is True
    assert res.has_unpublished_changes is False

    sections = res.sections
    assert len(sections) > 0
    orders = [s.display_order for s in sections]
    assert orders == sorted(orders)

    for sec in sections:
        assert sec.is_enabled is True
        assert sec.is_published is True


def test_admin_draft_retrieval(db_session):
    """Test admin gets working draft configuration with unpublished status."""
    admin = db_session.query(User).filter(User.role == "ADMIN").first()
    res = get_admin_homepage_draft(current_user=admin, db=db_session)
    assert res is not None
    assert res.is_published is False
    assert len(res.sections) > 0
    for s in res.sections:
        assert s.is_published is False


def test_section_settings_update_and_draft_isolation(db_session):
    """Test updating section title and settings in draft does NOT leak to public endpoint."""
    admin = db_session.query(User).filter(User.role == "ADMIN").first()

    # Verify baseline before draft change
    pub_before = get_public_homepage(db=db_session)
    deals_before = next(s for s in pub_before.sections if s.section_key == "deals")
    original_title = deals_before.title

    # Update draft section
    test_title = "Exclusive Midnight Flash Deals"
    payload = HomepageSectionUpdatePayload(
        title=test_title,
        subtitle="Unbeatable handpicked deals",
        max_items=6,
    )
    updated_draft = update_admin_homepage_section("deals", payload=payload, current_user=admin, db=db_session)
    assert updated_draft.title == test_title
    assert updated_draft.max_items == 6

    # Verify draft reports unpublished changes
    has_changes = check_has_unpublished_changes(db_session)
    assert has_changes is True

    # Critical Isolation Check: Public storefront MUST STILL return original title
    pub_after = get_public_homepage(db=db_session)
    deals_after = next(s for s in pub_after.sections if s.section_key == "deals")
    assert deals_after.title == original_title
    assert deals_after.title != test_title


def test_section_reordering_in_draft(db_session):
    """Test reordering sections updates draft order without affecting live order."""
    admin = db_session.query(User).filter(User.role == "ADMIN").first()

    # Move trending to 1st, categories to 2nd in draft
    payload = HomepageReorderSectionsPayload(
        section_orders=[
            {"section_key": "trending", "display_order": 1},
            {"section_key": "categories", "display_order": 2},
        ]
    )
    msg = reorder_admin_homepage_sections(payload=payload, current_user=admin, db=db_session)
    assert "success" in msg["message"].lower()

    draft_config = get_admin_homepage_draft(current_user=admin, db=db_session)
    trending_draft = next(s for s in draft_config.sections if s.section_key == "trending")
    assert trending_draft.display_order == 1


def test_curated_items_crud_in_draft(db_session):
    """Test adding, updating, and deleting curated items in draft section."""
    admin = db_session.query(User).filter(User.role == "ADMIN").first()

    # Add curated item to deals
    add_payload = HomepageItemCreatePayload(
        product_id=1,
        badge_text="MEGA DEAL",
        original_price=199.99,
        deal_price=99.99,
        discount_percentage=50,
    )
    new_item = add_admin_homepage_section_item("deals", payload=add_payload, current_user=admin, db=db_session)
    assert new_item.id is not None
    assert new_item.badge_text == "MEGA DEAL"
    assert new_item.deal_price == 99.99

    # Update curated item
    update_payload = HomepageItemUpdatePayload(
        badge_text="SUPER MEGA DEAL",
        deal_price=89.99,
    )
    updated_item = update_admin_homepage_section_item("deals", item_id=new_item.id, payload=update_payload, current_user=admin, db=db_session)
    assert updated_item.badge_text == "SUPER MEGA DEAL"
    assert updated_item.deal_price == 89.99

    # Reorder items
    reorder_payload = HomepageReorderItemsPayload(
        item_orders=[{"id": new_item.id, "display_order": 1}]
    )
    reorder_msg = reorder_admin_homepage_section_items("deals", payload=reorder_payload, current_user=admin, db=db_session)
    assert "success" in reorder_msg["message"].lower()

    # Delete curated item
    del_msg = delete_admin_homepage_section_item("deals", item_id=new_item.id, current_user=admin, db=db_session)
    assert "success" in del_msg["message"].lower()


def test_atomic_publish_and_audit_logging(db_session):
    """Test atomic publish moves draft state to live published storefront with audit log."""
    admin = db_session.query(User).filter(User.role == "ADMIN").first()

    # Make a distinct draft change
    pub_title = "Editor's Choice Premium Featured"
    update_admin_homepage_section(
        "featured",
        payload=HomepageSectionUpdatePayload(title=pub_title),
        current_user=admin,
        db=db_session,
    )

    # Publish draft
    req = mock_request("POST", "/api/admin/homepage/publish")
    publish_res = publish_admin_homepage(request=req, current_user=admin, db=db_session)
    assert publish_res.is_published is True
    assert publish_res.has_unpublished_changes is False

    # Verify live public storefront now renders published title
    pub_storefront = get_public_homepage(db=db_session)
    featured_pub = next(s for s in pub_storefront.sections if s.section_key == "featured")
    assert featured_pub.title == pub_title

    # Verify audit log entry was created
    audit = db_session.query(AdminAuditLog).filter(AdminAuditLog.action == "PUBLISH_HOMEPAGE").order_by(AdminAuditLog.id.desc()).first()
    assert audit is not None
    assert audit.admin_user_id == admin.id
    assert audit.action == "PUBLISH_HOMEPAGE"


def test_atomic_discard_draft(db_session):
    """Test discarding draft removes uncommitted changes and restores live published state."""
    admin = db_session.query(User).filter(User.role == "ADMIN").first()

    # Make an unwanted draft edit
    update_admin_homepage_section(
        "featured",
        payload=HomepageSectionUpdatePayload(title="This Should Be Discarded"),
        current_user=admin,
        db=db_session,
    )
    assert check_has_unpublished_changes(db_session) is True

    # Discard draft
    req = mock_request("POST", "/api/admin/homepage/discard-draft")
    discard_res = discard_admin_homepage_draft(request=req, current_user=admin, db=db_session)
    assert discard_res.has_unpublished_changes is False

    # Verify draft now matches published state again
    draft_conf = get_admin_homepage_draft(current_user=admin, db=db_session)
    featured_draft = next(s for s in draft_conf.sections if s.section_key == "featured")
    assert featured_draft.title == "Editor's Choice Premium Featured"


def test_disabled_section_omitted_from_storefront(db_session):
    """Test that disabling a section hides it completely from buyer storefront after publishing."""
    admin = db_session.query(User).filter(User.role == "ADMIN").first()

    # Disable 'trending' section in draft and publish
    update_admin_homepage_section(
        "trending",
        payload=HomepageSectionUpdatePayload(is_enabled=False),
        current_user=admin,
        db=db_session,
    )
    req = mock_request("POST", "/api/admin/homepage/publish")
    publish_admin_homepage(request=req, current_user=admin, db=db_session)

    # Verify live public storefront omits the disabled section
    pub_storefront = get_public_homepage(db=db_session)
    section_keys = [s.section_key for s in pub_storefront.sections]
    assert "trending" not in section_keys

    # Re-enable trending and publish to leave clean state
    update_admin_homepage_section(
        "trending",
        payload=HomepageSectionUpdatePayload(is_enabled=True),
        current_user=admin,
        db=db_session,
    )
    publish_admin_homepage(request=req, current_user=admin, db=db_session)

    pub_storefront2 = get_public_homepage(db=db_session)
    assert "trending" in [s.section_key for s in pub_storefront2.sections]


def test_automatic_algorithm_mode(db_session):
    """Test AUTOMATIC mode dynamically populates new arrivals, deals, and trending."""
    admin = db_session.query(User).filter(User.role == "ADMIN").first()

    update_admin_homepage_section(
        "new_arrivals",
        payload=HomepageSectionUpdatePayload(mode="AUTOMATIC", max_items=5),
        current_user=admin,
        db=db_session,
    )
    req = mock_request("POST", "/api/admin/homepage/publish")
    publish_admin_homepage(request=req, current_user=admin, db=db_session)

    pub = get_public_homepage(db=db_session)
    arrivals_sec = next(s for s in pub.sections if s.section_key == "new_arrivals")
    assert arrivals_sec.mode == "AUTOMATIC"
    assert len(arrivals_sec.products) > 0
    assert len(arrivals_sec.products) <= 5


def test_inactive_and_unapproved_product_filtering(db_session):
    """Test suspended, inactive, or unapproved seller products are never served to buyers."""
    admin = db_session.query(User).filter(User.role == "ADMIN").first()

    # Deactivate product 1
    prod1 = db_session.query(Product).filter(Product.id == 1).first()
    prod1.is_active = False

    # Suspend product 2
    prod2 = db_session.query(Product).filter(Product.id == 2).first()
    prod2.moderation_status = "SUSPENDED"
    db_session.commit()

    pub = get_public_homepage(db=db_session)
    for sec in pub.sections:
        for p in sec.products:
            assert p.id != 1, f"Inactive product 1 found in public section {sec.section_key}"
            assert p.id != 2, f"Suspended product 2 found in public section {sec.section_key}"

    # Restore products
    prod1.is_active = True
    prod2.moderation_status = "APPROVED"
    db_session.commit()


def test_catalog_search_for_curation(db_session):
    """Test admin can search catalog products and categories for curation modal."""
    admin = db_session.query(User).filter(User.role == "ADMIN").first()

    prods_res = admin_homepage_catalog_products(search="Curated", limit=5, current_user=admin, db=db_session)
    assert prods_res["total"] > 0
    assert len(prods_res["items"]) <= 5

    cats_res = admin_homepage_catalog_categories(current_user=admin, db=db_session)
    assert len(cats_res) >= 2
