"""Pytest suite for MarketHub Admin-Controlled Homepage Management System."""

import os
import sys
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi import HTTPException
from starlette.requests import Request

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db.session import Base
from app.models.user import User
from app.models.product import Category, Product
from app.models.homepage import HomepageSection, HomepageSectionItem
from app.models.admin import AdminAuditLog
from app.core.dependencies import get_current_admin
from app.services.homepage_service import init_homepage_sections
from app.api.routes.homepage import get_public_homepage
from app.api.routes.admin import (
    get_admin_homepage_draft,
    admin_homepage_catalog_products,
    admin_homepage_catalog_categories,
    update_admin_homepage_section,
    publish_admin_homepage,
    discard_admin_homepage_draft,
)
from app.schemas.homepage import (
    HomepageSectionUpdatePayload,
)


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

    # Seed Admin, Buyer, and Seller users
    admin = User(
        id=1,
        email="admin@markethub.com",
        name="MarketHub Administrator",
        role="ADMIN",
        account_status="ACTIVE",
    )
    buyer = User(
        id=2,
        email="buyer@markethub.com",
        name="Test Buyer",
        role="BUYER",
        account_status="ACTIVE",
    )
    seller = User(
        id=3,
        email="seller@markethub.com",
        name="Test Seller",
        role="SELLER",
        account_status="ACTIVE",
    )
    session.add_all([admin, buyer, seller])
    session.commit()

    # Seed category & product
    cat = Category(id=1, name="Electronics", slug="electronics")
    session.add(cat)
    session.commit()

    prod = Product(
        id=1,
        name="Wireless Headphones",
        price=1999,
        stock_quantity=25,
        category_id=cat.id,
        seller_id=seller.id,
        is_active=True,
        moderation_status="APPROVED",
    )
    session.add(prod)
    session.commit()

    # Seed default homepage sections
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


def test_admin_homepage_authorization(db_session):
    """Test RBAC permission enforcement on admin homepage endpoints."""
    admin = db_session.query(User).filter(User.role == "ADMIN").first()
    buyer = db_session.query(User).filter(User.role == "BUYER").first()
    seller = db_session.query(User).filter(User.role == "SELLER").first()

    # Non-admin users cannot access admin endpoints
    with pytest.raises(HTTPException) as exc_buyer:
        get_current_admin(current_user=buyer)
    assert exc_buyer.value.status_code == 403

    with pytest.raises(HTTPException) as exc_seller:
        get_current_admin(current_user=seller)
    assert exc_seller.value.status_code == 403

    # Admin access succeeds
    admin_user = get_current_admin(current_user=admin)
    assert admin_user.id == admin.id

    draft_config = get_admin_homepage_draft(current_user=admin, db=db_session)
    assert draft_config is not None
    assert draft_config.is_published is False
    assert len(draft_config.sections) > 0


def test_admin_catalog_search(db_session):
    """Test searching catalog products for admin picker."""
    admin = db_session.query(User).filter(User.role == "ADMIN").first()
    res = admin_homepage_catalog_products(
        search="Wireless",
        category_id=None,
        limit=10,
        offset=0,
        current_user=admin,
        db=db_session,
    )
    assert res["total"] > 0
    assert len(res["items"]) > 0
    first = res["items"][0]
    assert first.id == 1
    assert first.name == "Wireless Headphones"
    assert first.price == 1999


def test_admin_catalog_categories(db_session):
    """Test fetching catalog categories for admin picker."""
    admin = db_session.query(User).filter(User.role == "ADMIN").first()
    cats = admin_homepage_catalog_categories(current_user=admin, db=db_session)
    assert len(cats) > 0
    assert cats[0].id == 1
    assert cats[0].name == "Electronics"


def test_admin_draft_publish_and_discard_lifecycle(db_session):
    """Comprehensive test of draft edits, atomic publishing, audit logging, and discarding."""
    admin = db_session.query(User).filter(User.role == "ADMIN").first()
    mock_request = Request({"type": "http", "client": ("127.0.0.1", 12345), "headers": []})

    # 1. Clean baseline discard
    discard_admin_homepage_draft(request=mock_request, current_user=admin, db=db_session)

    # 2. Update section title in draft
    test_title = "Flash Deals & Limited Steals"
    payload = HomepageSectionUpdatePayload(title=test_title, subtitle="Curated daily bargains")
    updated_sec = update_admin_homepage_section(
        section_key="deals",
        payload=payload,
        current_user=admin,
        db=db_session,
    )
    assert updated_sec.title == test_title

    # 3. Verify draft indicates unpublished changes
    res_draft = get_admin_homepage_draft(current_user=admin, db=db_session)
    assert res_draft.has_unpublished_changes is True

    # 4. Verify live public endpoint still returns original title
    res_pub_before = get_public_homepage(db=db_session)
    deals_sec_before = next(s for s in res_pub_before.sections if s.section_key == "deals")
    assert deals_sec_before.title != test_title

    # 5. Publish draft
    res_publish = publish_admin_homepage(request=mock_request, current_user=admin, db=db_session)
    assert res_publish.has_unpublished_changes is False

    # 6. Verify audit log entry was created
    latest_log = db_session.query(AdminAuditLog).order_by(AdminAuditLog.id.desc()).first()
    assert latest_log is not None
    assert latest_log.action == "PUBLISH_HOMEPAGE"

    # 7. Verify live public endpoint now reflects published title
    res_pub_after = get_public_homepage(db=db_session)
    deals_sec_after = next(s for s in res_pub_after.sections if s.section_key == "deals")
    assert deals_sec_after.title == test_title

    # 8. Test Discard Draft
    update_admin_homepage_section(
        section_key="deals",
        payload=HomepageSectionUpdatePayload(title="This Title Will Be Discarded"),
        current_user=admin,
        db=db_session,
    )
    res_draft2 = get_admin_homepage_draft(current_user=admin, db=db_session)
    assert res_draft2.has_unpublished_changes is True

    # Call discard draft
    res_discard = discard_admin_homepage_draft(request=mock_request, current_user=admin, db=db_session)
    assert res_discard.has_unpublished_changes is False
    deals_sec_discarded = next(s for s in res_discard.sections if s.section_key == "deals")
    assert deals_sec_discarded.title == test_title
